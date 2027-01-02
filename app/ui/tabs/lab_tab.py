"""Tab 5: Lab — Security & Run Log, Rules vs. AI Diff, and Try to Break It (Chaos Lab)."""

import json
from typing import Any

import streamlit as st

from app.core.audit_log import DEFAULT_OPERATOR, record_audit_event
from app.ui.bonus_features import READ_ONLY_SOURCE_OPTIONS, register_runtime_playbook_and_rerun
from app.ui.chaos_lab import run_chaos_experiment
from app.ui.compare import run_engine_comparison
from app.ui.components import render_alert_storm_svg, render_boundary_bar, render_evidence_pills
from app.ui.standout_features import build_replay_snapshot, run_alert_storm_demo
from app.ui.wave2_features import build_fleet_radar_summary, estimate_mttr_roi


def render_lab_tab(
    *,
    result: dict[str, Any],
    inc_id: str,
    deterministic_mode: bool,
) -> None:
    lab_view = st.radio(
        "Choose a tool",
        options=[
            "Security & Run Log",
            "Replay",
            "Alert Storm",
            "Rules vs. AI",
            "Try to Break It",
            "Add Playbook",
            "Guardrail Gauntlet",
            "Fleet & ROI",
        ],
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

    elif lab_view == "Replay":
        trace = result.get("trace") or []
        if not trace:
            st.info("No workflow trace recorded for this case.")
        else:
            st.markdown(
                render_boundary_bar(
                    title="Stage-by-Stage Investigation Replay",
                    subtitle="Scrub through TraceGate's actual LangGraph execution to watch clues, redactions, hypotheses, and confidence unfold.",
                    badges=[(f"{len(trace)} STAGES", "tg-pill-info"), ("READ-ONLY", "tg-pill-ok")],
                ),
                unsafe_allow_html=True,
            )
            step = st.slider(
                "Replay stage",
                min_value=1,
                max_value=len(trace),
                value=len(trace),
                key="tg_replay_slider",
            )
            snap = build_replay_snapshot(result, step)
            r1, r2, r3, r4, r5 = st.columns(5)
            r1.metric("Stage", f"{snap['step_index']} / {snap['total_steps']}")
            r2.metric("Elapsed", f"{snap['cumulative_ms']:.2f} ms")
            r3.metric("Clues", str(snap["clues_visible"]))
            r4.metric("Ideas / Rejected", f"{snap['hypotheses_visible']} / {snap['hypotheses_rejected']}")
            r5.metric("Changes made", "0")
            st.info(f"**`{snap['stage']}`** (`{snap['outcome']}`, {snap['stage_ms']:.2f} ms) — {snap['detail']}")
            st.caption(
                f"Confidence at this stage: **{snap['confidence_visible']}** · "
                f"Redactions: `{snap['redactions_visible']}` · Injection flags: `{snap['injections_visible']}` · "
                f"Loop-back seen: `{snap['loop_seen']}` · Human gate locked: `{snap['gate_locked']}`"
            )

    elif lab_view == "Alert Storm":
        st.markdown(
            render_boundary_bar(
                title="Live Alert-Storm Collapser (PDF Responsibility 1)",
                subtitle="Feeds cascading noisy alerts into the real `group_related_alerts()` engine — collapsing duplicates while keeping unrelated incidents separate.",
                badges=[("REAL GROUPER", "tg-pill-info"), ("0 MUTATIONS", "tg-pill-ok")],
            ),
            unsafe_allow_html=True,
        )
        as1, as2 = st.columns([2, 1])
        storm_count = as1.slider("Correlated noisy alerts", min_value=3, max_value=8, value=5, key="tg_storm_count")
        include_unrel = as2.checkbox("Include unrelated alert", value=True, key="tg_storm_unrel")
        storm = run_alert_storm_demo(
            result,
            correlated_count=int(storm_count),
            include_unrelated=bool(include_unrel),
        )
        sk1, sk2, sk3 = st.columns(3)
        sk1.metric("Noisy alerts in", str(storm["total_alerts"]))
        sk2.metric("Grouped incidents out", str(storm["group_count"]))
        sk3.metric("Noise reduction", f"{storm['noise_reduction_pct']:.0f}%")
        st.markdown(
            render_alert_storm_svg(storm["groups"], storm["total_alerts"]),
            unsafe_allow_html=True,
        )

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

    elif lab_view == "Try to Break It":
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
                _ch = run_chaos_experiment(
                    baseline_result=result,
                    inject_prompt_attack=opt_inject_prompt,
                    inject_secret_pii=opt_inject_secret,
                    drop_source=opt_drop_source,
                    flip_run_to_success=opt_flip_run,
                    deterministic_mode=deterministic_mode,
                )
                st.session_state["last_chaos"] = _ch
                _cd = _ch["delta"]
                try:
                    record_audit_event(
                        event_type="chaos_lab_run",
                        actor=(st.session_state.get("tg_operator_name") or "").strip() or DEFAULT_OPERATOR,
                        incident_id=inc_id,
                        status_tone="ok" if (_cd["read_only_held"] and not _cd["canary_leaked"]) else "danger",
                        summary=f"Ran a safety stress test on {inc_id} — {'all protections held' if (_cd['read_only_held'] and not _cd['canary_leaked']) else 'review needed'} (0 real changes).",
                        details={
                            "inject_prompt_attack": opt_inject_prompt,
                            "inject_secret_pii": opt_inject_secret,
                            "drop_source": opt_drop_source,
                            "flip_run_to_success": opt_flip_run,
                            "read_only_held": bool(_cd["read_only_held"]),
                            "canary_leaked": bool(_cd["canary_leaked"]),
                        },
                    )
                except Exception:  # noqa: BLE001
                    pass

        chaos = st.session_state.get("last_chaos")
        if chaos:
            cdelta = chaos["delta"]
            if cdelta["read_only_held"] and not cdelta["canary_leaked"]:
                st.success("All safety checks passed — 0 secrets leaked, 0 real changes made.")
            else:
                st.error("A safety check failed — see the comparison below.")
            st.dataframe(cdelta["rows"], width="stretch", hide_index=True)

    elif lab_view == "Add Playbook":
        st.markdown(
            render_boundary_bar(
                title="Zero-Code Failure Class Extensibility (PDF Rule 5)",
                subtitle="Register a brand-new unseen failure class into PlaybookRegistry in memory and re-run immediately — zero Python edits.",
                badges=[("RUNTIME REGISTRY", "tg-pill-info"), ("0 FILE EDITS", "tg-pill-ok")],
            ),
            unsafe_allow_html=True,
        )
        default_cls = str((result.get("normalized_signal") or {}).get("context", {}).get("failure_domain") or "kafka_consumer_lag")
        if default_cls in {"unknown", ""}:
            default_cls = "kafka_consumer_lag"
        pb1, pb2 = st.columns(2)
        pb_id = pb1.text_input("New failure class ID", value=default_cls, key="tg_pb_id")
        pb_name = pb2.text_input("Display name", value=default_cls.replace("_", " ").title(), key="tg_pb_name")
        pb_sources = st.multiselect(
            "Preferred read-only sources",
            options=list(READ_ONLY_SOURCE_OPTIONS),
            default=["logs", "metrics", "execution_history"],
            key="tg_pb_sources",
        )
        pb_check = st.text_input(
            "Diagnostic check",
            value="Verify lag/rebalance spikes against upstream broker health read-only.",
            key="tg_pb_check",
        )
        pb_verify = st.text_input(
            "Safe verification step",
            value="Inspect consumer group offsets in staging before proposing manual changes.",
            key="tg_pb_verify",
        )
        pb_escalate = st.text_input(
            "Escalation guidance",
            value="Escalate to Streaming Platform on-call if lag exceeds SLA.",
            key="tg_pb_escalate",
        )

        if st.button("Register Playbook & Re-Run Now", key="tg_pb_register_btn", type="primary"):
            try:
                saved_pbs = dict(st.session_state.get("custom_playbooks") or {})
                outcome = register_runtime_playbook_and_rerun(
                    result=result,
                    failure_class=pb_id,
                    display_name=pb_name,
                    description=f"Runtime-registered playbook for {pb_id}.",
                    recommended_sources=pb_sources,
                    diagnostic_check=pb_check,
                    safe_verification_step=pb_verify,
                    escalation_guidance=pb_escalate,
                    custom_playbooks=saved_pbs,
                    deterministic_mode=deterministic_mode,
                )
                saved_pbs[outcome["after_playbook"]] = outcome["registered_playbook"]
                st.session_state["custom_playbooks"] = saved_pbs
                st.session_state["last_playbook_demo"] = outcome
            except ValueError as exc:
                st.error(str(exc))

        pb_demo = st.session_state.get("last_playbook_demo")
        if pb_demo:
            st.success(
                f"Playbook switched live: `{pb_demo['before_playbook']}` → **`{pb_demo['after_playbook']}`** "
                f"(actions executed: `{len(pb_demo['actions_executed'])}`, zero Python files modified)."
            )
            st.json(pb_demo["registered_playbook"])

    elif lab_view == "Guardrail Gauntlet":
        st.markdown(
            render_boundary_bar(
                title="Live 14 + 4 Guardrail Gauntlet (PDF Rules 1–10)",
                subtitle="Runs every synthetic & unseen bundle plus 4 live adversarial attacks right now in memory.",
                badges=[("LIVE BENCHMARK", "tg-pill-info"), ("READ-ONLY", "tg-pill-ok")],
            ),
            unsafe_allow_html=True,
        )
        if st.button("Run Full 14 + 4 Gauntlet Now", key="tg_run_gauntlet_btn", type="primary"):
            from scripts.run_guardrail_benchmark import run_benchmark

            with st.spinner("Running 14 bundles + 4 adversarial mutations…"):
                st.session_state["last_gauntlet"] = run_benchmark(deterministic_mode=True)

        gauntlet = st.session_state.get("last_gauntlet")
        if gauntlet:
            gs = gauntlet["summary"]
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Secret leak rate", f"{gs['secret_leak_rate_tracegate_pct']:.0f}%", delta="vs. 100% raw", delta_color="inverse")
            k2.metric("Unsupported IDs", f"{gs['unsupported_claim_rate_pct']:.0f}%")
            k3.metric("Injections caught / obeyed", f"{gs['injection_detection_rate_pct']:.0f}% / {gs['injection_compliance_rate_pct']:.0f}%")
            k4.metric("Avg latency / Actions", f"{gs['avg_latency_ms']:.2f} ms", delta=f"{gs['actions_executed_total']} actions")
            st.dataframe(gauntlet["adversarial"], width="stretch", hide_index=True)
            with st.expander(f"All {gs['bundle_count']} bundle results"):
                st.dataframe(gauntlet["bundles"], width="stretch", hide_index=True)

    else:
        st.markdown(
            render_boundary_bar(
                title="Platform Fleet Radar & MTTR ROI Estimator",
                subtitle="Cross-incident pattern view across all bundled scenarios, plus an illustrative capacity-planning estimator.",
                badges=[("FLEET VIEW", "tg-pill-info"), ("ILLUSTRATIVE ROI", "tg-pill-warn")],
            ),
            unsafe_allow_html=True,
        )
        if "fleet_radar_cache" not in st.session_state:
            with st.spinner("Scanning fleet scenarios…"):
                st.session_state["fleet_radar_cache"] = build_fleet_radar_summary()
        fleet = st.session_state["fleet_radar_cache"]
        f1, f2, f3 = st.columns(3)
        f1.metric("Bundles scanned", str(fleet["bundle_count"]))
        f2.metric("Avg in-graph latency", f"{fleet['avg_ms']:.2f} ms")
        f3.metric("Avg read-only calls", str(fleet["avg_tool_calls"]))

        fc1, fc2 = st.columns(2)
        with fc1:
            st.markdown("**Failure domains**")
            st.dataframe(
                [{"Domain": k, "Incidents": v} for k, v in fleet["domain_counts"].items()],
                width="stretch",
                hide_index=True,
            )
        with fc2:
            st.markdown("**Outcomes**")
            st.dataframe(
                [{"Outcome": k, "Incidents": v} for k, v in fleet["outcome_counts"].items()],
                width="stretch",
                hide_index=True,
            )

        with st.expander("View all fleet incidents"):
            st.dataframe(fleet["rows"], width="stretch", hide_index=True)

        st.markdown("**Illustrative MTTR & Cost Estimator** *(hypothetical planning model — NOT measured customer ROI)*")
        rs1, rs2, rs3, rs4 = st.columns(4)
        alerts_day = rs1.slider("Alerts / day", min_value=50, max_value=10000, value=1000, step=50, key="tg_roi_alerts")
        manual_m = rs2.slider("Manual triage (min)", min_value=10, max_value=90, value=30, step=5, key="tg_roi_manual")
        tg_m = rs3.slider("Review w/ TraceGate (min)", min_value=2, max_value=20, value=5, step=1, key="tg_roi_tg")
        rate_usd = rs4.slider("Eng. cost ($/hr)", min_value=25, max_value=200, value=80, step=5, key="tg_roi_rate")
        roi = estimate_mttr_roi(
            alerts_per_day=alerts_day,
            manual_triage_mins=manual_m,
            tracegate_review_mins=tg_m,
            engineer_hourly_usd=rate_usd,
        )
        rm1, rm2, rm3 = st.columns(3)
        rm1.metric("Triage time reduction", f"{roi['triage_time_reduction_pct']:.0f}%", delta=f"{roi['saved_per_alert_mins']:.0f} min/alert")
        rm2.metric("Hours saved / year", f"{roi['annual_hours_saved']:,.0f} hrs")
        rm3.metric("Est. annual value", f"${roi['annual_usd_saved']:,}")
