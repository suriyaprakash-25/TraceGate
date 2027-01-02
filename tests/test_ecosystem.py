"""Tests for Finale Ecosystem features: Re-Verify Fix, PR/CI Gate Exports, and Read-Only Live Connectors."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from app.adapters.live_connector import (
    fetch_readonly_https_json,
    ingest_live_connector_into_tracegate,
    parse_github_actions_run_json,
    tail_local_log_file,
    validate_safe_external_https_url,
)
from app.engines.reverify import build_simulated_healthy_after_result, compare_before_after_results
from app.main import run_investigation
from app.reporting.integrations import (
    build_github_check_run_payload,
    build_github_pr_comment_markdown,
    build_incident_webhook_payload,
)
from app.security.redaction import redact_text_with_stats

PRACTICE_DIR = Path("data/practice_incidents")
REPO_ROOT = Path(__file__).resolve().parents[1]


def test_reverify_fix_detects_verified_fixed_and_not_resolved() -> None:
    before = run_investigation(bundle_path=PRACTICE_DIR / "incident_012_schema_contract", deterministic_mode=True)

    # Comparing failing bundle to itself -> NOT_RESOLVED
    same_cmp = compare_before_after_results(before, before, is_simulated=False)
    assert same_cmp["verdict"] == "NOT_RESOLVED"
    assert same_cmp["actions_executed"] == 0

    # Simulated healthy post-fix run -> VERIFIED_FIXED with reduced errors & deps
    sim_after = build_simulated_healthy_after_result(before, deterministic_mode=True)
    ok_cmp = compare_before_after_results(before, sim_after, is_simulated=True)
    assert ok_cmp["verdict"] == "VERIFIED_FIXED"
    assert ok_cmp["is_simulated"] is True
    assert ok_cmp["after_error_count"] == 0
    assert ok_cmp["errors_delta"] < 0
    assert ok_cmp["actions_executed"] == 0


def test_github_pr_comment_check_run_and_webhook_payloads_are_secret_free() -> None:
    for bundle in ("incident_002", "incident_006_prompt_injection", "incident_012_schema_contract"):
        res = run_investigation(bundle_path=PRACTICE_DIR / bundle, deterministic_mode=True)
        pr_md = build_github_pr_comment_markdown(res, approval_status="pending_human_review")
        assert "applied: false" in pr_md
        assert "actions_executed: 0" in pr_md
        _, pr_hits = redact_text_with_stats(pr_md)
        assert not pr_hits

        ci_pending = build_github_check_run_payload(res, approval_status="pending_human_review")
        assert ci_pending["conclusion"] == "action_required"
        assert ci_pending["metadata"]["applied"] is False

        ci_approved = build_github_check_run_payload(res, approval_status="approved_for_manual_execution")
        assert ci_approved["conclusion"] == "neutral"

        ci_rejected = build_github_check_run_payload(res, approval_status="rejected")
        assert ci_rejected["conclusion"] == "failure"

        hook = build_incident_webhook_payload(res, approval_status="pending_human_review")
        assert hook["safety"]["mode"] == "read_only"
        assert hook["safety"]["actions_executed"] == 0


def test_live_connectors_enforce_ssrf_and_path_containment() -> None:
    # SSRF guard blocks non-HTTPS, loopback, and private IPs
    for bad_url in (
        "http://example.com/logs.json",
        "https://localhost/api",
        "https://127.0.0.1/status",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/internal",
        "file:///etc/passwd",
    ):
        with pytest.raises(ValueError):
            validate_safe_external_https_url(bad_url)

    # Local log tail blocks traversal & disallowed extensions
    with pytest.raises(ValueError):
        tail_local_log_file("../../etc/passwd", allowed_root=REPO_ROOT)
    with pytest.raises(ValueError):
        tail_local_log_file("/etc/passwd", allowed_root=REPO_ROOT)
    with pytest.raises(ValueError):
        tail_local_log_file(".env", allowed_root=REPO_ROOT)

    # Valid contained log tail works read-only
    ok_tail = tail_local_log_file("data/practice_incidents/incident_002/logs.jsonl", allowed_root=REPO_ROOT, max_lines=10)
    assert ok_tail["mode"] == "read_only"
    assert ok_tail["line_count"] >= 1

    # GitHub Actions run JSON parses cleanly into TraceGate pipeline
    gh_payload = json.dumps(
        {
            "name": "Payments Pipeline CI",
            "conclusion": "failure",
            "head_sha": "deadbeef1234",
            "updated_at": "2027-01-02T07:00:00Z",
            "jobs": [
                {
                    "name": "schema-check",
                    "conclusion": "failure",
                    "steps": [{"name": "Validate parquet schema", "conclusion": "failure"}],
                }
            ],
        }
    )
    parsed = parse_github_actions_run_json(gh_payload)
    assert parsed["conclusion"] == "FAILURE"
    assert parsed["line_count"] >= 3
    res = ingest_live_connector_into_tracegate(
        parsed["alert_text"],
        component_hint=parsed["component_hint"],
        deterministic_mode=True,
    )
    assert res["ingested_via_live_connector"] is True
    assert res["final_status"] != "invalid_input"

    # Mocked read-only HTTPS GET returns redacted preview
    fetched = fetch_readonly_https_json(
        "https://api.example.org/runs.json",
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"name": "CI", "token": "sk-TESTTOKEN1234567890123"})),
    )
    assert fetched["mode"] == "read_only_get"
    assert "sk-TESTTOKEN1234567890123" not in fetched["redacted_preview"]


def test_ui_ecosystem_tab_exercises_all_three_tools_cleanly() -> None:
    app_path = str(REPO_ROOT / "app" / "ui" / "streamlit_app.py")
    at = AppTest.from_file(app_path, default_timeout=45)
    at.run()
    [b for b in at.button if b.label == "Open Investigation Console"][0].click().run()

    sb = [s for s in at.selectbox if s.options and any("INC-012" in str(o) for o in s.options)][0]
    sb.select([o for o in sb.options if str(o).startswith("INC-012")][0]).run()
    [b for b in at.button if b.label == "Analyze incident"][0].click().run()
    assert not at.exception and not at.error

    # Re-Verify Fix -> Demo Simulation
    [b for b in at.button if b.label == "Simulate Healthy Post-Fix Demo"][0].click().run()
    assert not at.exception and not at.error
    assert any("VERIFIED_FIXED" in s.value for s in at.success)

    # PR & CI Gate
    eco_radio = [r for r in at.radio if r.options and "PR & CI Gate" in r.options][0]
    eco_radio.set_value("PR & CI Gate").run()
    assert not at.exception and not at.error

    # Live Connectors -> GitHub Actions JSON parse & ingest (re-query widget handle after rerun)
    [r for r in at.radio if r.options and "Live Connectors" in r.options][0].set_value("Live Connectors").run()
    assert not at.exception and not at.error
    [b for b in at.button if b.label == "Parse & Analyze in TraceGate"][0].click().run()
    assert not at.exception and not at.error
