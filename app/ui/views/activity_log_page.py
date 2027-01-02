"""Full-width, plain-English Activity History (Audit Logs) page for TraceGate."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import streamlit as st

from app.core.audit_log import (
    FILTER_GROUPS,
    clear_audit_log,
    export_audit_csv,
    export_usage_summary_md,
    filter_audit_events,
    format_friendly_time,
    load_audit_events,
    summarize_audit_metrics,
    verify_audit_chain,
)
from app.ui.components import esc

_TONE_COLOR: dict[str, str] = {
    "ok": "var(--tg-ok)",
    "accent": "var(--tg-accent)",
    "warn": "var(--tg-warn)",
    "danger": "var(--tg-danger)",
    "neutral": "var(--tg-text-muted)",
}

_TONE_BG: dict[str, str] = {
    "ok": "var(--tg-ok-soft)",
    "accent": "var(--tg-accent-soft)",
    "warn": "var(--tg-warn-soft)",
    "danger": "var(--tg-danger-soft)",
    "neutral": "var(--tg-neutral-soft)",
}


def render_activity_log_page(*, on_go_investigate: Any = None) -> None:
    """Render the calm, non-technical Activity History page with progressive disclosure."""
    all_events = load_audit_events()
    metrics = summarize_audit_metrics(all_events)

    # ------------------------------------------------------------------
    # Header + One-Click Tamper Check
    # ------------------------------------------------------------------
    h_left, h_right = st.columns([3.7, 1.3])
    with h_left:
        st.markdown(
            '<div style="padding:0.1rem 0 0.4rem 0;">'
            '  <div style="display:flex;align-items:center;gap:0.6rem;flex-wrap:wrap;">'
            '    <span style="font-size:1.55rem;font-weight:700;letter-spacing:-0.025em;color:var(--tg-text);">Activity History</span>'
            '    <span class="tg-pill tg-pill-ok">Read-Only &middot; 0 auto-changes</span>'
            '  </div>'
            '  <div style="font-size:0.93rem;color:var(--tg-text-secondary);margin-top:0.2rem;line-height:1.45;">'
            '    A plain-English record of every check, safety block, and team decision. Nothing changes automatically &mdash; TraceGate only recommends.'
            '  </div>'
            '</div>',
            unsafe_allow_html=True,
        )
    with h_right:
        st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
        if st.button("Check if untouched", type="primary", width="stretch", key="tg_verify_chain_btn"):
            sim_tamper = bool(st.session_state.get("tg_log_sim_tamper"))
            check_rows = [dict(r) for r in all_events]
            if sim_tamper and check_rows:
                check_rows[0] = dict(check_rows[0])
                check_rows[0]["summary"] = str(check_rows[0].get("summary") or "") + "!"
            st.session_state["tg_chain_check_result"] = verify_audit_chain(check_rows)
        if all_events:
            st.checkbox(
                "Simulate 1-char edit (in memory)",
                value=False,
                key="tg_log_sim_tamper",
                help="Tests tamper detection without modifying the saved file on disk.",
            )

    chain_res = st.session_state.get("tg_chain_check_result")
    if chain_res:
        if chain_res["valid"]:
            st.success(f"✓ Untouched & verified — {chain_res['message']}")
        else:
            st.error(f"⚠ Record may have been edited — {chain_res['message']}")

    # ------------------------------------------------------------------
    # 4 Calm Summary Cards (Zero Jargon)
    # ------------------------------------------------------------------
    c1, c2, c3, c4 = st.columns(4)
    _summary_card(
        c1,
        label="Checks Run",
        value=str(metrics["checks_total"]),
        sub=f"{metrics['checks_offline']} offline · {metrics['checks_ai']} with AI",
        accent="var(--tg-accent)",
    )
    _summary_card(
        c2,
        label="Team Decisions",
        value=str(metrics["decisions_total"]),
        sub=f"{metrics['approved']} approved · {metrics['rejected']} rejected · {metrics['more_info']} more info",
        accent="var(--tg-ok)",
    )
    _summary_card(
        c3,
        label="Risks Stopped",
        value=str(metrics["risks_stopped_total"]),
        sub=f"{metrics['keys_hidden']} keys hidden · {metrics['attacks_stopped']} blocked",
        accent="var(--tg-danger)" if metrics["attacks_stopped"] else "var(--tg-warn)",
    )
    _summary_card(
        c4,
        label="Auto-Changes",
        value=str(metrics["auto_actions"]),
        sub="Always zero (human decides)",
        accent="var(--tg-ok)",
    )

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # Friendly Empty State
    # ------------------------------------------------------------------
    if not all_events:
        st.markdown(
            '<div class="tg-card" style="text-align:center;padding:2.1rem 1.5rem;">'
            '  <div style="font-size:1.1rem;font-weight:650;color:var(--tg-text);margin-bottom:0.35rem;">No activity yet</div>'
            '  <div style="font-size:0.9rem;color:var(--tg-text-secondary);max-width:480px;margin:0 auto 0.25rem auto;line-height:1.5;">'
            '    Every incident check, safety protection, question, and team approval will show up here automatically in plain English.'
            '  </div>'
            '</div>',
            unsafe_allow_html=True,
        )
        if on_go_investigate is not None:
            _, btn_col, _ = st.columns([2, 1.3, 2])
            btn_col.button(
                "Go run a check",
                type="primary",
                width="stretch",
                key="tg_empty_go_btn",
                on_click=on_go_investigate,
            )
        return

    # ------------------------------------------------------------------
    # Simple Filter Bar (1 clean row)
    # ------------------------------------------------------------------
    actors = ["Anyone"] + sorted({str(r.get("actor") or "") for r in all_events if r.get("actor")})
    f1, f2, f3, f4 = st.columns([2.2, 1.3, 1.2, 1.0])
    search_q = f1.text_input(
        "Search",
        value="",
        placeholder="Search incidents, people, or notes…",
        label_visibility="collapsed",
        key="tg_log_search",
    )
    chosen_group = f2.selectbox(
        "Show",
        options=list(FILTER_GROUPS.keys()),
        index=0,
        label_visibility="collapsed",
        key="tg_log_group",
    )
    chosen_actor = f3.selectbox(
        "Person",
        options=actors,
        index=0,
        label_visibility="collapsed",
        key="tg_log_actor",
    )
    chosen_when = f4.selectbox(
        "When",
        options=["All time", "Today", "Last 7 days"],
        index=0,
        label_visibility="collapsed",
        key="tg_log_when",
    )

    filtered = filter_audit_events(
        all_events,
        search=search_q,
        group_label=chosen_group,
        actor=chosen_actor,
        time_window=chosen_when,
    )

    st.caption(f"Showing **{len(filtered)}** of **{len(all_events)}** recorded events (newest first).")

    # ------------------------------------------------------------------
    # Compact Visual Overview (hidden when < 2 events)
    # ------------------------------------------------------------------
    if len(filtered) >= 2:
        with st.expander("Activity at a glance", expanded=False):
            counts = Counter(str(r.get("category_label") or "Other") for r in filtered)
            st.bar_chart(counts, horizontal=True)

    # ------------------------------------------------------------------
    # Story-First Activity Feed (Grouped by Day, Progressive Disclosure)
    # ------------------------------------------------------------------
    if not filtered:
        st.info("No events match your current filters. Try clearing search or choosing 'Everything'.")
    else:
        grouped: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        for row in reversed(filtered):
            day_label, clock_label = format_friendly_time(row.get("timestamp_utc"))
            grouped.setdefault(day_label, []).append((clock_label, row))

        for day_label, items in grouped.items():
            st.markdown(
                f'<div style="font-size:0.78rem;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;'
                f'color:var(--tg-text-muted);margin:1.0rem 0 0.45rem 0.1rem;">{esc(day_label)}</div>',
                unsafe_allow_html=True,
            )
            for clock_label, row in items:
                tone = str(row.get("status_tone") or "accent")
                dot_color = _TONE_COLOR.get(tone, "var(--tg-accent)")
                pill_bg = _TONE_BG.get(tone, "var(--tg-accent-soft)")
                cat = esc(str(row.get("category_label") or "Event"))
                inc = str(row.get("incident_id") or "")
                inc_html = f'<span class="tg-mono-id">{esc(inc)}</span>' if inc else ""
                actor = esc(str(row.get("actor") or "On-Call Engineer"))
                summary = esc(str(row.get("summary") or ""))

                st.markdown(
                    '<div class="tg-card" style="padding:0.85rem 1.05rem;margin-bottom:0.4rem;">'
                    '  <div style="display:flex;align-items:center;gap:0.55rem;flex-wrap:wrap;">'
                    f'    <span style="width:9px;height:9px;border-radius:999px;background:{dot_color};display:inline-block;flex-shrink:0;"></span>'
                    f'    <span style="font-size:0.8rem;font-weight:600;color:var(--tg-text-muted);">{esc(clock_label)}</span>'
                    f'    <span style="font-size:0.74rem;font-weight:600;padding:0.12rem 0.5rem;border-radius:999px;background:{pill_bg};color:var(--tg-text);">{cat}</span>'
                    f'    {inc_html}'
                    f'    <span style="font-size:0.78rem;color:var(--tg-text-muted);margin-left:auto;">by {actor}</span>'
                    '  </div>'
                    f'  <div style="font-size:0.93rem;color:var(--tg-text);margin-top:0.35rem;line-height:1.48;">{summary}</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                with st.expander(f"See technical details · #{row.get('seq', '?')}", expanded=False):
                    d1, d2 = st.columns([1.1, 1.3])
                    with d1:
                        st.markdown(f"**Exact time (UTC):** `{row.get('timestamp_utc', '—')}`")
                        st.markdown(f"**Automatic changes:** `{row.get('actions_executed', 0)}`")
                        st.markdown(f"**Entry fingerprint:** `{str(row.get('entry_hash', ''))[:24]}…`")
                        st.markdown(f"**Previous link:** `{str(row.get('prev_hash', ''))[:24]}…`")
                    with d2:
                        st.json(row.get("details") or {})

    # ------------------------------------------------------------------
    # One-Click Exports (Live Deliverable #6)
    # ------------------------------------------------------------------
    st.markdown("<div style='height:0.9rem'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div style="font-size:0.82rem;font-weight:700;letter-spacing:0.04em;text-transform:uppercase;'
        'color:var(--tg-text-muted);margin-bottom:0.4rem;">Download a copy</div>',
        unsafe_allow_html=True,
    )
    e1, e2, e3 = st.columns(3)
    e1.download_button(
        "Spreadsheet (CSV)",
        data=export_audit_csv(filtered),
        file_name="tracegate_activity_history.csv",
        mime="text/csv",
        width="stretch",
        key="tg_log_dl_csv",
    )
    e2.download_button(
        "Full Record (JSON)",
        data=json.dumps(filtered, indent=2) + "\n",
        file_name="tracegate_activity_history.json",
        mime="application/json",
        width="stretch",
        key="tg_log_dl_json",
    )
    e3.download_button(
        "Usage Summary (.md)",
        data=export_usage_summary_md(all_events),
        file_name="tracegate_usage_summary.md",
        mime="text/markdown",
        width="stretch",
        key="tg_log_dl_md",
    )

    # ------------------------------------------------------------------
    # Safe Confirmation-Gated Demo Reset
    # ------------------------------------------------------------------
    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    with st.expander("Demo reset options"):
        st.caption("Useful before starting a live judge walkthrough. This clears the saved local history file.")
        confirm_clear = st.checkbox("Yes, clear all recorded activity history", value=False, key="tg_log_confirm_clear")
        if st.button("Clear demo history", disabled=not confirm_clear, key="tg_log_clear_btn"):
            clear_audit_log()
            st.session_state["tg_chain_check_result"] = None
            st.success("Activity history cleared cleanly.")
            st.rerun()


def _summary_card(col: Any, *, label: str, value: str, sub: str, accent: str) -> None:
    col.markdown(
        '<div class="tg-card" style="padding:0.95rem 1.05rem;border-top:3px solid ' + accent + ';">'
        f'  <div style="font-size:0.78rem;font-weight:600;color:var(--tg-text-muted);text-transform:uppercase;letter-spacing:0.04em;">{esc(label)}</div>'
        f'  <div style="font-size:1.65rem;font-weight:700;color:var(--tg-text);margin:0.18rem 0;line-height:1.15;">{esc(value)}</div>'
        f'  <div style="font-size:0.78rem;color:var(--tg-text-secondary);">{esc(sub)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )
