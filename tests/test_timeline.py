from pathlib import Path

from app.adapters.bundle_adapter import BundleAdapter
from app.engines.evidence_collector import collect_evidence
from app.engines.timeline_engine import build_timeline, validate_timeline_evidence_ids


def test_timeline_orders_mixed_timezone_offsets_chronologically():
    records = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T16:12:00+05:30",  # 10:42:00Z
            "observation": "Transformation failed",
            "metadata": {"level": "ERROR", "component": "etl"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T05:40:00-05:00",  # 10:40:00Z
            "observation": "Job started",
            "metadata": {"level": "INFO", "component": "etl"},
        },
        {
            "evidence_id": "EV-0003",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:41:00Z",  # 10:41:00Z
            "observation": "High latency warning",
            "metadata": {"level": "WARN", "component": "etl"},
        },
    ]

    timeline = build_timeline(records)

    assert [e["evidence_ids"][0] for e in timeline["events"]] == [
        "EV-0002",
        "EV-0003",
        "EV-0001",
    ]
    assert [e["timestamp"] for e in timeline["events"]] == [
        "2026-12-20T10:40:00Z",
        "2026-12-20T10:41:00Z",
        "2026-12-20T10:42:00Z",
    ]
    assert timeline["highlights"]["first_observed_failure"]["evidence_ids"] == ["EV-0001"]
    assert [w["evidence_ids"][0] for w in timeline["highlights"]["preceding_warnings"]] == ["EV-0003"]
    assert timeline["coverage"]["timestamped_evidence"] == 3
    assert timeline["coverage"]["untimestamped_evidence"] == 0


def test_timeline_handles_ties_deterministically():
    records = [
        {
            "evidence_id": "EV-0003",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Third",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "First",
            "metadata": {"level": "INFO"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "metric",
            "source_name": "metrics",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Second",
            "metadata": {"metric_name": "failures", "value": 1},
        },
    ]

    timeline = build_timeline(records)
    assert [e["evidence_ids"][0] for e in timeline["events"]] == [
        "EV-0001",
        "EV-0002",
        "EV-0003",
    ]


def test_timeline_preserves_missing_and_naive_timestamps():
    records = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": None,
            "observation": "No timestamp record",
            "metadata": {"level": "INFO"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:40:00",
            "observation": "Naive timestamp record",
            "metadata": {"level": "INFO"},
        },
        {
            "evidence_id": "EV-0003",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:41:00Z",
            "observation": "UTC aware record",
            "metadata": {"level": "INFO"},
        },
    ]

    timeline = build_timeline(records)

    assert [e["evidence_ids"][0] for e in timeline["events"]] == [
        "EV-0003",
        "EV-0002",
        "EV-0001",
    ]
    assert timeline["events"][1]["timestamp_note"] == "timezone_missing"
    assert timeline["events"][2]["timestamp"] is None
    assert timeline["events"][2]["timestamp_note"] == "timestamp_missing"
    assert timeline["coverage"]["timestamped_evidence"] == 2
    assert timeline["coverage"]["naive_timestamp_evidence"] == 1
    assert timeline["coverage"]["untimestamped_evidence"] == 1
    assert len(timeline["notes"]) == 2


def test_timeline_from_incident_001_bundle_and_relationships():
    bundle = BundleAdapter(Path("data/practice_incidents/incident_001")).load_bundle()
    evidence = collect_evidence(bundle)["evidence"]
    valid_ids = {item["evidence_id"] for item in evidence}

    timeline = build_timeline(evidence)

    assert validate_timeline_evidence_ids(timeline, valid_ids) == []
    assert timeline["coverage"]["total_evidence"] == 8
    assert timeline["coverage"]["timestamped_evidence"] == 8
    assert timeline["coverage"]["untimestamped_evidence"] == 0

    first_failure = timeline["highlights"]["first_observed_failure"]
    assert first_failure is not None
    assert first_failure["evidence_ids"] == ["EV-0003"]
    assert first_failure["relation_type"] == "direct_observation"

    failed_runs = timeline["highlights"]["failed_runs"]
    assert len(failed_runs) == 1
    assert failed_runs[0]["evidence_ids"] == ["EV-0008"]

    subsequent_ids = [e["evidence_ids"][0] for e in timeline["highlights"]["subsequent_effects"]]
    assert "EV-0004" in subsequent_ids
    assert "EV-0008" in subsequent_ids

    metric_changes = timeline["highlights"]["related_metric_changes"]
    assert len(metric_changes) == 1
    assert metric_changes[0]["metric_name"] == "pipeline_failure_count"
    assert metric_changes[0]["previous_value"] == 0
    assert metric_changes[0]["current_value"] == 1
    assert metric_changes[0]["relation_type"] == "inferred_relationship"
    assert metric_changes[0]["evidence_ids"] == ["EV-0005", "EV-0006"]

    assert set(timeline["groups"]["by_source"].keys()) == {
        "logs",
        "metrics",
        "execution_history",
    }
    assert "customer_etl" in timeline["groups"]["by_component"]
    assert "unknown" in timeline["groups"]["by_component"]


def test_timeline_redacts_secrets_and_flags_invalid_evidence_ids():
    records = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Error with password=TopSecretValue99",
            "metadata": {"level": "ERROR"},
        }
    ]
    timeline = build_timeline(records)
    assert "TopSecretValue99" not in timeline["events"][0]["description"]
    assert "[REDACTED_PASSWORD]" in timeline["events"][0]["description"]
    assert validate_timeline_evidence_ids(timeline, {"EV-9999"}) == ["EV-0001"]
