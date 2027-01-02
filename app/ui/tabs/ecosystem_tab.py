"""Tab 7: Ecosystem — Closed-Loop Re-Verify Fix, GitHub PR/CI Gate & Read-Only Live Connectors."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import streamlit as st

from app.core.audit_log import DEFAULT_OPERATOR, record_audit_event
from app.adapters.live_connector import (
    fetch_readonly_https_json,
    ingest_live_connector_into_tracegate,
    parse_github_actions_run_json,
    tail_local_log_file,
)
from app.engines.reverify import build_simulated_healthy_after_result, compare_before_after_results
from app.reporting.integrations import (
    build_github_check_run_payload,
    build_github_pr_comment_markdown,
    build_incident_webhook_payload,
    serialize_pretty_json,
)
from app.ui.components import render_boundary_bar
from app.ui.helpers import run_uploaded_bundle_investigation
from app.ui.raw_alert_parser import run_raw_alert_investigation

_PROJECT_ROOT = Path(__file__).resolve().parents[3]


def render_ecosystem_tab(
    *,
    result: dict[str, Any],
    inc_id: str,
    deterministic_mode: bool,
    current_approval_status: str,
    recorded_dec: dict[str, Any] | None,
) -> None:
    eco_view = st.radio(
        "Ecosystem tool",
        options=["Re-Verify Fix", "PR & CI Gate", "Live Connectors"],
        horizontal=True,
        label_visibility="collapsed",
        key="tg_eco_mode",
    )
    sha = (recorded_dec or {}).get("package_sha256")

    # ------------------------------------------------------------------
    # 1. Closed-Loop "Re-Verify Fix" Mode
    # ------------------------------------------------------------------
    if eco_view == "Re-Verify Fix":
        st.markdown(
            render_boundary_bar(
                title="Closed-Loop Re-Verify Fix (Before vs. After)",
                subtitle="Feed post-fix logs or bundles into TraceGate read-only to confirm errors cleared and blast radius returned healthy.",
                badges=[("CLOSED LOOP", "tg-pill-info"), ("0 MUTATIONS", "tg-pill-ok")],
            ),
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns([1.2, 1.0])
        with c1:
            after_upload = st.file_uploader(
                "Upload after-fix bundle (.zip or incident.json)",
                type=["zip", "json"],
                key="tg_reverify_upload",
            )
            after_logs = st.text_area(
                "Or paste after-fix logs / status",
                value="",
                placeholder=f"2027-01-02T09:00:00Z INFO service={inc_id} run SUCCESS 0 errors",
                height=86,
                key="tg_reverify_logs",
            )
        with c2:
            st.markdown("**Run Verification**")
            if st.button("Compare Against Uploaded / Pasted After-Fix", type="primary", width="stretch", key="tg_reverify_real_btn"):
                try:
                    if after_upload is not None:
                        after_res = run_uploaded_bundle_investigation(
                            filename=after_upload.name,
                            file_bytes=after_upload.getvalue(),
                            deterministic_mode=deterministic_mode,
                        )
                    elif after_logs.strip():
                        after_res = run_raw_alert_investigation(
                            after_logs,
                            component_hint=str(((result.get("normalized_signal") or {}).get("context") or {}).get("component") or ""),
                            deterministic_mode=deterministic_mode,
                        )
                    else:
                        st.warning("Upload an after-fix file or paste post-fix logs first (or use Demo Simulation below).")
                        after_res = None
                    if after_res is not None:
                        _rv = compare_before_after_results(
                            result,
                            after_res,
                            is_simulated=False,
                        )
                        st.session_state["tg_last_reverify"] = _rv
                        try:
                            record_audit_event(
                                event_type="ecosystem_action",
                                actor=(st.session_state.get("tg_operator_name") or "").strip() or DEFAULT_OPERATOR,
                                incident_id=inc_id,
                                status_tone="ok" if _rv["verdict"] == "VERIFIED_FIXED" else "warn",
                                summary=f"Re-checked {inc_id} after fix — result: {_rv['verdict_label']}.",
                                details={"action": "reverify_fix", "verdict": _rv["verdict"], "simulated": False},
                            )
                        except Exception:  # noqa: BLE001
                            pass
                except Exception as exc:  # noqa: BLE001 - safe UI error boundary
                    st.error(f"Re-verification failed safely: {exc}")

            if st.button("Simulate Healthy Post-Fix Demo", width="stretch", key="tg_reverify_sim_btn"):
                sim_after = build_simulated_healthy_after_result(result, deterministic_mode=deterministic_mode)
                _rv = compare_before_after_results(
                    result,
                    sim_after,
                    is_simulated=True,
                )
                st.session_state["tg_last_reverify"] = _rv
                try:
                    record_audit_event(
                        event_type="ecosystem_action",
                        actor=(st.session_state.get("tg_operator_name") or "").strip() or DEFAULT_OPERATOR,
                        incident_id=inc_id,
                        status_tone="neutral",
                        summary=f"Ran an in-memory fix re-check simulation on {inc_id} (no files changed).",
                        details={"action": "reverify_fix_simulation", "verdict": _rv["verdict"], "simulated": True},
                    )
                except Exception:  # noqa: BLE001
                    pass
            st.caption("Demo Simulation runs strictly in memory on a cloned healthy bundle — never edits files on disk.")

        rv = st.session_state.get("tg_last_reverify")
        if rv:
            sim_tag = " *(DEMO SIMULATION — synthetic healthy post-fix telemetry)*" if rv["is_simulated"] else ""
            if rv["verdict"] == "VERIFIED_FIXED":
                st.success(f"**{rv['verdict']}** — {rv['verdict_label']}{sim_tag}")
            elif rv["verdict"] == "IMPROVED_PARTIAL":
                st.warning(f"**{rv['verdict']}** — {rv['verdict_label']}{sim_tag}")
            else:
                st.error(f"**{rv['verdict']}** — {rv['verdict_label']}{sim_tag}")

            m1, m2, m3 = st.columns(3)
            m1.metric("Error records", str(rv["after_error_count"]), delta=f"{rv['errors_delta']:+d}", delta_color="inverse")
            m2.metric("Unhealthy deps", str(rv["after_unhealthy_deps"]), delta=f"{rv['unhealthy_deps_delta']:+d}", delta_color="inverse")
            m3.metric("Actions executed", "0")
            st.dataframe(rv["rows"], width="stretch", hide_index=True)

    # ------------------------------------------------------------------
    # 2. Webhook / GitHub PR Comment & CI-Gate Preview
    # ------------------------------------------------------------------
    elif eco_view == "PR & CI Gate":
        st.markdown(
            render_boundary_bar(
                title="GitHub PR Review, CI-Gate & Webhook Payloads",
                subtitle="Preview and download ready-to-post, secret-free payloads directly from the approval package (never POSTs automatically).",
                badges=[("EXPORT ONLY", "tg-pill-info"), ("0 AUTO-POSTS", "tg-pill-ok")],
            ),
            unsafe_allow_html=True,
        )
        pr_md = build_github_pr_comment_markdown(
            result,
            approval_status=current_approval_status,
            package_sha256=sha,
        )
        check_json = serialize_pretty_json(
            build_github_check_run_payload(result, approval_status=current_approval_status, package_sha256=sha)
        )
        hook_json = serialize_pretty_json(
            build_incident_webhook_payload(result, approval_status=current_approval_status, package_sha256=sha)
        )

        p1, p2, p3 = st.columns(3)
        p1.download_button(
            "Download PR Comment (.md)",
            data=pr_md,
            file_name=f"{inc_id}_github_pr_comment.md",
            mime="text/markdown",
            width="stretch",
            key="tg_dl_pr_md",
        )
        p2.download_button(
            "Download CI Check Run (.json)",
            data=check_json,
            file_name=f"{inc_id}_github_check_run.json",
            mime="application/json",
            width="stretch",
            key="tg_dl_ci_json",
        )
        p3.download_button(
            "Download Webhook Payload (.json)",
            data=hook_json,
            file_name=f"{inc_id}_webhook_payload.json",
            mime="application/json",
            width="stretch",
            key="tg_dl_hook_json",
        )

        with st.expander("Preview GitHub PR Review Comment (Markdown)", expanded=True):
            st.code(pr_md, language="markdown")
        with st.expander("Preview GitHub Actions Check-Run JSON"):
            st.code(check_json, language="json")
        with st.expander("Preview Generic Slack / PagerDuty Webhook JSON"):
            st.code(hook_json, language="json")

    # ------------------------------------------------------------------
    # 3. Read-Only Live Pipeline Connectors
    # ------------------------------------------------------------------
    else:
        st.markdown(
            render_boundary_bar(
                title="Read-Only Live Pipeline Connectors",
                subtitle="Ingest real errors straight into TraceGate via local file tail, GitHub Actions JSON, or SSRF-guarded HTTPS GET.",
                badges=[("READ-ONLY", "tg-pill-ok"), ("SSRF-GUARDED", "tg-pill-info")],
            ),
            unsafe_allow_html=True,
        )
        conn_type = st.selectbox(
            "Connector source",
            options=["GitHub Actions Run JSON", "Local Log-File Tail (workspace-only)", "HTTPS JSON Feed (read-only GET)"],
            key="tg_conn_type",
        )

        if conn_type == "GitHub Actions Run JSON":
            sample_gh = json.dumps(
                {
                    "name": "Orders ETL CI",
                    "conclusion": "failure",
                    "head_sha": "a1b2c3d4e5f6",
                    "updated_at": "2027-01-02T07:00:00Z",
                    "jobs": [
                        {
                            "name": "validate-schema",
                            "conclusion": "failure",
                            "steps": [{"name": "Run contract check", "conclusion": "failure"}],
                        }
                    ],
                },
                indent=2,
            )
            gh_raw = st.text_area("Paste GitHub Actions `/actions/runs` or `/jobs` JSON", value=sample_gh, height=180, key="tg_gh_json_in")
            if st.button("Parse & Analyze in TraceGate", type="primary", key="tg_gh_run_btn"):
                try:
                    parsed = parse_github_actions_run_json(gh_raw)
                    res_new = ingest_live_connector_into_tracegate(
                        parsed["alert_text"],
                        component_hint=parsed["component_hint"],
                        deterministic_mode=deterministic_mode,
                    )
                    st.session_state["last_result"] = res_new
                    st.session_state["last_human_decision"] = None
                    st.session_state["tg_chat_history"] = []
                    st.session_state["tg_chat_inc_id"] = None
                    st.success(f"Ingested {parsed['line_count']} signal line(s) from `{parsed['component_hint']}` — check Overview / Ask & Prompt!")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))

        elif conn_type == "Local Log-File Tail (workspace-only)":
            rel_path = st.text_input(
                "Relative path inside TraceGate workspace",
                value="data/practice_incidents/incident_002/logs.jsonl",
                key="tg_tail_path",
            )
            tail_n = st.slider("Lines from end", min_value=5, max_value=100, value=25, key="tg_tail_n")
            if st.button("Read Tail & Analyze in TraceGate", type="primary", key="tg_tail_run_btn"):
                try:
                    tailed = tail_local_log_file(rel_path, allowed_root=_PROJECT_ROOT, max_lines=tail_n)
                    res_new = ingest_live_connector_into_tracegate(
                        tailed["text"],
                        component_hint=Path(rel_path).parent.name,
                        deterministic_mode=deterministic_mode,
                    )
                    st.session_state["last_result"] = res_new
                    st.session_state["last_human_decision"] = None
                    st.session_state["tg_chat_history"] = []
                    st.session_state["tg_chat_inc_id"] = None
                    st.success(f"Read {tailed['line_count']} line(s) from `{tailed['source']}` (read-only).")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))

        else:
            url_in = st.text_input(
                "Read-only HTTPS JSON URL (private/loopback IPs blocked)",
                value="",
                placeholder="https://api.github.com/repos/suriyaprakash-25/TraceGate/actions/runs?per_page=1",
                key="tg_https_url",
            )
            tok_env = st.text_input("Optional bearer token ENV var name", value="", placeholder="e.g. GITHUB_TOKEN", key="tg_https_tok_env")
            if st.button("Fetch Read-Only JSON & Analyze", type="primary", key="tg_https_btn"):
                try:
                    fetched = fetch_readonly_https_json(url_in, bearer_token_env=tok_env)
                    parsed = parse_github_actions_run_json(fetched["raw_json"])
                    res_new = ingest_live_connector_into_tracegate(
                        parsed["alert_text"],
                        component_hint=parsed["component_hint"],
                        deterministic_mode=deterministic_mode,
                    )
                    st.session_state["last_result"] = res_new
                    st.session_state["last_human_decision"] = None
                    st.session_state["tg_chat_history"] = []
                    st.session_state["tg_chat_inc_id"] = None
                    st.success(f"Fetched `{fetched['url']}` (read-only GET) and analyzed.")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(str(exc))
