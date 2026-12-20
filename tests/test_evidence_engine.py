from pathlib import Path

from app.adapters.bundle_adapter import BundleAdapter
from app.engines.evidence_collector import collect_evidence
from app.engines.evidence_engine import EvidenceRegistry
from app.tools.history_reader import read_execution_history
from app.tools.log_reader import read_logs
from app.tools.metrics_reader import read_metrics


def test_registry_assigns_unique_ids():
    registry = EvidenceRegistry()
    first = registry.register(
        "logs",
        {
            "source_type": "application_log",
            "observation": "Pipeline started",
        },
    )
    second = registry.register(
        "logs",
        {
            "source_type": "application_log",
            "observation": "Pipeline failed",
        },
    )

    assert first.evidence_id == "EV-0001"
    assert second.evidence_id == "EV-0002"
    assert registry.count() == 2


def test_registry_retrieves_evidence():
    registry = EvidenceRegistry()
    evidence = registry.register(
        "metrics",
        {
            "source_type": "metric",
            "observation": "Metric 'pipeline_failure_count' recorded value 1",
            "relevance": "medium",
            "metadata": {"metric_name": "pipeline_failure_count", "value": 1},
        },
    )

    found = registry.get(evidence.evidence_id)
    assert found is not None
    assert found.source_name == "metrics"
    assert found.metadata["value"] == 1
    assert registry.get("EV-9999") is None


def test_read_logs_extracts_observations():
    source_dict_format = {
        "data": {
            "records": [
                {
                    "timestamp": "2026-12-20T10:42:00Z",
                    "level": "ERROR",
                    "component": "customer_etl",
                    "message": "Transformation execution failed",
                },
                {
                    "timestamp": "invalid-ts",
                    "level": "INFO",
                    "component": "customer_etl",
                    "message": "Started",
                },
            ]
        }
    }
    observations = read_logs(source_dict_format)
    assert len(observations) == 2
    assert observations[0]["relevance"] == "high"
    assert observations[0]["timestamp"] is not None
    assert observations[1]["relevance"] == "medium"
    assert observations[1]["timestamp"] is None


def test_read_metrics_and_history():
    metrics_source = {
        "data": {
            "metrics": [
                {
                    "timestamp": "2026-12-20T10:42:00Z",
                    "name": "pipeline_failure_count",
                    "value": 1,
                }
            ]
        }
    }
    history_source = {
        "data": {
            "runs": [
                {
                    "run_id": "RUN-001",
                    "component": "customer_etl",
                    "started_at": "2026-12-20T10:40:00Z",
                    "ended_at": "2026-12-20T10:42:05Z",
                    "status": "FAILED",
                }
            ]
        }
    }

    metric_obs = read_metrics(metrics_source)
    history_obs = read_execution_history(history_source)

    assert len(metric_obs) == 1
    assert metric_obs[0]["source_type"] == "metric"
    assert metric_obs[0]["metadata"]["value"] == 1

    assert len(history_obs) == 1
    assert history_obs[0]["source_type"] == "execution_history"
    assert history_obs[0]["relevance"] == "high"
    assert "RUN-001" in history_obs[0]["observation"]


def test_collect_evidence_from_bundle():
    bundle_path = Path("data/practice_incidents/incident_001")
    bundle = BundleAdapter(bundle_path).load_bundle()

    result = collect_evidence(bundle)

    assert result["evidence_count"] == 8
    assert result["source_errors"] == {}
    assert set(result["sources_processed"]) == {
        "logs",
        "metrics",
        "execution_history",
    }
    ids = [item["evidence_id"] for item in result["evidence"]]
    assert ids == [f"EV-{i:04d}" for i in range(1, 9)]
    assert ids[0] == "EV-0001"
    assert result["source_summary"]["logs"]["status"] == "success"
    assert result["source_summary"]["metrics"]["status"] == "success"
    assert result["source_summary"]["execution_history"]["status"] == "success"
    assert result["source_summary"]["configuration"]["status"] == "not_configured"
    assert all(item["metadata"].get("untrusted_content") is True for item in result["evidence"])


def test_metrics_reader_rejects_booleans_and_non_finite_values():
    metrics_source = {
        "data": {
            "metrics": [
                {"name": "valid_count", "value": 3, "timestamp": "2026-12-20T10:42:00Z"},
                {"name": "bool_true", "value": True},
                {"name": "bool_false", "value": False},
                {"name": "nan_metric", "value": float("nan")},
                {"name": "inf_metric", "value": float("inf")},
                {"name": "str_metric", "value": "123"},
                "not-a-dict",
            ]
        }
    }

    result = collect_evidence({"sources": {"metrics": metrics_source}})

    assert result["evidence_count"] == 1
    assert result["evidence"][0]["metadata"]["metric_name"] == "valid_count"
    summary = result["source_summary"]["metrics"]
    assert summary["status"] == "partial"
    assert summary["records_collected"] == 1
    assert summary["skipped_records"] == 6
    assert summary["error_count"] == 6
    assert "metrics" in result["source_errors"]


def test_readers_handle_malformed_shapes_without_crashing():
    bundle = {
        "sources": {
            "logs": {"status": "success", "data": "not-a-list"},
            "metrics": {"status": "success", "data": {"metrics": "bad-shape"}},
            "execution_history": {"status": "success", "data": {"runs": [123, {"status": "FAILED"}]}},
        }
    }

    result = collect_evidence(bundle)

    assert result["evidence_count"] == 0
    assert result["source_summary"]["logs"]["status"] == "failed"
    assert result["source_summary"]["metrics"]["status"] == "failed"
    assert result["source_summary"]["execution_history"]["status"] == "failed"
    assert result["source_summary"]["execution_history"]["skipped_records"] == 2
    assert result["source_summary"]["changes"]["status"] == "not_configured"


def test_partial_bundle_status_and_invalid_timestamps_are_preserved():
    bundle = {
        "sources": {
            "logs": {
                "status": "partial",
                "source_name": "logs.jsonl",
                "data": [
                    {
                        "timestamp": "not-a-date",
                        "level": "ERROR",
                        "component": "etl",
                        "message": "Step failed",
                    }
                ],
                "errors": [{"line": 2, "error": "Expecting value"}],
            },
            "configuration": {
                "status": "success",
                "source_name": "config.json",
                "data": {"mode": "staging"},
            },
            "runbooks": {
                "status": "success",
                "source_name": "runbooks.txt",
                "data": "step 1",
            },
        },
        "source_errors": {
            "logs": {
                "message": "Malformed records detected in logs.jsonl",
                "errors": [{"line": 2, "error": "Expecting value"}],
            },
            "dependencies": "Source file not found: dependencies.json",
        },
    }

    result = collect_evidence(bundle)

    assert result["evidence_count"] == 2
    assert result["evidence"][0]["retrieval_status"] == "partial"
    assert result["evidence"][0]["timestamp"] is None
    assert result["source_summary"]["logs"]["status"] == "partial"
    assert result["source_summary"]["logs"]["error_count"] >= 2
    assert result["source_summary"]["dependencies"]["status"] == "failed"
    assert result["source_summary"]["configuration"]["status"] == "success"
    assert result["source_summary"]["configuration"]["records_collected"] == 1
    assert result["source_summary"]["runbooks"]["status"] == "partial"
    assert any(
        "no reader" in msg.lower()
        for msg in result["source_summary"]["runbooks"]["diagnostics"]
    )


def test_diagnostics_do_not_leak_raw_untrusted_text():
    secret_like = "password=SUPER_SECRET_VALUE_999"
    bundle = {
        "sources": {
            "logs": {
                "status": "success",
                "data": [
                    {"message": secret_like, "timestamp": secret_like, "level": "INFO"},
                    {"message": "", "extra": secret_like},
                ],
            }
        }
    }

    result = collect_evidence(bundle)

    combined_diagnostics = " ".join(result["source_summary"]["logs"]["diagnostics"])
    assert "SUPER_SECRET_VALUE_999" not in combined_diagnostics

