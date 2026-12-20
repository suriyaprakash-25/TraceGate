import json

import pytest

from app.adapters.bundle_adapter import BundleAdapter


def create_test_bundle(tmp_path):
    manifest = {
        "incident_id": "TEST-001",
        "signal": {
            "name": "pipeline_execution_failed",
            "source": "test_monitor",
            "timestamp": "2026-12-20T10:00:00Z",
            "is_anomaly": True,
        },
        "context": {
            "component": "customer_etl_pipeline",
            "environment": "staging",
        },
        "sources": {
            "logs": "logs.jsonl",
            "metrics": "metrics.json",
        },
    }

    (tmp_path / "incident.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )
    (tmp_path / "logs.jsonl").write_text(
        '{"level":"ERROR","message":"Pipeline failed"}\n',
        encoding="utf-8",
    )
    (tmp_path / "metrics.json").write_text(
        '{"failure_count":1}',
        encoding="utf-8",
    )
    return tmp_path


def test_bundle_loading(tmp_path):
    bundle_path = create_test_bundle(tmp_path)
    adapter = BundleAdapter(bundle_path)
    result = adapter.load_bundle()

    assert result["incident"]["incident_id"] == "TEST-001"
    assert "logs" in result["sources"]
    assert "metrics" in result["sources"]
    assert result["sources"]["logs"]["status"] == "success"


def test_missing_source_is_reported(tmp_path):
    bundle_path = create_test_bundle(tmp_path)
    manifest = json.loads((bundle_path / "incident.json").read_text(encoding="utf-8"))
    manifest["sources"]["configuration"] = "missing.json"
    (bundle_path / "incident.json").write_text(json.dumps(manifest), encoding="utf-8")

    result = BundleAdapter(bundle_path).load_bundle()

    assert "configuration" in result["source_errors"]


def test_path_traversal_is_rejected(tmp_path):
    bundle_path = create_test_bundle(tmp_path)
    manifest = json.loads((bundle_path / "incident.json").read_text(encoding="utf-8"))
    manifest["sources"]["logs"] = "../outside.json"
    (bundle_path / "incident.json").write_text(json.dumps(manifest), encoding="utf-8")

    result = BundleAdapter(bundle_path).load_bundle()

    assert "logs" in result["source_errors"]
    assert "logs" not in result["sources"]


def test_malformed_jsonl_is_reported(tmp_path):
    bundle_path = create_test_bundle(tmp_path)
    (bundle_path / "logs.jsonl").write_text(
        '{"level":"INFO","message":"Started"}\n{not valid json\n',
        encoding="utf-8",
    )

    result = BundleAdapter(bundle_path).load_bundle()

    assert result["sources"]["logs"]["status"] == "partial"
    assert len(result["sources"]["logs"]["data"]) == 1
    assert result["sources"]["logs"]["errors"][0]["line"] == 2
    assert "logs" in result["source_errors"]


def test_invalid_manifest_is_rejected(tmp_path):
    (tmp_path / "incident.json").write_text("{invalid json", encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid manifest JSON"):
        BundleAdapter(tmp_path).load_bundle()
