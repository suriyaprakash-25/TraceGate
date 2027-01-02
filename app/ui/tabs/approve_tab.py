"""Tab 4: Approve — non-executing Human Approval Gate and report downloads."""

import json
from typing import Any

import streamlit as st

from app.core.audit_log import DEFAULT_OPERATOR, record_audit_event
from app.reporting import record_human_decision
from app.reporting.agent_prompt import build_remediation_prompt
from app.reporting.integrity import compute_package_sha256, verify_package_integrity
from app.reporting.postmortem import render_postmortem_markdown
from app.ui.bonus_features import build_manager_brief_data
from app.ui.components import render_boundary_bar, render_manager_brief_card


def render_approve_tab(
    *,
    result: dict[str, Any],
    inc_id: str,
    current_approval_status: str,
    recorded_dec: dict[str, Any] | None,
    json_text: str | None,
    md_text: str | None,
    full_zip_bytes: bytes,
) -> None:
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

    lens = st.radio(
        "Report lens",
        options=["On-Call SRE", "Engineering Manager"],
        horizontal=True,
        label_visibility="collapsed",
        key="tg_approve_lens",
    )
    if lens == "Engineering Manager":
        mgr_data = build_manager_brief_data(result, approval_status=current_approval_status)
        st.markdown(render_manager_brief_card(mgr_data), unsafe_allow_html=True)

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
                effective_reviewer = (
                    (reviewer_name or "").strip()
                    or (st.session_state.get("tg_operator_name") or "").strip()
                    or DEFAULT_OPERATOR
                )
                updated_pkg = record_human_decision(
                    result["approval_package"],
                    decision=chosen_decision,
                    reviewer=effective_reviewer,
                    notes=reviewer_notes,
                )
                st.session_state["last_human_decision"] = updated_pkg["approval"]
                _dec_map = {
                    "approved_for_manual_execution": ("approved the suggested fix for manual work", "ok"),
                    "rejected": ("rejected the suggested fix", "warn"),
                    "request_more_investigation": ("asked for more checks before deciding", "warn"),
                }
                _verb, _tone = _dec_map.get(chosen_decision, (chosen_decision, "accent"))
                _note_snip = f' Note: "{reviewer_notes.strip()}"' if reviewer_notes.strip() else ""
                try:
                    record_audit_event(
                        event_type="human_decision",
                        actor=effective_reviewer,
                        incident_id=inc_id,
                        status_tone=_tone,
                        summary=f"{effective_reviewer} {_verb} for {inc_id}.{_note_snip}",
                        details={
                            "decision": chosen_decision,
                            "package_sha256": updated_pkg["approval"].get("package_sha256"),
                            "notes": reviewer_notes.strip(),
                            "applied": False,
                        },
                    )
                except Exception:  # noqa: BLE001
                    pass
                st.rerun()

            if recorded_dec:
                receipt_sha = str(recorded_dec.get("package_sha256") or "")
                st.success(f"Saved `{recorded_dec['status']}` — applied: `false`, changes made: `0`.")
                if receipt_sha:
                    st.caption(f"Bound receipt: `{receipt_sha[:24]}…`")

            # Tamper-evident SHA-256 package integrity check
            pkg_dict = result["approval_package"]
            expected_sha = str((recorded_dec or {}).get("package_sha256") or compute_package_sha256(pkg_dict))
            with st.expander("Verify tamper-evident SHA-256 receipt"):
                st.caption(f"Package digest: `{expected_sha}`")
                simulate_tamper = st.checkbox(
                    "Simulate 1-byte tamper in memory",
                    value=False,
                    key="tg_sim_tamper_chk",
                )
                if st.button("Verify Package Integrity", key="tg_verify_sha_btn"):
                    check_pkg = dict(pkg_dict)
                    if simulate_tamper:
                        check_pkg["incident_id"] = str(check_pkg.get("incident_id") or "") + "!"
                    ver = verify_package_integrity(check_pkg, expected_sha)
                    if ver["valid"]:
                        st.success(f"VERIFIED — package matches receipt `{ver['actual'][:24]}…`")
                    else:
                        st.error(f"TAMPER DETECTED — expected `{ver['expected'][:20]}…`, got `{ver['actual'][:20]}…`")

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
            postmortem_md = render_postmortem_markdown(result["approval_package"])
            st.download_button(
                "Download Postmortem & Runbook (.md)",
                data=postmortem_md,
                file_name=f"{inc_id}_postmortem_runbook.md",
                mime="text/markdown",
                width="stretch",
                key="tg_tab_dl_postmortem",
            )
            agent_prompt = build_remediation_prompt(
                result,
                target="claude_code",
                approval_status=current_approval_status,
                package_sha256=(recorded_dec or {}).get("package_sha256"),
            )
            st.download_button(
                "Download Claude Code Prompt (.md)",
                data=agent_prompt["prompt_text"],
                file_name=agent_prompt["filename"],
                mime="text/markdown",
                width="stretch",
                key="tg_tab_dl_claude_prompt",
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

    if lens == "On-Call SRE" and json_text is not None and md_text is not None:
        with st.expander("Preview readable report (Markdown)"):
            st.markdown(md_text)
        with st.expander("Preview structured data (JSON)"):
            st.code(json_text, language="json")
