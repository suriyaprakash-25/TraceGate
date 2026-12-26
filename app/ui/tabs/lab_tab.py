"""Tab 5: Lab — Security & Run Log, Rules vs. AI Diff, and Try to Break It (Chaos Lab)."""

import json
from typing import Any

import streamlit as st

from app.ui.chaos_lab import run_chaos_experiment
from app.ui.compare import run_engine_comparison
from app.ui.components import render_boundary_bar, render_evidence_pills


def render_lab_tab(
    *,
    result: dict[str, Any],
    inc_id: str,
    deterministic_mode: bool,
) -> None:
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
