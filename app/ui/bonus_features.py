"""Final-Stage interactive differentiator helpers backed directly by real TraceGate engines."""

from __future__ import annotations

import re
from typing import Any

from app.core.dependencies import build_default_dependencies
from app.engines.confidence_engine import assess_confidence
from app.main import run_investigation
from app.playbooks import FailureClassPlaybook, PlaybookRegistry, build_default_playbook_registry

READ_ONLY_SOURCE_OPTIONS: tuple[str, ...] = (
    "logs",
    "metrics",
    "execution_history",
    "configuration",
    "changes",
    "dependencies",
    "code",
    "past_incidents",
)

_SAFE_CLASS_RE = re.compile(r"^[a-z][a-z0-9_]{2,48}$")


def simulate_confidence_what_if(
    diagnosis: dict[str, Any] | None,
    *,
    causal_strength_override: str | None = None,
    extra_source_types: int = 0,
    extra_contradictions: int = 0,
    resolved_missing_sources: int = 0,
    ordered_timestamps: bool = True,
) -> dict[str, Any]:
    """
    Re-run the real `assess_confidence()` rubric with counterfactual inputs.

    Pure simulation — never mutates the saved diagnosis or approval package.
    """
    diag = diagnosis or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    bd = conf.get("rubric_breakdown") or {}

    base_score = conf.get("score")
    base_unique_sources = int(bd.get("unique_supporting_source_types", 2) or 2)
    base_causal = str(bd.get("causal_evidence_strength") or "correlational")
    base_missing = list(diag.get("missing_evidence") or [])
    base_contradictions = len(diag.get("contradicting_evidence_ids") or [])
    base_support_count = max(1, len(diag.get("supporting_evidence_ids") or []))

    effective_causal = causal_strength_override or base_causal
    if effective_causal == "strong":
        sim_status = "supported"
    elif effective_causal == "correlational":
        sim_status = "probable"
    else:
        sim_status = "insufficient_evidence"

    total_contradictions = max(0, base_contradictions + int(extra_contradictions))
    if total_contradictions > 0:
        sim_status = "conflicting_evidence"

    sim_unique = max(1, base_unique_sources + int(extra_source_types))
    synthetic_types = [f"source_type_{i}" for i in range(sim_unique)]
    remaining_missing = base_missing[int(resolved_missing_sources):] if resolved_missing_sources > 0 else base_missing

    simulated = assess_confidence(
        supporting_source_types=synthetic_types,
        supporting_evidence_count=max(base_support_count, sim_unique),
        contradicting_evidence_count=total_contradictions,
        missing_sources=remaining_missing,
        has_partial_sources=False,
        has_ordered_timestamps=bool(ordered_timestamps),
        causal_evidence_strength=effective_causal,
        diagnosis_status=sim_status,
    )

    sim_score = simulated.score
    delta = None
    if isinstance(base_score, (int, float)) and isinstance(sim_score, (int, float)):
        delta = round(float(sim_score) - float(base_score), 2)

    return {
        "actual_score": base_score,
        "actual_level": conf.get("level", "low"),
        "actual_cap": bd.get("cap_applied"),
        "simulated_score": sim_score,
        "simulated_level": simulated.level,
        "simulated_cap": simulated.rubric_breakdown.get("cap_applied"),
        "delta": delta,
        "rationale": simulated.rationale,
        "breakdown": simulated.rubric_breakdown,
        "is_simulation_only": True,
    }


def register_runtime_playbook_and_rerun(
    *,
    result: dict[str, Any],
    failure_class: str,
    display_name: str,
    description: str,
    recommended_sources: list[str],
    diagnostic_check: str,
    safe_verification_step: str,
    escalation_guidance: str,
    custom_playbooks: dict[str, dict[str, Any]] | None = None,
    deterministic_mode: bool = True,
) -> dict[str, Any]:
    """
    Register a brand-new unseen failure-class playbook at runtime (zero Python edits)
    into an isolated session `PlaybookRegistry`, inject it via `InvestigationDependencies`,
    and re-run the current incident immediately.
    """
    clean_id = (failure_class or "").strip().lower().replace("-", "_").replace(" ", "_")
    if not _SAFE_CLASS_RE.match(clean_id):
        raise ValueError(
            "Failure class ID must start with a lowercase letter and use 3–49 characters (a-z, 0-9, _)."
        )

    registry: PlaybookRegistry = build_default_playbook_registry()
    for saved in (custom_playbooks or {}).values():
        registry.register(FailureClassPlaybook.model_validate(saved))

    clean_sources = [s for s in recommended_sources if s in READ_ONLY_SOURCE_OPTIONS] or ["logs", "metrics", "execution_history"]
    new_pb = FailureClassPlaybook(
        failure_class=clean_id,
        display_name=(display_name or clean_id.replace("_", " ").title()).strip(),
        description=(description or f"Custom runtime playbook for {clean_id}.").strip(),
        recommended_sources=clean_sources,
        diagnostic_checks=[(diagnostic_check or "Corroborate abnormal signal across independent read-only sources.").strip()],
        safe_verification_steps=[(safe_verification_step or "Validate hypothesis read-only before proposing changes.").strip()],
        escalation_guidance=(escalation_guidance or "Escalate to the owning service team when root cause remains unverified.").strip(),
    )
    registry.register(new_pb)

    # Clone incident in memory with the newly registered failure domain to demonstrate instant routing.
    base_inc = dict(result.get("normalized_signal") or {})
    ctx = dict(base_inc.get("context") or {})
    ctx["failure_domain"] = clean_id
    base_inc["context"] = ctx

    deps = build_default_dependencies()
    injected_deps = deps.__class__(
        adapter_factory=deps.adapter_factory,
        tool_policy_factory=deps.tool_policy_factory,
        playbook_registry=registry,
        event_bus=deps.event_bus,
    )

    rerun = run_investigation(
        raw_incident=base_inc,
        preloaded_evidence=result.get("evidence_records") or [],
        preloaded_source_summary=result.get("source_summary") or {},
        deterministic_mode=deterministic_mode,
        dependencies=injected_deps,
    )
    return {
        "before_playbook": str(result.get("playbook_used") or "generic_fallback"),
        "after_playbook": str(rerun.get("playbook_used") or "generic_fallback"),
        "registered_playbook": new_pb.model_dump(mode="json"),
        "rerun_result": rerun,
        "actions_executed": (rerun.get("final_report") or {}).get("safety", {}).get("actions_executed", []),
    }


def build_manager_brief_data(
    result: dict[str, Any],
    *,
    approval_status: str = "pending",
) -> dict[str, Any]:
    """Derive a 20-second executive Engineering Manager brief from the same immutable package."""
    pkg = result.get("approval_package") or {}
    cls = result.get("classification") or {}
    diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    impact = pkg.get("impact_assessment") or {}
    blast = result.get("blast_radius") or pkg.get("blast_radius") or {}
    recs = result.get("recommendations") or []
    signal_meta = result.get("normalized_signal") or {}
    ctx = signal_meta.get("context") or {}

    risk_order = {"low": 1, "medium": 2, "high": 3}
    top_risk = "low"
    for r in recs:
        rl = str(r.get("risk") or "low").lower()
        if risk_order.get(rl, 0) > risk_order.get(top_risk, 0):
            top_risk = rl

    featured_rec = next((r for r in recs if r.get("target_file") or r.get("proposed_patch")), recs[0] if recs else None)
    downstream = [str(c) for c in (blast.get("downstream_components") or []) if str(c).strip()]
    conf_score = conf.get("score")
    conf_text = f"{conf_score:.2f} ({conf.get('level', 'low')})" if isinstance(conf_score, (int, float)) else "Unset (stopped early)"

    if cls.get("label") == "likely_false_alarm":
        exec_decision = "Safe to close after confirming monitoring threshold."
    elif cls.get("label") == "needs_human_review":
        exec_decision = "Hold changes — conflicting signals require owner reconciliation."
    elif diag.get("status") == "insufficient_evidence":
        exec_decision = "Hold changes — request missing telemetry before approving any fix."
    elif top_risk == "high":
        exec_decision = "Escalate for peer review — proposed rollback/change carries high risk."
    else:
        exec_decision = "Ready for manual staging check and human approval decision."

    return {
        "incident_id": str(signal_meta.get("incident_id") or "incident"),
        "component": str(impact.get("affected_component") or ctx.get("component") or "unknown"),
        "environment": str(impact.get("environment") or ctx.get("environment") or "unknown"),
        "severity": str(impact.get("severity") or cls.get("severity") or "unassessed"),
        "business_impact": str(ctx.get("business_impact") or "Not specified in alert bundle"),
        "downstream_count": len(downstream),
        "downstream_preview": ", ".join(downstream[:4]) or "None traced",
        "confidence_text": conf_text,
        "highest_risk": top_risk,
        "proposed_target": str((featured_rec or {}).get("target_file") or "No target file identified yet"),
        "recommended_action": str((featured_rec or {}).get("title") or "No change proposed"),
        "rollback_summary": str((featured_rec or {}).get("rollback_considerations") or "Not applicable — zero mutations."),
        "exec_decision": exec_decision,
        "approval_status": approval_status,
        "actions_executed": 0,
    }
