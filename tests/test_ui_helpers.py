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
    build_plain_brief_copy,
    humanize_scenario_label,
    render_blast_radius_svg,
    render_boundary_bar,
    render_causal_chain_svg,
    render_confidence_strip,
    render_falsification_box,
    render_incident_brief,
    render_masthead,
    render_recommendation_card,
    render_sidebar_brand,
    render_timeline_html,
)
from app.ui.helpers import (
    build_blank_bundle_template_zip,
    build_download_payloads,
    build_full_evidence_pack_zip,
    build_landing_context,
    discover_scenarios,
    run_uploaded_bundle_investigation,
)
from app.ui.landing_page import (
    LANDING_IMAGE_FILES,
    PIPELINE_STAGES,
    build_landing_page_html,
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
    assert "#e9eef2" in light
    assert "#35213f" in light
    assert "#f2b544" in light
    assert "#855006" in light
    assert "#180f1d" in dark
    assert "#24172b" in dark
    assert "#f2b544" in dark
    assert "#1d4ed8" not in light
    assert "#3b82f6" not in dark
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


def test_landing_page_uses_real_backend_and_escapes_xss():
    ctx = build_landing_context("data/practice_incidents")
    assert ctx["scenario_count"] == 14
    assert ctx["policy"]["mode"] == "read_only"
    assert ctx["policy"]["remediation_execution_enabled"] is False
    assert len(ctx["policy"]["allowed_tools"]) == 9
    assert len(ctx["playbook_classes"]) == 9
    assert len(PIPELINE_STAGES) == 12

    page_html = build_landing_page_html(ctx)
    assert "Investigate" in page_html
    assert "Open Investigation Console" in page_html
    assert "Explore the Workflow" in page_html
    assert "Why TraceGate" in page_html
    assert "12-stage LangGraph investigation pipeline" in page_html
    assert "Read-only by construction, never by prompt wishfulness." in page_html
    assert "Bundled Scenarios" in page_html
    assert "Read-Only Tools" in page_html
    assert "Read-Only Adapters" not in page_html
    assert "Failure Playbooks" in page_html
    assert "Automated Mutations" in page_html
    assert "Live Dashboard Preview" not in page_html
    for preserved_text in (
        "EVIDENCE-GROUNDED INCIDENT INVESTIGATION",
        "Logs &amp; Metrics",
        "Change History",
        "Blast-Radius BFS",
        "EV-xxxx Citations",
        "Transparent Rubric",
        "Gap Disclosure",
        "Offline Default",
        "Redacted Only",
        "Schema Validated",
        "mode=read_only",
        "Pre-storage masking",
        "NOT EXECUTED",
        "Traversal-safe",
        "Read-Only Investigation Platform",
    ):
        assert preserved_text in page_html
    for forbidden_pill in ("999px", "99px", "eyebrow-dot", "status-pill", "wf-dot", "safety-chips"):
        assert forbidden_pill not in page_html
    for scroll_token in (
        'id="product"',
        'id="workflow"',
        'id="safety"',
        "scroll-margin-top",
        'class="feat-orbit-guide"',
        'class="feat-orbit-circle"',
        'class="feat-orbit-progress"',
        'class="feat-body"',
        'data-side="left" data-orbit-dir="cw" data-index="0"',
        'data-side="right" data-orbit-dir="ccw" data-index="1"',
        'data-side="left" data-orbit-dir="cw" data-index="2"',
        "STORY_PHASES",
        "kickerOrbitPos",
        "orbitDir:  1",
        "orbitDir: -1",
        "renderStoryMobile",
        'id="wfDrawingOverlay"',
        'id="workflowZigzag"',
        'class="wf-zz-row wf-side-left"',
        'class="wf-zz-row wf-side-right"',
        'class="wf-zz-node"',
        'class="wf-node-num mono"',
        "wf-pen-path",
        "wf-pen-node",
        "wf-pen-outline",
        "wf-pen-conn",
        "stroke: #35213F",
        "buildNodeScribblePath",
        "buildIrregularCardPath",
        "buildWfConnectorPath",
        'class="eyebrow-char"',
        "eyebrowCharRise",
        'class="hero-visual-panel"',
        'class="hero-crystal-stage"',
        'class="hero-crystal-img"',
        'class="hero-rail"',
        "EXPLORE",
        "crystal-orbit-1",
        "crystal-orbit-2",
        "crystal-orbit-3",
        "18s linear infinite",
        "26s linear infinite",
        "34s linear infinite",
        'class="page-loader"',
        "margin-left: auto",
        'id="classification"',
        'id="signalFunnelCanvas"',
        "confirmed_incident",
        "likely_false_alarm",
        "needs_human_review",
        "not live monitoring",
        'class="feat-orbit-halo"',
        "--mx",
        "is-lit",
        'class="cta-perspective-grid"',
        'class="footer-frame footer-inner"',
        'class="cta-cyber-layer"',
        "cta-signal",
        "cta-node-pulse",
        "#E9EEF2",
        "#35213F",
        "#F2B544",
        "#855006",
    ):
        assert scroll_token in page_html
    for removed_blue in ("#2155E8", "#101B36", "#4B7BF5", "#EDF3FF"):
        assert removed_blue not in page_html
    for removed_ring_token in ("ringPath0", "ringPath1", "ringPath2", "feat-ring-text-group"):
        assert removed_ring_token not in page_html
    for removed_other_scribble in (
        "storyScribblePath",
        "safetyScribblePath",
        "buildScribblePath",
        "wf-sticky-viewport",
        "buildDotPath",
    ):
        assert removed_other_scribble not in page_html
    for stage in PIPELINE_STAGES:
        assert stage["id"] in page_html

    xss = '<script>alert("xss")</script>'
    xss_html = build_landing_page_html(
        {
            "scenario_count": 11,
            "policy": {"mode": "read_only", "allowed_tools": [xss]},
            "playbook_classes": ["data_pipeline"],
        }
    )
    assert xss not in xss_html
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in xss_html


def test_landing_page_local_image_assets_exist():
    assets_dir = Path(__file__).resolve().parents[1] / "app" / "ui" / "assets" / "landing"
    assert assets_dir.is_dir()
    existing = [p.name for p in assets_dir.iterdir() if p.is_file()]
    assert len(existing) >= 7
    for name in LANDING_IMAGE_FILES.values():
        if (assets_dir / name).is_file():
            assert (assets_dir / name).stat().st_size > 10_000


def test_streamlit_app_renders_light_dark_and_runs_scenario_without_errors():
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(app_path, default_timeout=20).run()
    assert not at.exception
    assert any(b.label == "Open Investigation Console" for b in at.button)

    # Open the Investigation Console from the real landing page CTA button.
    open_btn = next(b for b in at.button if b.label == "Open Investigation Console")
    open_btn.click().run()
    assert not at.exception
    assert any("Investigate incidents with proof" in md.value for md in at.markdown)

    # Switch Dark mode toggle (now placed at bottom of sidebar) and run analysis.
    at.toggle[0].set_value(True).run()
    assert not at.exception
    assert any("color-scheme: dark" in md.value for md in at.markdown)
    assert any("tgRevealToDark" in md.value for md in at.markdown)

    at.sidebar.button[0].click().run()
    assert not at.exception
    assert not any("tgRevealToDark" in md.value for md in at.markdown)
    joined_md = "\n".join(md.value for md in at.markdown)
    assert "Read-Only" in joined_md
    assert "What broke" in joined_md
    assert "Best guess" in joined_md
    assert "Suggested step" in joined_md
    assert "How sure are we?" in joined_md
    assert "0</strong> changes made" in joined_md
    assert "NOT EXECUTED" in joined_md
    assert "Human Approval Gate" in joined_md
    assert any(m.label == "Changes made" and m.value == "0" for m in at.metric)


def test_source_coverage_failed_and_approval_reject_sync_without_executing():
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(app_path, default_timeout=20).run()
    assert not at.exception

    # Pick INC-002 (has probable diagnosis & full approval package).
    options = at.sidebar.selectbox[0].options
    inc2_label = next(opt for opt in options if "INC-002" in opt)
    at.sidebar.selectbox[0].set_value(inc2_label).run()
    at.sidebar.button[0].click().run()
    assert not at.exception

    # Click "Reject" button on Approve tab and verify state syncs immediately.
    reject_btn = next(b for b in at.button if b.label == "Reject")
    reject_btn.click().run()
    assert not at.exception
    joined_md = "\n".join(md.value for md in at.markdown)
    assert "Approval: Rejected" in joined_md
    assert "tg-pill-danger" in joined_md
    assert "applied: false" in joined_md
    assert "0</strong> changes made" in joined_md

    # Pick INC-004 (missing logs) and confirm degraded source coverage details render.
    inc4_label = next(opt for opt in at.sidebar.selectbox[0].options if "INC-004" in opt)
    at.sidebar.selectbox[0].set_value(inc4_label).run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert any("failed/partial" in exp.label for exp in at.expander)


def test_plain_brief_and_scenario_label_helpers():
    assert humanize_scenario_label("INC-002 — incident_002 [Synthetic]") == "INC-002"
    assert "False alarm" in humanize_scenario_label("INC-003 — incident_003_false_alarm [Synthetic]")

    result = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    brief = build_plain_brief_copy(result)
    assert brief["actions_executed"] == 0
    assert brief["conf_pct"] == 65
    assert "Timing alone" in brief["conf_note"]

    brief_html = render_incident_brief(brief)
    assert "What broke" in brief_html
    assert "Best guess" in brief_html
    assert "Suggested step" in brief_html
    assert "How sure are we?" in brief_html
    assert "<script>" not in brief_html


def test_landing_page_opens_console_and_navigates_back():
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(app_path, default_timeout=20).run()
    assert not at.exception

    open_btn = next(b for b in at.button if b.label == "Open Investigation Console")
    open_btn.click().run()
    assert not at.exception
    assert any("Investigate incidents with proof" in md.value for md in at.markdown)

    # Return to the Landing Overview via sidebar navigation.
    back_btn = next(b for b in at.sidebar.button if "Back to Overview" in b.label)
    back_btn.click().run()
    assert not at.exception
    assert any(b.label == "Open Investigation Console" for b in at.button)


def test_svg_diagrams_and_falsification_box_escape_xss():
    xss = '<script>alert("xss")</script>'
    blast_svg = render_blast_radius_svg(
        xss,
        {
            "upstream_components": [xss],
            "downstream_components": ["downstream_bi"],
            "unhealthy_upstream": [xss],
        },
    )
    assert "<svg" in blast_svg
    assert "<script>" not in blast_svg
    assert "DEGRADED" in blast_svg
    assert "IMPACTED" in blast_svg

    causal_svg = render_causal_chain_svg(
        [
            {"step_number": 1, "description": xss, "evidence_ids": ["EV-0001"], "relation_type": "direct_observation"},
            {"step_number": 2, "description": "Unverified gap", "evidence_ids": [], "relation_type": "unverified_gap"},
        ]
    )
    assert "<svg" in causal_svg
    assert "<script>" not in causal_svg
    assert "UNVERIFIED GAP" in causal_svg
    assert "stroke-dasharray" in causal_svg

    falsify = render_falsification_box(
        {
            "evidence_to_confirm_or_disprove": [xss],
            "missing_evidence": ["change_diff"],
        }
    )
    assert "<script>" not in falsify
    assert "&lt;script&gt;" in falsify
    assert "change_diff" in falsify


def test_judge_drop_in_template_and_full_evidence_pack_zip():
    template_bytes = build_blank_bundle_template_zip()
    result = run_uploaded_bundle_investigation(
        filename="tracegate_bundle_template.zip",
        file_bytes=template_bytes,
        deterministic_mode=True,
    )
    assert result["classification"]["label"] == "confirmed_incident"
    assert (result.get("final_report") or {}).get("safety", {}).get("actions_executed") == []

    pack_bytes = build_full_evidence_pack_zip(
        result,
        decision_record={"status": "approved_for_manual_execution", "applied": False},
    )
    with zipfile.ZipFile(BytesIO(pack_bytes), "r") as zf:
        names = set(zf.namelist())
        assert "approval_package.json" in names
        assert "approval_package.md" in names
        assert "reasoning_trace.json" in names
        assert "decision_record.json" in names
        pkg = json.loads(zf.read("approval_package.json").decode("utf-8"))
        assert pkg["safety"]["mode"] == "read_only"
        assert pkg["safety"]["actions_executed"] == []
