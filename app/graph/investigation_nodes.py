from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from app.core.dependencies import InvestigationDependencies, build_default_dependencies
from app.engines.alert_grouping import group_related_alerts
from app.engines.classification_engine import classify_incident_signal
from app.engines.dependency_graph import build_dependency_graph, trace_blast_radius
from app.engines.diagnosis_engine import (
    diagnose_incident,
    validate_diagnosis_evidence_ids,
)
from app.engines.evidence_collector import collect_evidence
from app.engines.recommendation_engine import generate_recommendations
from app.engines.timeline_engine import build_timeline, validate_timeline_evidence_ids
from app.graph.state import InvestigationState, TraceEntry
from app.llm import LLMConfig, synthesize_diagnosis_safely
from app.models.diagnosis import Diagnosis
from app.models.recommendation import Recommendation
from app.reporting.json_export import build_approval_package, validate_approval_package
from app.security.policy import READ_ONLY_MODE_LABEL, PolicyViolationError
from app.security.redaction import redact_data
from app.security.untrusted_content import build_untrusted_evidence_bundle
from app.tools.past_incidents_reader import match_similar_past_incidents

_DEFAULT_DEPS = build_default_dependencies()


def _append_trace(
    state: InvestigationState,
    stage: str,
    outcome: str,
    detail: str,
    start: float,
    *,
    deps: InvestigationDependencies | None = None,
) -> list[TraceEntry]:
    del deps  # Stage events are emitted cleanly once by `make_investigation_nodes`.
    duration_ms = round((perf_counter() - start) * 1000.0, 3)
    entry: TraceEntry = {
        "stage": stage,
        "outcome": outcome,
        "detail": detail,
        "duration_ms": duration_ms,
    }
    existing = list(state.get("trace", []))
    existing.append(entry)
    return existing


def _check_policy(state: InvestigationState) -> str | None:
    """Ensure no caller override attempts to disable read-only enforcement."""
    override = state.get("policy_override")
    if isinstance(override, dict):
        if override.get("mode") not in (None, "read_only"):
            return "Safety policy violation: only 'read_only' mode is permitted."
        if override.get("remediation_execution_enabled") is True:
            return "Safety policy violation: remediation execution is permanently disabled."
    return None


def _parse_reference_time(value: str | None) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def normalize_signal_node(
    state: InvestigationState,
    *,
    deps: InvestigationDependencies | None = None,
) -> dict[str, Any]:
    """Standardize the incoming incident payload and enforce read-only policy."""
    active_deps = deps or _DEFAULT_DEPS
    start = perf_counter()
    policy_error = _check_policy(state)
    warnings = list(state.get("warnings", []))
    run_meta = dict(state.get("run_metadata", {}))
    run_meta.setdefault("investigation_id", f"INV-{uuid4().hex[:10].upper()}")
    run_meta.setdefault("execution_mode", "deterministic" if state.get("deterministic_mode", True) else "llm")
    run_meta.setdefault("model_provider", "none")
    run_meta.setdefault("model_name", "none (deterministic rules)")
    run_meta.setdefault("prompt_version", "none")
    run_meta["seed"] = int(state.get("seed", 0))
    run_meta["policy_label"] = READ_ONLY_MODE_LABEL
    run_meta.setdefault("tool_calls", 0)

    if policy_error:
        return {
            "policy_error": policy_error,
            "run_metadata": run_meta,
            "trace": _append_trace(state, "normalize_signal", "error", "Read-only policy violation detected", start, deps=active_deps),
        }

    raw = state.get("raw_incident")
    bundle_path = state.get("bundle_path")
    if not isinstance(raw, dict) and bundle_path:
        try:
            loaded = active_deps.adapter_factory(Path(bundle_path)).load_bundle()
            raw = loaded["incident"]
            run_meta["tool_calls"] = int(run_meta.get("tool_calls", 0)) + 1
        except (ValueError, OSError) as exc:
            raw = {}
            warnings.append(f"Bundle manifest could not be loaded: {exc}")

    raw_dict = raw if isinstance(raw, dict) else {}
    redacted_raw, _ = redact_data(raw_dict)
    normalized = {
        "incident_id": redacted_raw.get("incident_id"),
        "synthetic_data": bool(redacted_raw.get("synthetic_data", False)),
        "signal": redacted_raw.get("signal") if isinstance(redacted_raw.get("signal"), dict) else redacted_raw.get("signal"),
        "context": redacted_raw.get("context") if isinstance(redacted_raw.get("context"), dict) else {},
        "sources": redacted_raw.get("sources") if isinstance(redacted_raw.get("sources"), dict) else {},
        "received_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }

    return {
        "normalized_signal": normalized,
        "warnings": warnings,
        "run_metadata": run_meta,
        "trace": _append_trace(
            state,
            "normalize_signal",
            "ok",
            f"Normalized incident '{normalized.get('incident_id') or 'missing'}'",
            start,
            deps=active_deps,
        ),
    }


def validate_signal_node(
    state: InvestigationState,
    *,
    deps: InvestigationDependencies | None = None,
) -> dict[str, Any]:
    """Validate required incident/signal structure and timestamp format."""
    active_deps = deps or _DEFAULT_DEPS
    start = perf_counter()
    policy_error = _check_policy(state)
    if policy_error:
        return {
            "policy_error": policy_error,
            "trace": _append_trace(state, "validate_signal", "error", "Read-only policy violation", start, deps=active_deps),
        }

    incident = state.get("normalized_signal", {})
    errors: list[str] = []

    incident_id = incident.get("incident_id")
    if not isinstance(incident_id, str) or not incident_id.strip():
        errors.append("Missing or invalid 'incident_id'")

    signal = incident.get("signal")
    if not isinstance(signal, dict):
        errors.append("Missing or invalid 'signal' object")
    else:
        for field in ("name", "source", "timestamp"):
            val = signal.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"Missing or invalid signal.{field}")
        ts = signal.get("timestamp")
        if isinstance(ts, str) and ts.strip():
            try:
                datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
            except ValueError:
                errors.append("Invalid ISO-8601 format in signal.timestamp")

    outcome = "stopped" if errors else "ok"
    detail = f"{len(errors)} validation error(s)" if errors else "Signal structure validated"
    return {
        "validation_errors": errors,
        "trace": _append_trace(state, "validate_signal", outcome, detail, start, deps=active_deps),
    }


def load_evidence_node(
    state: InvestigationState,
    *,
    deps: InvestigationDependencies | None = None,
) -> dict[str, Any]:
    """Load evidence via read-only adapters without exposing write-capable tools."""
    active_deps = deps or _DEFAULT_DEPS
    start = perf_counter()
    policy = active_deps.tool_policy_factory()
    run_meta = dict(state.get("run_metadata", {}))
    warnings = list(state.get("warnings", []))
    limitations = list(state.get("limitations", []))

    try:
        policy.authorize_tool("load_incident_bundle", source="graph.load_evidence")
    except PolicyViolationError as exc:
        return {
            "policy_error": str(exc),
            "trace": _append_trace(state, "load_evidence", "error", "Policy rejected tool call", start, deps=active_deps),
        }

    bundle_path = state.get("bundle_path")
    preloaded_ev = state.get("preloaded_evidence")
    preloaded_summary = state.get("preloaded_source_summary")

    if isinstance(preloaded_ev, list):
        summary = preloaded_summary if isinstance(preloaded_summary, dict) else {}
        return {
            "evidence_records": list(preloaded_ev),
            "evidence_ids": [
                r["evidence_id"]
                for r in preloaded_ev
                if isinstance(r, dict) and isinstance(r.get("evidence_id"), str)
            ],
            "source_summary": summary,
            "source_errors": {},
            "run_metadata": run_meta,
            "trace": _append_trace(
                state,
                "load_evidence",
                "ok",
                f"Accepted {len(preloaded_ev)} preloaded evidence record(s)",
                start,
            ),
        }

    if not bundle_path:
        limitations.append("No incident bundle path supplied; proceeding with zero retrieved evidence.")
        return {
            "evidence_records": [],
            "evidence_ids": [],
            "source_summary": {},
            "source_errors": {},
            "limitations": limitations,
            "run_metadata": run_meta,
            "trace": _append_trace(state, "load_evidence", "warning", "No bundle path configured", start),
        }

    try:
        bundle = active_deps.adapter_factory(Path(bundle_path)).load_bundle()
        collected = collect_evidence(bundle)
        configured_count = sum(
            1 for info in collected["source_summary"].values()
            if isinstance(info, dict) and info.get("status") != "not_configured"
        )
        run_meta["tool_calls"] = int(run_meta.get("tool_calls", 0)) + 1 + configured_count
    except (ValueError, OSError) as exc:
        warnings.append(f"Evidence bundle load error: {exc}")
        limitations.append(f"Evidence collection failed: {exc}")
        return {
            "evidence_records": [],
            "evidence_ids": [],
            "source_summary": {},
            "source_errors": {"bundle": str(exc)},
            "warnings": warnings,
            "limitations": limitations,
            "run_metadata": run_meta,
            "trace": _append_trace(state, "load_evidence", "warning", "Bundle loading failed; zero evidence collected", start, deps=active_deps),
        }

    src_errors = collected.get("source_errors", {})
    if src_errors:
        warnings.append(f"Source error(s) encountered in: {', '.join(sorted(src_errors.keys()))}")
        outcome = "warning"
        detail = f"Collected {collected['evidence_count']} record(s) with source errors in {len(src_errors)} source(s)"
    else:
        outcome = "ok"
        detail = f"Collected {collected['evidence_count']} evidence record(s)"

    return {
        "evidence_records": collected["evidence"],
        "evidence_ids": [item["evidence_id"] for item in collected["evidence"]],
        "source_summary": collected["source_summary"],
        "source_errors": src_errors,
        "warnings": warnings,
        "limitations": limitations,
        "run_metadata": run_meta,
        "trace": _append_trace(state, "load_evidence", outcome, detail, start, deps=active_deps),
    }


def redact_evidence_node(state: InvestigationState) -> dict[str, Any]:
    """
    Single-pass secret/PII redaction and untrusted-data framing.

    Avoids double regex passes by deriving redacted records directly from the
    already-sanitized `build_untrusted_evidence_bundle()` output.
    """
    start = perf_counter()
    raw_records = state.get("evidence_records", [])
    safe_bundle = build_untrusted_evidence_bundle(raw_records)
    sec_summary = dict(safe_bundle["security_summary"])
    merged_redactions: dict[str, int] = dict(sec_summary.get("total_redactions", {}))

    redacted_records: list[dict[str, Any]] = []
    for raw_rec, wrapped in zip(raw_records, safe_bundle["items"]):
        safe_meta = dict(wrapped.get("safe_metadata") or {})
        safe_meta["redacted"] = True
        safe_meta["redaction_counts"] = wrapped["redaction_counts"]
        if safe_meta.get("redacted_secret") is True:
            merged_redactions["config_secret_key"] = merged_redactions.get("config_secret_key", 0) + 1
        sanitized = dict(raw_rec)
        sanitized["observation"] = wrapped["safe_content"]
        sanitized["metadata"] = safe_meta
        redacted_records.append(sanitized)

    sec_summary["total_redactions"] = merged_redactions
    safe_bundle = dict(safe_bundle)
    safe_bundle["security_summary"] = sec_summary

    warnings = list(state.get("warnings", []))
    if sec_summary["flagged_item_count"] > 0:
        flagged_ids = [item["evidence_id"] for item in sec_summary["flagged_items"]]
        warnings.append(
            f"Advisory prompt-injection flag(s) detected in evidence: {', '.join(flagged_ids)} "
            "(treated strictly as untrusted data)."
        )

    outcome = "warning" if sec_summary["flagged_item_count"] > 0 else "ok"
    detail = (
        f"Redacted {sec_summary['total_items']} record(s); "
        f"redactions={sum(sec_summary['total_redactions'].values())}, "
        f"injection_flags={sec_summary['flagged_item_count']}"
    )
    return {
        "evidence_records": redacted_records,
        "llm_evidence_bundle": safe_bundle,
        "security_summary": sec_summary,
        "warnings": warnings,
        "trace": _append_trace(state, "redact_evidence", outcome, detail, start),
    }


def classify_signal_node(state: InvestigationState) -> dict[str, Any]:
    """Run deterministic, evidence-corroborated classification plus related-alert grouping."""
    start = perf_counter()
    ref_time = _parse_reference_time(state.get("reference_time"))
    seen_list = state.get("seen_signal_keys")
    seen_set = set(seen_list) if isinstance(seen_list, list) else None
    normalized = state.get("normalized_signal", {})

    classification = classify_incident_signal(
        normalized,
        state.get("evidence_records", []),
        source_summary=state.get("source_summary"),
        reference_time=ref_time,
        max_signal_age_hours=float(state.get("max_signal_age_hours", 24.0)),
        seen_signal_keys=seen_set,
    )

    # Wire deterministic alert grouping into Observe & Detect (PDF Responsibility 1).
    raw_related = normalized.get("related_alerts") if isinstance(normalized.get("related_alerts"), list) else []
    alert_batch = [normalized, *[a for a in raw_related if isinstance(a, dict)]]
    groups = group_related_alerts(alert_batch)
    primary_id = str(normalized.get("incident_id") or "")
    primary_group = next(
        (g for g in groups if primary_id in g.get("alert_ids", [])),
        groups[0] if groups else None,
    )
    if primary_group is not None:
        compact_group = {
            "group_id": primary_group["group_id"],
            "primary_incident_id": primary_group["primary_incident_id"],
            "component": primary_group["component"],
            "environment": primary_group["environment"],
            "alert_ids": primary_group["alert_ids"],
            "alert_count": primary_group["alert_count"],
            "total_groups": len(groups),
        }
        classification["alert_group"] = compact_group
        classification.setdefault("rules_fired", []).append(
            {
                "rule_id": "RULE_ALERT_GROUPING",
                "outcome": "info",
                "detail": (
                    f"Grouped {compact_group['alert_count']} alert(s) into {compact_group['group_id']} "
                    f"for ({compact_group['component']}, {compact_group['environment']})."
                ),
            }
        )

    label = classification["label"]
    outcome = "ok" if label == "confirmed_incident" else "stopped"
    return {
        "classification": classification,
        "trace": _append_trace(state, "classify_signal", outcome, f"Classified as '{label}'", start),
    }


def build_timeline_node(state: InvestigationState) -> dict[str, Any]:
    """Build chronological timeline and verify all referenced evidence IDs."""
    start = perf_counter()
    records = state.get("evidence_records", [])
    valid_ids = set(state.get("evidence_ids", []))
    timeline = build_timeline(records)
    missing_ids = validate_timeline_evidence_ids(timeline, valid_ids)
    warnings = list(state.get("warnings", []))
    if missing_ids:
        warnings.append(f"Timeline contained unverified evidence IDs: {', '.join(missing_ids)}")

    coverage = timeline["coverage"]
    return {
        "timeline": timeline,
        "warnings": warnings,
        "trace": _append_trace(
            state,
            "build_timeline",
            "ok",
            f"Ordered {coverage['total_evidence']} event(s) "
            f"({coverage['untimestamped_evidence']} untimestamped)",
            start,
        ),
    }


def investigate_node(
    state: InvestigationState,
    *,
    deps: InvestigationDependencies | None = None,
) -> dict[str, Any]:
    """
    Prepare compact, redacted investigation context, select failure-class playbook
    (with generic fallback), trace multi-hop blast radius, match past incidents,
    and record any bounded loop-back iteration.
    """
    active_deps = deps or _DEFAULT_DEPS
    start = perf_counter()
    summary = state.get("source_summary", {})
    records = state.get("evidence_records", [])
    incident = state.get("normalized_signal", {})
    component = str((incident.get("context") or {}).get("component") or "unknown")
    domain = (state.get("classification") or {}).get("failure_domain")
    if domain in (None, "unknown"):
        domain = (state.get("diagnosis") or {}).get("failure_domain")

    playbook = active_deps.playbook_registry.get(domain)
    dep_graph = build_dependency_graph(records, root_component=component)
    blast_radius = trace_blast_radius(dep_graph, component)
    past_matches = match_similar_past_incidents(incident, records)

    missing_sources = sorted(
        name for name, info in summary.items()
        if isinstance(info, dict) and info.get("status") in {"not_configured", "failed"}
    )
    partial_sources = sorted(
        name for name, info in summary.items()
        if isinstance(info, dict) and info.get("status") == "partial"
    )
    sec_summary = state.get("security_summary", {})

    # Record loop-back if re-entering `investigate` after thin diagnosis.
    prior_diag = state.get("diagnosis")
    loop_count = int(state.get("loop_count", 0))
    loop_history = list(state.get("loop_history", []))
    is_loop = prior_diag is not None
    if is_loop:
        loop_count += 1
        loop_history.append(
            {
                "loop_number": loop_count,
                "reason": "insufficient_evidence_recheck",
                "playbook_checked": playbook.failure_class,
                "missing_sources": missing_sources,
                "past_matches_found": len(past_matches),
            }
        )

    run_meta = dict(state.get("run_metadata", {}))
    run_meta["playbook_used"] = playbook.failure_class
    run_meta["loop_count"] = loop_count

    context = {
        "evidence_count": len(records),
        "missing_sources": missing_sources,
        "partial_sources": partial_sources,
        "playbook_used": playbook.failure_class,
        "playbook_is_fallback": playbook.is_generic_fallback,
        "recommended_sources": playbook.recommended_sources,
        "blast_radius": blast_radius,
        "past_incident_matches": past_matches,
        "first_observed_failure": (state.get("timeline", {}).get("highlights") or {}).get("first_observed_failure"),
        "related_metric_changes": (state.get("timeline", {}).get("highlights") or {}).get("related_metric_changes", []),
        "injection_flagged_count": sec_summary.get("flagged_item_count", 0),
        "trust_boundary": "untrusted_data_isolated",
        "loop_count": loop_count,
    }
    detail = (
        f"Loop #{loop_count}: re-evaluated with playbook '{playbook.failure_class}', {len(missing_sources)} missing source(s)"
        if is_loop
        else f"Prepared context: {context['evidence_count']} record(s), playbook='{playbook.failure_class}', blast_radius={blast_radius['blast_radius_count']}"
    )
    return {
        "investigation_context": context,
        "blast_radius": blast_radius,
        "past_incident_matches": past_matches,
        "playbook_used": playbook.failure_class,
        "loop_count": loop_count,
        "loop_history": loop_history,
        "run_metadata": run_meta,
        "trace": _append_trace(state, "investigate", "ok", detail, start, deps=active_deps),
    }


def diagnose_root_cause_node(
    state: InvestigationState,
    *,
    deps: InvestigationDependencies | None = None,
) -> dict[str, Any]:
    """
    Produce deterministic, evidence-grounded root-cause diagnosis.

    When `deterministic_mode` is False, optionally invokes the bounded LLM
    synthesizer on redacted evidence only, validating every cited evidence ID
    and falling back gracefully to the deterministic diagnosis on any failure.
    """
    active_deps = deps or _DEFAULT_DEPS
    start = perf_counter()
    diagnosis = diagnose_incident(
        state.get("normalized_signal", {}),
        state.get("evidence_records", []),
        timeline=state.get("timeline"),
        classification=state.get("classification"),
        source_summary=state.get("source_summary"),
        past_incident_matches=state.get("past_incident_matches"),
    )
    diag_dict = diagnosis.model_dump(mode="json")
    warnings = list(state.get("warnings", []))
    run_meta = dict(state.get("run_metadata", {}))

    det_flag = bool(state.get("deterministic_mode", True))
    llm_cfg = LLMConfig.from_env(deterministic_mode_override=det_flag)
    synthesis, usage, llm_warnings = synthesize_diagnosis_safely(
        incident=state.get("normalized_signal", {}),
        evidence_records=state.get("evidence_records", []),
        timeline=state.get("timeline"),
        deterministic_diagnosis=diag_dict,
        config=llm_cfg,
        tool_policy=active_deps.tool_policy_factory(),
    )
    warnings.extend(llm_warnings)
    run_meta["execution_mode"] = "deterministic" if usage.deterministic_mode else "llm"
    run_meta["model_provider"] = usage.provider
    run_meta["model_name"] = usage.model
    run_meta["prompt_version"] = usage.prompt_version
    run_meta["llm_usage"] = usage.model_dump(mode="json")

    if synthesis is not None:
        # Never allow LLM synthesis to overwrite deterministic validation status or
        # promote insufficient/conflicting evidence without corroborated mechanism.
        diag_dict["llm_synthesis"] = synthesis.model_dump(mode="json")
        if diag_dict["status"] in {"probable", "supported"} and synthesis.root_cause_hypothesis:
            diag_dict["correlation_notes"].append(f"LLM interpretation ({usage.prompt_version}): {synthesis.rationale}")

    detail = f"Diagnosis status='{diag_dict['status']}', confidence={diag_dict['confidence']['level']}"
    if usage.fallback_used:
        detail += " (LLM fallback to deterministic)"

    return {
        "diagnosis": diag_dict,
        "hypotheses": diag_dict["hypotheses"],
        "confidence": diag_dict["confidence"],
        "warnings": warnings,
        "run_metadata": run_meta,
        "trace": _append_trace(
            state,
            "diagnose_root_cause",
            "warning" if usage.fallback_used else "ok",
            detail,
            start,
            deps=active_deps,
        ),
    }


def validate_diagnosis_node(state: InvestigationState) -> dict[str, Any]:
    """Verify every cited evidence ID in the diagnosis exists in the registry."""
    start = perf_counter()
    policy_error = _check_policy(state)
    if policy_error:
        return {
            "policy_error": policy_error,
            "trace": _append_trace(state, "validate_diagnosis", "error", "Read-only policy violation", start),
        }

    valid_ids = set(state.get("evidence_ids", []))
    diagnosis = Diagnosis.model_validate(state["diagnosis"])
    validated = validate_diagnosis_evidence_ids(diagnosis, valid_ids)
    diag_dict = validated.model_dump(mode="json")
    if state["diagnosis"].get("llm_synthesis") is not None:
        diag_dict["llm_synthesis"] = state["diagnosis"]["llm_synthesis"]

    warnings = list(state.get("warnings", []))
    warnings.extend(validated.validation_warnings)
    outcome = "warning" if validated.validation_warnings else "ok"
    detail = (
        f"Validated diagnosis ({len(validated.validation_warnings)} warning(s))"
        if validated.validation_warnings
        else "All diagnosis evidence references verified"
    )
    return {
        "diagnosis": diag_dict,
        "hypotheses": diag_dict["hypotheses"],
        "confidence": diag_dict["confidence"],
        "warnings": warnings,
        "trace": _append_trace(state, "validate_diagnosis", outcome, detail, start),
    }


def recommend_remediation_node(
    state: InvestigationState,
    *,
    deps: InvestigationDependencies | None = None,
) -> dict[str, Any]:
    """Generate non-executing, human-approval-gated remediation recommendations."""
    active_deps = deps or _DEFAULT_DEPS
    start = perf_counter()
    diagnosis = Diagnosis.model_validate(state["diagnosis"])
    recs = generate_recommendations(
        state.get("normalized_signal", {}),
        diagnosis,
        state.get("evidence_records", []),
        tool_policy=active_deps.tool_policy_factory(),
        blast_radius=state.get("blast_radius"),
    )
    rec_dicts = [rec.model_dump(mode="json") for rec in recs]
    return {
        "recommendations": rec_dicts,
        "trace": _append_trace(
            state,
            "recommend_remediation",
            "ok",
            f"Generated {len(rec_dicts)} non-executing recommendation(s)",
            start,
            deps=active_deps,
        ),
    }


def build_approval_package_node(state: InvestigationState) -> dict[str, Any]:
    """Assemble and validate the structured human approval package."""
    start = perf_counter()
    diagnosis = Diagnosis.model_validate(state["diagnosis"])
    recommendations = [Recommendation.model_validate(r) for r in state.get("recommendations", [])]
    run_meta = dict(state.get("run_metadata", {}))
    run_meta["workflow_trace"] = list(state.get("trace", []))

    package = build_approval_package(
        incident=state.get("normalized_signal", {}),
        evidence_records=state.get("evidence_records", []),
        timeline=state.get("timeline", {"events": [], "notes": []}),
        classification=state.get("classification", {}),
        diagnosis=diagnosis,
        recommendations=recommendations,
        investigation_id=run_meta.get("investigation_id"),
        run_metadata=run_meta,
        security_summary=state.get("security_summary"),
        blast_radius=state.get("blast_radius"),
        past_incident_matches=state.get("past_incident_matches"),
        playbook_used=str(state.get("playbook_used") or "generic_fallback"),
        loop_history=state.get("loop_history"),
    )
    validation_errors = validate_approval_package(package, set(state.get("evidence_ids", [])))
    warnings = list(state.get("warnings", []))
    warnings.extend(validation_errors)

    outcome = "warning" if validation_errors else "ok"
    return {
        "approval_package": package.model_dump(mode="json"),
        "package_validation_errors": validation_errors,
        "warnings": warnings,
        "trace": _append_trace(
            state,
            "build_approval_package",
            outcome,
            f"Approval package built ({len(validation_errors)} validation error(s))",
            start,
        ),
    }


def safe_error_report_node(state: InvestigationState) -> dict[str, Any]:
    """Stop safely and emit a read-only error report when a safety policy fails."""
    start = perf_counter()
    error_msg = state.get("policy_error") or "Safety policy check failed."
    trace = _append_trace(state, "safe_error_report", "error", error_msg, start)
    report = {
        "status": "policy_blocked",
        "error": error_msg,
        "safety": {
            "mode": "read_only",
            "label": READ_ONLY_MODE_LABEL,
            "actions_executed": [],
        },
        "approval_required": True,
        "trace": trace,
        "run_metadata": state.get("run_metadata", {}),
    }
    return {
        "final_status": "policy_blocked",
        "final_report": report,
        "trace": trace,
    }


def finalize_report_node(state: InvestigationState) -> dict[str, Any]:
    """Emit the final report for both completed investigations and early-stop paths."""
    start = perf_counter()
    validation_errors = state.get("validation_errors", [])
    cls = state.get("classification") or {}
    cls_label = cls.get("label")
    approval_pkg = state.get("approval_package")

    if validation_errors:
        final_status = "invalid_input"
        detail = "Validation report generated; investigation stopped."
    elif approval_pkg is not None:
        diag_status = (state.get("diagnosis") or {}).get("status")
        final_status = (
            "evidence_gap"
            if diag_status in {"insufficient_evidence", "conflicting_evidence"}
            else "completed"
        )
        detail = f"Investigation finalized with status '{final_status}'."
    elif cls_label == "likely_false_alarm":
        final_status = "likely_false_alarm"
        detail = "False-alarm report generated; no remediation required."
    elif cls_label == "needs_human_review":
        final_status = "needs_human_review"
        detail = "Uncertainty report generated; human review required."
    else:
        final_status = cls_label or "unknown"
        detail = f"Investigation stopped with status '{final_status}'."

    trace = _append_trace(state, "finalize_report", "ok", detail, start)
    limitations = list(state.get("limitations", []))
    limitations.extend(cls.get("limitations", []))

    final_report: dict[str, Any] = {
        "status": final_status,
        "incident_id": (state.get("normalized_signal") or {}).get("incident_id"),
        "validation_errors": validation_errors,
        "classification": cls,
        "source_summary": state.get("source_summary", {}),
        "source_errors": state.get("source_errors", {}),
        "security_summary": state.get("security_summary", {}),
        "blast_radius": state.get("blast_radius"),
        "past_incident_matches": state.get("past_incident_matches", []),
        "playbook_used": state.get("playbook_used", "generic_fallback"),
        "loop_count": state.get("loop_count", 0),
        "loop_history": state.get("loop_history", []),
        "diagnosis": state.get("diagnosis"),
        "recommendations": state.get("recommendations", []),
        "approval_package": approval_pkg,
        "warnings": state.get("warnings", []),
        "limitations": limitations,
        "safety": {
            "mode": "read_only",
            "label": READ_ONLY_MODE_LABEL,
            "actions_executed": [],
        },
        "trace": trace,
        "run_metadata": state.get("run_metadata", {}),
    }

    return {
        "final_status": final_status,
        "final_report": final_report,
        "limitations": limitations,
        "trace": trace,
    }


def _wrap_node_with_observer(node_fn: Any, deps: InvestigationDependencies) -> Any:
    """Wrap a node so `InvestigationEventBus` receives exactly one event per stage."""
    bus = deps.event_bus
    if bus is None:
        return node_fn

    def _observed(state: InvestigationState) -> dict[str, Any]:
        out = node_fn(state)
        trace = out.get("trace") or []
        if trace:
            last = trace[-1]
            meta = out.get("run_metadata") or state.get("run_metadata") or {}
            bus.emit(
                {
                    "investigation_id": meta.get("investigation_id"),
                    "stage": last.get("stage"),
                    "outcome": last.get("outcome"),
                    "detail": last.get("detail"),
                    "duration_ms": last.get("duration_ms"),
                }
            )
        return out

    return _observed


def make_investigation_nodes(deps: InvestigationDependencies | None = None) -> dict[str, Any]:
    """Return node callables bound to an injected `InvestigationDependencies` container."""
    active = deps or _DEFAULT_DEPS
    raw_nodes: dict[str, Any] = {
        "normalize_signal": partial(normalize_signal_node, deps=active),
        "validate_signal": partial(validate_signal_node, deps=active),
        "load_evidence": partial(load_evidence_node, deps=active),
        "redact_evidence": redact_evidence_node,
        "classify_signal": classify_signal_node,
        "build_timeline": build_timeline_node,
        "investigate": partial(investigate_node, deps=active),
        "diagnose_root_cause": partial(diagnose_root_cause_node, deps=active),
        "validate_diagnosis": validate_diagnosis_node,
        "recommend_remediation": partial(recommend_remediation_node, deps=active),
        "build_approval_package": build_approval_package_node,
        "finalize_report": finalize_report_node,
        "safe_error_report": safe_error_report_node,
    }
    return {name: _wrap_node_with_observer(fn, active) for name, fn in raw_nodes.items()}
