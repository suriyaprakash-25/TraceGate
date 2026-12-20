import json
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

from app.main import run_investigation
from app.security.policy import READ_ONLY_MODE_LABEL
from app.ui.components import (
    LOGO_ICON_PATH,
    build_confidence_summary,
    render_boundary_bar,
    render_confidence_strip,
    render_masthead,
    render_recommendation_card,
    render_sidebar_brand,
    render_timeline_html,
)
from app.ui.helpers import (
    build_download_payloads,
    discover_scenarios,
    run_uploaded_bundle_investigation,
)
from app.ui.theme import build_theme_css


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

    evil_zip = _zip_bytes({"../escape.json": "{}"})
    with pytest.raises(ValueError, match="Unsafe path"):
        run_uploaded_bundle_investigation(filename="evil.zip", file_bytes=evil_zip)

    sh_zip = _zip_bytes({"run.sh": "echo pwned"})
    with pytest.raises(ValueError, match="Disallowed file type"):
        run_uploaded_bundle_investigation(filename="bad.zip", file_bytes=sh_zip)

    with pytest.raises(ValueError, match="Unsupported upload format"):
        run_uploaded_bundle_investigation(filename="notes.txt", file_bytes=b"hi")


def test_streamlit_app_has_no_execution_action_buttons():
    source = Path("app/ui/streamlit_app.py").read_text(encoding="utf-8")
    comp_source = Path("app/ui/components.py").read_text(encoding="utf-8")
    for forbidden_label in ('button("Fix"', 'button("Execute"', 'button("Deploy"', 'button("Apply"'):
        assert forbidden_label not in source
    assert "READ-ONLY MODE" in comp_source


def test_theme_css_supports_light_and_dark_modes_and_components_escape_xss():
    light = build_theme_css(dark_mode=False)
    dark = build_theme_css(dark_mode=True)
    assert "color-scheme: light" in light
    assert "color-scheme: dark" in dark
    assert "#f6f7f9" in light
    assert "#0b0f17" in dark
    assert "@keyframes tgFadeUp" in light
    assert "@keyframes tgGrowX" in light
    assert "@keyframes tgShimmer" in light
    assert "prefers-reduced-motion: reduce" in light
    assert "tgRevealToDark" not in dark
    assert "tgRevealToLight" not in light

    to_dark = build_theme_css(dark_mode=True, animate_theme_switch=True)
    to_light = build_theme_css(dark_mode=False, animate_theme_switch=True)
    assert "@keyframes tgRevealToDark" in to_dark
    assert "@keyframes tgLogoFlipDark" in to_dark
    assert "@keyframes tgRevealToLight" in to_light
    assert "@keyframes tgLogoFlipLight" in to_light

    xss = '<script>alert("xss")</script>'
    tl_html = render_timeline_html([{"timestamp": "2026-12-20T10:00:00Z", "event_type": "failure", "evidence_ids": [xss], "description": xss}])
    assert "<script>" not in tl_html
    assert "&lt;script&gt;" in tl_html

    rec_html = render_recommendation_card({"recommendation_id": "REC-1", "title": xss, "description": xss, "category": "inspect_verify", "risk": "low"})
    assert "<script>" not in rec_html
    assert "&lt;script&gt;" in rec_html
    assert "NOT EXECUTED" in rec_html
    assert "Approval: Pending human review" in rec_html

    boundary_html = render_boundary_bar(title=xss, subtitle=xss, badges=[(xss, "tg-pill-warn")])
    assert "<script>" not in boundary_html
    assert "&lt;script&gt;" in boundary_html

    assert LOGO_ICON_PATH.is_file()
    assert "data:image/png;base64," in render_masthead()
    assert "data:image/png;base64," in render_sidebar_brand()


def test_confidence_summary_computes_real_counts_for_incident_002():
    result = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    summary = build_confidence_summary(result)

    assert summary["supporting_count"] == len(result["diagnosis"]["supporting_evidence_ids"])
    assert summary["contradicting_count"] == len(result["diagnosis"]["contradicting_evidence_ids"])
    assert "code" in summary["unconfigured_sources"]
    assert "past_incidents" in summary["unconfigured_sources"]
    assert "Temporal association" in summary["reason"]

    strip_html = render_confidence_strip(summary)
    assert f"{summary['supporting_count']} record(s)" in strip_html
    assert "Temporal association" in strip_html


def test_streamlit_app_renders_light_dark_and_runs_scenario_without_errors():
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(app_path, default_timeout=20).run()
    assert not at.exception
    assert any("TraceGate" in md.value for md in at.markdown)

    # Switch Dark mode toggle and run investigation.
    at.toggle[0].set_value(True).run()
    assert not at.exception
    assert any("color-scheme: dark" in md.value for md in at.markdown)
    assert any("tgRevealToDark" in md.value for md in at.markdown)

    at.button[0].click().run()
    assert not at.exception
    assert not any("tgRevealToDark" in md.value for md in at.markdown)
    metric_labels = [m.label for m in at.metric]
    assert "Classification" in metric_labels
    assert "Diagnosis" in metric_labels
    assert "Actions Executed" in metric_labels
    assert any(m.label == "Actions Executed" and m.value == "0" for m in at.metric)
    joined_md = "\n".join(md.value for md in at.markdown)
    assert "Detection:" in joined_md
    assert "Diagnosis:" in joined_md
    assert "Supporting evidence:" in joined_md
    assert "Human Approval Boundary" in joined_md
    assert "NOT EXECUTED" in joined_md
    assert "Model, prompt &amp; reproducibility metadata" in joined_md


def test_source_coverage_failed_and_approval_reject_sync_without_executing():
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(app_path, default_timeout=20).run()
    assert not at.exception

    # Pick INC-002 (has probable diagnosis & full approval package).
    options = at.selectbox[0].options
    inc2_label = next(opt for opt in options if "INC-002" in opt)
    at.selectbox[0].set_value(inc2_label).run()
    at.button[0].click().run()
    assert not at.exception

    # Click "Reject" button on Approval tab and verify state syncs immediately.
    reject_btn = next(b for b in at.button if b.label == "Reject")
    reject_btn.click().run()
    assert not at.exception
    joined_md = "\n".join(md.value for md in at.markdown)
    assert "Approval: Rejected" in joined_md
    assert "tg-pill-danger" in joined_md
    assert "applied: false" in joined_md
    assert any(m.label == "Actions Executed" and m.value == "0" for m in at.metric)

    # Pick INC-004 (missing logs) and confirm degraded source coverage details render.
    inc4_label = next(opt for opt in at.sidebar.selectbox[0].options if "INC-004" in opt)
    at.sidebar.selectbox[0].set_value(inc4_label).run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert any("failed/partial" in exp.label for exp in at.expander)
