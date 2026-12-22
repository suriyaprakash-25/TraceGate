from datetime import datetime, timezone
from pathlib import Path

from app.adapters.bundle_adapter import BundleAdapter
from app.engines.classification_engine import classify_incident_signal
from app.engines.evidence_collector import collect_evidence


def _base_incident(is_anomaly=True, timestamp="2026-12-20T10:42:00Z"):
    return {
        "incident_id": "INC-TEST",
        "signal": {
            "name": "pipeline_execution_failed",
            "source": "monitoring_system",
            "timestamp": timestamp,
            "is_anomaly": is_anomaly,
        },
        "context": {"component": "customer_etl", "environment": "staging"},
    }


def test_real_incident_is_confirmed_with_multi_source_corroboration():
    bundle = BundleAdapter(Path("data/practice_incidents/incident_001")).load_bundle()
    evidence_result = collect_evidence(bundle)

    result = classify_incident_signal(
        bundle["incident"],
        evidence_result["evidence"],
        evidence_result["source_summary"],
    )

    assert result["label"] == "confirmed_incident"
    assert result["is_incident"] is True
    assert "EV-0003" in result["supporting_evidence_ids"]
    assert "EV-0006" in result["supporting_evidence_ids"]
    assert "EV-0008" in result["supporting_evidence_ids"]
    assert result["contradicting_evidence_ids"] == []
    assert "confidence" not in result
    assert any(r["rule_id"] == "RULE_EVIDENCE_CORROBORATION" for r in result["rules_fired"])
    assert result["failure_domain"] == "unknown"
    assert result["severity"] == "unassessed"


def test_false_alarm_when_evidence_is_healthy():
    incident = _base_incident(is_anomaly=True)
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "observation": "Job finished normally",
            "metadata": {"level": "INFO"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "metric",
            "source_name": "metrics",
            "observation": "Metric 'pipeline_failure_count' recorded value 0",
            "metadata": {"metric_name": "pipeline_failure_count", "value": 0},
        },
        {
            "evidence_id": "EV-0003",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "observation": "Run succeeded",
            "metadata": {"status": "SUCCESS"},
        },
    ]

    result = classify_incident_signal(incident, evidence)

    assert result["label"] == "likely_false_alarm"
    assert result["is_incident"] is False
    assert "EV-0002" in result["supporting_evidence_ids"]
    assert "EV-0003" in result["supporting_evidence_ids"]
    assert any(r["rule_id"] == "RULE_HEALTHY_CORROBORATION" for r in result["rules_fired"])
    assert any("does not corroborate" in lim for lim in result["limitations"])


def test_missing_fields_and_invalid_timestamp_return_invalid_input():
    missing = classify_incident_signal({"incident_id": "INC-BAD", "signal": {}})
    assert missing["label"] == "invalid_input"
    assert missing["is_incident"] is None
    assert len(missing["validation_errors"]) == 3
    assert any(r["rule_id"] == "RULE_REQUIRED_FIELDS" and r["outcome"] == "fail" for r in missing["rules_fired"])

    bad_ts = classify_incident_signal(_base_incident(timestamp="not-a-timestamp"))
    assert bad_ts["label"] == "invalid_input"
    assert any(r["rule_id"] == "RULE_TIMESTAMP_FORMAT" and r["outcome"] == "fail" for r in bad_ts["rules_fired"])


def test_stale_signal_is_flagged():
    incident = _base_incident(timestamp="2026-12-18T10:00:00Z")
    ref_time = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)

    result = classify_incident_signal(
        incident,
        evidence_records=[],
        reference_time=ref_time,
        max_signal_age_hours=24.0,
    )

    assert result["is_stale"] is True
    assert result["label"] == "needs_human_review"
    assert any(r["rule_id"] == "RULE_STALE_SIGNAL" and r["outcome"] == "flag" for r in result["rules_fired"])


def test_uncorroborated_and_single_source_signals_need_human_review():
    incident = _base_incident(is_anomaly=True)

    # No evidence at all — must NOT equate single alert with confirmed incident.
    no_ev = classify_incident_signal(incident, evidence_records=[])
    assert no_ev["label"] == "needs_human_review"
    assert no_ev["is_incident"] is None
    assert any(r["rule_id"] == "RULE_NO_CORROBORATION" for r in no_ev["rules_fired"])

    # Only a single source type reports failure.
    single_source = classify_incident_signal(
        incident,
        evidence_records=[
            {
                "evidence_id": "EV-0001",
                "source_type": "application_log",
                "source_name": "logs",
                "observation": "Transformation failed",
                "metadata": {"level": "ERROR"},
            }
        ],
    )
    assert single_source["label"] == "needs_human_review"
    assert single_source["supporting_evidence_ids"] == ["EV-0001"]
    assert any(r["rule_id"] == "RULE_SINGLE_SOURCE_LIMIT" for r in single_source["rules_fired"])


def test_conflicting_evidence_and_duplicate_signal_need_human_review():
    incident = _base_incident(is_anomaly=True)
    conflicting = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "observation": "Error occurred",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "observation": "Run succeeded",
            "metadata": {"status": "SUCCESS"},
        },
    ]

    conflict_res = classify_incident_signal(incident, conflicting)
    assert conflict_res["label"] == "needs_human_review"
    assert conflict_res["supporting_evidence_ids"] == ["EV-0001"]
    assert conflict_res["contradicting_evidence_ids"] == ["EV-0002"]
    assert any(r["rule_id"] == "RULE_CONFLICTING_EVIDENCE" for r in conflict_res["rules_fired"])

    seen = {conflict_res["signal_fingerprint"]}
    dup_res = classify_incident_signal(incident, conflicting, seen_signal_keys=seen)
    assert dup_res["is_duplicate"] is True
    assert dup_res["label"] == "needs_human_review"
    assert any(r["rule_id"] == "RULE_DUPLICATE_SIGNAL" and r["outcome"] == "flag" for r in dup_res["rules_fired"])


def test_auto_severity_uses_sla_breach_environment_and_downstream_spread():
    incident = _base_incident(is_anomaly=True)
    incident["context"] = {
        "component": "orders_etl",
        "environment": "prod",
        "sla_breach": True,
        "business_impact": "high",
    }
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "observation": "Job failed with SLA breach",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "observation": "Run failed",
            "metadata": {"status": "FAILED"},
        },
        {
            "evidence_id": "EV-0003",
            "source_type": "dependency_health",
            "source_name": "dependencies",
            "observation": "Downstream BI dashboard depends on orders_etl",
            "metadata": {
                "component": "orders_etl",
                "dependency_name": "rev_dashboard",
                "direction": "downstream",
                "dependency_status": "HEALTHY",
            },
        },
    ]

    result = classify_incident_signal(incident, evidence)
    assert result["label"] == "confirmed_incident"
    assert result["severity"] == "critical"
    assert "SLA breach" in result["severity_basis"]
    assert "downstream spread" in result["severity_basis"]
    assert any(r["rule_id"] == "RULE_SEVERITY_ASSESSMENT" for r in result["rules_fired"])


def test_classify_signal_node_groups_related_alerts_into_incident_cluster():
    from app.graph.investigation_nodes import classify_signal_node

    primary = _base_incident(is_anomaly=True)
    primary["incident_id"] = "ALERT-1"
    primary["context"] = {"component": "orders_etl", "environment": "prod"}
    primary["related_alerts"] = [
        {
            "incident_id": "ALERT-2",
            "signal": {
                "name": "latency_spike",
                "source": "monitor",
                "timestamp": "2026-12-20T10:45:00Z",
                "is_anomaly": True,
            },
            "context": {"component": "orders_etl", "environment": "prod"},
        },
        {
            "incident_id": "ALERT-OTHER",
            "signal": {
                "name": "unrelated",
                "source": "monitor",
                "timestamp": "2026-12-20T10:45:00Z",
                "is_anomaly": True,
            },
            "context": {"component": "billing_api", "environment": "prod"},
        },
    ]

    out = classify_signal_node({"normalized_signal": primary, "evidence_records": [], "trace": []})
    grp = out["classification"]["alert_group"]
    assert grp["alert_count"] == 2
    assert set(grp["alert_ids"]) == {"ALERT-1", "ALERT-2"}
    assert grp["total_groups"] == 2
    assert any(r["rule_id"] == "RULE_ALERT_GROUPING" for r in out["classification"]["rules_fired"])
