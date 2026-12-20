from pathlib import Path

from app.adapters.bundle_adapter import BundleAdapter
from app.engines.diagnosis_engine import diagnose_incident
from app.engines.evidence_collector import collect_evidence
from app.engines.timeline_engine import build_timeline
from app.tools.change_reader import read_changes_with_diagnostics
from app.tools.config_reader import read_configuration_with_diagnostics
from app.tools.dependency_reader import read_dependencies_with_diagnostics


def test_change_reader_preserves_provenance_and_redacts_author_email():
    source = {
        "source_name": "changes.json",
        "data": {
            "changes": [
                {
                    "change_id": "CHG-1",
                    "change_type": "deployment",
                    "component": "etl",
                    "previous_version": "1.0.0",
                    "version": "1.1.0",
                    "timestamp": "2026-12-20T10:30:00Z",
                    "author": "dev@example.com",
                    "summary": "Release with token=abc123456",
                },
                {"summary": "missing id"},
            ]
        },
    }
    result = read_changes_with_diagnostics(source)

    assert result["status"] == "partial"
    assert len(result["observations"]) == 1
    assert result["skipped_count"] == 1
    obs = result["observations"][0]
    assert obs["source_type"] == "change_history"
    assert obs["metadata"]["version"] == "1.1.0"
    assert obs["metadata"]["previous_version"] == "1.0.0"
    assert obs["metadata"]["source_provenance"] == "changes.json"
    assert "dev@example.com" not in str(obs["metadata"]["author"])
    assert "abc123456" not in obs["observation"]


def test_dependency_reader_validates_latency_and_marks_unhealthy():
    source = {
        "source_name": "dependencies.json",
        "data": {
            "dependencies": [
                {
                    "name": "auth_api",
                    "direction": "upstream",
                    "status": "DEGRADED",
                    "timestamp": "2026-12-20T10:40:00Z",
                    "latency_ms": True,  # boolean must be rejected
                },
                {
                    "name": "cache",
                    "direction": "downstream",
                    "status": "HEALTHY",
                    "latency_ms": 12.5,
                },
            ]
        },
    }
    result = read_dependencies_with_diagnostics(source)

    assert result["status"] == "partial"
    assert len(result["observations"]) == 2
    assert result["observations"][0]["source_type"] == "dependency_health"
    assert result["observations"][0]["relevance"] == "high"
    assert result["observations"][0]["metadata"]["latency_ms"] is None
    assert result["observations"][1]["relevance"] == "medium"
    assert result["observations"][1]["metadata"]["latency_ms"] == 12.5


def test_config_reader_redacts_secrets_and_preserves_non_secrets():
    source = {
        "source_name": "config.json",
        "data": {
            "component": "orders_etl",
            "version": "2.4.0",
            "environment": "staging",
            "settings": {
                "batch_size": 500,
                "db_password": "SUPER_SECRET_PASSWORD",
                "dsn": "postgresql://svc:pw123@db.local:5432/orders",
            },
        },
    }
    result = read_configuration_with_diagnostics(source)

    assert result["status"] == "success"
    assert result["redacted_keys_count"] == 2
    serialized = str(result["observations"])
    assert "SUPER_SECRET_PASSWORD" not in serialized
    assert "pw123" not in serialized
    assert "500" in serialized
    assert "orders_etl" in serialized


def test_incident_002_distinguishes_temporal_association_from_confirmed_cause():
    bundle = BundleAdapter(Path("data/practice_incidents/incident_002")).load_bundle()
    evidence_result = collect_evidence(bundle)
    evidence = evidence_result["evidence"]

    # All 6 sources succeed and synthetic secret is redacted.
    for name in ("logs", "metrics", "execution_history", "changes", "dependencies", "configuration"):
        assert evidence_result["source_summary"][name]["status"] == "success"
    assert "SYNTHETIC_TEST_PASSWORD_DO_NOT_LEAK" not in str(evidence)
    assert "release-bot@example.com" not in str(evidence)

    timeline = build_timeline(evidence)
    diagnosis = diagnose_incident(
        bundle["incident"],
        evidence,
        timeline=timeline,
        source_summary=evidence_result["source_summary"],
    )

    assert diagnosis.status == "probable"
    assert diagnosis.selected_hypothesis_id == "HYP-002"
    assert diagnosis.confidence.level != "high"
    assert diagnosis.confidence.score is not None and diagnosis.confidence.score <= 0.65
    assert any("temporal association" in n.lower() for n in diagnosis.correlation_notes)
    # Healthy dependencies must NOT be claimed as a cause.
    assert not any(
        h.hypothesis_id == "HYP-003" and h.status in {"supported", "probable"}
        for h in diagnosis.hypotheses
    )


def test_incident_001_without_change_data_continues_with_coverage_warning():
    bundle = BundleAdapter(Path("data/practice_incidents/incident_001")).load_bundle()
    evidence_result = collect_evidence(bundle)
    assert evidence_result["source_summary"]["changes"]["status"] == "not_configured"
    assert evidence_result["source_summary"]["dependencies"]["status"] == "not_configured"
    assert evidence_result["source_summary"]["configuration"]["status"] == "not_configured"

    diagnosis = diagnose_incident(
        bundle["incident"],
        evidence_result["evidence"],
        source_summary=evidence_result["source_summary"],
    )
    assert diagnosis.status == "insufficient_evidence"
    assert "changes" in diagnosis.missing_evidence
    assert "dependencies" in diagnosis.missing_evidence
    assert "configuration" in diagnosis.missing_evidence
