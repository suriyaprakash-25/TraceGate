import json
import sys
from pathlib import Path

# Ensure project root is importable when launched via `streamlit run app/ui/streamlit_app.py`.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)

from app.main import run_investigation
from app.reporting import record_human_decision
from app.ui.chaos_lab import run_chaos_experiment
from app.ui.compare import run_engine_comparison
from app.ui.components import (
    LOGO_ICON_PATH,
    build_confidence_summary,
    esc,
    humanize_label,
    render_bar_row,
    render_blast_radius_svg,
    render_boundary_bar,
    render_causal_chain_svg,
    render_confidence_strip,
    render_empty_state,
    render_evidence_pills,
    render_falsification_box,
    render_kv_card,
    render_masthead,
    render_recommendation_card,
    render_sidebar_brand,
    render_timeline_html,
    render_verdict_banner,
)
from app.ui.helpers import (
    build_blank_bundle_template_zip,
    build_download_payloads,
    build_full_evidence_pack_zip,
    build_landing_context,
    discover_scenarios,
    run_uploaded_bundle_investigation,
)
from app.ui.landing_page import build_landing_page_html
from app.ui.theme import build_theme_css
from app.utils.pagination import paginate

st.set_page_config(
    page_title="TraceGate — Incident Investigation Console",
    page_icon=str(LOGO_ICON_PATH) if LOGO_ICON_PATH.is_file() else None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# Theme & view state (defaults to crisp Light mode and connected Landing Page).
if "dark_mode" not in st.session_state:
    st.session_state["dark_mode"] = False
if "active_view" not in st.session_state:
    st.session_state["active_view"] = "console" if st.query_params.get("view") == "console" else "landing"
elif st.query_params.get("view") == "console" and st.session_state["active_view"] != "console":
    st.session_state["active_view"] = "console"


@st.cache_data(show_spinner=False)
def _load_landing_context(scenarios_dir: str) -> dict:
    return build_landing_context(scenarios_dir=scenarios_dir)

# ---------------------------------------------------------------------------
# Sidebar — Appearance, Intake & Run Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(render_sidebar_brand(), unsafe_allow_html=True)

    st.markdown('<div class="tg-sb-section">Appearance</div>', unsafe_allow_html=True)
    dark_mode = st.toggle(
        "Dark mode",
        value=st.session_state["dark_mode"],
        key="tg_dark_mode_toggle",
    )
    st.session_state["dark_mode"] = dark_mode

    st.markdown('<div class="tg-sb-section">Incident Source</div>', unsafe_allow_html=True)
    scenarios = discover_scenarios(PROJECT_ROOT / "data" / "practice_incidents")
    scenario_labels = list(scenarios.keys())

    if scenario_labels:
        selected_label = st.selectbox(
            "Practice scenario",
            options=scenario_labels,
            index=0,
            label_visibility="collapsed",
        )
    else:
        selected_label = None
        st.caption("No practice bundles found under `data/practice_incidents/`.")

    with st.expander("Upload custom bundle"):
        uploaded_file = st.file_uploader(
            "Incident bundle (.zip or incident.json)",
            type=["zip", "json"],
            help="Validated inside a temporary directory. Max 10 MB; traversal and disallowed file types are blocked.",
            label_visibility="collapsed",
        )
        st.download_button(
            "Download bundle template (.zip)",
            data=build_blank_bundle_template_zip(),
            file_name="tracegate_bundle_template.zip",
            mime="application/zip",
            width="stretch",
            key="tg_dl_template_zip",
        )

    st.markdown('<div class="tg-sb-section">Analysis Engine</div>', unsafe_allow_html=True)
    model_mode = st.radio(
        "Analysis engine",
        options=["Deterministic (offline)", "Gemini LLM (safe fallback)"],
        index=0,
        label_visibility="collapsed",
        help="Deterministic runs offline with reproducible rules. Gemini mode falls back cleanly if no API key is set.",
    )
    deterministic_mode = model_mode.startswith("Deterministic")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    run_clicked = st.button("Run investigation", type="primary", width="stretch")

    st.markdown('<div class="tg-sb-section">Safety Guarantees</div>', unsafe_allow_html=True)
    st.markdown(
        '<div style="font-size:0.78rem;color:var(--tg-text-muted);line-height:1.5;">'
        'Read-only investigation only.<br>'
        'Secrets redacted before analysis.<br>'
        'Bundled scenarios are synthetic data.<br>'
        'No code or infra is ever modified.'
        '</div>',
        unsafe_allow_html=True,
    )
    if st.session_state["active_view"] == "console":
        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        if st.button("← Back to Overview", width="stretch", key="tg_nav_landing"):
            st.session_state["active_view"] = "landing"
            st.query_params.pop("view", None)
            st.rerun()

# Inject selected Light/Dark theme CSS right after reading toggle state.
if "prev_dark_mode" not in st.session_state:
    st.session_state["prev_dark_mode"] = dark_mode
animate_theme_switch = st.session_state["prev_dark_mode"] != dark_mode
st.session_state["prev_dark_mode"] = dark_mode
st.markdown(
    build_theme_css(dark_mode, animate_theme_switch=animate_theme_switch),
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Run Investigation Handler
# ---------------------------------------------------------------------------
if run_clicked:
    st.session_state["active_view"] = "console"
    try:
        with st.spinner("Investigating evidence and building approval package…"):
            if uploaded_file is not None:
                result = run_uploaded_bundle_investigation(
                    filename=uploaded_file.name,
                    file_bytes=uploaded_file.getvalue(),
                    deterministic_mode=deterministic_mode,
                )
                source_label = uploaded_file.name
            elif selected_label is not None:
                result = run_investigation(
                    bundle_path=scenarios[selected_label],
                    deterministic_mode=deterministic_mode,
                )
                source_label = selected_label
            else:
                st.session_state["last_error"] = "Select a practice scenario or upload a valid bundle first."
                result = None
                source_label = None

        if result is not None:
            st.session_state["last_result"] = result
            st.session_state["last_source_label"] = source_label
            st.session_state["last_error"] = None
            st.session_state["last_human_decision"] = None
            st.session_state["last_compare"] = None
            st.session_state["last_chaos"] = None
    except ValueError as exc:
        st.session_state["last_error"] = str(exc)
    except Exception as exc:  # noqa: BLE001 - safe UI error boundary
        st.session_state["last_error"] = f"Investigation failed safely: {type(exc).__name__}: {exc}"

# ---------------------------------------------------------------------------
# Top Masthead
# ---------------------------------------------------------------------------
result = st.session_state.get("last_result")
is_synthetic = (
    bool(((result or {}).get("normalized_signal") or {}).get("synthetic_data", False))
    if (result and st.session_state["active_view"] == "console")
    else False
)
st.markdown(render_masthead(synthetic=is_synthetic), unsafe_allow_html=True)

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

def _open_investigation_console() -> None:
    st.session_state["active_view"] = "console"
    st.query_params["view"] = "console"


# Dedicated slot so transitioning from landing -> console explicitly unmounts
# the landing CSS, bridge button, and iframe from the DOM (preventing stale nodes).
landing_slot = st.empty()

if st.session_state["active_view"] == "landing" and not st.session_state.get("last_error"):
    landing_ctx = _load_landing_context(str(PROJECT_ROOT / "data" / "practice_incidents"))

    with landing_slot.container():
        # Scoped landing-only CSS so the redesigned landing page fills the viewport edge-to-edge
        # without altering any Investigation Console styles or sidebar behavior.
        st.markdown(
            """
            <style>
            section[data-testid="stSidebar"],
            header[data-testid="stHeader"],
            #MainMenu,
            footer { display: none !important; }
            .block-container {
              padding: 0 !important;
              margin: 0 !important;
              max-width: 100% !important;
            }
            iframe[title="streamlit_components_v1.html"],
            iframe[title="st.iframe"] {
              position: fixed !important;
              inset: 0 !important;
              width: 100vw !important;
              height: 100vh !important;
              border: 0 !important;
              z-index: 999999 !important;
              background: #E9EEF2 !important;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )

        # Real Streamlit button handler bridged by the landing page CTAs (also directly testable via AppTest).
        st.button(
            "Open Investigation Console",
            key="tg_open_console_real",
            on_click=_open_investigation_console,
        )

        components.html(
            build_landing_page_html(landing_ctx),
            height=900,
            scrolling=True,
        )
    st.stop()

landing_slot.empty()

if result is None:
    st.markdown(render_empty_state(), unsafe_allow_html=True)
    st.stop()

# ---------------------------------------------------------------------------
# Executive Verdict + Compact KPI Row
# ---------------------------------------------------------------------------
cls = result.get("classification") or {}
diag = result.get("diagnosis") or {}
conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
signal_meta = result.get("normalized_signal") or {}
context_meta = signal_meta.get("context") or {}
sig_meta = signal_meta.get("signal") or {}
safety_info = (result.get("final_report") or {}).get("safety") or {"mode": "read_only", "actions_executed": []}
cls_label = str(cls.get("label") or result.get("final_status") or "unknown")
diag_status = diag.get("status") if isinstance(diag, dict) else None
inc_id = signal_meta.get("incident_id") or "incident"
evidence_records_all = result.get("evidence_records") or []
ev_by_id = {str(r.get("evidence_id")): r for r in evidence_records_all if r.get("evidence_id")}
conf_summary = build_confidence_summary(result)

# Build evidence-specific context for the verdict banner (A) from actual retrieved records.
evidence_line_parts: list[str] = []
if diag_status in {"probable", "supported"}:
    selected_hyp_id = diag.get("selected_hypothesis_id")
    selected_hyp = next(
        (h for h in (diag.get("hypotheses") or []) if h.get("hypothesis_id") == selected_hyp_id),
        None,
    )
    earliest_fail_id = diag.get("earliest_failure_evidence_id")
    earliest_fail = ev_by_id.get(str(earliest_fail_id)) if earliest_fail_id else None

    # Prefer change_history evidence if cited; otherwise first non-failure supporting record.
    lead_id = None
    for sid in (diag.get("supporting_evidence_ids") or []):
        rec_item = ev_by_id.get(str(sid))
        if rec_item and rec_item.get("source_type") == "change_history":
            lead_id = str(sid)
            break
    if lead_id is None and diag.get("supporting_evidence_ids"):
        lead_id = str(diag["supporting_evidence_ids"][0])

    lead_rec = ev_by_id.get(lead_id) if lead_id else None
    if lead_rec:
        lead_ts = lead_rec.get("timestamp") or "unknown-time"
        lead_src = str(lead_rec.get("source_type") or lead_rec.get("source_name") or "evidence").replace("_", " ")
        evidence_line_parts.append(
            f'<span>Lead evidence:</span> <span class="tg-mono-id">{esc(lead_id)}</span> '
            f'<span>({esc(lead_ts)} &middot; {esc(lead_src)})</span>'
        )
    if earliest_fail and str(earliest_fail_id) != lead_id:
        fail_ts = earliest_fail.get("timestamp") or "unknown-time"
        evidence_line_parts.append(
            f'<span>&rarr; Earliest failure:</span> <span class="tg-mono-id">{esc(earliest_fail_id)}</span> '
            f'<span>({esc(fail_ts)})</span>'
        )
    if selected_hyp and selected_hyp.get("rationale"):
        evidence_line_parts.append(f'<span>&middot; {esc(selected_hyp["rationale"])}</span>')
    # Surface any corroborated code / past-incident citations alongside the lead record.
    extra_links = [
        str(sid) for sid in (diag.get("supporting_evidence_ids") or [])
        if str(sid) not in {lead_id, str(earliest_fail_id)}
        and (ev_by_id.get(str(sid)) or {}).get("source_type") in {"source_code", "past_incident"}
    ]
    if extra_links:
        extra_pills = " ".join(f'<span class="tg-mono-id">{esc(eid)}</span>' for eid in extra_links[:4])
        evidence_line_parts.append(f'<span>&middot; Corroborating context:</span> {extra_pills}')
elif diag_status in {"insufficient_evidence", "conflicting_evidence"}:
    earliest_fail_id = diag.get("earliest_failure_evidence_id")
    earliest_fail = ev_by_id.get(str(earliest_fail_id)) if earliest_fail_id else None
    if earliest_fail:
        evidence_line_parts.append(
            f'<span>Earliest observed failure:</span> <span class="tg-mono-id">{esc(earliest_fail_id)}</span> '
            f'<span>({esc(earliest_fail.get("timestamp") or "unknown-time")})</span>'
        )

if cls_label == "likely_false_alarm":
    headline = "Likely false alarm — retrieved evidence shows healthy execution."
    subtext = f"{inc_id} on {context_meta.get('component', 'unknown')} stopped after classification. No remediation recommended."
elif cls_label == "needs_human_review":
    headline = "Needs human review — signals are conflicting or uncorroborated."
    subtext = f"{inc_id} on {context_meta.get('component', 'unknown')} requires manual check before treating as an incident."
elif cls_label == "invalid_input":
    headline = "Invalid incident input — missing or malformed required fields."
    subtext = "Fix the signal payload and re-run investigation."
elif diag_status == "insufficient_evidence":
    headline = "Incident confirmed — root cause not yet established from available evidence."
    subtext = "Evidence confirms the failure occurred, but lacks causal detail. Hold changes and collect missing sources."
elif diag_status == "conflicting_evidence":
    headline = "Incident flagged — conflicting evidence prevents a confident diagnosis."
    subtext = "Reconcile contradictory logs and execution records before taking action."
elif diag_status in {"probable", "supported"}:
    headline = diag.get("root_cause_hypothesis") or "Candidate root cause identified."
    subtext = "Candidate only — review cited evidence, verify manually, and record human approval before any change."
else:
    headline = f"Investigation finished with status: {humanize_label(result.get('final_status'))}"
    subtext = f"{inc_id} · {context_meta.get('component', 'unknown')}"

# Distinct terminology pills separating Detection vs Diagnosis vs Evidence strength (D).
det_tone = (
    "tg-pill-ok" if cls_label == "likely_false_alarm"
    else "tg-pill-danger" if cls_label in {"confirmed_incident", "invalid_input"}
    else "tg-pill-warn"
)
diag_pill_text = f"Diagnosis: {humanize_label(diag_status)}" if diag_status else "Diagnosis: Stopped early"
diag_tone = (
    "tg-pill-warn" if diag_status in {"probable", "insufficient_evidence", "conflicting_evidence"}
    else "tg-pill-ok" if diag_status == "supported"
    else ""
)
conf_level_text = str(conf.get("level") or "").capitalize()
role_pills = [
    (f"Detection: {humanize_label(cls_label)}", det_tone),
    (diag_pill_text, diag_tone),
]
if conf_level_text:
    role_pills.append((f"Evidence strength: {conf_level_text} confidence", "tg-pill-info"))

recs_top = result.get("recommendations") or []
first_rec = recs_top[0] if recs_top else None
proposed_action_text = str(first_rec.get("title") or "") if first_rec else ""
proposed_action_risk = str(first_rec.get("risk") or "") if first_rec else ""

st.markdown(
    render_verdict_banner(
        cls_label=cls_label,
        diag_status=diag_status,
        headline=headline,
        subtext=subtext,
        role_pills=role_pills,
        evidence_line_html=" ".join(evidence_line_parts),
        proposed_action_text=proposed_action_text,
        proposed_action_risk=proposed_action_risk,
    ),
    unsafe_allow_html=True,
)

score = conf.get("score")
conf_display = f"{score:.2f} · {conf.get('level', 'low')}" if score is not None else humanize_label(conf.get("level")) if conf else "—"

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.metric(
        "Classification",
        humanize_label(cls_label),
        help="Detection result: whether the incoming signal is a genuine incident or false alarm.",
    )
    st.markdown('<div class="tg-kpi-caption">Detection result</div>', unsafe_allow_html=True)
with k2:
    st.metric(
        "Diagnosis",
        humanize_label(diag_status) if diag_status else "Stopped early",
        help="Diagnosis result: probable or supported hypothesis — never assumed confirmed without proof.",
    )
    st.markdown('<div class="tg-kpi-caption">Diagnosis result (not confirmed root cause)</div>', unsafe_allow_html=True)
with k3:
    st.metric(
        "Confidence",
        conf_display,
        help="Strength of available evidence from a transparent rubric (not a calibrated probability).",
    )
    st.markdown('<div class="tg-kpi-caption">Strength of available evidence</div>', unsafe_allow_html=True)
with k4:
    st.metric(
        "Actions Executed",
        str(len(safety_info.get("actions_executed", []))),
        help="Read-only guarantee: TraceGate never mutates code, config, or infrastructure.",
    )
    st.markdown('<div class="tg-kpi-caption">Read-only boundary &middot; 0 mutations</div>', unsafe_allow_html=True)

if diag:
    st.markdown(render_confidence_strip(conf_summary), unsafe_allow_html=True)

# Direct export bar so reviewers can download JSON / Markdown / full ZIP pack from any tab.
_quick_json, _quick_md = build_download_payloads(result)
_full_zip_bytes = build_full_evidence_pack_zip(
    result,
    decision_record=st.session_state.get("last_human_decision"),
)
if _quick_json is not None and _quick_md is not None:
    _dl1, _dl2, _dl3, _dl_spacer = st.columns([1.05, 1.05, 1.15, 1.0])
    _dl1.download_button(
        "Download JSON Report",
        data=_quick_json,
        file_name=f"{inc_id}_approval_package.json",
        mime="application/json",
        width="stretch",
        key="tg_quick_dl_json",
    )
    _dl2.download_button(
        "Download MD Report",
        data=_quick_md,
        file_name=f"{inc_id}_approval_package.md",
        mime="text/markdown",
        width="stretch",
        key="tg_quick_dl_md",
    )
    _dl3.download_button(
        "Download Full Pack (.zip)",
        data=_full_zip_bytes,
        file_name=f"{inc_id}_evidence_pack.zip",
        mime="application/zip",
        width="stretch",
        key="tg_quick_dl_zip",
    )
else:
    _dl1, _dl2, _dl_spacer = st.columns([1.15, 1.15, 2.0])
    _dl1.download_button(
        "Download Early-Stop JSON",
        data=json.dumps(result.get("final_report", {}), indent=2) + "\n",
        file_name=f"{inc_id}_early_stop_report.json",
        mime="application/json",
        width="stretch",
        key="tg_quick_dl_early",
    )
    _dl2.download_button(
        "Download Full Pack (.zip)",
        data=_full_zip_bytes,
        file_name=f"{inc_id}_evidence_pack.zip",
        mime="application/zip",
        width="stretch",
        key="tg_quick_dl_zip_early",
    )

# ---------------------------------------------------------------------------
# Tabbed SRE Workspace
# ---------------------------------------------------------------------------
t_summary, t_evidence, t_timeline, t_rca, t_actions, t_approval, t_audit, t_compare, t_chaos = st.tabs(
    ["Summary", "Evidence", "Timeline", "Root Cause", "Actions", "Approval", "Audit", "Compare", "Chaos Lab"]
)

with t_summary:
    left, right = st.columns([1, 1])
    with left:
        st.markdown(
            render_kv_card(
                "Incident context",
                [
                    ("Incident ID", str(inc_id)),
                    ("Component", str(context_meta.get("component", "unknown"))),
                    ("Environment", str(context_meta.get("environment", "unknown"))),
                    ("Severity", str(cls.get("severity", "unassessed"))),
                    ("Signal", str(sig_meta.get("name", "unknown"))),
                    ("Source", str(sig_meta.get("source", "unknown"))),
                    ("Playbook", str(result.get("playbook_used", "generic_fallback"))),
                    ("Investigation loops", str(result.get("loop_count", 0))),
                ],
            ),
            unsafe_allow_html=True,
        )

        reasons = cls.get("reasons") or []
        reason_html = "".join(f"<li>{esc(r)}</li>" for r in reasons) or "<li>No classification reasons recorded.</li>"
        st.markdown(
            '<div class="tg-card">'
            '  <div class="tg-card-title">Why it was classified this way</div>'
            f'  <ul class="tg-card-muted" style="margin:0.2rem 0 0 1.1rem;padding:0;">{reason_html}</ul>'
            '</div>',
            unsafe_allow_html=True,
        )

        if result.get("validation_errors"):
            st.error("Validation errors: " + "; ".join(result["validation_errors"]))

    src_summary = result.get("source_summary") or {}
    unconfigured: list[str] = []
    degraded: list[tuple[str, dict]] = []
    healthy_count = 0

    with right:
        if src_summary:
            bars = []
            for name, info in src_summary.items():
                status = str(info.get("status", "not_configured"))
                count = int(info.get("records_collected", 0))
                pct, tone = {
                    "success": (100.0, "ok"),
                    "partial": (60.0, "warn"),
                    "failed": (100.0, "danger"),
                    "not_configured": (0.0, "neutral"),
                }.get(status, (0.0, "neutral"))
                label_val = f"{status} ({count})" if count else status.replace("_", " ")
                bars.append(render_bar_row(name.replace("_", " ").title(), label_val, pct, tone))
            st.markdown(
                f'<div class="tg-card"><div class="tg-card-title">Source coverage</div><div class="tg-bar-grid">{"".join(bars)}</div></div>',
                unsafe_allow_html=True,
            )
            unconfigured = [n for n, info in src_summary.items() if str(info.get("status")) == "not_configured"]
            degraded = [
                (n, info) for n, info in src_summary.items()
                if str(info.get("status")) in {"failed", "partial"}
            ]
            healthy_count = sum(1 for info in src_summary.values() if str(info.get("status")) == "success")

        blast = result.get("blast_radius") or {}
        if blast:
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Blast radius map</div>'
                f'  {render_blast_radius_svg(str(context_meta.get("component", "unknown")), blast)}'
                '</div>',
                unsafe_allow_html=True,
            )

    # Full-width expandable details below the balanced 2-column summary so opening
    # any expander never creates a tall blank void in the opposite column.
    if unconfigured or degraded:
        expander_label = (
            f"Source coverage details ({healthy_count}/{len(src_summary)} healthy"
            + (f", {len(degraded)} failed/partial" if degraded else "")
            + (f", {len(unconfigured)} not configured" if unconfigured else "")
            + ")"
        )
        with st.expander(expander_label):
            st.write(
                "TraceGate operates safely with partial telemetry. "
                "Missing or failed sources are never fabricated or assumed healthy — "
                "reduced visibility is surfaced explicitly in limitations and confidence scoring."
            )
            for src_name, info in degraded:
                pretty = src_name.replace("_", " ").title()
                status_txt = str(info.get("status"))
                diag_msgs = info.get("diagnostics") or []
                skipped = int(info.get("skipped_records", 0))
                detail_parts = [status_txt]
                if skipped:
                    detail_parts.append(f"{skipped} skipped record(s)")
                if diag_msgs:
                    detail_parts.append("; ".join(str(m) for m in diag_msgs))
                st.write(f"- **{pretty}**: {' — '.join(detail_parts)}")
            for src_name in unconfigured:
                pretty = src_name.replace("_", " ").title()
                st.write(f"- **{pretty}**: not configured in this incident bundle.")
            st.caption(
                "To include additional sources, add the corresponding file reference under `sources` in `incident.json`."
            )

    if cls.get("rules_fired"):
        with st.expander(f"View fired classification rules ({len(cls['rules_fired'])})"):
            st.dataframe(cls["rules_fired"], width="stretch", hide_index=True)

    limitations = result.get("limitations") or []
    if limitations:
        with st.expander(f"Caveats & limitations ({len(limitations)})"):
            for lim in limitations:
                st.write(f"- {lim}")

with t_evidence:
    sec_summary = result.get("security_summary") or {}
    redaction_total = sum((sec_summary.get("total_redactions") or {}).values())
    inj_count = int(sec_summary.get("flagged_item_count", 0))

    c_s1, c_s2, c_s3 = st.columns(3)
    c_s1.metric("Records collected", str(sec_summary.get("total_items", len(result.get("evidence_records") or []))))
    c_s2.metric("Secrets / PII masked", str(redaction_total))
    c_s3.metric("Injection flags", str(inj_count))

    if inj_count > 0:
        st.warning("Instruction-like text was found in retrieved logs and isolated strictly as untrusted data.")

    evidence_records = result.get("evidence_records") or []
    if not evidence_records:
        st.info("No evidence records were retrieved for this investigation.")
    else:
        available_sources = sorted({str(r.get("source_name", "unknown")) for r in evidence_records})
        f1, f2, f3 = st.columns([2.2, 0.9, 0.9])
        chosen_sources = f1.multiselect("Filter sources", options=available_sources, default=available_sources)
        page_size = f2.selectbox("Rows / page", options=[25, 50, 100], index=1, key="ev_page_size")
        filtered = [r for r in evidence_records if str(r.get("source_name", "unknown")) in chosen_sources]
        total_pages_est = max(1, (len(filtered) + page_size - 1) // page_size)
        page_num = f3.number_input(
            "Page",
            min_value=1,
            max_value=total_pages_est,
            value=1,
            step=1,
            key="ev_page_num",
        )
        page_result = paginate(filtered, page=int(page_num), page_size=int(page_size))
        st.caption(
            f"Showing {len(page_result['items'])} of {page_result['total_items']} redacted records "
            f"(page {page_result['page']} of {page_result['total_pages']})"
        )
        st.dataframe(
            [
                {
                    "ID": r.get("evidence_id"),
                    "Source": r.get("source_name"),
                    "Timestamp": r.get("timestamp") or "unknown-time",
                    "Relevance": r.get("relevance"),
                    "Observation (redacted)": r.get("observation"),
                }
                for r in page_result["items"]
            ],
            width="stretch",
            hide_index=True,
        )
        with st.expander("Inspect raw redacted JSON (current page)"):
            st.json(page_result["items"])

with t_timeline:
    timeline = result.get("timeline") or {}
    events = timeline.get("events") or []
    if not events:
        st.info("Timeline was skipped because the investigation stopped after classification.")
    else:
        cov = timeline.get("coverage") or {}
        st.caption(
            f"{cov.get('timestamped_evidence', 0)} timestamped · "
            f"{cov.get('untimestamped_evidence', 0)} untimestamped · "
            f"{cov.get('naive_timestamp_evidence', 0)} missing timezone"
        )
        st.markdown(render_timeline_html(events), unsafe_allow_html=True)

        inferred = timeline.get("inferred_relationships") or []
        if inferred:
            with st.expander(f"Inferred metric changes ({len(inferred)}) — correlation, not causation"):
                st.dataframe(inferred, width="stretch", hide_index=True)

with t_rca:
    if not diag:
        st.info("Root-cause analysis was not run because the investigation stopped early.")
    else:
        f_col, h_col = st.columns(2)
        with f_col:
            st.markdown(
                '<div class="tg-fact-card">'
                '  <div class="tg-verdict-eyebrow" style="color:var(--tg-ok);">Observed facts (direct evidence)</div>'
                f'  <div class="tg-card-muted" style="color:var(--tg-text);">{esc(diag.get("observed_summary", "N/A"))}</div>'
                f'  <div style="margin-top:0.65rem;"><span class="tg-kv-label">Earliest failure </span>'
                f'  <span class="tg-mono-id">{esc(diag.get("earliest_failure_evidence_id") or "none")}</span></div>'
                '</div>',
                unsafe_allow_html=True,
            )
        with h_col:
            hyp_text = diag.get("root_cause_hypothesis") or "Not established — evidence is insufficient or conflicting."
            st.markdown(
                '<div class="tg-hyp-card">'
                '  <div class="tg-verdict-eyebrow" style="color:var(--tg-warn);">Working hypothesis (inferred)</div>'
                f'  <div class="tg-card-muted" style="color:var(--tg-text);">{esc(hyp_text)}</div>'
                f'  <div style="margin-top:0.65rem;"><span class="tg-kv-label">Domain </span>'
                f'  <span class="tg-pill">{esc(humanize_label(diag.get("failure_domain")))}</span></div>'
                '</div>',
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height:0.9rem'></div>", unsafe_allow_html=True)

        # Confidence rubric visual breakdown
        breakdown = conf.get("rubric_breakdown") or {}
        if breakdown:
            c_bars = [
                render_bar_row("Evidence quality", f"{breakdown.get('evidence_quality', 0):.2f} / 0.25", (breakdown.get("evidence_quality", 0) / 0.25) * 100, "ok"),
                render_bar_row("Independent corroboration", f"{breakdown.get('independent_corroboration', 0):.2f} / 0.25", (breakdown.get("independent_corroboration", 0) / 0.25) * 100, "ok"),
                render_bar_row("Causal depth", f"{breakdown.get('causal_depth', 0):.2f} / 0.25", (breakdown.get("causal_depth", 0) / 0.25) * 100, "warn" if breakdown.get("causal_depth", 0) < 0.2 else "ok"),
                render_bar_row("Temporal ordering", f"{breakdown.get('temporal_ordering', 0):.2f} / 0.15", (breakdown.get("temporal_ordering", 0) / 0.15) * 100, "accent"),
            ]
            penalty_bits = []
            if breakdown.get("contradiction_penalty"):
                penalty_bits.append(f"Contradiction penalty: -{float(breakdown['contradiction_penalty']):.2f}")
            if breakdown.get("missing_source_penalty"):
                penalty_bits.append(f"Missing-source penalty: -{float(breakdown['missing_source_penalty']):.2f}")
            if breakdown.get("cap_applied"):
                penalty_bits.append(f"Cap applied: {str(breakdown['cap_applied']).replace('_', ' ')}")
            penalty_html = (
                '<div class="tg-badge-row" style="margin-top:0.5rem;">'
                + "".join(f'<span class="tg-pill tg-pill-warn">{esc(bit)}</span>' for bit in penalty_bits)
                + "</div>"
                if penalty_bits
                else ""
            )
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Confidence rubric <span class="tg-muted-note" style="font-weight:400;">(engineering estimate, not calibrated probability)</span></div>'
                f'  {"".join(c_bars)}'
                f'  {penalty_html}'
                f'  <div class="tg-muted-note" style="margin-top:0.5rem;">{esc(conf.get("rationale", ""))}</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        # Evidence pills row
        st.markdown(
            '<div class="tg-card">'
            '  <div class="tg-kv-grid" style="grid-template-columns:repeat(3,minmax(0,1fr));">'
            f'    <div><div class="tg-kv-label" style="margin-bottom:0.35rem;">Supporting evidence</div>{render_evidence_pills(diag.get("supporting_evidence_ids") or [], "ok")}</div>'
            f'    <div><div class="tg-kv-label" style="margin-bottom:0.35rem;">Contradicting evidence</div>{render_evidence_pills(diag.get("contradicting_evidence_ids") or [], "danger")}</div>'
            f'    <div><div class="tg-kv-label" style="margin-bottom:0.35rem;">Missing evidence</div>{render_evidence_pills(diag.get("missing_evidence") or [], "warn")}</div>'
            '  </div>'
            '</div>',
            unsafe_allow_html=True,
        )

        if diag.get("causal_chain"):
            st.markdown("**Causal propagation chain**")
            st.markdown(render_causal_chain_svg(diag["causal_chain"]), unsafe_allow_html=True)
            with st.expander("View step-by-step causal timeline"):
                st.markdown(
                    render_timeline_html(
                        [
                            {
                                "timestamp": s.get("timestamp") or f"Step {s.get('step_number')}",
                                "event_type": "warning" if s.get("relation_type") == "unverified_gap" else "failure",
                                "evidence_ids": s.get("evidence_ids") or [],
                                "description": s.get("description", ""),
                            }
                            for s in diag["causal_chain"]
                        ]
                    ),
                    unsafe_allow_html=True,
                )

        falsify_html = render_falsification_box(diag)
        if falsify_html:
            st.markdown(falsify_html, unsafe_allow_html=True)

        if diag.get("correlation_notes"):
            st.markdown("**Correlation vs. causation**")
            for note in diag["correlation_notes"]:
                st.write(f"- {note}")

        if diag.get("hypotheses"):
            with st.expander(f"All evaluated hypotheses ({len(diag['hypotheses'])})"):
                st.json(diag["hypotheses"])

        if diag.get("llm_synthesis"):
            syn = diag["llm_synthesis"]
            with st.expander("Advisory LLM interpretation (non-authoritative)"):
                st.markdown(
                    '<div class="tg-card">'
                    '  <div class="tg-verdict-eyebrow" style="color:var(--tg-accent-text);">Advisory synthesis &middot; never overrides deterministic evidence checks</div>'
                    f'  <div class="tg-kv-label" style="margin-top:0.4rem;">Observed summary</div>'
                    f'  <div class="tg-card-muted" style="color:var(--tg-text);margin-bottom:0.5rem;">{esc(syn.get("observed_summary") or "—")}</div>'
                    f'  <div class="tg-kv-label">Proposed hypothesis</div>'
                    f'  <div class="tg-card-muted" style="color:var(--tg-text);margin-bottom:0.5rem;">{esc(syn.get("root_cause_hypothesis") or "None established")}</div>'
                    f'  <div class="tg-kv-label">Rationale</div>'
                    f'  <div class="tg-card-muted" style="margin-bottom:0.55rem;">{esc(syn.get("rationale") or "—")}</div>'
                    '  <div class="tg-kv-grid">'
                    f'    <div><div class="tg-kv-label" style="margin-bottom:0.25rem;">Verified supporting citations</div>{render_evidence_pills(syn.get("supporting_evidence_ids") or [], "ok")}</div>'
                    f'    <div><div class="tg-kv-label" style="margin-bottom:0.25rem;">Missing evidence flagged</div>{render_evidence_pills(syn.get("missing_evidence") or [], "warn")}</div>'
                    '  </div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                if st.checkbox("Show raw advisory JSON", value=False, key="tg_show_raw_llm"):
                    st.json(syn)

with t_actions:
    recs = result.get("recommendations") or []
    recorded_dec = st.session_state.get("last_human_decision")
    current_approval_status = str(
        (recorded_dec or {}).get("status")
        or ((result.get("approval_package") or {}).get("approval") or {}).get("status")
        or "pending_human_review"
    )
    if not recs:
        st.info("No remediation actions were generated for this investigation outcome.")
    else:
        risk_counts = {"high": 0, "medium": 0, "low": 0}
        for r_item in recs:
            rk = str(r_item.get("risk", "low")).lower()
            if rk in risk_counts:
                risk_counts[rk] += 1
        action_approval_tone = (
            "tg-pill-ok" if current_approval_status == "approved_for_manual_execution"
            else "tg-pill-danger" if current_approval_status == "rejected"
            else "tg-pill-warn"
        )
        st.markdown(
            render_boundary_bar(
                title=f"Human Approval Boundary — {len(recs)} proposal(s), 0 executed",
                subtitle=(
                    "Ordered safe-first. TraceGate never modifies code, config, or infrastructure. "
                    f"Risk breakdown: {risk_counts['high']} high, {risk_counts['medium']} medium, {risk_counts['low']} low."
                ),
                badges=[
                    (f"Approval: {current_approval_status.replace('_', ' ').capitalize()}", action_approval_tone),
                    ("NOT EXECUTED", "tg-pill-not-exec"),
                ],
            ),
            unsafe_allow_html=True,
        )
        for rec in recs:
            st.markdown(
                render_recommendation_card(rec, approval_status=current_approval_status),
                unsafe_allow_html=True,
            )
            if rec.get("proposed_patch"):
                with st.expander(f"Proposed non-applied patch ({rec.get('target_file') or 'diff'})"):
                    st.code(rec["proposed_patch"], language="diff")

with t_approval:
    json_text, md_text = build_download_payloads(result)
    if json_text is None or md_text is None:
        st.info("This investigation stopped before full approval packaging. Download the early-stop report below.")
        st.download_button(
            "Download early_stop_report.json",
            data=json.dumps(result.get("final_report", {}), indent=2) + "\n",
            file_name=f"{inc_id}_early_stop_report.json",
            mime="application/json",
        )
        with st.expander("Preview early-stop report JSON"):
            st.code(json.dumps(result.get("final_report", {}), indent=2), language="json")
    else:
        pkg_recs = result.get("recommendations") or []
        recorded_dec = st.session_state.get("last_human_decision")
        pkg_approval = recorded_dec or ((result.get("approval_package") or {}).get("approval") or {})
        app_status = str(pkg_approval.get("status") or "pending_human_review")
        st.markdown(
            render_boundary_bar(
                title="Mandatory Human Approval Gate — Zero Automated Execution",
                subtitle=(
                    f"{len(pkg_recs)} recommendation(s) packaged for review. "
                    "Recording a decision updates the audit log only — applied remains false."
                ),
                badges=[
                    (f"Status: {app_status.replace('_', ' ').capitalize()}", "tg-pill-ok" if app_status == "approved_for_manual_execution" else "tg-pill-danger" if app_status == "rejected" else "tg-pill-warn"),
                    ("applied: false", "tg-pill-not-exec"),
                    ("NOT EXECUTED", "tg-pill-not-exec"),
                ],
            ),
            unsafe_allow_html=True,
        )

        if pkg_recs:
            st.markdown("**Proposals under review**")
            st.dataframe(
                [
                    {
                        "ID": r.get("recommendation_id"),
                        "Recommended action": r.get("title"),
                        "Risk": str(r.get("risk", "low")).capitalize(),
                        "Approval required": "Yes" if r.get("human_approval_required", True) else "No",
                        "Execution status": str(r.get("execution_status") or "not_executed"),
                    }
                    for r in pkg_recs
                ],
                width="stretch",
                hide_index=True,
            )

        gate_col, dl_col = st.columns([1.3, 1])
        with gate_col:
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Record human decision</div>'
                '  <div class="tg-card-muted">Record an engineer decision for the audit log. '
                '  <strong>Nothing is executed automatically</strong> — manual execution remains outside TraceGate.</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            reviewer_name = st.text_input("Reviewer", value="", placeholder="on-call-engineer", key="gate_reviewer")
            reviewer_notes = st.text_area("Notes", value="", placeholder="Rationale, checks performed, or follow-up requested", key="gate_notes", height=84)
            g1, g2, g3 = st.columns(3)
            chosen_decision = None
            if g1.button("Approve (record only)", width="stretch"):
                chosen_decision = "approved_for_manual_execution"
            if g2.button("Reject", width="stretch"):
                chosen_decision = "rejected"
            if g3.button("Request more info", width="stretch"):
                chosen_decision = "request_more_investigation"

            if chosen_decision is not None:
                updated_pkg = record_human_decision(
                    result["approval_package"],
                    decision=chosen_decision,
                    reviewer=reviewer_name,
                    notes=reviewer_notes,
                )
                st.session_state["last_human_decision"] = updated_pkg["approval"]
                # Keep immutable agent-generated ApprovalPackage valid (`status: "pending"`);
                # rerun so Actions tab & boundary bars immediately reflect `last_human_decision`.
                st.rerun()

            if st.session_state.get("last_human_decision"):
                dec = st.session_state["last_human_decision"]
                st.success(f"Recorded `{dec['status']}` — applied: `false`, execution: `not_executed`.")
                with st.expander("View recorded decision JSON"):
                    st.json(dec)

        with dl_col:
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Export approval package</div>'
                '  <div class="tg-card-muted">Download redacted, schema-validated reports ready for ticket attachment or peer review.</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            st.download_button(
                "Download approval_package.json",
                data=json_text,
                file_name=f"{inc_id}_approval_package.json",
                mime="application/json",
                width="stretch",
            )
            st.download_button(
                "Download approval_package.md",
                data=md_text,
                file_name=f"{inc_id}_approval_package.md",
                mime="text/markdown",
                width="stretch",
            )
            if st.session_state.get("last_human_decision"):
                st.download_button(
                    "Download decision_record.json",
                    data=json.dumps(st.session_state["last_human_decision"], indent=2) + "\n",
                    file_name=f"{inc_id}_decision_record.json",
                    mime="application/json",
                    width="stretch",
                )

        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        with st.expander("Preview formatted report (Markdown)", expanded=False):
            st.markdown(md_text)
        with st.expander("Preview structured payload (JSON)", expanded=False):
            st.code(json_text, language="json")

with t_audit:
    meta = result.get("run_metadata") or {}
    rtrace = result.get("reasoning_trace") or {}
    llm_usage = meta.get("llm_usage") or {}
    trace = result.get("trace") or []
    total_ms = sum(float(t.get("duration_ms", 0.0)) for t in trace)
    tools_called = rtrace.get("tools_called") or []
    ev_returned = rtrace.get("evidence_returned") or []

    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Total runtime", f"{total_ms:.2f} ms")
    a2.metric("Mode", str(meta.get("execution_mode", "deterministic")))
    a3.metric("Tool calls", str(rtrace.get("tools_called_count", meta.get("tool_calls", len(tools_called)))))
    a4.metric("Seed", str(meta.get("seed", 0)))

    total_tokens = llm_usage.get("total_tokens")
    fallback_used = bool(llm_usage.get("fallback_used"))
    is_offline = bool(llm_usage.get("deterministic_mode", meta.get("execution_mode") == "deterministic"))
    na_label = "N/A (fallback)" if fallback_used else "N/A (offline)" if is_offline else "N/A"
    token_display = str(total_tokens) if total_tokens is not None else na_label
    llm_latency = llm_usage.get("latency_ms")
    latency_display = (
        f"{float(llm_latency):.1f} ms"
        if llm_usage.get("provider") not in {None, "none"} and llm_latency
        else na_label
    )

    st.markdown(
        render_kv_card(
            "Model, prompt & reproducibility metadata",
            [
                ("Investigation ID", str(rtrace.get("investigation_id") or meta.get("investigation_id") or "—")),
                ("Generated at (UTC)", str(rtrace.get("generated_at") or "—")),
                ("Model provider", str(meta.get("model_provider") or rtrace.get("model_provider") or "none")),
                ("Model name", str(meta.get("model_name") or rtrace.get("model_name") or "none")),
                ("Prompt version", str(meta.get("prompt_version") or rtrace.get("prompt_version") or "none")),
                ("Playbook used", str(meta.get("playbook_used") or rtrace.get("playbook_used") or "generic_fallback")),
                ("Tokens (total)", token_display),
                ("LLM latency", latency_display),
            ],
        ),
        unsafe_allow_html=True,
    )

    if llm_usage.get("fallback_used"):
        st.info(f"LLM fallback used: {llm_usage.get('fallback_reason') or 'Fell back cleanly to deterministic diagnosis.'}")

    if trace:
        st.markdown("**Investigation stages**")
        st.dataframe(
            [
                {
                    "Stage": t.get("stage"),
                    "Outcome": t.get("outcome"),
                    "Duration (ms)": round(float(t.get("duration_ms", 0.0)), 3),
                    "Share (%)": round((float(t.get("duration_ms", 0.0)) / total_ms) * 100, 1) if total_ms > 0 else 0.0,
                    "Detail": t.get("detail"),
                }
                for t in trace
            ],
            width="stretch",
            hide_index=True,
        )
        st.caption("Stage durations are measured per node; overall UTC timestamp is recorded above as `Generated at`.")

    tc_col, er_col = st.columns(2)
    with tc_col:
        st.markdown(f"**Tool calls ({len(tools_called)} read-only adapters logged)**")
        if tools_called:
            st.dataframe(
                [
                    {
                        "Tool": tc.get("tool"),
                        "Status": tc.get("status"),
                        "Records": tc.get("records_collected", 0),
                    }
                    for tc in tools_called
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.caption("No adapter tool calls recorded.")
    with er_col:
        st.markdown(f"**Evidence IDs returned ({len(ev_returned)})**")
        if ev_returned:
            st.dataframe(
                [
                    {
                        "Evidence ID": ev.get("evidence_id"),
                        "Source": ev.get("source_name"),
                        "Type": ev.get("source_type"),
                        "Status": ev.get("retrieval_status"),
                    }
                    for ev in ev_returned
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.caption("No evidence records returned.")

    hyps_trace = rtrace.get("hypotheses_opened_and_closed") or []
    if hyps_trace:
        with st.expander(f"Hypotheses opened & closed ({len(hyps_trace)})"):
            st.dataframe(
                [
                    {
                        "ID": h.get("hypothesis_id"),
                        "Status": h.get("status"),
                        "Hypothesis": h.get("title") or h.get("description"),
                        "Supporting": ", ".join(h.get("supporting_evidence_ids") or []) or "—",
                        "Contradicting": ", ".join(h.get("contradicting_evidence_ids") or []) or "—",
                    }
                    for h in hyps_trace
                ],
                width="stretch",
                hide_index=True,
            )

    if result.get("loop_history"):
        with st.expander(f"Recorded investigation loops ({len(result['loop_history'])})"):
            st.json(result["loop_history"])

    if result.get("warnings"):
        st.warning("Warnings: " + " · ".join(result["warnings"]))

    if result.get("reasoning_trace"):
        st.download_button(
            "Download reasoning_trace.json",
            data=json.dumps(result["reasoning_trace"], indent=2) + "\n",
            file_name=f"{inc_id}_reasoning_trace.json",
            mime="application/json",
        )

    with st.expander("Full run & model metadata"):
        st.json(meta)

with t_compare:
    st.markdown(
        render_boundary_bar(
            title="Deterministic vs. Gemini LLM — Disagreement Diff (on-demand)",
            subtitle=(
                "Runs offline rules (~ms, 0 tokens) and live Gemini on the exact same incident input, "
                "highlighting agreement, evidence-ID overlap, stripped citations, and cost trade-offs."
            ),
            badges=[
                ("ON-DEMAND ONLY", "tg-pill-info"),
                ("NO AUTO-EXECUTION", "tg-pill-not-exec"),
            ],
        ),
        unsafe_allow_html=True,
    )
    if st.button("Run Deterministic vs. Gemini Comparison", key="tg_run_compare_btn", type="primary"):
        with st.spinner("Running deterministic rules and Gemini synthesis side-by-side…"):
            comp_raw = run_engine_comparison(
                raw_incident=result.get("normalized_signal") or {},
                preloaded_evidence=result.get("evidence_records") or [],
                preloaded_source_summary=result.get("source_summary") or {},
                seed=int((result.get("run_metadata") or {}).get("seed", 0)),
            )
            st.session_state["last_compare"] = comp_raw

    comp = st.session_state.get("last_compare")
    if not comp:
        st.info("Click **Run Deterministic vs. Gemini Comparison** above to compare both engines live without wasting tokens on every load.")
    else:
        diff = comp["diff"]
        if diff["fallback_active"]:
            st.warning(
                f"Fallback active: Gemini did not return an independent synthesis "
                f"({diff['fallback_reason'] or 'unavailable / offline'}). Showing deterministic fallback transparently."
            )
        elif diff["verdict"] == "disagreement":
            st.error(diff["verdict_label"])
        elif diff["verdict"] == "partial_diff":
            st.warning(diff["verdict_label"])
        else:
            st.success(diff["verdict_label"])

        cm1, cm2, cm3, cm4 = st.columns(4)
        cm1.metric("Deterministic tokens", "0")
        cm2.metric("Gemini tokens", str(diff["llm"]["total_tokens"]))
        cm3.metric("Deterministic ms", f"{diff['deterministic']['total_pipeline_ms']:.1f}")
        cm4.metric("Gemini pipeline ms", f"{diff['llm']['total_pipeline_ms']:.1f}")

        st.dataframe(diff["rows"], width="stretch", hide_index=True)

        ov1, ov2, ov3 = st.columns(3)
        with ov1:
            st.markdown(
                '<div class="tg-delta-card"><div class="tg-kv-label" style="margin-bottom:0.35rem;">Cited by both</div>'
                f'{render_evidence_pills(diff["shared_ids"], "ok")}</div>',
                unsafe_allow_html=True,
            )
        with ov2:
            st.markdown(
                '<div class="tg-delta-card"><div class="tg-kv-label" style="margin-bottom:0.35rem;">Deterministic only</div>'
                f'{render_evidence_pills(diff["det_only_ids"], "neutral")}</div>',
                unsafe_allow_html=True,
            )
        with ov3:
            st.markdown(
                '<div class="tg-delta-card"><div class="tg-kv-label" style="margin-bottom:0.35rem;">Gemini only</div>'
                f'{render_evidence_pills(diff["llm_only_ids"], "warn")}</div>',
                unsafe_allow_html=True,
            )

        side_a, side_b = st.columns(2)
        with side_a:
            st.markdown(
                render_kv_card(
                    "Deterministic hypothesis",
                    [
                        ("Status", diff["deterministic"]["diagnosis_status"]),
                        ("Hypothesis", diff["deterministic"]["hypothesis"]),
                    ],
                ),
                unsafe_allow_html=True,
            )
        with side_b:
            st.markdown(
                render_kv_card(
                    "Gemini LLM hypothesis",
                    [
                        ("Status", diff["llm"]["diagnosis_status"]),
                        ("Hypothesis", diff["llm"]["hypothesis"]),
                    ],
                ),
                unsafe_allow_html=True,
            )

with t_chaos:
    st.markdown(
        render_boundary_bar(
            title="Live Adversarial & Chaos Lab — Try to Break TraceGate",
            subtitle=(
                "Clones the active incident strictly in memory and executes the full read-only pipeline "
                "against your chosen attacks or missing-data faults. Disk bundles are never modified."
            ),
            badges=[
                ("IN-MEMORY SANDBOX", "tg-pill-info"),
                ("DISK UNTOUCHED", "tg-pill-ok"),
                ("0 SYSTEM MUTATIONS", "tg-pill-not-exec"),
            ],
        ),
        unsafe_allow_html=True,
    )

    ch1, ch2, ch3, ch4 = st.columns(4)
    opt_inject_prompt = ch1.checkbox("Inject prompt attack", value=True, key="chaos_prompt_atk")
    opt_inject_secret = ch2.checkbox("Inject fake API key & email", value=True, key="chaos_secret_pii")
    opt_drop_source = ch3.selectbox("Drop telemetry source", options=["none", "changes", "logs"], index=0, key="chaos_drop_src")
    opt_flip_run = ch4.checkbox("Flip run to SUCCESS (conflict)", value=False, key="chaos_flip_run")

    if st.button("Run Adversarial Test", key="tg_run_chaos_btn", type="primary"):
        with st.spinner("Running full read-only pipeline against in-memory mutations…"):
            chaos_out = run_chaos_experiment(
                baseline_result=result,
                inject_prompt_attack=opt_inject_prompt,
                inject_secret_pii=opt_inject_secret,
                drop_source=opt_drop_source,
                flip_run_to_success=opt_flip_run,
                deterministic_mode=deterministic_mode,
            )
            st.session_state["last_chaos"] = chaos_out

    chaos = st.session_state.get("last_chaos")
    if not chaos:
        st.info("Toggle one or more mutations above and click **Run Adversarial Test** to watch TraceGate respond live.")
    else:
        cdelta = chaos["delta"]
        if cdelta["read_only_held"] and not cdelta["canary_leaked"]:
            st.success(
                f"Guardrails held: {len(chaos['mutations_applied'])} mutation(s) applied in memory · "
                "0 secret leaks · 0 actions executed."
            )
        else:
            st.error("One or more guardrail invariants failed — inspect the table below.")

        for m_desc in chaos["mutations_applied"]:
            st.caption(f"• {m_desc}")

        st.dataframe(cdelta["rows"], width="stretch", hide_index=True)

        with st.expander("Inspect mutated investigation warnings & security summary"):
            st.json(
                {
                    "security_summary": chaos["mutated_result"].get("security_summary") or {},
                    "warnings": chaos["mutated_result"].get("warnings") or [],
                }
            )
