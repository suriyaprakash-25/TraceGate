import json
import sys
from pathlib import Path

# Ensure project root is importable when launched via `streamlit run app/ui/streamlit_app.py`.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
from dotenv import load_dotenv

load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)

from app.main import run_investigation
from app.reporting import record_human_decision
from app.ui.chaos_lab import run_chaos_experiment
from app.ui.compare import run_engine_comparison
from app.ui.components import (
    LOGO_ICON_PATH,
    build_plain_brief_copy,
    esc,
    humanize_label,
    humanize_scenario_label,
    render_bar_row,
    render_blast_radius_svg,
    render_boundary_bar,
    render_causal_chain_svg,
    render_empty_state,
    render_evidence_pills,
    render_falsification_box,
    render_incident_brief,
    render_kv_card,
    render_masthead,
    render_proposed_change_preview,
    render_recommendation_card,
    render_sidebar_brand,
    render_simple_story_strip,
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


def _open_investigation_console() -> None:
    st.session_state["active_view"] = "console"
    st.query_params["view"] = "console"


# ---------------------------------------------------------------------------
# Sidebar — Calm, Task-First Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(render_sidebar_brand(), unsafe_allow_html=True)

    st.markdown('<div class="tg-sb-section">Pick a Demo Case</div>', unsafe_allow_html=True)
    scenarios = discover_scenarios(PROJECT_ROOT / "data" / "practice_incidents")
    scenario_labels = list(scenarios.keys())
    friendly_by_raw = {raw: humanize_scenario_label(raw) for raw in scenario_labels}

    if scenario_labels:
        selected_label = st.selectbox(
            "Demo case",
            options=scenario_labels,
            index=0,
            format_func=lambda raw: friendly_by_raw.get(raw, raw),
            label_visibility="collapsed",
        )
    else:
        selected_label = None
        st.caption("No practice bundles found under `data/practice_incidents/`.")

    with st.expander("Try your own file"):
        uploaded_file = st.file_uploader(
            "Incident bundle (.zip or incident.json)",
            type=["zip", "json"],
            help="Checked safely inside a temporary folder (max 10 MB).",
            label_visibility="collapsed",
        )
        st.download_button(
            "Get blank template (.zip)",
            data=build_blank_bundle_template_zip(),
            file_name="tracegate_bundle_template.zip",
            mime="application/zip",
            width="stretch",
            key="tg_dl_template_zip",
        )

    st.markdown('<div class="tg-sb-section">How to Analyze</div>', unsafe_allow_html=True)
    model_mode = st.radio(
        "How to analyze",
        options=["Fast offline rules (Recommended)", "Rules + Gemini AI (safe fallback)"],
        index=0,
        label_visibility="collapsed",
        help="Offline rules are instant and reproducible. Gemini adds a plain-language summary when configured.",
    )
    deterministic_mode = model_mode.startswith("Fast offline")

    st.markdown("<div style='height:0.45rem'></div>", unsafe_allow_html=True)
    run_clicked = st.button("Analyze incident", type="primary", width="stretch")

    st.markdown(
        '<div style="font-size:0.78rem;color:var(--tg-sidebar-muted);line-height:1.55;margin-top:0.65rem;">'
        'Read-only &middot; Secrets hidden<br>'
        'Demo cases use synthetic data.<br>'
        'Zero automatic changes.'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="tg-sb-section" style="margin-top:1.4rem;">Preferences</div>', unsafe_allow_html=True)
    dark_mode = st.toggle(
        "Dark mode",
        value=st.session_state["dark_mode"],
        key="tg_dark_mode_toggle",
    )
    st.session_state["dark_mode"] = dark_mode

    if st.session_state["active_view"] == "console":
        st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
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
        with st.spinner("Reading clues and preparing your report…"):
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
                st.session_state["last_error"] = "Choose a demo case or upload a valid file first."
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
        st.session_state["last_error"] = f"Analysis stopped safely: {type(exc).__name__}: {exc}"

result = st.session_state.get("last_result")

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

# Dedicated slot so transitioning landing -> console explicitly unmounts the landing iframe.
landing_slot = st.empty()

if st.session_state["active_view"] == "landing" and not st.session_state.get("last_error"):
    landing_ctx = _load_landing_context(str(PROJECT_ROOT / "data" / "practice_incidents"))

    with landing_slot.container():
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

        st.button(
            "Open Investigation Console",
            key="tg_open_console_real",
            on_click=_open_investigation_console,
        )

        st.iframe(
            build_landing_page_html(landing_ctx),
            height=900,
            width="stretch",
        )
    st.stop()

landing_slot.empty()

# ---------------------------------------------------------------------------
# Layer 1 — Quiet Single-Line Header + Compact Export Menu
# ---------------------------------------------------------------------------
if result is None:
    st.markdown(render_masthead(synthetic=False), unsafe_allow_html=True)
    st.markdown(render_empty_state(), unsafe_allow_html=True)
    st.stop()

cls = result.get("classification") or {}
diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
signal_meta = result.get("normalized_signal") or {}
context_meta = signal_meta.get("context") or {}
sig_meta = signal_meta.get("signal") or {}
inc_id = str(signal_meta.get("incident_id") or "incident")
is_synthetic = bool(signal_meta.get("synthetic_data", False))
evidence_records = result.get("evidence_records") or []
ev_by_id = {str(r.get("evidence_id")): r for r in evidence_records if r.get("evidence_id")}
recorded_dec = st.session_state.get("last_human_decision")
current_approval_status = str(
    (recorded_dec or {}).get("status")
    or ((result.get("approval_package") or {}).get("approval") or {}).get("status")
    or "pending_human_review"
)

json_text, md_text = build_download_payloads(result)
full_zip_bytes = build_full_evidence_pack_zip(result, decision_record=recorded_dec)

h_left, h_right = st.columns([4.2, 1.0])
with h_left:
    synth_tag = '<span class="tg-pill">Demo data</span>' if is_synthetic else ""
    st.markdown(
        '<div style="display:flex;align-items:center;gap:0.65rem;flex-wrap:wrap;padding:0.15rem 0;">'
        '  <span style="font-size:1.35rem;font-weight:700;letter-spacing:-0.025em;color:var(--tg-text);">TraceGate</span>'
        f'  <span class="tg-mono-id">{esc(inc_id)}</span>'
        f'  {synth_tag}'
        '  <span class="tg-pill tg-pill-ok">Read-Only &middot; 0 changes</span>'
        '</div>',
        unsafe_allow_html=True,
    )
with h_right:
    with st.popover("Export ▾", width="stretch"):
        st.caption("Save a copy of this report:")
        if json_text is not None and md_text is not None:
            st.download_button(
                "Readable report (.md)",
                data=md_text,
                file_name=f"{inc_id}_approval_package.md",
                mime="text/markdown",
                width="stretch",
                key="tg_pop_dl_md",
            )
            st.download_button(
                "Structured data (.json)",
                data=json_text,
                file_name=f"{inc_id}_approval_package.json",
                mime="application/json",
                width="stretch",
                key="tg_pop_dl_json",
            )
        else:
            st.download_button(
                "Early-stop report (.json)",
                data=json.dumps(result.get("final_report", {}), indent=2) + "\n",
                file_name=f"{inc_id}_early_stop_report.json",
                mime="application/json",
                width="stretch",
                key="tg_pop_dl_early",
            )
        st.download_button(
            "Full evidence pack (.zip)",
            data=full_zip_bytes,
            file_name=f"{inc_id}_evidence_pack.zip",
            mime="application/zip",
            width="stretch",
            key="tg_pop_dl_zip",
        )

# ---------------------------------------------------------------------------
# Layer 2 — ONE Calm, Plain-English Incident Brief (Zero Repetition)
# ---------------------------------------------------------------------------
brief = build_plain_brief_copy(result)
st.markdown(
    render_incident_brief(brief, approval_status=current_approval_status),
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Layer 3 — 5 Human-Friendly Tabs
# ---------------------------------------------------------------------------
t_overview, t_clues, t_cause, t_approve, t_lab = st.tabs(
    ["Overview", "Clues & Timeline", "Cause & Fix", "Approve", "Lab"]
)

# ================= TAB 1: OVERVIEW =================
with t_overview:
    # Simple 3-step visual story so even a non-tech reader gets the plot immediately.
    lead_id = None
    for sid in (diag.get("supporting_evidence_ids") or []):
        rec_item = ev_by_id.get(str(sid))
        if rec_item and rec_item.get("source_type") == "change_history":
            lead_id = str(sid)
            break
    earliest_fail_id = diag.get("earliest_failure_evidence_id")
    earliest_fail = ev_by_id.get(str(earliest_fail_id)) if earliest_fail_id else None
    lead_rec = ev_by_id.get(lead_id) if lead_id else None

    if brief["cls_label"] == "likely_false_alarm":
        story_steps = [
            ("1 · Alert fired", str(sig_meta.get("name", "Alert")).replace("_", " ").capitalize(), str(sig_meta.get("timestamp") or "Recent")),
            ("2 · Clues checked", f"{len(evidence_records)} record(s) reviewed", "Logs, runs & metrics healthy"),
            ("3 · Outcome", "False alarm", "No fix required"),
        ]
    elif brief["cls_label"] == "needs_human_review":
        story_steps = [
            ("1 · Alert fired", str(sig_meta.get("name", "Alert")).replace("_", " ").capitalize(), str(sig_meta.get("timestamp") or "Recent")),
            ("2 · Clues checked", "Mixed signals found", "Records disagree with each other"),
            ("3 · Outcome", "Paused for human check", "TraceGate refused to guess"),
        ]
    else:
        step1 = (
            "1 · Before the error",
            "Recent change spotted",
            f"{lead_rec.get('timestamp') or 'Unknown time'} · {lead_id}",
        ) if lead_rec else (
            "1 · Before the error",
            "No change record found",
            "Missing or unconfigured history",
        )
        step2 = (
            "2 · First sign of trouble",
            "Error detected in logs/runs",
            f"{earliest_fail.get('timestamp') or 'Unknown time'} · {earliest_fail_id}",
        ) if earliest_fail else (
            "2 · First sign of trouble",
            "Failure signal reported",
            str(sig_meta.get("timestamp") or "Recent"),
        )
        step3 = (
            "3 · TraceGate decision",
            brief["best_guess"],
            "Waiting for your approval",
        )
        story_steps = [step1, step2, step3]

    st.markdown(render_simple_story_strip(story_steps), unsafe_allow_html=True)

    col_a, col_b = st.columns([1, 1])
    src_summary = result.get("source_summary") or {}
    healthy_count = sum(1 for info in src_summary.values() if str(info.get("status")) == "success")
    degraded = [
        (n, info) for n, info in src_summary.items()
        if str(info.get("status")) in {"failed", "partial"}
    ]
    unconfigured = [n for n, info in src_summary.items() if str(info.get("status")) == "not_configured"]

    with col_a:
        st.markdown(
            render_kv_card(
                "At a glance",
                [
                    ("Case ID", inc_id),
                    ("System", brief["component_pretty"]),
                    ("Environment", brief["environment"]),
                    ("Severity", brief["severity"]),
                    ("Signal", str(sig_meta.get("name", "unknown")).replace("_", " ").capitalize()),
                    ("Data checked", f"{healthy_count} of {len(src_summary)} sources ready" if src_summary else "None"),
                ],
            ),
            unsafe_allow_html=True,
        )

        reasons = cls.get("reasons") or []
        if reasons:
            reason_html = "".join(f"<li>{esc(r)}</li>" for r in reasons)
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Why we flagged this</div>'
                f'  <ul class="tg-card-muted" style="margin:0.2rem 0 0 1.1rem;padding:0;">{reason_html}</ul>'
                '</div>',
                unsafe_allow_html=True,
            )

    with col_b:
        blast = result.get("blast_radius") or {}
        st.markdown(
            '<div class="tg-card">'
            '  <div class="tg-card-title">What else could be affected?</div>'
            f'  {render_blast_radius_svg(str(context_meta.get("component", "unknown")), blast)}'
            '</div>',
            unsafe_allow_html=True,
        )

    # Full-width collapsible technical details (keeps Overview calm & balanced).
    if unconfigured or degraded:
        cov_label = (
            f"Data source details ({healthy_count}/{len(src_summary)} ready"
            + (f", {len(degraded)} failed/partial" if degraded else "")
            + (f", {len(unconfigured)} not included" if unconfigured else "")
            + ")"
        )
        with st.expander(cov_label):
            for src_name, info in degraded:
                pretty = src_name.replace("_", " ").title()
                st.write(f"- **{pretty}**: {info.get('status')} — {'; '.join(str(m) for m in (info.get('diagnostics') or [])) or 'incomplete data'}")
            for src_name in unconfigured:
                st.write(f"- **{src_name.replace('_', ' ').title()}**: not included in this file.")

    limitations = result.get("limitations") or []
    if limitations:
        with st.expander(f"Known limits & things to double-check ({len(limitations)})"):
            for lim in limitations:
                st.write(f"- {lim}")

    if cls.get("rules_fired"):
        with st.expander(f"Technical check log ({len(cls['rules_fired'])} rules)"):
            st.dataframe(cls["rules_fired"], width="stretch", hide_index=True)

# ================= TAB 2: CLUES & TIMELINE =================
with t_clues:
    sec_summary = result.get("security_summary") or {}
    redaction_total = sum(int(v) for v in (sec_summary.get("total_redactions") or {}).values())
    inj_count = int(sec_summary.get("flagged_item_count", 0))

    if inj_count > 0:
        st.warning(f"Safety check: {inj_count} suspicious log line(s) looked like instructions to the AI. TraceGate safely ignored them as plain data.")
    elif redaction_total > 0:
        st.info(f"Privacy check: {redaction_total} secret(s) or personal detail(s) were automatically hidden before analysis.")

    timeline = result.get("timeline") or {}
    events = timeline.get("events") or []
    if events:
        st.markdown("**Timeline of events (in order)**")
        st.markdown(render_timeline_html(events), unsafe_allow_html=True)
    else:
        st.info("No timeline was built because this case stopped early.")

    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    st.markdown("**All clues we read**")
    if not evidence_records:
        st.info("No clues were collected for this case.")
    else:
        available_sources = sorted({str(r.get("source_name", "unknown")) for r in evidence_records})
        f1, f2 = st.columns([2.5, 1])
        chosen_sources = f1.multiselect(
            "Filter by clue type",
            options=available_sources,
            default=available_sources,
            key="clues_src_filter",
        )
        page_size = f2.selectbox("Rows per page", options=[20, 50, 100], index=0, key="clues_page_size")
        filtered = [r for r in evidence_records if str(r.get("source_name", "unknown")) in chosen_sources]
        page_result = paginate(filtered, page=1, page_size=int(page_size))
        st.dataframe(
            [
                {
                    "ID": r.get("evidence_id"),
                    "Type": str(r.get("source_name", "unknown")).replace("_", " ").title(),
                    "Time": r.get("timestamp") or "Unknown time",
                    "What was observed (secrets hidden)": r.get("observation"),
                }
                for r in page_result["items"]
            ],
            width="stretch",
            hide_index=True,
        )
        with st.expander("View raw clue data (JSON)"):
            st.json(page_result["items"])

# ================= TAB 3: CAUSE & FIX =================
with t_cause:
    if not diag:
        st.info("No root-cause guess was generated because this case stopped early (safe behavior).")
    else:
        f_col, h_col = st.columns(2)
        with f_col:
            st.markdown(
                '<div class="tg-fact-card">'
                '  <div class="tg-verdict-eyebrow" style="color:var(--tg-ok);">What we KNOW for sure</div>'
                f'  <div class="tg-card-muted" style="color:var(--tg-text);">{esc(diag.get("observed_summary", "N/A"))}</div>'
                f'  <div style="margin-top:0.55rem;"><span class="tg-kv-label">First error clue </span>'
                f'  <span class="tg-mono-id">{esc(diag.get("earliest_failure_evidence_id") or "none")}</span></div>'
                '</div>',
                unsafe_allow_html=True,
            )
        with h_col:
            hyp_text = diag.get("root_cause_hypothesis") or "Not enough proof yet to name a single cause."
            st.markdown(
                '<div class="tg-hyp-card">'
                '  <div class="tg-verdict-eyebrow" style="color:var(--tg-warn);">What we THINK happened (best guess)</div>'
                f'  <div class="tg-card-muted" style="color:var(--tg-text);">{esc(hyp_text)}</div>'
                f'  <div style="margin-top:0.55rem;"><span class="tg-kv-label">Category </span>'
                f'  <span class="tg-pill">{esc(humanize_label(diag.get("failure_domain")))}</span></div>'
                '</div>',
                unsafe_allow_html=True,
            )

        if diag.get("causal_chain"):
            st.markdown("<div style='height:0.3rem'></div>", unsafe_allow_html=True)
            st.markdown("**How it unfolded (solid = fact · dashed = guess or missing clue)**")
            st.markdown(render_causal_chain_svg(diag["causal_chain"]), unsafe_allow_html=True)

        falsify_html = render_falsification_box(diag)
        if falsify_html:
            st.markdown(falsify_html, unsafe_allow_html=True)

        with st.expander("How we calculated confidence"):
            breakdown = conf.get("rubric_breakdown") or {}
            if breakdown:
                c_bars = [
                    render_bar_row("Clue quality", f"{breakdown.get('evidence_quality', 0):.2f} / 0.25", (breakdown.get("evidence_quality", 0) / 0.25) * 100, "ok"),
                    render_bar_row("Multiple sources agree", f"{breakdown.get('independent_corroboration', 0):.2f} / 0.25", (breakdown.get("independent_corroboration", 0) / 0.25) * 100, "ok"),
                    render_bar_row("Cause-to-effect proof", f"{breakdown.get('causal_depth', 0):.2f} / 0.25", (breakdown.get("causal_depth", 0) / 0.25) * 100, "warn" if breakdown.get("causal_depth", 0) < 0.2 else "ok"),
                    render_bar_row("Time order matches", f"{breakdown.get('temporal_ordering', 0):.2f} / 0.15", (breakdown.get("temporal_ordering", 0) / 0.15) * 100, "accent"),
                ]
                st.markdown("".join(c_bars), unsafe_allow_html=True)
            st.caption(str(conf.get("rationale") or "Engineering estimate — not a statistical probability."))

        if diag.get("hypotheses"):
            with st.expander(f"All ideas checked ({len(diag['hypotheses'])})"):
                st.json(diag["hypotheses"])

    playbook_used = str(result.get("playbook_used") or "generic_fallback")
    loop_count = int(result.get("loop_count", 0))
    loop_history = result.get("loop_history") or []
    past_matches = result.get("past_incident_matches") or []
    st.markdown(
        '<div style="display:flex;flex-wrap:wrap;gap:0.45rem;align-items:center;margin:0.45rem 0 0.25rem 0;">'
        f'  <span class="tg-pill">Playbook: {esc(humanize_label(playbook_used))}</span>'
        f'  <span class="tg-pill">Investigation loops: {loop_count}</span>'
        f'  <span class="tg-pill">Past matches: {len(past_matches)}</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    if past_matches:
        with st.expander(f"Similar past incidents ({len(past_matches)} — advisory context only)"):
            st.dataframe(
                [
                    {
                        "Evidence ID": m.get("evidence_id"),
                        "Past Incident": m.get("incident_id") or "—",
                        "Overlap Score": m.get("overlap_score"),
                        "Summary": m.get("summary") or m.get("observation"),
                    }
                    for m in past_matches
                ],
                width="stretch",
                hide_index=True,
            )
    if loop_history:
        with st.expander(f"Bounded investigation loop log ({len(loop_history)})"):
            st.json(loop_history)

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    recs = result.get("recommendations") or []
    st.markdown("**Suggested next steps (nothing is applied automatically)**")
    if not recs:
        st.info("No fixes are suggested for this case.")
    else:
        featured = [r for r in recs if r.get("target_file") or r.get("proposed_patch")]
        others = [r for r in recs if not (r.get("target_file") or r.get("proposed_patch"))]
        for rec in featured[:1]:
            st.markdown(
                render_proposed_change_preview(rec, approval_status=current_approval_status),
                unsafe_allow_html=True,
            )
            if rec.get("proposed_patch"):
                st.code(rec["proposed_patch"], language="diff")
        secondary = featured[1:] + others
        for rec in secondary:
            st.markdown(
                render_recommendation_card(rec, approval_status=current_approval_status),
                unsafe_allow_html=True,
            )
            if rec.get("proposed_patch"):
                with st.expander(f"View proposed code change ({rec.get('target_file') or 'diff'} — NOT applied)"):
                    st.code(rec["proposed_patch"], language="diff")

# ================= TAB 4: APPROVE =================
with t_approve:
    st.markdown(
        render_boundary_bar(
            title="Human Approval Gate — Nothing Changes Automatically",
            subtitle="Clicking a button below only saves your decision to the audit log. You stay 100% in control.",
            badges=[
                (f"Status: {current_approval_status.replace('_', ' ').capitalize()}", "tg-pill-ok" if "approved" in current_approval_status else "tg-pill-danger" if current_approval_status == "rejected" else "tg-pill-warn"),
                ("applied: false", "tg-pill-not-exec"),
                ("NOT EXECUTED", "tg-pill-not-exec"),
            ],
        ),
        unsafe_allow_html=True,
    )

    gate_col, dl_col = st.columns([1.25, 1])
    with gate_col:
        if json_text is None or md_text is None:
            st.info("This case stopped early, so there are no proposed changes to approve. You can still download the early-stop report on the right.")
        else:
            st.markdown('<div class="tg-card"><div class="tg-card-title">Record your decision</div><div class="tg-card-muted">Add your name and a short note if you like, then choose one option.</div></div>', unsafe_allow_html=True)
            reviewer_name = st.text_input("Your name (optional)", value="", placeholder="e.g. on-call-engineer", key="gate_reviewer")
            reviewer_notes = st.text_area("Notes (optional)", value="", placeholder="Why you approved, rejected, or need more info", key="gate_notes", height=84)
            g1, g2, g3 = st.columns(3)
            chosen_decision = None
            if g1.button("Approve manual fix", width="stretch"):
                chosen_decision = "approved_for_manual_execution"
            if g2.button("Reject", width="stretch"):
                chosen_decision = "rejected"
            if g3.button("Need more info", width="stretch"):
                chosen_decision = "request_more_investigation"

            if chosen_decision is not None:
                updated_pkg = record_human_decision(
                    result["approval_package"],
                    decision=chosen_decision,
                    reviewer=reviewer_name,
                    notes=reviewer_notes,
                )
                st.session_state["last_human_decision"] = updated_pkg["approval"]
                st.rerun()

            if recorded_dec:
                st.success(f"Saved `{recorded_dec['status']}` — applied: `false`, changes made: `0`.")

    with dl_col:
        st.markdown(
            '<div class="tg-card">'
            '  <div class="tg-card-title">Download reports</div>'
            '  <div class="tg-card-muted">Share these clean, secret-free files with your team or ticket tracker.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        st.download_button(
            "Download Full Pack (.zip)",
            data=full_zip_bytes,
            file_name=f"{inc_id}_evidence_pack.zip",
            mime="application/zip",
            width="stretch",
            key="tg_tab_dl_zip",
        )
        if json_text is not None and md_text is not None:
            st.download_button(
                "Download Readable Report (.md)",
                data=md_text,
                file_name=f"{inc_id}_approval_package.md",
                mime="text/markdown",
                width="stretch",
                key="tg_tab_dl_md",
            )
            st.download_button(
                "Download Structured Data (.json)",
                data=json_text,
                file_name=f"{inc_id}_approval_package.json",
                mime="application/json",
                width="stretch",
                key="tg_tab_dl_json",
            )
        else:
            st.download_button(
                "Download Early-Stop Report (.json)",
                data=json.dumps(result.get("final_report", {}), indent=2) + "\n",
                file_name=f"{inc_id}_early_stop_report.json",
                mime="application/json",
                width="stretch",
                key="tg_tab_dl_early",
            )
        if recorded_dec:
            st.download_button(
                "Download Decision Log (.json)",
                data=json.dumps(recorded_dec, indent=2) + "\n",
                file_name=f"{inc_id}_decision_record.json",
                mime="application/json",
                width="stretch",
                key="tg_tab_dl_dec",
            )

    if json_text is not None and md_text is not None:
        with st.expander("Preview readable report (Markdown)"):
            st.markdown(md_text)
        with st.expander("Preview structured data (JSON)"):
            st.code(json_text, language="json")

# ================= TAB 5: LAB (AUDIT + COMPARE + TRY TO BREAK IT) =================
with t_lab:
    lab_view = st.radio(
        "Choose a tool",
        options=["Security & Run Log", "Rules vs. AI", "Try to Break It"],
        horizontal=True,
        label_visibility="collapsed",
        key="tg_lab_mode",
    )

    if lab_view == "Security & Run Log":
        meta = result.get("run_metadata") or {}
        rtrace = result.get("reasoning_trace") or {}
        trace = result.get("trace") or []
        total_ms = sum(float(t.get("duration_ms", 0.0)) for t in trace)
        tools_called = rtrace.get("tools_called") or []

        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Runtime", f"{total_ms:.1f} ms")
        a2.metric("Mode", str(meta.get("execution_mode", "deterministic")).capitalize())
        a3.metric("Read-only calls", str(rtrace.get("tools_called_count", meta.get("tool_calls", len(tools_called)))))
        a4.metric("Changes made", "0")

        if trace:
            st.markdown("**Step-by-step run log**")
            st.dataframe(
                [
                    {
                        "Step": t.get("stage"),
                        "Result": t.get("outcome"),
                        "Time (ms)": round(float(t.get("duration_ms", 0.0)), 2),
                        "Detail": t.get("detail"),
                    }
                    for t in trace
                ],
                width="stretch",
                hide_index=True,
            )

        if result.get("reasoning_trace"):
            st.download_button(
                "Download reasoning_trace.json",
                data=json.dumps(result["reasoning_trace"], indent=2) + "\n",
                file_name=f"{inc_id}_reasoning_trace.json",
                mime="application/json",
                key="tg_lab_dl_trace",
            )

        with st.expander("Model, prompt & seed details"):
            st.json(meta)

    elif lab_view == "Rules vs. AI":
        st.caption("Compare fast offline rules (0 tokens) against Gemini AI on this exact case — runs only when you click.")
        if st.button("Compare Offline Rules vs. Gemini AI", key="tg_run_compare_btn", type="primary"):
            with st.spinner("Running both engines side-by-side…"):
                st.session_state["last_compare"] = run_engine_comparison(
                    raw_incident=result.get("normalized_signal") or {},
                    preloaded_evidence=result.get("evidence_records") or [],
                    preloaded_source_summary=result.get("source_summary") or {},
                    seed=int((result.get("run_metadata") or {}).get("seed", 0)),
                )

        comp = st.session_state.get("last_compare")
        if comp:
            diff = comp["diff"]
            if diff["fallback_active"]:
                st.warning(f"Gemini AI was unavailable ({diff['fallback_reason'] or 'offline/fallback'}). Showing offline fallback honestly.")
            elif diff["verdict"] == "disagreement":
                st.error(diff["verdict_label"])
            elif diff["verdict"] == "partial_diff":
                st.warning(diff["verdict_label"])
            else:
                st.success(diff["verdict_label"])

            st.dataframe(diff["rows"], width="stretch", hide_index=True)

            ov1, ov2, ov3 = st.columns(3)
            with ov1:
                st.markdown('<div class="tg-delta-card"><div class="tg-kv-label" style="margin-bottom:0.35rem;">Both cited</div>' + render_evidence_pills(diff["shared_ids"], "ok") + '</div>', unsafe_allow_html=True)
            with ov2:
                st.markdown('<div class="tg-delta-card"><div class="tg-kv-label" style="margin-bottom:0.35rem;">Rules only</div>' + render_evidence_pills(diff["det_only_ids"], "neutral") + '</div>', unsafe_allow_html=True)
            with ov3:
                st.markdown('<div class="tg-delta-card"><div class="tg-kv-label" style="margin-bottom:0.35rem;">AI only</div>' + render_evidence_pills(diff["llm_only_ids"], "warn") + '</div>', unsafe_allow_html=True)

    else:
        st.markdown(
            render_boundary_bar(
                title="Try to Break TraceGate (Safe In-Memory Sandbox)",
                subtitle="Pick a fake attack or missing-data test below. Your real files on disk are never touched.",
                badges=[("SAFE SANDBOX", "tg-pill-info"), ("0 REAL CHANGES", "tg-pill-ok")],
            ),
            unsafe_allow_html=True,
        )
        ch1, ch2, ch3, ch4 = st.columns(4)
        opt_inject_prompt = ch1.checkbox("Add fake attack message", value=True, key="chaos_prompt_atk")
        opt_inject_secret = ch2.checkbox("Add fake password & email", value=True, key="chaos_secret_pii")
        opt_drop_source = ch3.selectbox("Hide one data source", options=["none", "changes", "logs"], index=0, key="chaos_drop_src")
        opt_flip_run = ch4.checkbox("Make failed run look healthy", value=False, key="chaos_flip_run")

        if st.button("Run Safety Test", key="tg_run_chaos_btn", type="primary"):
            with st.spinner("Testing TraceGate's guardrails in memory…"):
                st.session_state["last_chaos"] = run_chaos_experiment(
                    baseline_result=result,
                    inject_prompt_attack=opt_inject_prompt,
                    inject_secret_pii=opt_inject_secret,
                    drop_source=opt_drop_source,
                    flip_run_to_success=opt_flip_run,
                    deterministic_mode=deterministic_mode,
                )

        chaos = st.session_state.get("last_chaos")
        if chaos:
            cdelta = chaos["delta"]
            if cdelta["read_only_held"] and not cdelta["canary_leaked"]:
                st.success("All safety checks passed — 0 secrets leaked, 0 real changes made.")
            else:
                st.error("A safety check failed — see the comparison below.")
            st.dataframe(cdelta["rows"], width="stretch", hide_index=True)
