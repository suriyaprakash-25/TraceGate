from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from app.engines.dependency_graph import build_dependency_graph, trace_blast_radius
from app.utils.constants import (
    DEFAULT_MAX_SIGNAL_AGE_HOURS,
    FAILED_RUN_STATUSES,
    FAILURE_LOG_LEVELS,
    FAILURE_METRIC_TOKENS,
    HEALTHY_RUN_STATUSES,
)
from app.utils.time_utils import parse_iso_datetime

ClassificationLabel = Literal[
    "confirmed_incident",
    "likely_false_alarm",
    "needs_human_review",
    "invalid_input",
]


def _build_signal_fingerprint(incident: dict[str, Any]) -> str:
    signal = incident.get("signal") if isinstance(incident.get("signal"), dict) else {}
    context = incident.get("context") if isinstance(incident.get("context"), dict) else {}
    return "|".join(
        [
            str(incident.get("incident_id", "")),
            str(signal.get("name", "")),
            str(signal.get("source", "")),
            str(signal.get("timestamp", "")),
            str(context.get("component", "")),
        ]
    )


def _evaluate_evidence_signals(evidence_records: list[dict[str, Any]]) -> dict[str, Any]:
    failure_ids: list[str] = []
    failure_sources: set[str] = set()
    healthy_ids: list[str] = []
    healthy_sources: set[str] = set()
    metric_values: dict[str, list[tuple[str, float]]] = {}

    for record in evidence_records:
        if not isinstance(record, dict) or not isinstance(record.get("evidence_id"), str):
            continue
        eid = record["evidence_id"]
        src_type = str(record.get("source_type", "unknown"))
        meta = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}

        if src_type == "application_log" and str(meta.get("level", "")).upper() in FAILURE_LOG_LEVELS:
            failure_ids.append(eid)
            failure_sources.add(src_type)
        elif src_type == "execution_history":
            status = str(meta.get("status", "")).upper()
            if status in FAILED_RUN_STATUSES:
                failure_ids.append(eid)
                failure_sources.add(src_type)
            elif status in HEALTHY_RUN_STATUSES:
                healthy_ids.append(eid)
                healthy_sources.add(src_type)
        elif src_type == "metric":
            name, val = meta.get("metric_name"), meta.get("value")
            if isinstance(name, str) and not isinstance(val, bool) and isinstance(val, (int, float)):
                metric_values.setdefault(name.lower(), []).append((eid, float(val)))

    for metric_name, points in metric_values.items():
        if not any(tok in metric_name for tok in FAILURE_METRIC_TOKENS):
            continue
        if any(val > 0 for _, val in points):
            for eid, val in points:
                if val > 0:
                    failure_ids.append(eid)
                    failure_sources.add("metric")
        elif all(val == 0 for _, val in points):
            for eid, _ in points:
                healthy_ids.append(eid)
                healthy_sources.add("metric")

    return {
        "failure_ids": failure_ids,
        "failure_sources": sorted(failure_sources),
        "healthy_ids": healthy_ids,
        "healthy_sources": sorted(healthy_sources),
    }


def _summarize_source_availability(
    source_summary: dict[str, dict[str, Any]] | None,
    evidence_records: list[dict[str, Any]],
) -> dict[str, Any]:
    if isinstance(source_summary, dict) and source_summary:
        return {
            "available_sources": sorted(k for k, v in source_summary.items() if isinstance(v, dict) and v.get("status") in {"success", "partial"}),
            "failed_sources": sorted(k for k, v in source_summary.items() if isinstance(v, dict) and v.get("status") == "failed"),
            "not_configured_sources": sorted(k for k, v in source_summary.items() if isinstance(v, dict) and v.get("status") == "not_configured"),
            "evidence_record_count": len(evidence_records),
        }
    present = sorted({str(r.get("source_name")) for r in evidence_records if isinstance(r, dict) and r.get("source_name")})
    return {"available_sources": present, "failed_sources": [], "not_configured_sources": [], "evidence_record_count": len(evidence_records)}


def _invalid_result(
    errors: list[str],
    rules: list[dict[str, str]],
    reason: str,
    limitation: str,
    availability: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any]:
    return {
        "label": "invalid_input",
        "is_incident": None,
        "failure_domain": context.get("failure_domain", "unknown") or "unknown",
        "severity": context.get("severity", "unassessed") or "unassessed",
        "validation_errors": errors,
        "rules_fired": rules,
        "reasons": [reason],
        "supporting_evidence_ids": [],
        "contradicting_evidence_ids": [],
        "limitations": [limitation],
        "source_availability": availability,
        "is_stale": None,
        "is_duplicate": None,
        "signal_fingerprint": None,
    }


def _validate_required_fields(incident: Any) -> list[str]:
    if not isinstance(incident, dict):
        return ["Incident payload must be an object"]
    errors: list[str] = []
    if not isinstance(incident.get("incident_id"), str) or not incident["incident_id"].strip():
        errors.append("Missing or invalid 'incident_id'")
    signal = incident.get("signal")
    if not isinstance(signal, dict):
        errors.append("Missing or invalid 'signal' object")
    else:
        for field in ("name", "source", "timestamp"):
            val = signal.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"Missing or invalid signal.{field}")
    return errors


def _resolve_label(
    *,
    is_duplicate: bool | None,
    is_stale: bool | None,
    supplied_anomaly: Any,
    ev_eval: dict[str, Any],
    records_empty: bool,
    record_rule: Any,
    reasons: list[str],
    limitations: list[str],
) -> tuple[ClassificationLabel, bool | None, list[str], list[str]]:
    f_ids, f_src = ev_eval["failure_ids"], ev_eval["failure_sources"]
    h_ids, h_src = ev_eval["healthy_ids"], ev_eval["healthy_sources"]

    if is_duplicate:
        limitations.append("Duplicate signals require human confirmation before treating as a new incident.")
        return "needs_human_review", None, f_ids, h_ids
    if is_stale and not f_ids:
        reasons.append("Stale signal has no corroborating failure evidence.")
        return "needs_human_review", None, [], h_ids
    if f_ids and h_ids and "execution_history" in h_src:
        record_rule("RULE_CONFLICTING_EVIDENCE", "flag", f"Failure evidence ({len(f_ids)}) conflicts with healthy execution history ({len(h_ids)})")
        reasons.append("Retrieved evidence contains conflicting failure and healthy execution signals.")
        return "needs_human_review", None, f_ids, h_ids
    if len(f_src) >= 2:
        record_rule("RULE_EVIDENCE_CORROBORATION", "confirmed", f"Failure corroborated across {len(f_src)} independent source types: {', '.join(f_src)}")
        reasons.append(f"Abnormal signal is corroborated across multiple independent sources ({', '.join(f_src)}).")
        if supplied_anomaly is False:
            limitations.append("Manifest marked is_anomaly=false, but multi-source failure evidence contradicts that flag.")
        return "confirmed_incident", True, f_ids, h_ids
    if len(f_src) == 1:
        record_rule("RULE_SINGLE_SOURCE_LIMIT", "flag", f"Failure observed in only one source type ({f_src[0]}) without independent corroboration")
        reasons.append(f"Failure evidence appears in only one source type ({f_src[0]}); independent corroboration is missing.")
        limitations.append("Single-source failure evidence is insufficient to confirm incident automatically.")
        return "needs_human_review", None, f_ids, h_ids
    if h_ids and not f_ids:
        record_rule("RULE_HEALTHY_CORROBORATION", "false_alarm", f"No failure evidence found; healthy/normal readings observed in {', '.join(h_src)}")
        reasons.append(f"Available evidence ({', '.join(h_src)}) shows healthy execution with no corroborating failure.")
        if supplied_anomaly is True:
            limitations.append("Incoming signal flagged is_anomaly=true, but retrieved evidence does not corroborate a failure.")
        return "likely_false_alarm", False, h_ids, []
    if supplied_anomaly is False and records_empty:
        record_rule("RULE_EXPLICIT_NON_ANOMALY", "false_alarm", "Signal explicitly marked is_anomaly=false with no contradicting failure evidence")
        reasons.append("Signal explicitly reports is_anomaly=false and no failure evidence was retrieved.")
        limitations.append("No source evidence was attached to independently verify the false-alarm assessment.")
        return "likely_false_alarm", False, [], []
    record_rule("RULE_NO_CORROBORATION", "flag", "No corroborating failure or healthy evidence available to confirm or dismiss the signal")
    reasons.append("Signal lacks sufficient corroborating evidence to classify as a confirmed incident or false alarm.")
    limitations.append("Do not equate an uncorroborated alert with a confirmed incident.")
    return "needs_human_review", None, [], []


def _assess_severity(
    context: dict[str, Any],
    signal: dict[str, Any],
    records: list[dict[str, Any]],
    label: ClassificationLabel,
) -> tuple[str, str]:
    """
    Preserve explicit caller severity or derive an explainable severity estimate
    from SLA breach indicators, business impact hints, environment, and downstream spread.
    """
    explicit = str(context.get("severity") or "").strip().lower()
    if explicit and explicit != "unassessed":
        return explicit, "Supplied directly in incident context."

    if label == "likely_false_alarm":
        return "low", "No active incident confirmed; retrieved evidence indicates healthy execution."
    if label == "invalid_input":
        return "unassessed", "Input payload invalid; severity cannot be assessed."

    factors: list[str] = []
    score = 0

    sla_flag = bool(context.get("sla_breach") or signal.get("sla_breach"))
    if not sla_flag:
        for rec in records:
            meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
            obs = str(rec.get("observation") or "").lower()
            if meta.get("sla_breach") is True or "sla breach" in obs or "sla_breach" in obs:
                sla_flag = True
                break
    if sla_flag:
        score += 2
        factors.append("SLA breach detected (+2)")

    biz_impact = str(context.get("business_impact") or "").strip().lower()
    if biz_impact in {"critical", "severe"}:
        score += 3
        factors.append(f"business_impact={biz_impact} (+3)")
    elif biz_impact == "high":
        score += 2
        factors.append("business_impact=high (+2)")
    elif biz_impact == "medium":
        score += 1
        factors.append("business_impact=medium (+1)")

    env = str(context.get("environment") or "").strip().lower()
    if env in {"prod", "production"}:
        score += 1
        factors.append(f"environment={env} (+1)")

    component = str(context.get("component") or "unknown")
    dep_graph = build_dependency_graph(records, root_component=component)
    downstream_count = len(trace_blast_radius(dep_graph, component).get("downstream_components") or [])
    if downstream_count >= 3:
        score += 2
        factors.append(f"downstream spread={downstream_count} components (+2)")
    elif downstream_count >= 1:
        score += 1
        factors.append(f"downstream spread={downstream_count} component(s) (+1)")

    if not factors:
        return (
            "unassessed",
            "No SLA breach, production environment, business-impact hint, or downstream spread reported; left unassessed honestly.",
        )

    if score >= 4:
        level = "critical"
    elif score >= 2:
        level = "high"
    else:
        level = "medium"

    return level, f"Derived from: {'; '.join(factors)} (score={score})."


def classify_incident_signal(
    incident: dict[str, Any],
    evidence_records: list[dict[str, Any]] | None = None,
    source_summary: dict[str, dict[str, Any]] | None = None,
    reference_time: datetime | None = None,
    max_signal_age_hours: float = DEFAULT_MAX_SIGNAL_AGE_HOURS,
    seen_signal_keys: set[str] | None = None,
) -> dict[str, Any]:
    """Deterministically validate and classify an incident signal using retrieved evidence."""
    records = evidence_records if isinstance(evidence_records, list) else []
    rules_fired: list[dict[str, str]] = []
    reasons: list[str] = []
    limitations: list[str] = []
    availability = _summarize_source_availability(source_summary, records)
    context = incident.get("context") if isinstance(incident, dict) and isinstance(incident.get("context"), dict) else {}

    def record_rule(rule_id: str, outcome: str, detail: str) -> None:
        rules_fired.append({"rule_id": rule_id, "outcome": outcome, "detail": detail})

    validation_errors = _validate_required_fields(incident)
    if validation_errors:
        record_rule("RULE_REQUIRED_FIELDS", "fail", f"Missing or invalid required fields: {len(validation_errors)} error(s)")
        return _invalid_result(validation_errors, rules_fired, "Required incident/signal fields are missing or invalid.", "Classification stopped before evidence evaluation.", availability, context)

    record_rule("RULE_REQUIRED_FIELDS", "pass", "All required incident and signal fields present")
    signal = incident["signal"]
    record_rule("RULE_SIGNAL_TYPE_AND_SOURCE", "pass", f"Validated signal '{signal['name'].strip()}' from source '{signal['source'].strip()}'")

    parsed_ts, ts_status = parse_iso_datetime(signal.get("timestamp"))
    if ts_status == "missing" or parsed_ts is None:
        record_rule("RULE_TIMESTAMP_FORMAT", "fail", "Signal timestamp is not valid ISO-8601")
        return _invalid_result(["Invalid ISO timestamp in signal.timestamp"], rules_fired, "Signal timestamp could not be parsed as ISO-8601.", "Classification stopped due to invalid signal timestamp.", availability, context)
    if ts_status == "naive":
        record_rule("RULE_TIMESTAMP_FORMAT", "warn", "Signal timestamp has no timezone offset")
        limitations.append("Signal timestamp lacks a timezone offset; staleness cannot be verified reliably.")
        signal_utc = None
    else:
        record_rule("RULE_TIMESTAMP_FORMAT", "pass", "Signal timestamp parsed as timezone-aware UTC")
        signal_utc = parsed_ts.astimezone(timezone.utc)

    if availability["failed_sources"]:
        limitations.append(f"Unavailable/failed evidence source(s): {', '.join(availability['failed_sources'])}.")
    if availability["not_configured_sources"]:
        limitations.append(f"Not configured source(s): {', '.join(availability['not_configured_sources'])}.")
    record_rule("RULE_SOURCE_AVAILABILITY", "info", f"{len(availability['available_sources'])} available source(s), {len(records)} evidence record(s)")

    fingerprint = _build_signal_fingerprint(incident)
    is_duplicate: bool | None = None
    if seen_signal_keys is not None:
        is_duplicate = fingerprint in seen_signal_keys
        record_rule("RULE_DUPLICATE_SIGNAL", "flag" if is_duplicate else "pass", "Matching signal fingerprint already observed" if is_duplicate else "Signal fingerprint is unique in current batch")
        if is_duplicate:
            reasons.append("Signal matches a previously processed fingerprint (possible duplicate).")
    else:
        limitations.append("Duplicate signal check skipped (no prior signal history supplied).")

    is_stale: bool | None = None
    if reference_time is not None and signal_utc is not None:
        ref_utc = reference_time.astimezone(timezone.utc) if reference_time.tzinfo is not None else reference_time.replace(tzinfo=timezone.utc)
        is_stale = (ref_utc - signal_utc) > timedelta(hours=max_signal_age_hours)
        record_rule("RULE_STALE_SIGNAL", "flag" if is_stale else "pass", f"Signal is older than {max_signal_age_hours:g} hour(s) relative to reference time" if is_stale else "Signal timestamp is within freshness window")
        if is_stale:
            reasons.append(f"Signal timestamp exceeds staleness threshold ({max_signal_age_hours:g}h).")
    else:
        limitations.append("Staleness check skipped (no deterministic reference_time supplied).")

    label, is_incident, supporting_ids, contradicting_ids = _resolve_label(
        is_duplicate=is_duplicate,
        is_stale=is_stale,
        supplied_anomaly=signal.get("is_anomaly"),
        ev_eval=_evaluate_evidence_signals(records),
        records_empty=not records,
        record_rule=record_rule,
        reasons=reasons,
        limitations=limitations,
    )
    if is_stale and label == "confirmed_incident":
        limitations.append("Corroborated evidence exists, but signal timestamp is stale relative to reference_time.")

    severity, severity_basis = _assess_severity(context, signal, records, label)
    record_rule("RULE_SEVERITY_ASSESSMENT", "info", f"Severity '{severity}': {severity_basis}")

    return {
        "label": label,
        "is_incident": is_incident,
        "failure_domain": context.get("failure_domain", "unknown") or "unknown",
        "severity": severity,
        "severity_basis": severity_basis,
        "validation_errors": [],
        "rules_fired": rules_fired,
        "reasons": reasons,
        "supporting_evidence_ids": supporting_ids,
        "contradicting_evidence_ids": contradicting_ids,
        "limitations": limitations,
        "source_availability": availability,
        "is_stale": is_stale,
        "is_duplicate": is_duplicate,
        "signal_fingerprint": fingerprint,
    }
