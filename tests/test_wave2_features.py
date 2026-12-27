"""Tests for Phase B standout features: Citation Provenance, Postmortem Exporter, Gauntlet, and Fleet/ROI."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.main import run_investigation
from app.reporting.postmortem import render_postmortem_markdown
from app.ui.wave2_features import (
    build_fleet_radar_summary,
    collect_cited_evidence_ids,
    estimate_mttr_roi,
    get_citation_provenance,
)

PRACTICE_DIR = Path("data/practice_incidents")


def test_citation_provenance_drawer_returns_exact_redacted_metadata() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_012_schema_contract")
    cited = collect_cited_evidence_ids(res)
    assert cited, "Expected cited evidence IDs for INC-012"
    prov = get_citation_provenance(res["evidence_records"], cited[0])
    assert prov is not None
    assert prov["evidence_id"] == cited[0]
    assert prov["untrusted_content"] is True
    assert prov["redacted"] is True
    assert get_citation_provenance(res["evidence_records"], "EV-DOES-NOT-EXIST") is None


def test_postmortem_markdown_exporter_is_blameless_secret_free_and_read_only() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_002")
    md = render_postmortem_markdown(res["approval_package"])
    assert "Blameless Postmortem & Runbook Stub — INC-002" in md
    assert "Actions auto-executed:** `0`" in md
    assert "SYNTHETIC_TEST_PASSWORD_DO_NOT_LEAK" not in md
    assert "release-bot@example.com" not in md
    assert "Reusable Runbook Stub" in md
    assert "Preventive Action Items" in md


def test_fleet_radar_and_mttr_roi_estimator() -> None:
    fleet = build_fleet_radar_summary(PRACTICE_DIR)
    assert fleet["bundle_count"] == 14
    assert len(fleet["rows"]) == 14
    assert fleet["avg_ms"] > 0
    assert fleet["avg_tool_calls"] >= 5.0

    roi = estimate_mttr_roi(
        alerts_per_day=1000,
        manual_triage_mins=30,
        tracegate_review_mins=5,
        engineer_hourly_usd=80,
    )
    assert roi["is_illustrative_estimate"] is True
    assert roi["saved_per_alert_mins"] == 25.0
    assert roi["annual_hours_saved"] > 100000
    assert roi["annual_usd_saved"] > 0


def test_ui_exercises_all_phase_b_features_cleanly() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    [b for b in at.button if b.label == "Open Investigation Console"][0].click().run()

    sb = [s for s in at.selectbox if s.options and any("INC-012" in str(o) for o in s.options)][0]
    sb.select([o for o in sb.options if str(o).startswith("INC-012")][0]).run()
    [b for b in at.button if b.label == "Analyze incident"][0].click().run()
    assert not at.exception and not at.error

    # #5 Citation Provenance selector renders cleanly
    cite_sbs = [s for s in at.selectbox if "evidence ID" in s.label]
    assert cite_sbs, "Citation provenance selector missing"
    if len(cite_sbs[0].options) > 1:
        cite_sbs[0].select(cite_sbs[0].options[1]).run()
        assert not at.exception and not at.error

    # #7 Lab -> Guardrail Gauntlet live execution
    lab_opts = [r for r in at.radio if r.options and "Guardrail Gauntlet" in r.options][0].options
    assert len(lab_opts) == 8
    [r for r in at.radio if r.options == lab_opts][0].set_value("Guardrail Gauntlet").run()
    [b for b in at.button if "Gauntlet" in b.label][0].click().run()
    assert not at.exception and not at.error

    # #8 Lab -> Fleet & ROI
    [r for r in at.radio if r.options == lab_opts][0].set_value("Fleet & ROI").run()
    assert not at.exception and not at.error
    assert any("Illustrative MTTR" in m.value for m in at.markdown)
