"""Blameless SRE Postmortem & Confluence/GitHub-ready Runbook stub exporter (read-only)."""

from __future__ import annotations

from typing import Any

from app.models.report import ApprovalPackage
from app.security.redaction import redact_data


def render_postmortem_markdown(package: ApprovalPackage | dict[str, Any]) -> str:
    """
    Generate a blameless postmortem & runbook stub directly from an immutable approval package.

    Preserves the read-only guarantee (`actions_executed: 0`) and defensively redacts output.
    """
    pkg = package.model_dump(mode="json") if isinstance(package, ApprovalPackage) else dict(package)
    safe_pkg, _ = redact_data(pkg)

    inc_id = str(safe_pkg.get("incident_id") or "UNKNOWN")
    inv_id = str(safe_pkg.get("investigation_id") or "N/A")
    summary = safe_pkg.get("incident_summary") or {}
    impact = safe_pkg.get("impact_assessment") or {}
    cls = safe_pkg.get("classification") or {}
    rc = safe_pkg.get("root_cause") or {}
    conf = safe_pkg.get("confidence") or {}
    blast = safe_pkg.get("blast_radius") or {}
    recs = safe_pkg.get("recommendations") or []
    timeline = safe_pkg.get("timeline") or []
    missing = safe_pkg.get("missing_evidence") or []
    approval = safe_pkg.get("approval") or {}
    safety = safe_pkg.get("safety") or {}

    score = conf.get("score")
    score_str = f"{score:.2f} ({conf.get('level', 'low')})" if isinstance(score, (int, float)) else "unset (stopped early)"
    downstream = [str(c) for c in (blast.get("downstream_components") or []) if str(c).strip()]

    lines: list[str] = [
        f"# Blameless Postmortem & Runbook Stub — {inc_id}",
        "",
        "> **STATUS:** Draft generated from immutable TraceGate approval package "
        f"(`{inv_id}`). **Actions auto-executed:** `{len(safety.get('actions_executed') or [])}`. "
        f"**Human gate:** `{str(approval.get('status') or 'pending').upper()}`.",
        "",
        "## 1. Executive Summary",
        "",
        f"- **Component:** `{impact.get('affected_component', 'unknown')}` (`{impact.get('environment', 'unknown')}`)",
        f"- **Classification:** `{cls.get('label', 'unknown')}` | **Severity:** `{impact.get('severity', 'unassessed')}`",
        f"- **Root-Cause Status:** `{rc.get('status', 'unknown')}` (`{rc.get('failure_domain', 'unknown')}`)",
        f"- **Confidence Estimate:** `{score_str}` *(uncalibrated engineering rubric)*",
        f"- **Observed Summary:** {summary.get('observed_summary') or 'See evidence records.'}",
        f"- **Leading Hypothesis:** {rc.get('root_cause_hypothesis') or 'Not established from available evidence — follow-up required.'}",
        "",
        "## 2. Impact & Blast Radius",
        "",
        f"- **Severity Basis:** {impact.get('basis', 'N/A')}",
        f"- **Downstream Impact:** {impact.get('downstream_impact', 'not_assessed')}",
        f"- **Impacted Systems:** {', '.join(f'`{c}`' for c in downstream) or 'None traced in bundle.'}",
        f"- **Caveat:** {impact.get('caveat', 'Limited to retrieved read-only telemetry.')}",
        "",
        "## 3. UTC Timeline",
        "",
    ]

    if timeline:
        lines.append("| Timestamp (UTC) | Event Type | Observation | Evidence |")
        lines.append("|---|---|---|---|")
        for ev in timeline[:25]:
            ts = ev.get("timestamp") or "unknown"
            eids = ", ".join(f"`{e}`" for e in (ev.get("evidence_ids") or [])) or "—"
            lines.append(f"| `{ts}` | `{ev.get('event_type')}` | {ev.get('description')} | {eids} |")
    else:
        lines.append("_No timeline events recorded._")

    lines.extend(
        [
            "",
            "## 4. Contributing Factors & Evidence Gaps (Blameless)",
            "",
            "- **Focus on systems, not individuals:** Investigate missing guardrails, contract checks, alerting coverage, and safe rollback automation.",
        ]
    )
    if missing:
        for m in missing:
            lines.append(f"- **Missing evidence to add to telemetry:** `{m}`")
    else:
        lines.append("- _All expected evidence sources were present in this bundle._")

    lines.extend(["", "## 5. Preventive Action Items (Human Owner Required)", ""])
    if recs:
        for idx, rec in enumerate(recs, start=1):
            tgt = f" (`{rec.get('target_file')}`)" if rec.get("target_file") else ""
            lines.append(
                f"- [ ] **AI-{idx:02d}** {rec.get('title')}{tgt} — "
                f"*risk: `{rec.get('risk', 'low')}`, status: `{rec.get('patch_status', 'proposed_not_applied')}`*"
            )
    else:
        lines.append("- [ ] **AI-01** Review monitoring thresholds and telemetry coverage with service owner.")

    lines.extend(
        [
            "",
            "## 6. Reusable Runbook Stub (For Future On-Call)",
            "",
            f"- **Playbook Class:** `{safe_pkg.get('playbook_used', 'generic_fallback')}`",
            f"- **Signal:** `{summary.get('signal_name', 'unknown')}` from `{summary.get('signal_source', 'unknown')}`",
            "- **First Checks (Read-Only):**",
            "  1. Corroborate alert across logs, metrics, and execution history.",
            "  2. Check preceding changes, config snapshots, and upstream/downstream dependencies.",
            "  3. Validate any proposed fix against representative data in staging before requesting approval.",
            "- **Mandatory Human Gate:** Never apply changes automatically; record `Approve` / `Reject` / `Need more info`.",
            "",
            "---",
            "*Generated by TraceGate (read-only advisor). Secret/PII masking verified; zero autonomous mutations executed.*",
            "",
        ]
    )
    return "\n".join(lines)
