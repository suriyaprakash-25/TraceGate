"""Tests for DI container, live Observer EventBus wiring, static landing assets, and production API service."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.api.service import InvestigationAPIService
from app.core.dependencies import InvestigationDependencies, build_default_dependencies
from app.core.storage import Principal
from app.main import run_investigation
from app.playbooks.registry import FailureClassPlaybook, PlaybookRegistry
from app.security.policy import ToolPolicy
from app.ui.helpers import build_landing_context
from app.ui.landing_page import build_landing_page_html
from app.utils.resilience import InvestigationEventBus

INC2 = Path("data/practice_incidents/incident_002")


def test_event_bus_emits_live_stage_events_and_isolates_failing_subscriber() -> None:
    bus = InvestigationEventBus()
    received: list[dict] = []

    def bad_observer(event: dict) -> None:
        raise RuntimeError("telemetry sink down")

    def good_observer(event: dict) -> None:
        received.append(event)

    bus.subscribe(bad_observer)
    bus.subscribe(good_observer)

    deps = build_default_dependencies(event_bus=bus)
    result = run_investigation(bundle_path=INC2, dependencies=deps)

    assert result["final_status"] == "completed"
    stages = [ev["stage"] for ev in received]
    assert "normalize_signal" in stages
    assert "classify_signal" in stages
    assert "recommend_remediation" in stages
    assert "finalize_report" in stages
    assert len(received) == len(result["trace"])
    assert bus.observer_errors == len(received)


def test_di_container_accepts_custom_playbook_registry() -> None:
    custom_pb = FailureClassPlaybook(
        failure_class="custom_injected_class",
        display_name="Custom Injected Class",
        description="DI test playbook",
        escalation_guidance="Notify test team",
    )
    registry = PlaybookRegistry(fallback=custom_pb)
    deps = InvestigationDependencies(
        adapter_factory=build_default_dependencies().adapter_factory,
        tool_policy_factory=ToolPolicy,
        playbook_registry=registry,
    )
    result = run_investigation(bundle_path=INC2, dependencies=deps)
    assert result["playbook_used"] == "custom_injected_class"
    assert result["final_report"]["safety"]["actions_executed"] == []


def test_api_service_async_submit_health_and_rbac_approval_gate() -> None:
    svc = InvestigationAPIService(max_workers=2)
    try:
        assert svc.healthz()["status"] == "ok"
        assert svc.readyz()["status"] == "ready"

        viewer = Principal(subject="alice", role="viewer")
        investigator = Principal(subject="bob", role="investigator")
        approver = Principal(subject="carol", role="approver")

        # Viewer cannot submit investigations
        with pytest.raises(PermissionError):
            svc.submit_investigation(principal=viewer, bundle_path=INC2)

        # Investigator submits async -> 202 Accepted + queue message published
        accepted = svc.submit_investigation(principal=investigator, bundle_path=INC2, wait=False)
        assert accepted["http_status"] == 202
        assert accepted["status"] == "accepted"
        assert accepted["safety"]["actions_executed"] == []
        job_id = accepted["job_id"]
        assert len(svc.queue_publisher.messages) == 1  # type: ignore[attr-defined]

        # Wait via synchronous helper submit for deterministic RBAC check
        completed = svc.submit_investigation(principal=investigator, bundle_path=INC2, wait=True)
        assert completed["http_status"] == 200
        comp_id = completed["job_id"]

        # Viewer cannot approve
        with pytest.raises(PermissionError):
            svc.record_decision(
                comp_id,
                principal=viewer,
                decision="approved_for_manual_execution",
                notes="unauthorized attempt",
            )

        # Approver records non-executing decision
        dec = svc.record_decision(
            comp_id,
            principal=approver,
            decision="approved_for_manual_execution",
            notes="Verified diff and rollback plan",
        )
        assert dec["approval"]["status"] == "approved_for_manual_execution"
        assert dec["approval"]["executed"] is False
        assert dec["safety"]["actions_executed"] == []

        fetched = svc.get_investigation(comp_id, principal=viewer)
        assert fetched is not None and len(fetched["decisions"]) == 1
        assert svc.get_investigation(job_id, principal=viewer) is not None
    finally:
        svc.shutdown()


def test_landing_page_static_assets_render_with_zero_leftover_tokens() -> None:
    ctx = build_landing_context("data/practice_incidents")
    html = build_landing_page_html(ctx)
    assert "<!DOCTYPE html>" in html
    assert "__TG_" not in html
    assert "Open Investigation Console" in html
