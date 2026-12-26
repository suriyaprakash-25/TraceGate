"""Dependency-injection container for TraceGate's investigation graph (DIP/OCP)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.adapters.bundle_adapter import BundleAdapter
from app.core.interfaces import IncidentAdapter
from app.playbooks import PlaybookRegistry, build_default_playbook_registry
from app.security.policy import ToolPolicy
from app.utils.resilience import InvestigationEventBus

AdapterFactory = Callable[[Path], IncidentAdapter]
PolicyFactory = Callable[[], ToolPolicy]


@dataclass(frozen=True)
class InvestigationDependencies:
    """
    Runtime dependencies injected into the 12-stage LangGraph workflow.

    Enables true Dependency Inversion (DIP) and deterministic test doubles
    without monkeypatching module globals.
    """

    adapter_factory: AdapterFactory
    tool_policy_factory: PolicyFactory
    playbook_registry: PlaybookRegistry
    event_bus: InvestigationEventBus | None = None


def build_default_dependencies(
    *,
    event_bus: InvestigationEventBus | None = None,
) -> InvestigationDependencies:
    """Construct default production-safe, read-only dependencies."""
    return InvestigationDependencies(
        adapter_factory=lambda path: BundleAdapter(path),
        tool_policy_factory=ToolPolicy,
        playbook_registry=build_default_playbook_registry(),
        event_bus=event_bus,
    )
