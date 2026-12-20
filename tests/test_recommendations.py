from pathlib import Path

import pytest

from app.adapters.bundle_adapter import BundleAdapter
from app.engines.diagnosis_engine import diagnose_incident
from app.engines.evidence_collector import collect_evidence
from app.engines.recommendation_engine import generate_recommendations
from app.engines.timeline_engine import build_timeline
from app.security.policy import PolicyViolationError, ToolPolicy


def test_incident_001_insufficient_evidence_recommends_do_not_proceed_and_no_rollback():
    bundle = BundleAdapter(Path("data/practice_incidents/incident_001")).load_bundle()
    evidence = collect_evidence(bundle)["evidence"]
    valid_ids = {item["evidence_id"] for item in evidence}
    diagnosis = diagnose_incident(bundle["incident"], evidence)

    recs = generate_recommendations(bundle["incident"], diagnosis, evidence)

    assert len(recs) >= 2
    assert recs[0].category == "inspect_verify"
    assert recs[0].risk == "low"
    assert any(r.category == "do_not_proceed" for r in recs)
    assert not any(r.category == "rollback_change" for r in recs)

    for rec in recs:
        assert rec.human_approval_required is True
        assert rec.execution_status == "not_executed"
        assert rec.applied is False
        assert rec.preconditions
        assert rec.verification_steps
        for eid in rec.supporting_evidence_ids:
            assert eid in valid_ids


def test_incident_002_rollback_is_guarded_and_retry_lists_idempotency_preconditions():
    bundle = BundleAdapter(Path("data/practice_incidents/incident_002")).load_bundle()
    ev_result = collect_evidence(bundle)
    evidence = ev_result["evidence"]
    valid_ids = {item["evidence_id"] for item in evidence}
    timeline = build_timeline(evidence)
    diagnosis = diagnose_incident(
        bundle["incident"],
        evidence,
        timeline=timeline,
        source_summary=ev_result["source_summary"],
    )

    recs = generate_recommendations(bundle["incident"], diagnosis, evidence)

    # Reversible low-risk verification must come first.
    assert recs[0].category == "inspect_verify"
    assert recs[0].risk == "low"

    rollback_recs = [r for r in recs if r.category == "rollback_change"]
    assert len(rollback_recs) == 1
    rollback = rollback_recs[0]
    assert rollback.safe_to_consider is False  # probable/correlational only!
    assert rollback.risk == "high"
    assert "WARNING" in rollback.risk_notes
    assert rollback.supporting_evidence_ids  # cites actual change evidence
    for eid in rollback.supporting_evidence_ids:
        assert eid in valid_ids

    retry_recs = [r for r in recs if r.category == "retry_or_replay"]
    assert len(retry_recs) == 1
    retry = retry_recs[0]
    assert retry.safe_to_consider is False
    assert any("idempotency" in p.lower() for p in retry.preconditions)

    for rec in recs:
        assert rec.human_approval_required is True
        assert rec.execution_status == "not_executed"
        assert rec.applied is False


def test_conflicting_evidence_never_recommends_rollback_or_retry():
    incident = {
        "incident_id": "INC-CONFLICT",
        "signal": {
            "name": "pipeline_failed",
            "source": "monitor",
            "timestamp": "2026-12-20T10:42:00Z",
        },
        "context": {"component": "billing_etl"},
    }
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Error occurred",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "timestamp": "2026-12-20T10:42:05Z",
            "observation": "Run succeeded",
            "metadata": {"status": "SUCCESS"},
        },
    ]
    diagnosis = diagnose_incident(incident, evidence)
    recs = generate_recommendations(incident, diagnosis, evidence)

    assert any(r.category == "do_not_proceed" for r in recs)
    assert not any(r.category == "rollback_change" for r in recs)
    assert not any(r.category == "retry_or_replay" for r in recs)


def test_recommendation_engine_refuses_non_readonly_policy_and_executes_no_tools():
    class FakeUnsafePolicy(ToolPolicy):
        mode = "read_write"
        remediation_execution_enabled = True

    incident = {"incident_id": "INC-SAFE", "context": {"component": "etl"}}
    diagnosis = diagnose_incident(incident, [])

    with pytest.raises(PolicyViolationError):
        generate_recommendations(
            incident,
            diagnosis,
            [],
            tool_policy=FakeUnsafePolicy(),
        )

    # Normal read-only policy records zero blocked or executed mutation calls.
    safe_policy = ToolPolicy()
    recs = generate_recommendations(incident, diagnosis, [], tool_policy=safe_policy)
    assert recs
    assert safe_policy.blocked_attempts == []
    assert safe_policy.remediation_execution_enabled is False


def test_dependency_degradation_recommends_check_dependency_not_rollback():
    incident = {
        "incident_id": "INC-DEP",
        "signal": {
            "name": "pipeline_failed",
            "source": "monitor",
            "timestamp": "2026-12-20T10:42:00Z",
        },
        "context": {"component": "ingest_job"},
    }
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "dependency_health",
            "source_name": "dependencies",
            "timestamp": "2026-12-20T10:40:00Z",
            "observation": "Dependency 'upstream_api' reported DEGRADED",
            "metadata": {"dependency_status": "DEGRADED"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Pipeline failed",
            "metadata": {"level": "ERROR"},
        },
    ]
    diagnosis = diagnose_incident(incident, evidence)
    recs = generate_recommendations(incident, diagnosis, evidence)

    assert any(r.category == "check_dependency" for r in recs)
    assert not any(r.category == "rollback_change" for r in recs)
