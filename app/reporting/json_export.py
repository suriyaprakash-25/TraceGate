import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.models.diagnosis import Diagnosis
from app.models.recommendation import Recommendation
from app.models.report import ApprovalInfo, ApprovalPackage, ImpactAssessment, SafetyInfo
from app.security.policy import READ_ONLY_MODE_LABEL
from app.security.redaction import redact_data

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def validate_safe_filename(filename: str, expected_suffix: str | None = None) -> str:
    """Validate a single filename segment to prevent path traversal or escapes."""
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Output filename must be a non-empty string")
    if filename != filename.strip():
        raise ValueError("Output filename must not have leading or trailing whitespace")
    if "/" in filename or "\\" in filename or "\x00" in filename:
        raise ValueError(f"Output filename contains forbidden path separators: {filename}")
    if filename in {".", ".."} or ".." in filename:
        raise ValueError(f"Output filename must not contain traversal segments: {filename}")
    if not _SAFE_SEGMENT_RE.match(filename):
        raise ValueError(f"Output filename contains unsupported characters: {filename}")
    if expected_suffix and not filename.lower().endswith(expected_suffix.lower()):
        raise ValueError(f"Output filename must end with '{expected_suffix}': {filename}")
    return filename


def resolve_safe_output_path(output_dir: str | Path, filename: str, expected_suffix: str) -> Path:
    """Resolve `output_dir / filename` safely and reject escapes outside `output_dir`."""
    safe_name = validate_safe_filename(filename, expected_suffix=expected_suffix)
    base_dir = Path(output_dir).resolve()
    base_dir.mkdir(parents=True, exist_ok=True)
    target = (base_dir / safe_name).resolve()
    if not target.is_relative_to(base_dir):
        raise ValueError(f"Resolved output path escapes output directory: {filename}")
    if target.parent != base_dir:
        raise ValueError(f"Output file must stay directly inside output directory: {filename}")
    return target


def _safe_id_set(evidence_records: list[dict[str, Any]]) -> set[str]:
    return {
        rec["evidence_id"]
        for rec in evidence_records
        if isinstance(rec, dict) and isinstance(rec.get("evidence_id"), str)
    }


def _dedupe_strs(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def build_approval_package(
    *,
    incident: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    timeline: dict[str, Any],
    classification: dict[str, Any],
    diagnosis: Diagnosis,
    recommendations: list[Recommendation],
    investigation_id: str | None = None,
    generated_at: str | None = None,
    run_metadata: dict[str, Any] | None = None,
    security_summary: dict[str, Any] | None = None,
    blast_radius: dict[str, Any] | None = None,
    past_incident_matches: list[dict[str, Any]] | None = None,
    playbook_used: str = "generic_fallback",
    loop_history: list[dict[str, Any]] | None = None,
) -> ApprovalPackage:
    """Assemble a redacted, validated, read-only `ApprovalPackage`."""
    context = incident.get("context") if isinstance(incident.get("context"), dict) else {}
    signal = incident.get("signal") if isinstance(incident.get("signal"), dict) else {}
    incident_id = str(incident.get("incident_id") or "UNKNOWN")
    inv_id = investigation_id or f"INV-{incident_id}-{uuid4().hex[:8].upper()}"
    gen_at = generated_at or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    # Defensively redact all evidence records before embedding in any export.
    redacted_records, _ = redact_data(evidence_records)
    record_by_id = {
        rec["evidence_id"]: rec
        for rec in redacted_records
        if isinstance(rec, dict) and isinstance(rec.get("evidence_id"), str)
    }
    valid_ids = set(record_by_id.keys())

    # Combine supporting/contradicting evidence IDs from classification + diagnosis.
    sup_ids = _dedupe_strs(
        [
            eid
            for eid in list(diagnosis.supporting_evidence_ids)
            + list(classification.get("supporting_evidence_ids", []))
            if eid in valid_ids
        ]
    )
    con_ids = _dedupe_strs(
        [
            eid
            for eid in list(diagnosis.contradicting_evidence_ids)
            + list(classification.get("contradicting_evidence_ids", []))
            if eid in valid_ids
        ]
    )
    supporting_evidence = [record_by_id[eid] for eid in sup_ids]
    contradicting_evidence = [record_by_id[eid] for eid in con_ids]

    severity = str(classification.get("severity") or context.get("severity") or "unassessed")
    severity_basis = classification.get("severity_basis")
    if isinstance(severity_basis, str) and severity_basis.strip():
        impact_basis = severity_basis.strip()
    elif severity == "unassessed":
        impact_basis = "No severity or business-impact SLA metadata was supplied in the incident bundle."
    else:
        impact_basis = f"Severity '{severity}' was supplied in incident metadata."

    safe_blast_radius: dict[str, Any] | None = None
    downstream_summary = "not_assessed"
    if isinstance(blast_radius, dict) and blast_radius:
        safe_blast_radius, _ = redact_data(blast_radius)
        ds = [str(c) for c in (safe_blast_radius.get("downstream_components") or []) if isinstance(c, str) and c.strip()]
        if ds:
            downstream_summary = f"{len(ds)} downstream component(s): {', '.join(ds[:6])}" + (f" (+{len(ds) - 6} more)" if len(ds) > 6 else "")
        elif int(safe_blast_radius.get("edge_count", 0)) > 0:
            downstream_summary = "0 downstream components impacted (graph inspected)"

    impact = ImpactAssessment(
        severity=severity,
        basis=impact_basis,
        caveat=(
            "Impact estimate is limited to available bundle metadata; live SLA breach "
            "and downstream consumer counts are not independently verified."
        ),
        affected_component=str(context.get("component") or "unknown"),
        environment=str(context.get("environment") or "unknown"),
        downstream_impact=downstream_summary,
    )

    redacted_signal, _ = redact_data(signal)
    incident_summary = {
        "incident_id": incident_id,
        "component": impact.affected_component,
        "environment": impact.environment,
        "signal_name": redacted_signal.get("name"),
        "signal_source": redacted_signal.get("source"),
        "signal_timestamp": redacted_signal.get("timestamp"),
        "synthetic_data": bool(incident.get("synthetic_data", False)),
        "observed_summary": diagnosis.observed_summary,
    }

    safe_classification, _ = redact_data(classification)
    safe_timeline_events, _ = redact_data(timeline.get("events", []))
    safe_diagnosis = diagnosis.model_dump(mode="json")
    safe_diagnosis, _ = redact_data(safe_diagnosis)
    safe_recs, _ = redact_data([rec.model_dump(mode="json") for rec in recommendations])

    root_cause = {
        "status": safe_diagnosis["status"],
        "failure_domain": safe_diagnosis["failure_domain"],
        "observed_summary": safe_diagnosis["observed_summary"],
        "earliest_failure_evidence_id": safe_diagnosis["earliest_failure_evidence_id"],
        "root_cause_hypothesis": safe_diagnosis["root_cause_hypothesis"],
        "selected_hypothesis_id": safe_diagnosis["selected_hypothesis_id"],
        "hypotheses": safe_diagnosis["hypotheses"],
        "causal_chain": safe_diagnosis["causal_chain"],
        "correlation_notes": safe_diagnosis["correlation_notes"],
        "evidence_to_confirm_or_disprove": safe_diagnosis["evidence_to_confirm_or_disprove"],
        "validation_warnings": safe_diagnosis["validation_warnings"],
    }

    limitations = _dedupe_strs(
        list(safe_classification.get("limitations", []))
        + list(timeline.get("notes", []))
        + list(safe_diagnosis.get("validation_warnings", []))
        + [
            "Read-only advisor: no code, configuration, or infrastructure changes are executed.",
            "Approval package requires human review before any manual action is taken.",
        ]
    )
    if incident.get("synthetic_data"):
        limitations.append("Scenario uses synthetic practice data — not live production telemetry.")

    metadata: dict[str, Any] = {
        "execution_mode": "deterministic",
        "model_provider": "none",
        "model_name": "none (deterministic rules)",
        "prompt_version": "none",
        "evidence_count": len(redacted_records),
        "synthetic_data": bool(incident.get("synthetic_data", False)),
        "policy_label": READ_ONLY_MODE_LABEL,
    }
    if isinstance(security_summary, dict):
        safe_sec, _ = redact_data(security_summary)
        metadata["security_summary"] = safe_sec
    if isinstance(run_metadata, dict):
        safe_extra, _ = redact_data(run_metadata)
        metadata.update(safe_extra)

    safe_past_matches, _ = redact_data(list(past_incident_matches or []))
    safe_loop_history, _ = redact_data(list(loop_history or []))

    return ApprovalPackage(
        schema_version="1.0",
        investigation_id=inv_id,
        incident_id=incident_id,
        generated_at=gen_at,
        incident_summary=incident_summary,
        classification=safe_classification,
        impact_assessment=impact,
        timeline=safe_timeline_events,
        root_cause=root_cause,
        confidence=safe_diagnosis["confidence"],
        supporting_evidence=supporting_evidence,
        contradicting_evidence=contradicting_evidence,
        missing_evidence=list(safe_diagnosis["missing_evidence"]),
        recommendations=safe_recs,
        blast_radius=safe_blast_radius,
        past_incident_matches=safe_past_matches,
        playbook_used=str(playbook_used or "generic_fallback"),
        loop_history=safe_loop_history,
        approval=ApprovalInfo(),
        safety=SafetyInfo(),
        limitations=limitations,
        run_metadata=metadata,
    )


def validate_approval_package(
    package: ApprovalPackage,
    valid_evidence_ids: set[str] | None = None,
) -> list[str]:
    """
    Validate safety invariants and evidence-ID resolution on an `ApprovalPackage`.

    Returns a list of validation error strings (empty list means valid).
    """
    errors: list[str] = []

    if package.safety.mode != "read_only":
        errors.append("Safety mode must be 'read_only'.")
    if package.safety.actions_executed:
        errors.append("Safety violation: actions_executed must be empty.")
    if package.approval.required is not True or package.approval.status != "pending":
        errors.append("Approval must remain required=True and status='pending' on export.")

    known_ids = (
        set(valid_evidence_ids)
        if valid_evidence_ids is not None
        else _safe_id_set(package.supporting_evidence + package.contradicting_evidence)
        | {
            eid
            for ev in package.timeline
            for eid in ev.get("evidence_ids", [])
            if isinstance(eid, str)
        }
    )

    for ev in package.supporting_evidence:
        eid = ev.get("evidence_id")
        if eid not in known_ids:
            errors.append(f"Unresolved supporting evidence ID: {eid}")

    for ev in package.contradicting_evidence:
        eid = ev.get("evidence_id")
        if eid not in known_ids:
            errors.append(f"Unresolved contradicting evidence ID: {eid}")

    for step in package.root_cause.get("causal_chain", []):
        for eid in step.get("evidence_ids", []):
            if eid not in known_ids:
                errors.append(f"Unresolved causal_chain evidence ID: {eid}")

    earliest = package.root_cause.get("earliest_failure_evidence_id")
    if earliest is not None and earliest not in known_ids:
        errors.append(f"Unresolved earliest_failure_evidence_id: {earliest}")

    for rec in package.recommendations:
        if rec.get("human_approval_required") is not True:
            errors.append(f"Recommendation {rec.get('recommendation_id')} missing human approval gate.")
        if rec.get("execution_status") != "not_executed":
            errors.append(f"Recommendation {rec.get('recommendation_id')} execution_status must be 'not_executed'.")
        if rec.get("applied") is not False:
            errors.append(f"Recommendation {rec.get('recommendation_id')} must have applied=False.")
        for eid in rec.get("supporting_evidence_ids", []):
            if eid not in known_ids:
                errors.append(
                    f"Unresolved evidence ID '{eid}' in recommendation {rec.get('recommendation_id')}"
                )

    return errors


def export_approval_package_json(
    package: ApprovalPackage,
    output_dir: str | Path,
    filename: str = "approval_package.json",
) -> Path:
    """Write `approval_package.json` safely inside `output_dir`."""
    target = resolve_safe_output_path(output_dir, filename, expected_suffix=".json")
    payload = json.dumps(package.model_dump(mode="json"), indent=2)
    target.write_text(payload + "\n", encoding="utf-8")
    return target
