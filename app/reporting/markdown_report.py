from pathlib import Path

from app.models.report import ApprovalPackage
from app.reporting.json_export import export_approval_package_json, resolve_safe_output_path
from app.security.policy import READ_ONLY_MODE_LABEL


def render_approval_package_markdown(package: ApprovalPackage) -> str:
    """Render a concise, human-readable Markdown approval package (all 13 sections)."""
    summary = package.incident_summary
    cls = package.classification
    impact = package.impact_assessment
    rc = package.root_cause
    conf = package.confidence
    meta = package.run_metadata

    lines: list[str] = [
        f"# TraceGate — Incident Approval Package ({package.incident_id})",
        "",
        f"> **READ-ONLY GUARANTEE:** {READ_ONLY_MODE_LABEL}. "
        f"Actions executed: **{len(package.safety.actions_executed)}**. "
        f"Human approval: **{package.approval.status.upper()}**.",
        "",
        f"- **Investigation ID:** `{package.investigation_id}`",
        f"- **Generated At:** `{package.generated_at}`",
        f"- **Schema Version:** `{package.schema_version}`",
        "",
        "## 1. Incident Summary",
        "",
        f"- **Incident ID:** `{package.incident_id}`",
        f"- **Component:** `{impact.affected_component}`",
        f"- **Environment:** `{impact.environment}`",
        f"- **Signal:** `{summary.get('signal_name')}` (source: `{summary.get('signal_source')}`, time: `{summary.get('signal_timestamp')}`)",
        f"- **Data Type:** {'Synthetic practice data' if summary.get('synthetic_data') else 'Submitted bundle (unverified origin)'}",
        f"- **Summary:** {summary.get('observed_summary', 'N/A')}",
        "",
        "## 2. Classification and Reasons",
        "",
        f"- **Label:** `{cls.get('label', 'unknown')}`",
        f"- **Is Incident:** `{cls.get('is_incident')}`",
    ]

    for reason in cls.get("reasons", []):
        lines.append(f"- **Reason:** {reason}")
    if cls.get("rules_fired"):
        lines.append("")
        lines.append("| Rule | Outcome | Detail |")
        lines.append("|---|---|---|")
        for rule in cls["rules_fired"]:
            lines.append(f"| `{rule.get('rule_id')}` | `{rule.get('outcome')}` | {rule.get('detail')} |")

    lines.extend(
        [
            "",
            "## 3. Severity and Impact Estimate",
            "",
            f"- **Severity:** `{impact.severity}`",
            f"- **Basis:** {impact.basis}",
            f"- **Downstream Impact:** {impact.downstream_impact}",
            f"- **Caveat:** {impact.caveat}",
            "",
        ]
    )

    if isinstance(package.blast_radius, dict) and package.blast_radius.get("edge_count", 0) > 0:
        up = ", ".join(f"`{c}`" for c in package.blast_radius.get("upstream_components", [])) or "none"
        down = ", ".join(f"`{c}`" for c in package.blast_radius.get("downstream_components", [])) or "none"
        lines.extend(
            [
                "### Blast-Radius Graph Summary",
                "",
                f"- **Upstream Dependencies:** {up}",
                f"- **Downstream Impacted:** {down}",
                f"- **Unhealthy Upstream:** {', '.join(f'`{c}`' for c in package.blast_radius.get('unhealthy_upstream', [])) or 'none'}",
                "",
            ]
        )

    lines.extend(
        [
            "## 4. Timeline",
            "",
        ]
    )

    if package.timeline:
        lines.append("| Timestamp | Type | Observation | Evidence |")
        lines.append("|---|---|---|---|")
        for ev in package.timeline:
            ts = ev.get("timestamp") or "unknown-time"
            eids = ", ".join(f"`{eid}`" for eid in ev.get("evidence_ids", []))
            lines.append(f"| `{ts}` | `{ev.get('event_type')}` | {ev.get('description')} | {eids} |")
    else:
        lines.append("_No timeline events recorded._")

    lines.extend(
        [
            "",
            "## 5. Root-Cause Hypothesis and Causal Chain",
            "",
            f"- **Diagnosis Status:** `{rc.get('status')}`",
            f"- **Failure Domain:** `{rc.get('failure_domain')}`",
            f"- **Playbook Used:** `{package.playbook_used}` | **Investigation Loops:** `{len(package.loop_history)}`",
            f"- **Earliest Failure Evidence:** `{rc.get('earliest_failure_evidence_id')}`",
            f"- **Root-Cause Hypothesis:** {rc.get('root_cause_hypothesis') or 'Not yet established (insufficient or conflicting evidence).'}",
            "",
        ]
    )

    if package.past_incident_matches:
        lines.append("### Similar Past Incidents (Advisory Context Only)")
        lines.append("")
        for pm in package.past_incident_matches[:5]:
            lines.append(
                f"- **`{pm.get('incident_id') or pm.get('evidence_id')}`** "
                f"(evidence: `{pm.get('evidence_id')}`, score: `{pm.get('overlap_score', 'n/a')}`): "
                f"{pm.get('summary') or pm.get('observation') or 'Historical overlap'}"
            )
        lines.append("")

    if rc.get("causal_chain"):
        lines.append("### Causal Chain")
        lines.append("")
        for step in rc["causal_chain"]:
            eids = ", ".join(f"`{eid}`" for eid in step.get("evidence_ids", [])) or "none"
            lines.append(
                f"{step.get('step_number')}. **[{step.get('relation_type')}]** "
                f"{step.get('description')} *(evidence: {eids})*"
            )
        lines.append("")

    if rc.get("correlation_notes"):
        lines.append("### Correlation vs. Causation Notes")
        lines.append("")
        for note in rc["correlation_notes"]:
            lines.append(f"- {note}")
        lines.append("")

    score_display = "unset" if conf.get("score") is None else f"{conf.get('score'):.2f}"
    lines.extend(
        [
            "## 6. Confidence Assessment",
            "",
            f"- **Score:** `{score_display}` (**{conf.get('level', 'low')}**)",
            f"- **Calibrated Probability:** `{conf.get('is_calibrated_probability', False)}` (transparent engineering estimate)",
            f"- **Rationale:** {conf.get('rationale', 'N/A')}",
            "",
            "## 7. Supporting and Contradicting Evidence",
            "",
            "### Supporting Evidence",
            "",
        ]
    )

    if package.supporting_evidence:
        for ev in package.supporting_evidence:
            lines.append(
                f"- **`{ev.get('evidence_id')}`** (`{ev.get('source_name')}` / `{ev.get('source_type')}`, "
                f"`{ev.get('timestamp') or 'unknown-time'}`): {ev.get('observation')}"
            )
    else:
        lines.append("_None._")

    lines.extend(["", "### Contradicting Evidence", ""])
    if package.contradicting_evidence:
        for ev in package.contradicting_evidence:
            lines.append(
                f"- **`{ev.get('evidence_id')}`** (`{ev.get('source_name')}` / `{ev.get('source_type')}`, "
                f"`{ev.get('timestamp') or 'unknown-time'}`): {ev.get('observation')}"
            )
    else:
        lines.append("_None identified._")

    lines.extend(["", "## 8. Missing Evidence", ""])
    if package.missing_evidence:
        for item in package.missing_evidence:
            lines.append(f"- `{item}`")
    else:
        lines.append("_No missing evidence sources flagged._")

    lines.extend(["", "## 9. Recommended Next Steps & 10. Risk, Preconditions, Rollback, Verification", ""])
    if package.recommendations:
        for rec in package.recommendations:
            eids = ", ".join(f"`{eid}`" for eid in rec.get("supporting_evidence_ids", [])) or "general diagnostic step"
            lines.extend(
                [
                    f"### {rec.get('recommendation_id')}: {rec.get('title')}",
                    "",
                    f"- **Category:** `{rec.get('category')}` | **Risk:** `{rec.get('risk')}` | "
                    f"**Safe to consider:** `{rec.get('safe_to_consider')}`",
                    f"- **Target Component:** `{rec.get('target_component')}`",
                    f"- **Target File / Config:** `{rec.get('target_file') or 'none identified in evidence'}` | "
                    f"**Patch Status:** `{rec.get('patch_status', 'proposed_not_applied')}`",
                    f"- **Impacted Components:** {', '.join(f'`{c}`' for c in rec.get('impacted_components', [])) or 'none traced'}",
                    f"- **Execution Status:** `{rec.get('execution_status')}` | **Applied:** `{rec.get('applied')}` | "
                    f"**Human Approval Required:** `{rec.get('human_approval_required')}`",
                    f"- **Description:** {rec.get('description')}",
                    f"- **Rationale:** {rec.get('rationale')}",
                    f"- **Evidence References:** {eids}",
                    f"- **Expected Outcome:** {rec.get('expected_outcome')}",
                    f"- **Risk Notes:** {rec.get('risk_notes')}",
                    f"- **Preconditions:** {'; '.join(rec.get('preconditions', [])) or 'None'}",
                    f"- **Rollback Considerations:** {rec.get('rollback_considerations')}",
                    f"- **Verification Steps:** {'; '.join(rec.get('verification_steps', [])) or 'None'}",
                    "",
                ]
            )
            if rec.get("proposed_patch"):
                lines.extend(
                    [
                        "```diff",
                        str(rec["proposed_patch"]),
                        "```",
                        "",
                    ]
                )
    else:
        lines.append("_No recommendations generated._\n")

    lines.extend(
        [
            "## 11. Human Approval Status",
            "",
            f"- **Approval Required:** `{package.approval.required}`",
            f"- **Status:** `{package.approval.status}`",
            f"- **Approved By:** `{package.approval.approved_by}`",
            f"- **Approved At:** `{package.approval.approved_at}`",
            "",
            "## 12. Read-Only Guarantee",
            "",
            f"- **Mode:** `{package.safety.mode}` ({package.safety.label})",
            f"- **Remediation Execution Enabled:** `{package.safety.remediation_execution_enabled}`",
            f"- **Actions Executed:** `{package.safety.actions_executed}`",
            "",
            "## 13. Model, Run Metadata and Limitations",
            "",
            f"- **Execution Mode:** `{meta.get('execution_mode')}`",
            f"- **Model Provider:** `{meta.get('model_provider')}`",
            f"- **Model Name:** `{meta.get('model_name')}`",
            f"- **Prompt Version:** `{meta.get('prompt_version')}`",
            f"- **Evidence Count:** `{meta.get('evidence_count')}`",
            "",
            "### Limitations",
            "",
        ]
    )

    for lim in package.limitations:
        lines.append(f"- {lim}")

    lines.append("")
    return "\n".join(lines)


def export_approval_package_markdown(
    package: ApprovalPackage,
    output_dir: str | Path,
    filename: str = "approval_package.md",
) -> Path:
    """Write `approval_package.md` safely inside `output_dir`."""
    target = resolve_safe_output_path(output_dir, filename, expected_suffix=".md")
    target.write_text(render_approval_package_markdown(package), encoding="utf-8")
    return target


def export_approval_package(
    package: ApprovalPackage,
    output_dir: str | Path,
) -> dict[str, Path]:
    """Export both `approval_package.json` and `approval_package.md` safely."""
    json_path = export_approval_package_json(package, output_dir)
    md_path = export_approval_package_markdown(package, output_dir)
    return {"json": json_path, "markdown": md_path}
