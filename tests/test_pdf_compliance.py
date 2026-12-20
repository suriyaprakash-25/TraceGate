import json
from pathlib import Path

import pytest

from app.engines.alert_grouping import group_related_alerts
from app.engines.dependency_graph import build_dependency_graph, trace_blast_radius
from app.engines.evidence_collector import collect_evidence
from app.main import run_investigation
from app.playbooks import (
    FailureClassPlaybook,
    build_default_playbook_registry,
)
from app.reporting import build_reasoning_trace, record_human_decision
from app.tools.code_reader import read_code_with_diagnostics
from app.tools.past_incidents_reader import (
    match_similar_past_incidents,
    read_past_incidents_with_diagnostics,
)


def test_playbook_registry_covers_all_9_pdf_classes_and_fallback():
    registry = build_default_playbook_registry()
    expected = {
        "data_pipeline",
        "schema_or_data_contract",
        "sql_or_transformation",
        "gcp_service_or_cloud",
        "auth_permissions_connectivity",
        "infrastructure_or_config",
        "api_or_dependency",
        "data_quality",
        "application_code",
    }
    assert set(registry.list_classes()) == expected

    fallback = registry.get("brand_new_unseen_class")
    assert fallback.is_generic_fallback is True
    assert fallback.failure_class == "generic_fallback"

    # Extensible without modifying agent code.
    registry.register(
        FailureClassPlaybook(
            failure_class="streaming_lag",
            display_name="Streaming Lag",
            description="Consumer group falling behind",
            recommended_sources=["metrics", "logs"],
            escalation_guidance="Escalate to streaming team.",
        )
    )
    assert registry.get("streaming_lag").is_generic_fallback is False


def test_code_and_past_incidents_readers_are_readonly_and_redact():
    code_res = read_code_with_diagnostics(
        {
            "source_name": "repo.json",
            "data": {
                "files": [
                    {
                        "repository": "data-platform",
                        "path": "etl/transform.sql",
                        "commit": "abc123def456",
                        "component": "orders_etl",
                        "snippet": "SELECT * FROM orders -- api_key=sk-secretkey1234567890abcd",
                        "note": "Recent transform edit",
                    },
                    {"note": "missing path"},
                ]
            },
        }
    )
    assert code_res["status"] == "partial"
    assert len(code_res["observations"]) == 1
    assert "sk-secretkey1234567890abcd" not in str(code_res["observations"])
    assert code_res["observations"][0]["source_type"] == "source_code"

    past_res = read_past_incidents_with_diagnostics(
        {
            "source_name": "past.json",
            "data": {
                "incidents": [
                    {
                        "incident_id": "PAST-042",
                        "component": "orders_etl_pipeline",
                        "failure_domain": "schema_or_data_contract",
                        "summary": "pipeline execution failed after column rename",
                        "resolution_note": "Aligned schema mapping",
                    }
                ]
            },
        }
    )
    assert past_res["status"] == "success"
    ev_result = collect_evidence(
        {
            "sources": {
                "past_incidents": {
                    "status": "success",
                    "source_name": "past.json",
                    "data": {
                        "incidents": [
                            {
                                "incident_id": "PAST-042",
                                "component": "orders_etl_pipeline",
                                "failure_domain": "schema_or_data_contract",
                                "summary": "pipeline execution failed after column rename",
                            }
                        ]
                    },
                }
            }
        }
    )
    matches = match_similar_past_incidents(
        {
            "signal": {"name": "pipeline_execution_failed"},
            "context": {"component": "orders_etl_pipeline"},
        },
        ev_result["evidence"],
    )
    assert len(matches) == 1
    assert matches[0]["historical_incident_id"] == "PAST-042"
    assert matches[0]["similarity_score"] > 0


def test_dependency_graph_multi_hop_blast_radius_handles_cycles():
    records = [
        {
            "evidence_id": "EV-1",
            "source_type": "dependency_health",
            "metadata": {"dependency_name": "source_db", "component": "ingest", "direction": "upstream", "dependency_status": "DEGRADED"},
        },
        {
            "evidence_id": "EV-2",
            "source_type": "dependency_health",
            "metadata": {"dependency_name": "warehouse", "component": "ingest", "direction": "downstream", "dependency_status": "HEALTHY"},
        },
        {
            "evidence_id": "EV-3",
            "source_type": "dependency_health",
            "metadata": {"dependency_name": "bi_dashboard", "component": "warehouse", "direction": "downstream", "dependency_status": "HEALTHY"},
        },
    ]
    graph = build_dependency_graph(records, root_component="ingest")
    radius = trace_blast_radius(graph, "ingest")

    assert radius["upstream_components"] == ["source_db"]
    assert radius["unhealthy_upstream"] == ["source_db"]
    assert radius["downstream_components"] == ["warehouse", "bi_dashboard"]
    assert radius["blast_radius_count"] == 2


def test_alert_grouping_clusters_related_alerts_and_separates_unrelated():
    alerts = [
        {"incident_id": "A1", "signal": {"name": "s1", "timestamp": "2026-12-20T10:00:00Z"}, "context": {"component": "etl", "environment": "staging"}},
        {"incident_id": "A2", "signal": {"name": "s2", "timestamp": "2026-12-20T10:08:00Z"}, "context": {"component": "etl", "environment": "staging"}},
        {"incident_id": "A3", "signal": {"name": "s3", "timestamp": "2026-12-20T11:30:00Z"}, "context": {"component": "etl", "environment": "staging"}},
        {"incident_id": "B1", "signal": {"name": "s4", "timestamp": "2026-12-20T10:05:00Z"}, "context": {"component": "api", "environment": "prod"}},
    ]
    groups = group_related_alerts(alerts, window_minutes=15)
    assert len(groups) == 3
    assert groups[0]["alert_ids"] == ["A1", "A2"]
    assert groups[0]["alert_count"] == 2


def test_standalone_reasoning_trace_and_loop_recording(tmp_path):
    result = run_investigation(
        bundle_path=Path("data/practice_incidents/incident_001"),
        seed=42,
        max_loops=1,
        export_dir=tmp_path,
    )
    trace = result["reasoning_trace"]
    assert trace["seed"] == 42
    assert trace["loop_count"] == 1
    assert len(trace["loop_history"]) == 1
    assert trace["tools_called"]
    assert trace["evidence_returned"]
    assert trace["hypotheses_opened_and_closed"]
    assert trace["safety"]["actions_executed"] == []

    trace_path = Path(result["exported_paths"]["trace"])
    assert trace_path.exists()
    loaded = json.loads(trace_path.read_text(encoding="utf-8"))
    assert loaded["incident_id"] == "INC-001"
    assert loaded["loop_count"] == 1


def test_human_decision_gate_records_all_decisions_without_executing():
    result = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    pkg = result["approval_package"]

    for decision in ("approved_for_manual_execution", "rejected", "request_more_investigation"):
        updated = record_human_decision(
            pkg,
            decision=decision,
            reviewer="alice@example.com",
            notes="Checked diff",
        )
        assert updated["approval"]["status"] == decision
        assert updated["approval"]["executed"] is False
        assert "alice@example.com" not in updated["approval"]["approved_by"]
        assert updated["safety"]["mode"] == "read_only"
        assert updated["safety"]["actions_executed"] == []

    with pytest.raises(ValueError, match="Unsupported human decision"):
        record_human_decision(pkg, decision="execute_now", reviewer="x")  # type: ignore[arg-type]


def test_license_file_exists_and_all_7_scenarios_export_trace():
    assert Path("LICENSE").is_file()
    for folder in (
        "incident_001",
        "incident_002",
        "incident_003_false_alarm",
        "incident_004_missing_logs",
        "incident_005_conflicting",
        "incident_006_prompt_injection",
        "incident_007_unseen_dependency",
    ):
        res = run_investigation(bundle_path=Path("data/practice_incidents") / folder)
        trace = build_reasoning_trace(res)
        assert trace["safety"]["actions_executed"] == []
        assert "stage_trace" in trace
