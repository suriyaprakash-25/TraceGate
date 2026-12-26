"""Production-ready storage, queue, cache, and RBAC protocols + in-memory adapters (DIP/OCP)."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any, Literal, Protocol, runtime_checkable

Role = Literal["viewer", "investigator", "approver", "admin"]


@dataclass(frozen=True)
class Principal:
    """Authenticated caller identity used for RBAC enforcement."""

    subject: str
    role: Role
    email: str | None = None


@runtime_checkable
class InvestigationStore(Protocol):
    def save(self, investigation_id: str, record: dict[str, Any]) -> None: ...
    def get(self, investigation_id: str) -> dict[str, Any] | None: ...


@runtime_checkable
class ApprovalStore(Protocol):
    def save_decision(self, investigation_id: str, decision_record: dict[str, Any]) -> None: ...
    def get_decisions(self, investigation_id: str) -> list[dict[str, Any]]: ...


@runtime_checkable
class QueuePublisher(Protocol):
    def publish(self, topic: str, payload: dict[str, Any]) -> str: ...


@runtime_checkable
class AuthProvider(Protocol):
    def authorize(self, principal: Principal, required_roles: frozenset[Role]) -> None: ...


class InMemoryInvestigationStore:
    """Thread-safe reference `InvestigationStore` (swap with PostgreSQL in prod)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, dict[str, Any]] = {}

    def save(self, investigation_id: str, record: dict[str, Any]) -> None:
        with self._lock:
            self._records[investigation_id] = dict(record)

    def get(self, investigation_id: str) -> dict[str, Any] | None:
        with self._lock:
            found = self._records.get(investigation_id)
            return dict(found) if found is not None else None


class InMemoryApprovalStore:
    """Thread-safe append-only reference `ApprovalStore` (swap with ACID PostgreSQL in prod)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._decisions: dict[str, list[dict[str, Any]]] = {}

    def save_decision(self, investigation_id: str, decision_record: dict[str, Any]) -> None:
        with self._lock:
            self._decisions.setdefault(investigation_id, []).append(dict(decision_record))

    def get_decisions(self, investigation_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(item) for item in self._decisions.get(investigation_id, [])]


class InMemoryQueuePublisher:
    """Reference `QueuePublisher` capturing async job envelopes (swap with Pub/Sub/SQS/Kafka)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.messages: list[tuple[str, str, dict[str, Any]]] = []

    def publish(self, topic: str, payload: dict[str, Any]) -> str:
        with self._lock:
            msg_id = f"MSG-{len(self.messages) + 1:05d}"
            self.messages.append((msg_id, topic, dict(payload)))
            return msg_id


class RBACAuthProvider:
    """Minimal role-based access control guard (pair with OIDC/SSO JWT verification in prod)."""

    def authorize(self, principal: Principal, required_roles: frozenset[Role]) -> None:
        if principal.role not in required_roles:
            raise PermissionError(
                f"Role '{principal.role}' is not authorized for this operation "
                f"(required: {', '.join(sorted(required_roles))})."
            )
