"""Tab 3: Cause & Fix — facts vs hypotheses, causal SVG, playbook/loop log, Proposed Change Preview."""

from typing import Any

import streamlit as st

from app.ui.components import (
    esc,
    humanize_label,
    render_bar_row,
    render_causal_chain_svg,
    render_falsification_box,
    render_proposed_change_preview,
    render_recommendation_card,
)


def render_cause_tab(
    *,
    result: dict[str, Any],
    diag: dict[str, Any],
    conf: dict[str, Any],
    current_approval_status: str,
) -> None:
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
