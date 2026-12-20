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
from app.ui.components import (
    LOGO_ICON_PATH,
    esc,
    humanize_label,
    render_bar_row,
    render_empty_state,
    render_evidence_pills,
    render_kv_card,
    render_masthead,
    render_recommendation_card,
    render_sidebar_brand,
    render_timeline_html,
    render_verdict_banner,
)
from app.ui.helpers import (
    build_download_payloads,
    discover_scenarios,
    run_uploaded_bundle_investigation,
)
from app.ui.theme import build_theme_css
from app.utils.pagination import paginate

st.set_page_config(
    page_title="TraceGate — Incident Investigation Console",
    page_icon=str(LOGO_ICON_PATH) if LOGO_ICON_PATH.is_file() else None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# Theme state (defaults to crisp Light mode; user can toggle Dark mode anytime).
if "dark_mode" not in st.session_state:
    st.session_state["dark_mode"] = False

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
    run_clicked = st.button("Run investigation", type="primary", use_container_width=True)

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
    except ValueError as exc:
        st.session_state["last_error"] = str(exc)
    except Exception as exc:  # noqa: BLE001 - safe UI error boundary
        st.session_state["last_error"] = f"Investigation failed safely: {type(exc).__name__}: {exc}"

# ---------------------------------------------------------------------------
# Top Masthead
# ---------------------------------------------------------------------------
result = st.session_state.get("last_result")
is_synthetic = bool(((result or {}).get("normalized_signal") or {}).get("synthetic_data", False)) if result else False
st.markdown(render_masthead(synthetic=is_synthetic), unsafe_allow_html=True)

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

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
    subtext = "Review supporting evidence, verify manually, and record approval before any change."
else:
    headline = f"Investigation finished with status: {humanize_label(result.get('final_status'))}"
    subtext = f"{inc_id} · {context_meta.get('component', 'unknown')}"

st.markdown(
    render_verdict_banner(
        cls_label=cls_label,
        diag_status=diag_status,
        headline=headline,
        subtext=subtext,
    ),
    unsafe_allow_html=True,
)

score = conf.get("score")
conf_display = f"{score:.2f} · {conf.get('level', 'low')}" if score is not None else humanize_label(conf.get("level")) if conf else "—"

k1, k2, k3, k4 = st.columns(4)
k1.metric("Classification", humanize_label(cls_label))
k2.metric("Diagnosis", humanize_label(diag_status) if diag_status else "Stopped early")
k3.metric("Confidence", conf_display)
k4.metric("Actions Executed", str(len(safety_info.get("actions_executed", []))))

# ---------------------------------------------------------------------------
# Tabbed SRE Workspace
# ---------------------------------------------------------------------------
t_summary, t_evidence, t_timeline, t_rca, t_actions, t_approval, t_audit = st.tabs(
    ["Summary", "Evidence", "Timeline", "Root Cause", "Actions", "Approval", "Audit"]
)

with t_summary:
    left, right = st.columns([1.25, 1])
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
            f'  <ul class="tg-card-muted" style="margin:0.25rem 0 0 1.1rem;padding:0;">{reason_html}</ul>'
            '</div>',
            unsafe_allow_html=True,
        )

        if result.get("validation_errors"):
            st.error("Validation errors: " + "; ".join(result["validation_errors"]))

        if cls.get("rules_fired"):
            with st.expander("View fired classification rules"):
                st.dataframe(cls["rules_fired"], use_container_width=True, hide_index=True)

    with right:
        src_summary = result.get("source_summary") or {}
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
                f'<div class="tg-card"><div class="tg-card-title">Source coverage</div>{"".join(bars)}</div>',
                unsafe_allow_html=True,
            )

        blast = result.get("blast_radius") or {}
        if blast:
            up = blast.get("upstream_components") or []
            down = blast.get("downstream_components") or []
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Blast radius</div>'
                f'  <div class="tg-kv-label" style="margin-top:0.2rem;">Upstream</div>'
                f'  <div style="margin:0.25rem 0 0.65rem 0;">{render_evidence_pills(up, "warn" if blast.get("unhealthy_upstream") else "neutral")}</div>'
                f'  <div class="tg-kv-label">Downstream impacted ({len(down)})</div>'
                f'  <div style="margin-top:0.25rem;">{render_evidence_pills(down)}</div>'
                '</div>',
                unsafe_allow_html=True,
            )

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
            use_container_width=True,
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
                st.dataframe(inferred, use_container_width=True, hide_index=True)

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
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Confidence rubric <span class="tg-muted-note" style="font-weight:400;">(engineering estimate, not calibrated probability)</span></div>'
                f'  {"".join(c_bars)}'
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
            st.markdown("**Causal chain**")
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

        if diag.get("correlation_notes"):
            st.markdown("**Correlation vs. causation**")
            for note in diag["correlation_notes"]:
                st.write(f"- {note}")

        if diag.get("hypotheses"):
            with st.expander(f"All evaluated hypotheses ({len(diag['hypotheses'])})"):
                st.json(diag["hypotheses"])

        if diag.get("llm_synthesis"):
            with st.expander("Advisory LLM interpretation"):
                st.json(diag["llm_synthesis"])

with t_actions:
    recs = result.get("recommendations") or []
    if not recs:
        st.info("No remediation actions were generated for this investigation outcome.")
    else:
        st.caption("Ordered safe-first. TraceGate never applies changes — every recommendation stays not executed until a human acts manually.")
        for rec in recs:
            st.markdown(render_recommendation_card(rec), unsafe_allow_html=True)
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
        gate_col, dl_col = st.columns([1.3, 1])
        with gate_col:
            st.markdown(
                '<div class="tg-card">'
                '  <div class="tg-card-title">Human decision gate</div>'
                '  <div class="tg-card-muted">Record an engineer decision for the audit log. '
                '  <strong>Nothing is executed automatically</strong> — manual execution remains outside TraceGate.</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            reviewer_name = st.text_input("Reviewer", value="", placeholder="on-call-engineer", key="gate_reviewer")
            reviewer_notes = st.text_area("Notes", value="", placeholder="Rationale, checks performed, or follow-up requested", key="gate_notes", height=84)
            g1, g2, g3 = st.columns(3)
            chosen_decision = None
            if g1.button("Approve (record only)", use_container_width=True):
                chosen_decision = "approved_for_manual_execution"
            if g2.button("Reject", use_container_width=True):
                chosen_decision = "rejected"
            if g3.button("Request more info", use_container_width=True):
                chosen_decision = "request_more_investigation"

            if chosen_decision is not None:
                updated_pkg = record_human_decision(
                    result["approval_package"],
                    decision=chosen_decision,
                    reviewer=reviewer_name,
                    notes=reviewer_notes,
                )
                st.session_state["last_human_decision"] = updated_pkg["approval"]

            if st.session_state.get("last_human_decision"):
                dec = st.session_state["last_human_decision"]
                st.success(f"Recorded `{dec['status']}` — executed: `false`.")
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
                use_container_width=True,
            )
            st.download_button(
                "Download approval_package.md",
                data=md_text,
                file_name=f"{inc_id}_approval_package.md",
                mime="text/markdown",
                use_container_width=True,
            )

        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        with st.expander("Preview formatted report (Markdown)", expanded=False):
            st.markdown(md_text)
        with st.expander("Preview structured payload (JSON)", expanded=False):
            st.code(json_text, language="json")

with t_audit:
    meta = result.get("run_metadata") or {}
    trace = result.get("trace") or []
    total_ms = sum(float(t.get("duration_ms", 0.0)) for t in trace)

    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Total runtime", f"{total_ms:.2f} ms")
    a2.metric("Mode", str(meta.get("execution_mode", "deterministic")))
    a3.metric("Playbook", str(meta.get("playbook_used", "generic_fallback")))
    a4.metric("Seed", str(meta.get("seed", 0)))

    if trace:
        st.markdown("**Stage execution trace**")
        st.dataframe(
            [
                {
                    "Stage": t.get("stage"),
                    "Outcome": t.get("outcome"),
                    "Duration (ms)": t.get("duration_ms"),
                    "Detail": t.get("detail"),
                }
                for t in trace
            ],
            use_container_width=True,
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
