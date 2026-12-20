import json
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

from app.main import run_investigation
from app.security.policy import READ_ONLY_MODE_LABEL
from app.ui.helpers import (
    build_download_payloads,
    discover_scenarios,
    run_uploaded_bundle_investigation,
)


def _zip_bytes(entries: dict[str, str]) -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def test_discover_scenarios_finds_practice_bundles():
    scenarios = discover_scenarios("data/practice_incidents")
    joined = " ".join(scenarios.keys())
    assert "INC-001" in joined
    assert "INC-002" in joined
    assert "Synthetic" in joined


def test_build_download_payloads_returns_valid_json_and_markdown():
    result = run_investigation(bundle_path=Path("data/practice_incidents/incident_001"))
    json_text, md_text = build_download_payloads(result)

    assert json_text is not None and md_text is not None
    parsed = json.loads(json_text)
    assert parsed["incident_id"] == "INC-001"
    assert parsed["safety"]["mode"] == "read_only"
    assert READ_ONLY_MODE_LABEL in md_text


def test_uploaded_zip_bundle_valid_and_security_rejections():
    valid_zip = _zip_bytes(
        {
            "incident.json": json.dumps(
                {
                    "incident_id": "INC-ZIP",
                    "synthetic_data": True,
                    "signal": {
                        "name": "job_failed",
                        "source": "monitor",
                        "timestamp": "2026-12-20T10:42:00Z",
                        "is_anomaly": True,
                    },
                    "context": {"component": "etl"},
                    "sources": {"logs": "logs.jsonl", "execution_history": "runs.json"},
                }
            ),
            "logs.jsonl": '{"timestamp":"2026-12-20T10:42:00Z","level":"ERROR","message":"boom"}\n',
            "runs.json": json.dumps(
                {"runs": [{"run_id": "R1", "status": "FAILED", "ended_at": "2026-12-20T10:42:05Z"}]}
            ),
        }
    )
    result = run_uploaded_bundle_investigation(
        filename="bundle.zip",
        file_bytes=valid_zip,
        deterministic_mode=True,
    )
    assert result["final_status"] == "evidence_gap"
    assert result["classification"]["label"] == "confirmed_incident"

    # Reject zip-slip path traversal.
    evil_zip = _zip_bytes({"../escape.json": "{}"})
    with pytest.raises(ValueError, match="Unsafe path"):
        run_uploaded_bundle_investigation(filename="evil.zip", file_bytes=evil_zip)

    # Reject disallowed extension.
    sh_zip = _zip_bytes({"run.sh": "echo pwned"})
    with pytest.raises(ValueError, match="Disallowed file type"):
        run_uploaded_bundle_investigation(filename="bad.zip", file_bytes=sh_zip)

    # Reject invalid upload format.
    with pytest.raises(ValueError, match="Unsupported upload format"):
        run_uploaded_bundle_investigation(filename="notes.txt", file_bytes=b"hi")


def test_streamlit_app_has_no_execution_action_buttons():
    source = Path("app/ui/streamlit_app.py").read_text(encoding="utf-8")
    for forbidden_label in ('button("Fix"', 'button("Execute"', 'button("Deploy"', 'button("Apply"'):
        assert forbidden_label not in source
    assert "READ-ONLY MODE" in source


def test_streamlit_app_renders_and_runs_scenario_without_errors():
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(app_path, default_timeout=20).run()
    assert not at.exception
    assert any("SelfHeal AI" in t.value for t in at.title)

    # Trigger "Run investigation" button and verify KPIs & tabs render cleanly.
    at.button[0].click().run()
    assert not at.exception
    metric_labels = [m.label for m in at.metric]
    assert "Classification" in metric_labels
    assert "Diagnosis" in metric_labels
    assert "Actions Executed" in metric_labels
    assert any(m.label == "Actions Executed" and m.value == "0" for m in at.metric)
