"""Decoupled, framework-agnostic API service supporting async dispatch, stores, and RBAC."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.dependencies import InvestigationDependencies, build_default_dependencies
from app.core.storage import (
    ApprovalStore,
    AuthProvider,
    InMemoryApprovalStore,
    InMemoryInvestigationStore,
    InMemoryQueuePublisher,
    InvestigationStore,
    Principal,
    QueuePublisher,
    RBACAuthProvider,
    Role,
)
from app.main import run_investigation
from app.reporting.decision_gate import HumanDecision, record_human_decision
from app.utils.async_runner import AsyncInvestigationDispatcher
from app.utils.time_utils import utc_now_iso

READ_ROLES: frozenset[Role] = frozenset({"viewer", "investigator", "approver", "admin"})
SUBMIT_ROLES: frozenset[Role] = frozenset({"investigator", "approver", "admin"})
APPROVE_ROLES: frozenset[Role] = frozenset({"approver", "admin"})


class InvestigationAPIService:
    """
    Production-ready service boundary separating UI from worker execution.

    Uses injected `InvestigationStore`, `ApprovalStore`, `QueuePublisher`,
    `AuthProvider`, `InvestigationDependencies`, and `AsyncInvestigationDispatcher`
    so Postgres, Redis, Pub/Sub/SQS, and OIDC/SSO drop in without changing business logic.
    """

    def __init__(
        self,
        *,
        investigation_store: InvestigationStore | None = None,
        approval_store: ApprovalStore | None = None,
        queue_publisher: QueuePublisher | None = None,
        auth_provider: AuthProvider | None = None,
        dependencies: InvestigationDependencies | None = None,
        max_workers: int = 2,
    ) -> None:
        self.investigation_store = investigation_store or InMemoryInvestigationStore()
        self.approval_store = approval_store or InMemoryApprovalStore()
        self.queue_publisher = queue_publisher or InMemoryQueuePublisher()
        self.auth_provider = auth_provider or RBACAuthProvider()
        self.dependencies = dependencies or build_default_dependencies()
        self.dispatcher = AsyncInvestigationDispatcher(max_workers=max_workers)

    def healthz(self) -> dict[str, Any]:
        return {"status": "ok", "mode": "read_only", "actions_executed": 0}

    def readyz(self) -> dict[str, Any]:
        return {
            "status": "ready",
            "mode": "read_only",
            "playbook_count": len(self.dependencies.playbook_registry.list_classes()),
            "timestamp": utc_now_iso(),
        }

    def submit_investigation(
        self,
        *,
        principal: Principal,
        bundle_path: str | Path | None = None,
        raw_incident: dict[str, Any] | None = None,
        deterministic_mode: bool = True,
        wait: bool = False,
    ) -> dict[str, Any]:
        """Accept an alert/bundle, enqueue async worker execution, and return 202 envelope."""
        self.auth_provider.authorize(principal, SUBMIT_ROLES)
        job_id = f"JOB-{uuid4().hex[:10].upper()}"
        msg_id = self.queue_publisher.publish(
            "tracegate.investigations",
            {
                "job_id": job_id,
                "submitted_by": principal.subject,
                "bundle_path": str(bundle_path) if bundle_path else None,
                "deterministic_mode": deterministic_mode,
                "submitted_at": utc_now_iso(),
            },
        )
        self.investigation_store.save(
            job_id,
            {
                "job_id": job_id,
                "status": "queued",
                "message_id": msg_id,
                "submitted_by": principal.subject,
                "submitted_at": utc_now_iso(),
            },
        )

        def _execute() -> dict[str, Any]:
            result = run_investigation(
                bundle_path=bundle_path,
                raw_incident=raw_incident,
                deterministic_mode=deterministic_mode,
                dependencies=self.dependencies,
            )
            self.investigation_store.save(
                job_id,
                {
                    "job_id": job_id,
                    "status": result.get("final_status", "completed"),
                    "message_id": msg_id,
                    "submitted_by": principal.subject,
                    "completed_at": utc_now_iso(),
                    "result": result,
                },
            )
            return result

        future = self.dispatcher.submit(_execute)
        if wait:
            future.result(timeout=30)
            record = self.investigation_store.get(job_id) or {"job_id": job_id, "status": "completed"}
            return {"http_status": 200, **record}

        return {
            "http_status": 202,
            "job_id": job_id,
            "status": "accepted",
            "message_id": msg_id,
            "safety": {"mode": "read_only", "actions_executed": []},
        }

    def get_investigation(self, job_id: str, *, principal: Principal) -> dict[str, Any] | None:
        self.auth_provider.authorize(principal, READ_ROLES)
        record = self.investigation_store.get(job_id)
        if record is None:
            return None
        record["decisions"] = self.approval_store.get_decisions(job_id)
        return record

    def record_decision(
        self,
        job_id: str,
        *,
        principal: Principal,
        decision: HumanDecision,
        notes: str = "",
    ) -> dict[str, Any]:
        """RBAC-protected non-executing human approval decision endpoint."""
        self.auth_provider.authorize(principal, APPROVE_ROLES)
        record = self.investigation_store.get(job_id)
        if record is None or not isinstance(record.get("result"), dict):
            raise KeyError(f"Investigation '{job_id}' not found or not yet completed.")
        pkg = record["result"].get("approval_package")
        if not isinstance(pkg, dict):
            raise ValueError(f"Investigation '{job_id}' has no approval package (stopped early).")

        updated = record_human_decision(
            pkg,
            decision=decision,
            reviewer=principal.subject,
            notes=notes,
        )
        self.approval_store.save_decision(job_id, updated["approval"])
        return {
            "job_id": job_id,
            "approval": updated["approval"],
            "safety": updated["safety"],
        }

    def shutdown(self) -> None:
        self.dispatcher.shutdown(wait=True)
