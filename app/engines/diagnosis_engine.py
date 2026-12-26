from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.interfaces import HypothesisEvaluator
from app.engines.confidence_engine import assess_confidence
from app.engines.timeline_engine import build_timeline
from app.models.diagnosis import (
    CausalChainStep,
    Diagnosis,
    DiagnosisStatus,
    FailureDomain,
    Hypothesis,
)
from app.security.redaction import redact_text
from app.utils.constants import (
    FAILED_RUN_STATUSES,
    FAILURE_LOG_LEVELS,
    FAILURE_METRIC_TOKENS,
    HEALTHY_DEP_STATUSES,
    HEALTHY_RUN_STATUSES,
    UNHEALTHY_DEP_STATUSES,
)
from app.utils.time_utils import parse_utc_datetime

_ALLOWED_FAILURE_DOMAINS: frozenset[str] = frozenset(
    {
        "data_pipeline",
        "schema_or_data_contract",
        "sql_or_transformation",
        "gcp_service_or_cloud",
        "auth_permissions_connectivity",
        "infrastructure_or_config",
        "api_or_dependency",
        "data_quality",
        "application_code",
        "unknown",
    }
)


def _normalize_domain(value: Any) -> FailureDomain:
    if isinstance(value, str) and value in _ALLOWED_FAILURE_DOMAINS:
        return value  # type: ignore[return-value]
    return "unknown"


def _unique_preserve(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _partition_by_failure_time(
    evidence_ids: list[str],
    record_by_id: dict[str, dict[str, Any]],
    earliest_failure_utc: datetime | None,
) -> tuple[list[str], list[str], list[str]]:
    before: list[str] = []
    after: list[str] = []
    unknown: list[str] = []
    for eid in evidence_ids:
        ts = parse_utc_datetime(record_by_id[eid].get("timestamp"))
        if ts is not None and earliest_failure_utc is not None:
            (before if ts <= earliest_failure_utc else after).append(eid)
        else:
            unknown.append(eid)
    return before, after, unknown


@dataclass
class DiagnosisContext:
    """Extracted signal groupings passed to polymorphic `HypothesisEvaluator` strategies."""

    supplied_domain: FailureDomain
    earliest_failure_id: str | None
    earliest_failure_utc: datetime | None
    record_by_id: dict[str, dict[str, Any]]
    failure_log_ids: list[str] = field(default_factory=list)
    failed_run_ids: list[str] = field(default_factory=list)
    healthy_run_ids: list[str] = field(default_factory=list)
    failure_metric_ids: list[str] = field(default_factory=list)
    change_ids: list[str] = field(default_factory=list)
    unhealthy_dep_ids: list[str] = field(default_factory=list)
    healthy_dep_ids: list[str] = field(default_factory=list)
    config_ids: list[str] = field(default_factory=list)
    source_code_ids: list[str] = field(default_factory=list)
    past_incident_ids: list[str] = field(default_factory=list)
    past_incident_matches: list[dict[str, Any]] = field(default_factory=list)
    changes_before: list[str] = field(default_factory=list)
    changes_after: list[str] = field(default_factory=list)
    changes_unknown_time: list[str] = field(default_factory=list)
    deps_before: list[str] = field(default_factory=list)
    deps_after: list[str] = field(default_factory=list)
    deps_unknown_time: list[str] = field(default_factory=list)
    source_code_before: list[str] = field(default_factory=list)
    source_code_after: list[str] = field(default_factory=list)
    source_code_unknown_time: list[str] = field(default_factory=list)
    missing_sources: list[str] = field(default_factory=list)
    has_detailed_cause_metadata: bool = False

    @property
    def all_failure_symptom_ids(self) -> list[str]:
        return _unique_preserve(self.failure_log_ids + self.failed_run_ids + self.failure_metric_ids)

    @property
    def failure_source_types(self) -> list[str]:
        return sorted(
            {
                str(self.record_by_id[eid].get("source_type", "unknown"))
                for eid in self.all_failure_symptom_ids
                if eid in self.record_by_id
            }
        )


# ---------------------------------------------------------------------------
# Strategy classes (SRP / OCP — add evaluators without modifying core flow)
# ---------------------------------------------------------------------------

class SymptomHypothesisEvaluator:
    def evaluate(self, ctx: DiagnosisContext) -> tuple[list[Hypothesis], list[str], list[str]]:
        symptoms = ctx.all_failure_symptom_ids
        if not symptoms:
            return [], [], []
        hyp = Hypothesis(
            hypothesis_id="HYP-001",
            title="Execution or processing failure confirmed (root cause unobserved)",
            description=(
                "Evidence confirms that the component failed, but failure symptoms "
                "alone do not reveal the underlying cause."
            ),
            failure_domain=ctx.supplied_domain,
            status="unresolved",
            supporting_evidence_ids=symptoms,
            contradicting_evidence_ids=ctx.healthy_run_ids,
            missing_evidence=[
                "Underlying error details/stack trace or schema/query diagnostics",
                *[f"Missing source: {s}" for s in ctx.missing_sources],
            ],
            evidence_relationship="direct_observation",
            rationale=(
                f"Failure is corroborated by {len(symptoms)} evidence record(s) "
                f"across {len(ctx.failure_source_types)} source type(s), confirming what failed—not why."
            ),
        )
        return [hyp], [], []


class ChangeCorrelationEvaluator:
    def evaluate(self, ctx: DiagnosisContext) -> tuple[list[Hypothesis], list[str], list[str]]:
        if not ctx.change_ids:
            return [], [], []
        if ctx.changes_before:
            note = (
                "A recorded change occurred before or at the first observed failure; "
                "this is a temporal association, not confirmed proof of causation."
            )
            hyp = Hypothesis(
                hypothesis_id="HYP-002",
                title="Recent change temporally associated with failure window",
                description=(
                    "One or more changes preceded the earliest observed failure and "
                    "merit inspection as a candidate cause."
                ),
                failure_domain="infrastructure_or_config" if ctx.supplied_domain == "unknown" else ctx.supplied_domain,
                status="probable",
                supporting_evidence_ids=_unique_preserve(ctx.changes_before + ctx.all_failure_symptom_ids),
                contradicting_evidence_ids=ctx.changes_after,
                missing_evidence=["Change diff, deployment logs, or reproduction confirming causal link"],
                evidence_relationship="temporal_correlation",
                rationale=(
                    f"Change evidence ({', '.join(ctx.changes_before)}) precedes the first observed failure "
                    f"({ctx.earliest_failure_id or 'unknown'}), making it a plausible candidate pending verification."
                ),
            )
            return [hyp], [note], []
        if ctx.changes_after:
            note = "Recorded change(s) occurred AFTER the earliest observed failure and cannot explain its onset."
            hyp = Hypothesis(
                hypothesis_id="HYP-002",
                title="Recent change caused the initial failure",
                description="Evaluate whether recorded changes explain the failure onset.",
                failure_domain="infrastructure_or_config",
                status="rejected",
                supporting_evidence_ids=[],
                contradicting_evidence_ids=ctx.changes_after,
                missing_evidence=[],
                evidence_relationship="unsupported",
                rationale=(
                    f"Rejected because change evidence ({', '.join(ctx.changes_after)}) occurred "
                    f"after the first observed failure ({ctx.earliest_failure_id or 'unknown'})."
                ),
            )
            return [hyp], [note], list(ctx.changes_after)
        hyp = Hypothesis(
            hypothesis_id="HYP-002",
            title="Recent change temporally associated with failure window",
            description="Change record(s) exist but lack comparable UTC timestamps.",
            failure_domain="infrastructure_or_config",
            status="unresolved",
            supporting_evidence_ids=ctx.changes_unknown_time,
            contradicting_evidence_ids=[],
            missing_evidence=["Comparable UTC timestamps linking change timing to failure onset"],
            evidence_relationship="temporal_correlation",
            rationale="Cannot establish temporal precedence because timestamps are missing or naive.",
        )
        return [hyp], [], []


class DependencyHypothesisEvaluator:
    def evaluate(self, ctx: DiagnosisContext) -> tuple[list[Hypothesis], list[str], list[str]]:
        if not ctx.unhealthy_dep_ids and not ctx.healthy_dep_ids:
            return [], [], []
        if ctx.deps_before:
            note = (
                "Dependency degradation precedes or aligns with failure onset; "
                "verify error propagation before confirming root cause."
            )
            hyp = Hypothesis(
                hypothesis_id="HYP-003",
                title="Upstream or downstream dependency degradation",
                description="Dependency health evidence indicates degradation prior to or at failure onset.",
                failure_domain="api_or_dependency" if ctx.supplied_domain == "unknown" else ctx.supplied_domain,
                status="probable",
                supporting_evidence_ids=_unique_preserve(ctx.deps_before + ctx.all_failure_symptom_ids),
                contradicting_evidence_ids=_unique_preserve(ctx.healthy_dep_ids + ctx.deps_after),
                missing_evidence=["Dependency timeout/error payload confirming propagation path"],
                evidence_relationship="temporal_correlation",
                rationale=f"Unhealthy dependency evidence ({', '.join(ctx.deps_before)}) precedes or aligns with failure onset.",
            )
            return [hyp], [note], []
        if ctx.deps_after:
            # Post-onset downstream degradation is expected blast-radius impact, not
            # contradicting evidence against an earlier root cause.
            downstream_after = [
                eid for eid in ctx.deps_after
                if str(((ctx.record_by_id.get(eid) or {}).get("metadata") or {}).get("direction", "")).lower() == "downstream"
            ]
            initiator_contradictions = [eid for eid in ctx.deps_after if eid not in downstream_after]
            notes: list[str] = []
            if downstream_after:
                notes.append(
                    f"Downstream dependency degradation ({', '.join(downstream_after)}) occurred after failure onset "
                    "— treated as downstream impact rather than contradicting evidence."
                )
            hyp = Hypothesis(
                hypothesis_id="HYP-003",
                title="Upstream dependency degradation initiated the failure",
                description="Evaluate whether dependency degradation caused failure onset.",
                failure_domain="api_or_dependency",
                status="rejected",
                supporting_evidence_ids=[],
                contradicting_evidence_ids=initiator_contradictions,
                missing_evidence=[],
                evidence_relationship="unsupported",
                rationale=(
                    f"Rejected because unhealthy dependency event(s) ({', '.join(ctx.deps_after)}) "
                    "occurred after the first observed failure"
                    + (" (downstream blast-radius impact)." if downstream_after and not initiator_contradictions else ".")
                ),
            )
            return [hyp], notes, initiator_contradictions
        if ctx.healthy_dep_ids and not ctx.unhealthy_dep_ids:
            hyp = Hypothesis(
                hypothesis_id="HYP-003",
                title="Upstream dependency outage",
                description="Evaluate whether an upstream dependency outage caused the failure.",
                failure_domain="api_or_dependency",
                status="rejected",
                supporting_evidence_ids=[],
                contradicting_evidence_ids=ctx.healthy_dep_ids,
                missing_evidence=[],
                evidence_relationship="unsupported",
                rationale=f"Rejected because available dependency evidence ({', '.join(ctx.healthy_dep_ids)}) reports healthy status.",
            )
            return [hyp], [], []
        return [], [], []


class ConfigSnapshotEvaluator:
    def evaluate(self, ctx: DiagnosisContext) -> tuple[list[Hypothesis], list[str], list[str]]:
        if ctx.config_ids and not ctx.changes_before and not ctx.deps_before:
            hyp = Hypothesis(
                hypothesis_id="HYP-004",
                title="Configuration misconfiguration (unverified)",
                description="Configuration data is available but no baseline or change diff confirms a defect.",
                failure_domain="infrastructure_or_config" if ctx.supplied_domain == "unknown" else ctx.supplied_domain,
                status="unresolved",
                supporting_evidence_ids=[],
                contradicting_evidence_ids=[],
                missing_evidence=["Known-good configuration baseline or recent configuration diff"],
                evidence_relationship="unsupported",
                rationale="Presence of a configuration snapshot alone does not prove misconfiguration without a diff or failing constraint.",
            )
            return [hyp], [], []
        return [], [], []


class CodeSnippetEvaluator:
    """Evaluate read-only repository/source-code evidence generically (no hardcoding)."""

    def evaluate(self, ctx: DiagnosisContext) -> tuple[list[Hypothesis], list[str], list[str]]:
        if not ctx.source_code_ids:
            return [], [], []

        def _label_for(eid: str) -> str:
            meta = (ctx.record_by_id.get(eid) or {}).get("metadata") or {}
            repo = str(meta.get("repository") or "").strip()
            path = str(meta.get("file_path") or "").strip()
            return f"{repo}/{path}" if repo and path else (path or eid)

        if ctx.source_code_before:
            labels = ", ".join(dict.fromkeys(_label_for(e) for e in ctx.source_code_before))
            note = (
                f"Retrieved source file(s) ({labels}) precede or align with failure onset; "
                "verify code/SQL diff before confirming causation."
            )
            hyp = Hypothesis(
                hypothesis_id="HYP-005",
                title=f"Source-code evidence linked to failure window ({labels})",
                description=(
                    f"Read-only repository inspection retrieved {labels} with timestamp "
                    "preceding or aligning with the earliest observed failure."
                ),
                failure_domain="sql_or_transformation" if ctx.supplied_domain == "sql_or_transformation" else (
                    "application_code" if ctx.supplied_domain == "unknown" else ctx.supplied_domain
                ),
                status="probable" if ctx.all_failure_symptom_ids else "unresolved",
                supporting_evidence_ids=_unique_preserve(ctx.source_code_before + ctx.all_failure_symptom_ids),
                contradicting_evidence_ids=ctx.source_code_after,
                missing_evidence=["Staging reproduction or diff review confirming the exact defective line"],
                evidence_relationship="temporal_correlation",
                rationale=(
                    f"Source-code evidence ({', '.join(ctx.source_code_before)}) referencing {labels} "
                    f"precedes or aligns with the failure ({ctx.earliest_failure_id or 'unknown'})."
                ),
            )
            return [hyp], [note], []

        if ctx.source_code_after:
            labels = ", ".join(dict.fromkeys(_label_for(e) for e in ctx.source_code_after))
            note = f"Retrieved source file(s) ({labels}) are timestamped AFTER failure onset."
            hyp = Hypothesis(
                hypothesis_id="HYP-005",
                title=f"Source-code update initiated failure ({labels})",
                description="Evaluate whether retrieved source-code metadata explains failure onset.",
                failure_domain="application_code" if ctx.supplied_domain == "unknown" else ctx.supplied_domain,
                status="rejected",
                supporting_evidence_ids=[],
                contradicting_evidence_ids=ctx.source_code_after,
                missing_evidence=[],
                evidence_relationship="unsupported",
                rationale=(
                    f"Rejected because source-code timestamp ({', '.join(ctx.source_code_after)}) "
                    f"follows the first observed failure ({ctx.earliest_failure_id or 'unknown'})."
                ),
            )
            return [hyp], [note], list(ctx.source_code_after)

        labels = ", ".join(dict.fromkeys(_label_for(e) for e in ctx.source_code_unknown_time))
        note = f"Retrieved source file(s) ({labels}) lack comparable UTC timestamps for precedence."
        hyp = Hypothesis(
            hypothesis_id="HYP-005",
            title=f"Source-code context retrieved ({labels})",
            description="Source file metadata was retrieved read-only without a comparable UTC commit timestamp.",
            failure_domain="application_code" if ctx.supplied_domain == "unknown" else ctx.supplied_domain,
            status="unresolved",
            supporting_evidence_ids=_unique_preserve(ctx.source_code_unknown_time),
            contradicting_evidence_ids=[],
            missing_evidence=["Comparable commit/deploy timestamp linking source file to failure onset"],
            evidence_relationship="direct_observation",
            rationale=f"Source-code evidence ({', '.join(ctx.source_code_unknown_time)}) provides review context only.",
        )
        return [hyp], [note], []


class PastIncidentEvaluator:
    """Advisory historical-pattern context; never treated as sole proof of causation."""

    def evaluate(self, ctx: DiagnosisContext) -> tuple[list[Hypothesis], list[str], list[str]]:
        if not ctx.past_incident_matches and not ctx.past_incident_ids:
            return [], [], []
        match_ids = [
            str(m.get("evidence_id"))
            for m in ctx.past_incident_matches
            if isinstance(m, dict) and isinstance(m.get("evidence_id"), str)
        ]
        cited_ids = _unique_preserve(match_ids or ctx.past_incident_ids)
        count = len(ctx.past_incident_matches) if ctx.past_incident_matches else len(cited_ids)
        note = (
            f"Historical context: {count} similar past incident record(s) retrieved "
            f"({', '.join(cited_ids)}). Similarity is advisory context only and does not prove causation."
        )
        hyp = Hypothesis(
            hypothesis_id="HYP-006",
            title="Recurring pattern observed in historical incidents (advisory)",
            description=(
                f"{count} historical incident record(s) share structured metadata overlap with this signal. "
                "Verify current telemetry independently before applying any prior resolution."
            ),
            failure_domain=ctx.supplied_domain,
            status="unresolved",
            supporting_evidence_ids=cited_ids,
            contradicting_evidence_ids=[],
            missing_evidence=["Independent confirmation that current failure shares the historical root cause"],
            evidence_relationship="temporal_correlation",
            rationale="Historical match is context only and does not prove this incident shares the same cause.",
        )
        return [hyp], [note], []


DEFAULT_HYPOTHESIS_EVALUATORS: tuple[HypothesisEvaluator, ...] = (
    SymptomHypothesisEvaluator(),
    ChangeCorrelationEvaluator(),
    DependencyHypothesisEvaluator(),
    ConfigSnapshotEvaluator(),
    CodeSnippetEvaluator(),
    PastIncidentEvaluator(),
)


# ---------------------------------------------------------------------------
# Evidence validation & extraction helpers
# ---------------------------------------------------------------------------

def validate_diagnosis_evidence_ids(
    diagnosis: Diagnosis,
    valid_evidence_ids: set[str],
) -> Diagnosis:
    """Strip unverified/fabricated evidence IDs and downgrade unsupported claims."""
    warnings = list(diagnosis.validation_warnings)

    def filter_ids(ids: list[str], label: str) -> list[str]:
        kept: list[str] = []
        for eid in ids:
            if eid in valid_evidence_ids:
                kept.append(eid)
            else:
                warnings.append(f"Removed unverified evidence ID '{eid}' from {label}.")
        return _unique_preserve(kept)

    supporting = filter_ids(diagnosis.supporting_evidence_ids, "diagnosis.supporting_evidence_ids")
    contradicting = filter_ids(diagnosis.contradicting_evidence_ids, "diagnosis.contradicting_evidence_ids")

    earliest = diagnosis.earliest_failure_evidence_id
    if earliest is not None and earliest not in valid_evidence_ids:
        warnings.append(f"Removed unverified evidence ID '{earliest}' from diagnosis.earliest_failure_evidence_id.")
        earliest = None

    validated_hyps = _validate_hypotheses(diagnosis.hypotheses, filter_ids, warnings)
    validated_chain = _validate_causal_chain(diagnosis.causal_chain, filter_ids, warnings)

    status, root_cause, selected_id, confidence = (
        diagnosis.status,
        diagnosis.root_cause_hypothesis,
        diagnosis.selected_hypothesis_id,
        diagnosis.confidence,
    )
    if status in {"supported", "probable"} and not supporting:
        warnings.append("Downgraded diagnosis to 'insufficient_evidence' because no valid supporting evidence IDs remained.")
        status, root_cause, selected_id = "insufficient_evidence", None, None
        confidence = confidence.model_copy(
            update={
                "score": None,
                "level": "low",
                "rationale": "Downgraded: cited supporting evidence IDs were not present in the registry.",
            }
        )

    if selected_id is not None:
        match = [h for h in validated_hyps if h.hypothesis_id == selected_id]
        if not match or match[0].status == "rejected":
            selected_id, root_cause = None, None
            if status in {"supported", "probable"}:
                status = "insufficient_evidence"

    return diagnosis.model_copy(
        update={
            "status": status,
            "earliest_failure_evidence_id": earliest,
            "root_cause_hypothesis": root_cause,
            "selected_hypothesis_id": selected_id,
            "hypotheses": validated_hyps,
            "causal_chain": validated_chain,
            "supporting_evidence_ids": supporting,
            "contradicting_evidence_ids": contradicting,
            "confidence": confidence,
            "validation_warnings": _unique_preserve(warnings),
        }
    )


def _validate_hypotheses(hypotheses: list[Hypothesis], filter_ids: Any, warnings: list[str]) -> list[Hypothesis]:
    result: list[Hypothesis] = []
    for hyp in hypotheses:
        h_sup = filter_ids(hyp.supporting_evidence_ids, f"hypothesis {hyp.hypothesis_id}.supporting")
        h_con = filter_ids(hyp.contradicting_evidence_ids, f"hypothesis {hyp.hypothesis_id}.contradicting")
        h_status, h_rel = hyp.status, hyp.evidence_relationship
        if not h_sup and h_status in {"supported", "probable"}:
            warnings.append(f"Downgraded hypothesis {hyp.hypothesis_id} to 'rejected' (no valid supporting evidence).")
            h_status, h_rel = "rejected", "unsupported"
        result.append(
            hyp.model_copy(
                update={
                    "supporting_evidence_ids": h_sup,
                    "contradicting_evidence_ids": h_con,
                    "status": h_status,
                    "evidence_relationship": h_rel,
                }
            )
        )
    return result


def _validate_causal_chain(chain: list[CausalChainStep], filter_ids: Any, warnings: list[str]) -> list[CausalChainStep]:
    result: list[CausalChainStep] = []
    for idx, step in enumerate(chain, start=1):
        c_ids = filter_ids(step.evidence_ids, f"causal_chain[{idx}]")
        if step.relation_type != "unverified_gap" and step.evidence_ids and not c_ids:
            warnings.append(f"Dropped causal_chain step #{step.step_number} (all cited evidence IDs were unverified).")
            continue
        result.append(step.model_copy(update={"step_number": len(result) + 1, "evidence_ids": c_ids}))
    return result


def _extract_missing_sources(
    source_summary: dict[str, dict[str, Any]] | None,
    evidence_records: list[dict[str, Any]],
) -> tuple[list[str], bool]:
    present_types = {str(rec.get("source_type")) for rec in evidence_records if isinstance(rec, dict)}
    has_partial = any(isinstance(rec, dict) and rec.get("retrieval_status") == "partial" for rec in evidence_records)
    if isinstance(source_summary, dict) and source_summary:
        missing: list[str] = []
        for name in ("logs", "metrics", "execution_history", "configuration", "changes", "dependencies"):
            info = source_summary.get(name)
            if not isinstance(info, dict) or info.get("status") in {"not_configured", "failed"}:
                missing.append(name)
            elif info.get("status") == "partial":
                has_partial = True
                if info.get("records_collected", 0) == 0:
                    missing.append(name)
        return missing, has_partial

    missing = []
    if "configuration" not in present_types:
        missing.append("configuration")
    if "change_history" not in present_types:
        missing.append("changes")
    if "dependency_health" not in present_types and not any(
        isinstance(rec, dict) and rec.get("source_name") == "dependencies" for rec in evidence_records
    ):
        missing.append("dependencies")
    return missing, has_partial


def _build_context(
    incident: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    timeline: dict[str, Any],
    missing_sources: list[str],
    past_incident_matches: list[dict[str, Any]] | None = None,
) -> DiagnosisContext:
    record_by_id = {
        rec["evidence_id"]: rec
        for rec in evidence_records
        if isinstance(rec, dict) and isinstance(rec.get("evidence_id"), str)
    }
    context = incident.get("context") if isinstance(incident.get("context"), dict) else {}
    first_event = (timeline.get("highlights") or {}).get("first_observed_failure")
    earliest_id = (
        first_event["evidence_ids"][0]
        if isinstance(first_event, dict) and first_event.get("evidence_ids")
        else None
    )
    earliest_utc = parse_utc_datetime(record_by_id[earliest_id].get("timestamp")) if earliest_id in record_by_id else None

    ctx = DiagnosisContext(
        supplied_domain=_normalize_domain(context.get("failure_domain")),
        earliest_failure_id=earliest_id,
        earliest_failure_utc=earliest_utc,
        record_by_id=record_by_id,
        past_incident_matches=list(past_incident_matches or []),
        missing_sources=list(missing_sources),
    )
    for eid, rec in record_by_id.items():
        _classify_record_into_context(eid, rec, ctx)

    ctx.changes_before, ctx.changes_after, ctx.changes_unknown_time = _partition_by_failure_time(
        ctx.change_ids, record_by_id, earliest_utc
    )
    ctx.deps_before, ctx.deps_after, ctx.deps_unknown_time = _partition_by_failure_time(
        ctx.unhealthy_dep_ids, record_by_id, earliest_utc
    )
    ctx.source_code_before, ctx.source_code_after, ctx.source_code_unknown_time = _partition_by_failure_time(
        ctx.source_code_ids, record_by_id, earliest_utc
    )
    return ctx


def _classify_record_into_context(eid: str, rec: dict[str, Any], ctx: DiagnosisContext) -> None:
    src_type = str(rec.get("source_type", "unknown"))
    src_name = str(rec.get("source_name", "unknown"))
    meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
    if meta.get("root_cause_signal") or meta.get("error_detail"):
        ctx.has_detailed_cause_metadata = True

    if src_type == "application_log" and str(meta.get("level", "")).upper() in FAILURE_LOG_LEVELS:
        ctx.failure_log_ids.append(eid)
    elif src_type == "execution_history":
        status = str(meta.get("status", "")).upper()
        if status in FAILED_RUN_STATUSES:
            ctx.failed_run_ids.append(eid)
        elif status in HEALTHY_RUN_STATUSES:
            ctx.healthy_run_ids.append(eid)
    elif src_type == "metric":
        name = str(meta.get("metric_name", "")).lower()
        val = meta.get("value")
        if any(t in name for t in FAILURE_METRIC_TOKENS) and not isinstance(val, bool) and isinstance(val, (int, float)) and val > 0:
            ctx.failure_metric_ids.append(eid)
    elif src_type == "change_history":
        ctx.change_ids.append(eid)
    elif src_type == "dependency_health" or src_name == "dependencies" or meta.get("dependency_status") is not None:
        dep_status = str(meta.get("dependency_status") or meta.get("status") or "").upper()
        if dep_status in UNHEALTHY_DEP_STATUSES:
            ctx.unhealthy_dep_ids.append(eid)
        elif dep_status in HEALTHY_DEP_STATUSES:
            ctx.healthy_dep_ids.append(eid)
    elif src_type == "configuration":
        ctx.config_ids.append(eid)
    elif src_type == "source_code":
        file_path = meta.get("file_path")
        if isinstance(file_path, str) and file_path.strip():
            ctx.source_code_ids.append(eid)
    elif src_type == "past_incident":
        ctx.past_incident_ids.append(eid)


def _build_direct_chain(timeline: dict[str, Any], ctx: DiagnosisContext) -> list[CausalChainStep]:
    relevant_ids = set(ctx.failure_metric_ids + ctx.unhealthy_dep_ids + ctx.source_code_before)
    relevant_types = {"failure", "failed_run", "change_event", "dependency_degraded"}
    chain: list[CausalChainStep] = []
    seen_eids: set[str] = set()
    for event in timeline.get("events", []):
        eids = list(event.get("evidence_ids", []))
        if event.get("event_type") in relevant_types or (eids and eids[0] in relevant_ids):
            chain.append(
                CausalChainStep(
                    step_number=len(chain) + 1,
                    description=redact_text(str(event.get("description", ""))),
                    evidence_ids=eids,
                    relation_type="direct_observation",
                    timestamp=event.get("timestamp"),
                )
            )
            seen_eids.update(eids)
    # Ensure preceding source-code evidence is visibly linked if timeline used a generic event type.
    for eid in ctx.source_code_before:
        if eid not in seen_eids and eid in ctx.record_by_id:
            rec = ctx.record_by_id[eid]
            chain.insert(
                0,
                CausalChainStep(
                    step_number=1,
                    description=redact_text(str(rec.get("observation", "Source-code file retrieved"))),
                    evidence_ids=[eid],
                    relation_type="direct_observation",
                    timestamp=rec.get("timestamp"),
                ),
            )
    for idx, step in enumerate(chain, start=1):
        step.step_number = idx
    return chain


def _select_outcome(
    ctx: DiagnosisContext,
    classification_label: str | None,
    causal_chain: list[CausalChainStep],
    contradicting_ids: list[str],
    missing_evidence: list[str],
) -> tuple[DiagnosisStatus, str | None, str | None, FailureDomain, str, list[str], list[str], list[str]]:
    symptoms = ctx.all_failure_symptom_ids
    confirm: list[str] = []

    if symptoms and ctx.healthy_run_ids:
        contradicting_ids = _unique_preserve(contradicting_ids + ctx.healthy_run_ids)
        causal_chain.append(
            CausalChainStep(
                step_number=len(causal_chain) + 1,
                description="Contradiction detected: failure evidence coexists with healthy execution history; root cause cannot be confirmed without reconciliation.",
                evidence_ids=_unique_preserve(symptoms + ctx.healthy_run_ids),
                relation_type="unverified_gap",
            )
        )
        confirm.append("Reconcile conflicting run IDs, timestamps, and component scopes between logs and execution history.")
        return "conflicting_evidence", None, None, ctx.supplied_domain, "none", symptoms, contradicting_ids, confirm

    if classification_label == "likely_false_alarm" or (not symptoms and ctx.healthy_run_ids):
        contradicting_ids = _unique_preserve(contradicting_ids + ctx.healthy_run_ids)
        confirm.append("Verify alerting threshold configuration and confirm whether the signal represents a false alarm.")
        return "needs_human_review", None, None, ctx.supplied_domain, "none", [], contradicting_ids, confirm

    if not symptoms:
        causal_chain.append(
            CausalChainStep(
                step_number=len(causal_chain) + 1,
                description="Insufficient evidence: no corroborated failure or causal mechanism found.",
                evidence_ids=[],
                relation_type="unverified_gap",
            )
        )
        confirm.extend([
            "Collect application logs, execution history, and relevant metrics for the signal window.",
            "Include configuration, change history, and dependency health data.",
        ])
        return "insufficient_evidence", None, None, ctx.supplied_domain, "none", [], contradicting_ids, confirm

    if ctx.has_detailed_cause_metadata:
        selected_hyp_id: str | None = None
        domain: FailureDomain = ctx.supplied_domain
        supporting_ids = list(symptoms)
        root_cause_text = "Corroborated failure with explicit causal detail present in retrieved evidence metadata."
        if ctx.changes_before:
            selected_hyp_id = "HYP-002"
            if domain == "unknown":
                domain = "infrastructure_or_config"
            supporting_ids = _unique_preserve(ctx.changes_before + symptoms)
            root_cause_text = (
                "A recent change preceded failure onset and explicit causal detail in retrieved "
                "evidence metadata supports the failure mechanism."
            )
            confirm.append("Review the change diff and pre-change baseline before executing manual remediation.")
        elif ctx.deps_before:
            selected_hyp_id = "HYP-003"
            if domain == "unknown":
                domain = "api_or_dependency"
            supporting_ids = _unique_preserve(ctx.deps_before + symptoms)
            root_cause_text = (
                "Upstream or downstream dependency degradation preceded failure onset and explicit "
                "causal detail in retrieved evidence metadata supports the failure mechanism."
            )
            confirm.append("Verify dependency health recovery and error propagation before manual remediation.")
        return (
            "supported",
            selected_hyp_id,
            root_cause_text,
            domain,
            "strong",
            supporting_ids,
            contradicting_ids,
            confirm,
        )

    if ctx.deps_before and not ctx.changes_before:
        domain = "api_or_dependency" if ctx.supplied_domain == "unknown" else ctx.supplied_domain
        confirm.append("Inspect dependency error responses and propagation logs to confirm causal link.")
        return (
            "probable",
            "HYP-003",
            "Upstream or downstream dependency degradation preceded the observed failure (pending causal verification).",
            domain,
            "correlational",
            _unique_preserve(ctx.deps_before + symptoms),
            contradicting_ids,
            confirm,
        )

    if ctx.changes_before:
        domain = "infrastructure_or_config" if ctx.supplied_domain == "unknown" else ctx.supplied_domain
        confirm.append("Review the change diff, deployment logs, and pre-change baseline to confirm or disprove causation.")
        return (
            "probable",
            "HYP-002",
            "A recent change occurred prior to failure onset and is the leading candidate cause (temporally associated, not yet confirmed).",
            domain,
            "correlational",
            _unique_preserve(ctx.changes_before + symptoms),
            contradicting_ids,
            confirm,
        )

    if ctx.source_code_before and not ctx.changes_before and not ctx.deps_before:
        domain = "application_code" if ctx.supplied_domain == "unknown" else ctx.supplied_domain
        confirm.append("Inspect the retrieved source file snippet and verify the suspected defect in a non-production test.")
        return (
            "probable",
            "HYP-005",
            "Retrieved repository source-code evidence precedes or aligns with the failure window (pending diff verification).",
            domain,
            "correlational",
            _unique_preserve(ctx.source_code_before + symptoms),
            contradicting_ids,
            confirm,
        )

    missing_evidence.append("detailed_error_or_stack_trace")
    causal_chain.append(
        CausalChainStep(
            step_number=len(causal_chain) + 1,
            description="Gap: available evidence establishes that the failure occurred, but does not contain underlying cause details (code/SQL error, schema diff, recent change, configuration diff, or dependency outage).",
            evidence_ids=[],
            relation_type="unverified_gap",
        )
    )
    confirm.extend([
        "Detailed error message, stack trace, or transformation query/code logs.",
        "Recent change history or deployment diff preceding the failure.",
        "Configuration snapshot compared against the last known-good state.",
        "Upstream and downstream dependency health metrics around the failure window.",
    ])
    return "insufficient_evidence", None, None, ctx.supplied_domain, "none", symptoms, contradicting_ids, confirm


def diagnose_incident(
    incident: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    *,
    timeline: dict[str, Any] | None = None,
    classification: dict[str, Any] | None = None,
    source_summary: dict[str, dict[str, Any]] | None = None,
    past_incident_matches: list[dict[str, Any]] | None = None,
    evaluators: tuple[HypothesisEvaluator, ...] = DEFAULT_HYPOTHESIS_EVALUATORS,
) -> Diagnosis:
    """Produce a deterministic, evidence-grounded `Diagnosis` via pluggable evaluators."""
    tl = timeline if isinstance(timeline, dict) else build_timeline(evidence_records)
    missing_sources, has_partial_sources = _extract_missing_sources(source_summary, evidence_records)
    ctx = _build_context(incident, evidence_records, tl, missing_sources, past_incident_matches=past_incident_matches)
    valid_ids = set(ctx.record_by_id.keys())

    hypotheses: list[Hypothesis] = []
    correlation_notes: list[str] = []
    contradicting_ids: list[str] = []
    for evaluator in evaluators:
        h_list, n_list, c_list = evaluator.evaluate(ctx)
        hypotheses.extend(h_list)
        correlation_notes.extend(n_list)
        contradicting_ids.extend(c_list)

    causal_chain = _build_direct_chain(tl, ctx)
    missing_evidence = list(missing_sources)
    cls_label = classification.get("label") if isinstance(classification, dict) else None
    (
        status,
        selected_id,
        root_cause,
        failure_domain,
        causal_strength,
        supporting_ids,
        contradicting_ids,
        confirm_steps,
    ) = _select_outcome(ctx, cls_label, causal_chain, contradicting_ids, missing_evidence)

    if not evidence_records:
        observed_summary = "No evidence records were retrieved for this incident."
    elif not ctx.all_failure_symptom_ids:
        observed_summary = f"Retrieved {len(evidence_records)} evidence record(s), with no corroborated failure log, failed run, or positive failure metric."
    else:
        observed_summary = (
            f"Retrieved {len(evidence_records)} evidence record(s). Failure symptoms were "
            f"observed across {', '.join(ctx.failure_source_types)} (earliest failure: {ctx.earliest_failure_id or 'unknown'})."
        )

    cov = tl.get("coverage") or {}
    has_ordered_ts = cov.get("untimestamped_evidence", 0) == 0 and cov.get("naive_timestamp_evidence", 0) == 0 and cov.get("total_evidence", 0) > 0
    confidence = assess_confidence(
        supporting_source_types=[str(ctx.record_by_id[e].get("source_type", "unknown")) for e in supporting_ids if e in ctx.record_by_id],
        supporting_evidence_count=len(supporting_ids),
        contradicting_evidence_count=len(contradicting_ids),
        missing_sources=_unique_preserve(missing_evidence),
        has_partial_sources=has_partial_sources,
        has_ordered_timestamps=has_ordered_ts,
        causal_evidence_strength=causal_strength,
        diagnosis_status=status,
    )

    diagnosis = Diagnosis(
        status=status,
        failure_domain=failure_domain,
        observed_summary=observed_summary,
        earliest_failure_evidence_id=ctx.earliest_failure_id,
        root_cause_hypothesis=root_cause,
        selected_hypothesis_id=selected_id,
        hypotheses=hypotheses,
        causal_chain=causal_chain,
        supporting_evidence_ids=supporting_ids,
        contradicting_evidence_ids=_unique_preserve(contradicting_ids),
        missing_evidence=_unique_preserve(missing_evidence),
        evidence_to_confirm_or_disprove=_unique_preserve(confirm_steps),
        correlation_notes=_unique_preserve(correlation_notes),
        confidence=confidence,
        validation_warnings=[],
    )
    return validate_diagnosis_evidence_ids(diagnosis, valid_ids)
