"""Tab 1: Overview — 3-step story strip, At-a-glance card, Blast-radius SVG, technical details."""

from typing import Any

import streamlit as st

from app.ui.components import (
    esc,
    render_blast_radius_svg,
    render_kv_card,
    render_simple_story_strip,
)


def render_overview_tab(
    *,
    result: dict[str, Any],
    brief: dict[str, Any],
    cls: dict[str, Any],
    diag: dict[str, Any],
    sig_meta: dict[str, Any],
    context_meta: dict[str, Any],
    inc_id: str,
    evidence_records: list[dict[str, Any]],
    ev_by_id: dict[str, dict[str, Any]],
) -> None:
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
