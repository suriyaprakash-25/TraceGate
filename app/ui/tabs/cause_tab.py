"""Tab 3: Cause & Fix — facts vs hypotheses, causal SVG, playbook/loop log, Proposed Change Preview."""

from typing import Any

import streamlit as st

from app.engines.patch_dryrun import build_fix_tradeoff_matrix, run_patch_dry_run
from app.ui.bonus_features import simulate_confidence_what_if
from app.ui.wave2_features import collect_cited_evidence_ids, get_citation_provenance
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

        cited_ids = collect_cited_evidence_ids(result)
        ev_records = result.get("evidence_records") or []
        if cited_ids and ev_records:
            with st.expander(f"Verify any citation ({len(cited_ids)} clue IDs — zero-trust provenance)"):
                chosen_eid = st.selectbox(
                    "Pick an evidence ID to audit",
                    options=cited_ids,
                    index=0,
                    key="tg_cite_verify_id",
                )
                prov = get_citation_provenance(ev_records, chosen_eid)
                if prov:
                    pc1, pc2, pc3 = st.columns(3)
                    pc1.metric("Source", f"{prov['source_name']} ({prov['retrieval_status']})")
                    pc2.metric("Timestamp (UTC)", prov["timestamp"])
                    pc3.metric("Redactions", str(prov["redaction_total"]))
                    if prov.get("file_path"):
                        repo_prefix = f"{prov['repository']}/" if prov.get("repository") else ""
                        st.caption(f"Repository target: `{repo_prefix}{prov['file_path']}` (commit `{str(prov.get('commit') or 'n/a')[:12]}`)")
                    st.code(prov["observation"], language="text")
                    st.caption(
                        f"Trust boundary: `untrusted_content={prov['untrusted_content']}` · "
                        f"`redacted={prov['redacted']}` · `relevance={prov['relevance']}`"
                    )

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

            st.markdown("---")
            st.markdown("**What-If Confidence Simulator** *(live `confidence_engine` — simulation only)*")
            wf1, wf2, wf3 = st.columns(3)
            base_causal = str(breakdown.get("causal_evidence_strength") or "correlational")
            causal_choices = ["none", "correlational", "strong"]
            sim_causal = wf1.selectbox(
                "Causal proof strength",
                options=causal_choices,
                index=causal_choices.index(base_causal) if base_causal in causal_choices else 1,
                key="tg_whatif_causal",
            )
            sim_extra_src = wf2.slider("Extra agreeing sources", min_value=-2, max_value=3, value=0, key="tg_whatif_src")
            sim_extra_con = wf3.slider("Contradicting records", min_value=0, max_value=3, value=0, key="tg_whatif_con")
            wf4, wf5 = st.columns(2)
            sim_resolved_miss = wf4.slider("Missing sources supplied", min_value=0, max_value=5, value=0, key="tg_whatif_miss")
            sim_ordered = wf5.checkbox("All timestamps UTC-ordered", value=True, key="tg_whatif_ordered")

            sim = simulate_confidence_what_if(
                diag,
                causal_strength_override=sim_causal,
                extra_source_types=int(sim_extra_src),
                extra_contradictions=int(sim_extra_con),
                resolved_missing_sources=int(sim_resolved_miss),
                ordered_timestamps=bool(sim_ordered),
            )
            sc1, sc2, sc3 = st.columns(3)
            act_txt = f"{sim['actual_score']:.2f}" if isinstance(sim["actual_score"], (int, float)) else "unset"
            sim_txt = f"{sim['simulated_score']:.2f}" if isinstance(sim["simulated_score"], (int, float)) else "unset"
            delta_txt = f"{sim['delta']:+.2f}" if isinstance(sim["delta"], (int, float)) else "—"
            sc1.metric("Actual rubric score", act_txt, help=str(sim.get("actual_cap") or "No cap"))
            sc2.metric("What-If rubric score", sim_txt, delta=delta_txt, help=str(sim.get("simulated_cap") or "No cap"))
            sc3.metric("What-If level", str(sim["simulated_level"]).capitalize())
            st.caption(f"Cap: `{sim.get('simulated_cap') or 'none'}` — {sim['rationale']}")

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
                if st.button("Preview Patch Checks (Dry-Run · 0 changes)", key="tg_patch_dryrun_btn"):
                    st.session_state["tg_last_dryrun"] = {
                        "target": rec.get("target_file"),
                        "report": run_patch_dry_run(rec),
                    }
                dr_state = st.session_state.get("tg_last_dryrun")
                if dr_state and dr_state.get("target") == rec.get("target_file"):
                    rep = dr_state["report"]
                    if rep["overall_status"] == "pass":
                        st.success(f"Dry-run PASSED — {rep['added_lines']} added / {rep['removed_lines']} removed · applied: false · 0 files edited.")
                    elif rep["overall_status"] == "warn":
                        st.warning("Dry-run PASSED with review notes — verify partial snippet before manual edit.")
                    else:
                        st.error("Dry-run FLAGGED an issue — review checks below before approving.")
                    st.dataframe(
                        [
                            {
                                "Check": c["check"],
                                "Result": "✓ Pass" if c["status"] == "pass" else "⚠ Note" if c["status"] == "warn" else "✕ Flag",
                                "Detail": c["detail"],
                            }
                            for c in rep["checks"]
                        ],
                        width="stretch",
                        hide_index=True,
                    )
            with st.expander("Compare options: Do nothing vs. Rollback vs. Minimal patch"):
                st.dataframe(build_fix_tradeoff_matrix(result, rec), width="stretch", hide_index=True)
                st.caption("Never fabricates dollar/SLA figures — items without cited impact evidence are explicitly marked *Unverified — estimate only*.")
        secondary = featured[1:] + others
        for rec in secondary:
            st.markdown(
                render_recommendation_card(rec, approval_status=current_approval_status),
                unsafe_allow_html=True,
            )
            if rec.get("proposed_patch"):
                with st.expander(f"View proposed code change ({rec.get('target_file') or 'diff'} — NOT applied)"):
                    st.code(rec["proposed_patch"], language="diff")
