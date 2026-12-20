import json
import sys
from pathlib import Path

# Ensure project root is importable when launched via `streamlit run app/ui/streamlit_app.py`.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from app.main import run_investigation
from app.reporting import record_human_decision
from app.security.policy import READ_ONLY_MODE_LABEL
from app.ui.helpers import (
    build_download_payloads,
    discover_scenarios,
    run_uploaded_bundle_investigation,
)
from app.utils.pagination import paginate

st.set_page_config(
    page_title="SelfHeal AI — Incident Investigation",
    page_icon="🛡️",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Header & Read-Only Banner
# ---------------------------------------------------------------------------
header_left, header_right = st.columns([4, 1])
with header_left:
    st.title("SelfHeal AI")
    st.caption("Evidence-grounded incident investigation. Read-only. Human-approved remediation.")
with header_right:
    st.markdown("")
    st.success("READ-ONLY MODE")
    st.caption(READ_ONLY_MODE_LABEL)

st.divider()

# ---------------------------------------------------------------------------
# Sidebar — Scenario Intake & Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Investigation Setup")

    scenarios = discover_scenarios(PROJECT_ROOT / "data" / "practice_incidents")
    scenario_labels = list(scenarios.keys())

    if scenario_labels:
        selected_label = st.selectbox(
            "Select practice scenario",
            options=scenario_labels,
            index=0,
        )
    else:
        selected_label = None
        st.warning("No practice scenarios found in `data/practice_incidents/`.")

    uploaded_file = st.file_uploader(
        "Or upload incident bundle (.zip / incident.json)",
        type=["zip", "json"],
        help="Validated strictly in a temporary directory. Max 10 MB, no path traversal or disallowed extensions.",
    )

    model_mode = st.radio(
        "Analysis mode",
        options=["Deterministic (offline)", "LLM (Gemini with safe fallback)"],
        index=0,
        help="Deterministic mode runs fully offline. LLM mode uses environment-configured credentials and falls back safely if unset.",
    )
    deterministic_mode = model_mode.startswith("Deterministic")

    run_clicked = st.button("Run investigation", type="primary", use_container_width=True)

    st.divider()
    st.subheader("About & Limitations")
    st.markdown(
        "- **Read-only advisor:** Never executes remediation, edits code, or mutates infrastructure.\n"
        "- **Human approval mandatory:** Every recommendation stays `not_executed` and `applied=false`.\n"
        "- **Synthetic data notice:** Bundled practice scenarios are synthetic, not live production telemetry.\n"
        "- **Honest uncertainty:** Weak or conflicting evidence returns `insufficient_evidence` or `needs_human_review`."
    )

# ---------------------------------------------------------------------------
# Execute Investigation on Button Click
# ---------------------------------------------------------------------------
if run_clicked:
    try:
        with st.spinner("Running 12-stage read-only LangGraph investigation..."):
            if uploaded_file is not None:
                result = run_uploaded_bundle_investigation(
                    filename=uploaded_file.name,
                    file_bytes=uploaded_file.getvalue(),
                    deterministic_mode=deterministic_mode,
                )
                source_label = f"Uploaded: {uploaded_file.name}"
            elif selected_label is not None:
                bundle_dir = scenarios[selected_label]
                result = run_investigation(
                    bundle_path=bundle_dir,
                    deterministic_mode=deterministic_mode,
                )
                source_label = selected_label
            else:
                st.error("Please select a practice scenario or upload a valid incident bundle.")
                result = None
                source_label = None

        if result is not None:
            st.session_state["last_result"] = result
            st.session_state["last_source_label"] = source_label
            st.session_state["last_error"] = None
    except ValueError as exc:
        st.session_state["last_error"] = str(exc)
    except Exception as exc:  # noqa: BLE001 - safe UI error boundary
        st.session_state["last_error"] = f"Investigation failed safely: {type(exc).__name__}: {exc}"

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

result = st.session_state.get("last_result")
if result is None:
    st.info(
        "Select a synthetic scenario or upload a validated incident bundle in the sidebar, "
        "then click **Run investigation** to inspect evidence, timeline, diagnosis, recommendations, "
        "and downloadable approval packages."
    )
    st.stop()

# ---------------------------------------------------------------------------
# Executive Summary Strip (uncluttered first screen)
# ---------------------------------------------------------------------------
cls = result.get("classification") or {}
diag = result.get("diagnosis") or {}
conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
signal_meta = result.get("normalized_signal") or {}
context_meta = signal_meta.get("context") or {}
safety_info = (result.get("final_report") or {}).get("safety") or {"mode": "read_only", "actions_executed": []}
source_label = st.session_state.get("last_source_label", "Scenario")

if signal_meta.get("synthetic_data"):
    st.caption(f"Source: {source_label} · Synthetic practice data (not live production telemetry)")
else:
    st.caption(f"Source: {source_label}")

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Classification", cls.get("label", result.get("final_status", "unknown")))
kpi2.metric("Diagnosis", diag.get("status", "not_run") if diag else "stopped_early")
score = conf.get("score")
conf_display = f"{score:.2f} ({conf.get('level', 'low')})" if score is not None else conf.get("level", "n/a")
kpi3.metric("Confidence (Rubric)", conf_display)
kpi4.metric("Actions Executed", str(len(safety_info.get("actions_executed", []))))

# ---------------------------------------------------------------------------
# Tabbed Workspace covering all 8 Roadmap Sections
# ---------------------------------------------------------------------------
tab_overview, tab_evidence, tab_timeline, tab_rca, tab_recs, tab_pkg, tab_trace = st.tabs(
    [
        "Overview & Detection",
        "Evidence Explorer",
        "Timeline",
        "Root Cause & Confidence",
        "Recommendations",
        "Approval Package",
        "Audit Trace",
    ]
)

with tab_overview:
    st.subheader("1. Incident Overview")
    sig = signal_meta.get("signal") or {}
    c1, c2, c3 = st.columns(3)
    c1.write(f"**Incident ID:** `{signal_meta.get('incident_id') or 'N/A'}`")
    c1.write(f"**Component:** `{context_meta.get('component', 'unknown')}`")
    c2.write(f"**Environment:** `{context_meta.get('environment', 'unknown')}`")
    c2.write(f"**Severity:** `{cls.get('severity', 'unassessed')}`")
    c3.write(f"**Signal:** `{sig.get('name', 'unknown')}`")
    c3.write(f"**Status:** `{result.get('final_status', 'unknown')}`")

    st.subheader("2. Detection & Classification")
    st.write(f"**Label:** `{cls.get('label', result.get('final_status', 'unknown'))}`")
    for reason in cls.get("reasons", []):
        st.write(f"- {reason}")
    if result.get("validation_errors"):
        st.error("Validation errors:")
        for err in result["validation_errors"]:
            st.write(f"- {err}")

    if cls.get("rules_fired"):
        st.markdown("**Rules Fired**")
        st.dataframe(cls["rules_fired"], use_container_width=True, hide_index=True)

    limitations = result.get("limitations") or []
    if limitations:
        with st.expander("Limitations & Coverage Caveats"):
            for lim in limitations:
                st.write(f"- {lim}")

with tab_evidence:
    st.subheader("3. Evidence Explorer (Redacted)")
    src_summary = result.get("source_summary") or {}
    sec_summary = result.get("security_summary") or {}

    if sec_summary:
        s1, s2, s3 = st.columns(3)
        s1.metric("Evidence Records", str(sec_summary.get("total_items", 0)))
        s2.metric("Secrets/PII Redacted", str(sum((sec_summary.get("total_redactions") or {}).values())))
        s3.metric("Injection Flags", str(sec_summary.get("flagged_item_count", 0)))
        if sec_summary.get("flagged_item_count", 0) > 0:
            st.warning(
                "Prompt-injection-like text was detected in retrieved evidence and treated strictly as untrusted data."
            )

    if src_summary:
        st.markdown("**Source Coverage**")
        st.dataframe(
            [
                {
                    "source": name,
                    "status": info.get("status"),
                    "collected": info.get("records_collected", 0),
                    "skipped": info.get("skipped_records", 0),
                    "errors": info.get("error_count", 0),
                }
                for name, info in src_summary.items()
            ],
            use_container_width=True,
            hide_index=True,
        )

    evidence_records = result.get("evidence_records") or []
    if not evidence_records:
        st.info("No evidence records were retrieved for this investigation.")
    else:
        available_sources = sorted({str(r.get("source_name", "unknown")) for r in evidence_records})
        chosen_sources = st.multiselect(
            "Filter by source",
            options=available_sources,
            default=available_sources,
        )
        filtered = [r for r in evidence_records if str(r.get("source_name", "unknown")) in chosen_sources]
        p_col1, p_col2 = st.columns([2, 1])
        page_size = p_col2.selectbox("Page size", options=[25, 50, 100], index=1, key="ev_page_size")
        total_pages_est = max(1, (len(filtered) + page_size - 1) // page_size)
        page_num = p_col1.number_input(
            f"Page (1–{total_pages_est})",
            min_value=1,
            max_value=total_pages_est,
            value=1,
            step=1,
            key="ev_page_num",
        )
        page_result = paginate(filtered, page=int(page_num), page_size=int(page_size))
        st.caption(
            f"Showing {len(page_result['items'])} of {page_result['total_items']} record(s) "
            f"(page {page_result['page']}/{page_result['total_pages']})"
        )
        st.dataframe(
            [
                {
                    "evidence_id": r.get("evidence_id"),
                    "source": r.get("source_name"),
                    "type": r.get("source_type"),
                    "timestamp": r.get("timestamp") or "unknown-time",
                    "relevance": r.get("relevance"),
                    "status": r.get("retrieval_status"),
                    "observation (redacted)": r.get("observation"),
                }
                for r in page_result["items"]
            ],
            use_container_width=True,
            hide_index=True,
        )
        with st.expander("Inspect current page redacted evidence records (JSON)"):
            st.json(page_result["items"])

with tab_timeline:
    st.subheader("4. Incident Timeline")
    timeline = result.get("timeline") or {}
    events = timeline.get("events") or []
    if not events:
        st.info("No timeline events available (investigation may have stopped before timeline construction).")
    else:
        cov = timeline.get("coverage") or {}
        st.caption(
            f"Timestamped: {cov.get('timestamped_evidence', 0)} · "
            f"Untimestamped: {cov.get('untimestamped_evidence', 0)} · "
            f"Naive TZ: {cov.get('naive_timestamp_evidence', 0)}"
        )
        st.dataframe(
            [
                {
                    "timestamp": ev.get("timestamp") or "unknown-time",
                    "event_type": ev.get("event_type"),
                    "relation": ev.get("relation_type"),
                    "evidence_ids": ", ".join(ev.get("evidence_ids", [])),
                    "description": ev.get("description"),
                }
                for ev in events
            ],
            use_container_width=True,
            hide_index=True,
        )
        inferred = timeline.get("inferred_relationships") or []
        if inferred:
            st.markdown("**Inferred Temporal Metric Changes** *(not causal proof)*")
            st.dataframe(inferred, use_container_width=True, hide_index=True)

with tab_rca:
    st.subheader("5. Root Cause & Confidence")
    if not diag:
        st.info("Diagnosis was not run because the investigation stopped after classification/validation.")
    else:
        st.markdown("**Observed Facts (Direct Evidence)**")
        st.write(diag.get("observed_summary", "N/A"))
        st.write(f"**Earliest Failure Evidence:** `{diag.get('earliest_failure_evidence_id')}`")

        st.markdown("**Hypothesis / Root-Cause Assessment** *(inferred, not fact)*")
        st.write(f"**Status:** `{diag.get('status')}` · **Failure Domain:** `{diag.get('failure_domain')}`")
        if diag.get("root_cause_hypothesis"):
            st.warning(diag["root_cause_hypothesis"])
        else:
            st.info("No root cause claimed — evidence is insufficient or conflicting.")

        st.markdown("**Confidence Rationale** *(engineering estimate, not calibrated probability)*")
        st.write(conf.get("rationale", "N/A"))

        if diag.get("causal_chain"):
            st.markdown("**Causal Chain**")
            st.dataframe(
                [
                    {
                        "step": s.get("step_number"),
                        "relation": s.get("relation_type"),
                        "timestamp": s.get("timestamp") or "—",
                        "evidence_ids": ", ".join(s.get("evidence_ids", [])) or "none",
                        "description": s.get("description"),
                    }
                    for s in diag["causal_chain"]
                ],
                use_container_width=True,
                hide_index=True,
            )

        e1, e2, e3 = st.columns(3)
        e1.markdown("**Supporting IDs**")
        e1.write(diag.get("supporting_evidence_ids") or ["None"])
        e2.markdown("**Contradicting IDs**")
        e2.write(diag.get("contradicting_evidence_ids") or ["None"])
        e3.markdown("**Missing Evidence**")
        e3.write(diag.get("missing_evidence") or ["None"])

        if diag.get("hypotheses"):
            with st.expander("View all evaluated hypotheses"):
                st.json(diag["hypotheses"])

        if diag.get("correlation_notes"):
            st.markdown("**Correlation vs. Causation Notes**")
            for note in diag["correlation_notes"]:
                st.write(f"- {note}")

        if diag.get("llm_synthesis"):
            with st.expander("Bounded LLM interpretation (advisory only)"):
                st.json(diag["llm_synthesis"])

with tab_recs:
    st.subheader("6. Remediation Recommendations (Human Approval Required)")
    recs = result.get("recommendations") or []
    if not recs:
        st.info("No recommendations generated for this investigation outcome.")
    else:
        st.caption(
            "SelfHeal AI never executes changes. Every recommendation remains `not_executed` and `applied=false`."
        )
        for rec in recs:
            with st.container(border=True):
                st.markdown(f"**{rec.get('recommendation_id')}: {rec.get('title')}**")
                st.write(
                    f"Category: `{rec.get('category')}` · Risk: `{rec.get('risk')}` · "
                    f"Safe to consider: `{rec.get('safe_to_consider')}` · "
                    f"Execution status: `{rec.get('execution_status')}`"
                )
                st.write(rec.get("description"))
                st.write(f"**Rationale:** {rec.get('rationale')}")
                st.write(f"**Risk notes:** {rec.get('risk_notes')}")
                st.write(f"**Expected outcome:** {rec.get('expected_outcome')}")
                st.write(f"**Preconditions:** {'; '.join(rec.get('preconditions', [])) or 'None'}")
                st.write(f"**Rollback considerations:** {rec.get('rollback_considerations')}")
                st.write(f"**Verification steps:** {'; '.join(rec.get('verification_steps', [])) or 'None'}")
                refs = rec.get("supporting_evidence_ids") or []
                st.caption(
                    f"Evidence IDs: {', '.join(refs) if refs else 'General diagnostic step'} · "
                    f"Human approval required: {rec.get('human_approval_required')}"
                )

with tab_pkg:
    st.subheader("7. Human Approval Package")
    json_text, md_text = build_download_payloads(result)
    if json_text is None or md_text is None:
        st.info("No full approval package was produced because the investigation stopped early.")
        with st.expander("View final early-stop report (JSON)"):
            st.json(result.get("final_report", {}))
    else:
        inc_id = signal_meta.get("incident_id") or "incident"
        d1, d2 = st.columns(2)
        d1.download_button(
            "Download approval_package.json",
            data=json_text,
            file_name=f"{inc_id}_approval_package.json",
            mime="application/json",
            use_container_width=True,
        )
        d2.download_button(
            "Download approval_package.md",
            data=md_text,
            file_name=f"{inc_id}_approval_package.md",
            mime="text/markdown",
            use_container_width=True,
        )
        with st.expander("Preview Markdown Approval Package", expanded=True):
            st.markdown(md_text)
        with st.expander("Preview JSON Approval Package"):
            st.code(json_text, language="json")

        st.divider()
        st.markdown("**Human Decision Gate** *(records decision only — executes nothing)*")
        reviewer_name = st.text_input("Reviewer name", value="", placeholder="e.g. on-call-engineer", key="gate_reviewer")
        reviewer_notes = st.text_area("Decision notes", value="", placeholder="Optional rationale or follow-up request", key="gate_notes")
        g1, g2, g3 = st.columns(3)
        chosen_decision = None
        if g1.button("Approve (record only)", use_container_width=True):
            chosen_decision = "approved_for_manual_execution"
        if g2.button("Reject", use_container_width=True):
            chosen_decision = "rejected"
        if g3.button("Request More Investigation", use_container_width=True):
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
            st.success(f"Decision recorded (no action executed): `{st.session_state['last_human_decision']['status']}`")
            st.json(st.session_state["last_human_decision"])

with tab_trace:
    st.subheader("8. Workflow Audit Trace & Run Metadata")
    trace = result.get("trace") or []
    if trace:
        st.dataframe(trace, use_container_width=True, hide_index=True)

    if result.get("loop_history"):
        st.markdown("**Recorded Investigation Loops**")
        st.json(result["loop_history"])

    if result.get("reasoning_trace"):
        inc_id = signal_meta.get("incident_id") or "incident"
        st.download_button(
            "Download reasoning_trace.json",
            data=json.dumps(result["reasoning_trace"], indent=2) + "\n",
            file_name=f"{inc_id}_reasoning_trace.json",
            mime="application/json",
        )

    if result.get("warnings"):
        st.warning("Warnings")
        for w in result["warnings"]:
            st.write(f"- {w}")

    st.markdown("**Run & Model Metadata**")
    st.json(result.get("run_metadata") or {})
