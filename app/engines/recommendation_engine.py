from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.core.interfaces import RecommendationRule
from app.models.diagnosis import Diagnosis
from app.models.recommendation import Recommendation
from app.security.policy import PolicyViolationError, ToolPolicy
from app.security.redaction import redact_text


def _filter_valid(ids: list[str], valid: set[str]) -> list[str]:
    return [eid for eid in dict.fromkeys(ids) if eid in valid]


@dataclass
class RecommendationContext:
    target_component: str
    diagnosis: Diagnosis
    sup_ids: list[str]
    con_ids: list[str]
    earliest_ids: list[str]
    evidenced_change_ids: list[str]
    evidenced_dep_ids: list[str]
    evidenced_code_ids: list[str]
    evidenced_config_ids: list[str]
    valid_ids: set[str]
    record_by_id: dict[str, dict[str, Any]]
    blast_radius: dict[str, Any] | None = None
    impacted_components: list[str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.impacted_components is None:
            downstream = (self.blast_radius or {}).get("downstream_components") or []
            self.impacted_components = [str(c) for c in dict.fromkeys(downstream) if isinstance(c, str) and c.strip()]


def _derive_code_target_and_patch(ctx: RecommendationContext) -> tuple[str | None, str | None, list[str]]:
    """Build an evidence-grounded non-applied patch preview from `source_code` records."""
    for eid in ctx.evidenced_code_ids:
        rec = ctx.record_by_id.get(eid) or {}
        meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
        file_path = str(meta.get("file_path") or "").strip()
        if not file_path:
            continue
        repo = str(meta.get("repository") or "").strip()
        commit = str(meta.get("commit") or "").strip()
        target = f"{repo}/{file_path}" if repo else file_path
        snippet = redact_text(str(meta.get("snippet") or "").strip())
        obs = redact_text(str(rec.get("observation") or "").strip())

        lines = [
            f"--- a/{target}",
            f"+++ b/{target}",
            f"@@ commit:{commit[:12] if commit else 'unknown'} ({eid}) @@",
        ]
        if snippet:
            for sline in snippet.splitlines()[:8]:
                lines.append(f"- {sline}")
            lines.append(f"+ # REVIEW ({ctx.diagnosis.failure_domain}): validate & propose minimal safe fix")
            if obs:
                lines.append(f"+ # Evidence note: {obs[:160]}")
        else:
            lines.append(f"# Read-only target identified from {eid}: {target}")
            if obs:
                lines.append(f"# Evidence note: {obs[:180]}")
        lines.append("# STATUS: PROPOSED ONLY — NOT APPLIED (human approval required)")
        return target, "\n".join(lines), [eid]
    return None, None, []


def _derive_change_or_config_target_and_patch(ctx: RecommendationContext) -> tuple[str | None, str | None, list[str]]:
    """Build an evidence-grounded change/config diff proposal (never fabricates keys or values)."""
    for eid in ctx.evidenced_change_ids:
        rec = ctx.record_by_id.get(eid) or {}
        meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
        change_id = str(meta.get("change_id") or "").strip()
        comp = str(meta.get("component") or ctx.target_component).strip()
        ver = str(meta.get("version") or "").strip()
        prev = str(meta.get("previous_version") or "").strip()
        if not change_id and not (ver and prev):
            continue
        target = f"{comp} ({change_id})" if change_id else comp
        lines = [
            f"--- a/{comp}",
            f"+++ b/{comp}",
            f"@@ change:{change_id or 'evidenced'} ({eid}) @@",
        ]
        if prev and ver:
            lines.append(f"- version: {ver}")
            lines.append(f"+ version: {prev}  # candidate rollback (manual review required)")
        elif ver:
            lines.append(f"- current_version: {ver}")
            lines.append("+ # Verify prior known-good version before planning rollback")
        else:
            lines.append(f"# Review diff for change {change_id} on {comp}")
        lines.append("# STATUS: PROPOSED ONLY — NOT APPLIED (human approval required)")
        return target, "\n".join(lines), [eid]

    # Fall back to configuration snapshot keys if no change diff/version is available.
    non_secret_items: list[tuple[str, str, str]] = []
    for eid in ctx.evidenced_config_ids:
        rec = ctx.record_by_id.get(eid) or {}
        meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
        if meta.get("redacted_secret") is True:
            continue
        key = str(meta.get("config_key") or "").strip()
        if key:
            non_secret_items.append((eid, key, redact_text(str(meta.get("config_value")))))
    if non_secret_items:
        first_eid = non_secret_items[0][0]
        comp = str(((ctx.record_by_id.get(first_eid) or {}).get("metadata") or {}).get("component") or ctx.target_component)
        target = f"config:{comp}"
        lines = [
            f"--- a/{target}",
            f"+++ b/{target}",
            f"@@ snapshot review ({first_eid}) @@",
        ]
        for eid, key, val in non_secret_items[:6]:
            lines.append(f"  {key}: {val}  # ({eid}) verify against known-good baseline")
        lines.append("# STATUS: PROPOSED ONLY — NOT APPLIED (human approval required)")
        return target, "\n".join(lines), [e for e, _, _ in non_secret_items[:6]]

    return None, None, []


def _format_impact_suffix(impacted: list[str]) -> str:
    if not impacted:
        return ""
    preview = ", ".join(impacted[:5])
    more = f" (+{len(impacted) - 5} more)" if len(impacted) > 5 else ""
    return f" Traced downstream impact ({len(impacted)}): {preview}{more}."


# ---------------------------------------------------------------------------
# Strategy Rule classes (SRP / OCP — extend safely without editing core loop)
# ---------------------------------------------------------------------------

class InsufficientEvidenceRule:
    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        return diagnosis_status == "insufficient_evidence"

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        inspect_refs = _filter_valid(ctx.earliest_ids + ctx.sup_ids, ctx.valid_ids)
        missing_text = ", ".join(ctx.diagnosis.missing_evidence) or "detailed diagnostics"
        return [
            Recommendation(
                recommendation_id=next_id(),
                category="inspect_verify",
                title="Inspect the earliest observed failure and gather missing evidence",
                description="Read-only diagnostic step: inspect detailed logs, stack traces, configuration diffs, recent changes, and dependency health around the failure window before choosing any corrective action.",
                target_component=ctx.target_component,
                rationale="Available evidence confirms failure symptoms but does not establish the underlying root cause.",
                supporting_evidence_ids=inspect_refs,
                is_general_diagnostic_step=not bool(inspect_refs),
                expected_outcome="Identify the actual failure mechanism so remediation can be targeted safely.",
                risk="low",
                risk_notes="Read-only inspection has no operational mutation risk.",
                preconditions=["Read-only access to component logs, config history, change logs, and dependency telemetry."],
                rollback_considerations="Not applicable — read-only investigation makes no changes.",
                verification_steps=["Confirm missing evidence sources are retrieved and attached to a new investigation run.", "Verify the underlying error detail explains the earliest observed failure event."],
                safe_to_consider=True,
            ),
            Recommendation(
                recommendation_id=next_id(),
                category="do_not_proceed",
                title="Do not proceed with remediation or rollback yet",
                description="Hold all code, configuration, rollback, or retry actions until sufficient evidence establishes the root cause and confirms side-effect safety.",
                target_component=ctx.target_component,
                rationale="Blind remediation risks masking the true cause, duplicating records, or rolling back an unrelated change.",
                supporting_evidence_ids=ctx.sup_ids,
                is_general_diagnostic_step=not bool(ctx.sup_ids),
                expected_outcome="Prevent unnecessary outages, data corruption, or wasted rollback effort.",
                risk="low",
                risk_notes="Holding changes carries potential delay risk if SLA impact is active; coordinate with on-call owner.",
                preconditions=["Assess current business/SLA impact manually before deciding to wait."],
                rollback_considerations="Not applicable — no change is performed.",
                verification_steps=["Confirm incident owner acknowledges evidence gaps and tracks follow-up investigation."],
                safe_to_consider=True,
            ),
            Recommendation(
                recommendation_id=next_id(),
                category="escalate",
                title="Escalate to component owner for missing diagnostic context",
                description=f"General diagnostic next step: request owner review of missing sources ({missing_text}).",
                target_component=ctx.target_component,
                rationale="Human domain knowledge and restricted diagnostic logs are needed to close evidence gaps.",
                supporting_evidence_ids=ctx.sup_ids,
                is_general_diagnostic_step=True,
                expected_outcome="Service owner supplies missing evidence or confirms manual remediation path.",
                risk="low",
                risk_notes="Escalation introduces no system mutation risk.",
                preconditions=["Confirm active on-call/service owner contact for the component."],
                rollback_considerations="Not applicable — escalation does not alter production state.",
                verification_steps=["Confirm owner receipt and attach newly gathered evidence to the incident ticket."],
                safe_to_consider=True,
            ),
        ]


class ConflictingEvidenceRule:
    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        return diagnosis_status == "conflicting_evidence"

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        refs = _filter_valid(ctx.sup_ids + ctx.con_ids, ctx.valid_ids)
        return [
            Recommendation(
                recommendation_id=next_id(),
                category="inspect_verify",
                title="Reconcile conflicting failure and healthy execution signals",
                description="Compare run IDs, component identifiers, environments, and timestamps across failure evidence and healthy execution records.",
                target_component=ctx.target_component,
                rationale="Failure and healthy signals conflict; root cause cannot be trusted until reconciled.",
                supporting_evidence_ids=refs,
                is_general_diagnostic_step=False,
                expected_outcome="Clarify whether signals belong to different runs, retries, or misconfigured monitors.",
                risk="low",
                risk_notes="Read-only comparison carries no mutation risk.",
                preconditions=["Access to run metadata and log correlation IDs."],
                rollback_considerations="Not applicable — inspection makes no changes.",
                verification_steps=["Confirm exact status of the affected run ID in the authoritative execution store."],
                safe_to_consider=True,
            ),
            Recommendation(
                recommendation_id=next_id(),
                category="do_not_proceed",
                title="Do not proceed with remediation while evidence conflicts",
                description="Do not retry, modify configuration, or roll back until the conflict between failure and healthy signals is resolved.",
                target_component=ctx.target_component,
                rationale="Acting on contradictory telemetry risks disrupting a healthy component.",
                supporting_evidence_ids=refs,
                is_general_diagnostic_step=False,
                expected_outcome="Avoid unnecessary intervention on a potentially healthy service.",
                risk="low",
                risk_notes="Monitor SLA impact while verifying authoritative run state.",
                preconditions=["Human engineer reviews both conflicting evidence sets."],
                rollback_considerations="Not applicable — no change is made.",
                verification_steps=["Record written reconciliation decision before closing or remediating."],
                safe_to_consider=True,
            ),
            Recommendation(
                recommendation_id=next_id(),
                category="escalate",
                title="Escalate conflicting telemetry to service owner",
                description="General diagnostic next step: escalate to confirm true operational state.",
                target_component=ctx.target_component,
                rationale="Contradictory monitoring/execution signals require owner verification.",
                supporting_evidence_ids=refs,
                is_general_diagnostic_step=True,
                expected_outcome="Authoritative confirmation of incident vs monitoring discrepancy.",
                risk="low",
                risk_notes="No mutation risk.",
                preconditions=["Include both supporting and contradicting evidence IDs in escalation."],
                rollback_considerations="Not applicable.",
                verification_steps=["Service owner verifies output data integrity and run outcome."],
                safe_to_consider=True,
            ),
        ]


class NeedsReviewRule:
    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        return diagnosis_status == "needs_human_review"

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        refs = _filter_valid(ctx.sup_ids + ctx.con_ids, ctx.valid_ids)
        return [
            Recommendation(
                recommendation_id=next_id(),
                category="inspect_verify",
                title="Verify signal validity and monitoring threshold configuration",
                description="Inspect the originating alert definition, threshold window, and current component health before closing or escalating.",
                target_component=ctx.target_component,
                rationale="Signal is either uncorroborated or contradicted by healthy evidence.",
                supporting_evidence_ids=refs,
                is_general_diagnostic_step=not bool(refs),
                expected_outcome="Confirm whether the alert is a false alarm or needs additional telemetry.",
                risk="low",
                risk_notes="Read-only verification carries no mutation risk.",
                preconditions=["Read-only access to alert rules and recent component status."],
                rollback_considerations="Not applicable — no change is made.",
                verification_steps=["Confirm downstream data freshness and expected outputs remain normal."],
                safe_to_consider=True,
            ),
            Recommendation(
                recommendation_id=next_id(),
                category="do_not_proceed",
                title="Do not apply changes for an uncorroborated or likely false-alarm signal",
                description="Avoid mutating code, config, or jobs without corroborated failure evidence.",
                target_component=ctx.target_component,
                rationale="No confirmed failure justifies operational change risk.",
                supporting_evidence_ids=ctx.con_ids,
                is_general_diagnostic_step=not bool(ctx.con_ids),
                expected_outcome="Preserve normal system stability.",
                risk="low",
                risk_notes="Re-open investigation if fresh failure evidence emerges.",
                preconditions=["Human reviewer confirms no active SLA or data-quality impact."],
                rollback_considerations="Not applicable.",
                verification_steps=["Document human review decision in incident log."],
                safe_to_consider=True,
            ),
        ]


class VerifyLeadingHypothesisRule:
    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        return diagnosis_status in {"probable", "supported"}

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        return [
            Recommendation(
                recommendation_id=next_id(),
                category="inspect_verify",
                title="Verify the leading hypothesis before making any change",
                description="Perform read-only verification of the leading candidate cause, inspecting diffs, detailed error output, and impacted downstream components.",
                target_component=ctx.target_component,
                rationale=ctx.diagnosis.root_cause_hypothesis or "Leading hypothesis requires human confirmation prior to remediation.",
                supporting_evidence_ids=ctx.sup_ids,
                is_general_diagnostic_step=False,
                expected_outcome="Confirm or rule out the leading hypothesis with minimal risk.",
                risk="low",
                risk_notes="Read-only verification introduces no production mutation risk.",
                preconditions=["Read-only access to detailed logs, diffs, and downstream checks."],
                rollback_considerations="Not applicable — no changes are performed.",
                verification_steps=["Confirm the observed failure matches the suspected mechanism.", "Record findings and confirm blast radius before seeking remediation approval."],
                safe_to_consider=True,
            )
        ]


class DependencyCheckRule:
    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        return diagnosis_status in {"probable", "supported"} and bool(ctx.evidenced_dep_ids)

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        return [
            Recommendation(
                recommendation_id=next_id(),
                category="check_dependency",
                title="Inspect degraded upstream/downstream dependency health",
                description="Review error responses, latency, rate-limit status, and service health for the degraded dependency before changing this component.",
                target_component=ctx.target_component,
                rationale="Dependency health evidence precedes or aligns with the observed failure.",
                supporting_evidence_ids=ctx.evidenced_dep_ids,
                is_general_diagnostic_step=False,
                expected_outcome="Determine whether recovery requires waiting on or escalating the dependency.",
                risk="low",
                risk_notes="Read-only check carries no mutation risk.",
                preconditions=["Access to dependency status dashboard or owner contact."],
                rollback_considerations="Not applicable — read-only check.",
                verification_steps=["Confirm dependency returns to healthy status before planning any manual rerun."],
                safe_to_consider=True,
            )
        ]


class ProposedChangeFixRule:
    """
    Emit an evidence-backed Proposed Change Preview (target + minimal non-applied diff
    + risk/impact + 4-step validation plan + rollback considerations) ONLY when retrieved
    repository (`source_code`) or `change_history`/`configuration` evidence supports it.
    """

    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        if diagnosis_status not in {"probable", "supported"}:
            return False
        return bool(ctx.evidenced_code_ids or ctx.evidenced_change_ids or ctx.evidenced_config_ids)

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        code_target, code_patch, code_refs = _derive_code_target_and_patch(ctx)
        if code_target and code_patch:
            target_file, proposed_patch, refs = code_target, code_patch, _filter_valid(code_refs + ctx.sup_ids, ctx.valid_ids)
            category = "correct_data_or_schema"
            title = f"Review minimal proposed change for {target_file} (not applied)"
            desc = (
                f"Evidence-grounded proposal targeting `{target_file}` based on read-only repository "
                "inspection. Validate and refine the minimal fix manually in a non-production branch "
                "before requesting deployment approval."
            )
            risk_level = "medium"
            rollback_text = (
                f"Preserve the previous commit/version of `{target_file}` before any approved change. "
                "If validation or post-change checks fail, revert to the prior artifact subject to engineer approval."
            )
        else:
            chg_target, chg_patch, chg_refs = _derive_change_or_config_target_and_patch(ctx)
            if not (chg_target and chg_patch):
                return []
            target_file, proposed_patch, refs = chg_target, chg_patch, _filter_valid(chg_refs + ctx.sup_ids, ctx.valid_ids)
            category = "restore_config"
            title = f"Review proposed configuration / version proposal for {target_file} (not applied)"
            desc = (
                f"Evidence-grounded change/configuration review proposal targeting `{target_file}`. "
                "Confirm against the last known-good baseline before approving any manual change."
            )
            risk_level = "high" if ctx.diagnosis.status == "probable" and ctx.evidenced_change_ids else "medium"
            rollback_text = (
                "Keep the current release/config snapshot documented prior to any manual adjustment so "
                "engineers can roll forward or restore cleanly if unexpected behavior occurs."
            )

        impact_suffix = _format_impact_suffix(ctx.impacted_components)
        return [
            Recommendation(
                recommendation_id=next_id(),
                category=category,  # type: ignore[arg-type]
                title=title,
                description=desc,
                target_component=ctx.target_component,
                rationale=(
                    f"Target `{target_file}` is directly derived from retrieved read-only evidence "
                    f"({', '.join(refs[:5])}). Proposal only — TraceGate never edits files or executes changes."
                ),
                supporting_evidence_ids=refs,
                is_general_diagnostic_step=False,
                expected_outcome="Address the evidenced defect with minimal blast radius after human review and validation.",
                risk=risk_level,  # type: ignore[arg-type]
                risk_notes=(
                    f"Change proposal carries {risk_level} operational risk pending manual diff review."
                    + impact_suffix
                    + " Mandatory human approval required."
                ),
                preconditions=[
                    f"Verify the cited evidence and exact target `{target_file}` with the component owner.",
                    "Confirm schema, contract, and backward compatibility against downstream consumers.",
                    "Obtain explicit human approval before editing any repository, config, or deployment.",
                ],
                rollback_considerations=rollback_text,
                verification_steps=[
                    "Test the proposed change against representative input data covering the failing condition.",
                    "Verify schema and interface compatibility with upstream/downstream components.",
                    "Execute a dry run in a non-production/staging environment.",
                    "Confirm output data quality, error rate, and pipeline completion before production sign-off.",
                ],
                safe_to_consider=ctx.diagnosis.status == "supported",
                target_file=target_file,
                proposed_patch=proposed_patch,
                patch_status="proposed_not_applied",
                impacted_components=list(ctx.impacted_components),
            )
        ]


class EvidencedRollbackRule:
    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        return diagnosis_status in {"probable", "supported"} and bool(ctx.evidenced_change_ids)

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        is_only_probable = ctx.diagnosis.status == "probable"
        target_file, proposed_patch, _ = _derive_change_or_config_target_and_patch(ctx)
        return [
            Recommendation(
                recommendation_id=next_id(),
                category="rollback_change",
                title="Consider rolling back the evidenced recent change (recommendation only)",
                description="If human review confirms the preceding change introduced the failure, prepare a controlled rollback to the previous known-good version. TraceGate will NOT execute this rollback.",
                target_component=ctx.target_component,
                rationale=(
                    "Change-history evidence precedes failure onset. "
                    + (
                        "Note: current evidence shows temporal correlation only, not confirmed causation."
                        if is_only_probable
                        else "Evidence supports evaluating rollback after human diff review."
                    )
                ),
                supporting_evidence_ids=ctx.evidenced_change_ids,
                is_general_diagnostic_step=False,
                expected_outcome="Restore prior known-good behavior if the recent change caused the regression.",
                risk="high" if is_only_probable else "medium",
                risk_notes=(
                    "WARNING: Rollback is potentially disruptive and may revert unrelated fixes or fail if schema/data migrations are not backward compatible."
                    + _format_impact_suffix(ctx.impacted_components)
                    + " Mandatory human approval required."
                ),
                preconditions=[
                    "Confirm via change diff and logs that the change actually caused the failure.",
                    "Verify the previous version is available and compatible with current data/schema state.",
                    "Obtain explicit human approval from the service owner before executing manually.",
                ],
                rollback_considerations="If rolling back introduces new issues, keep the failed release artifact available for controlled roll-forward after patching.",
                verification_steps=[
                    "Validate health in staging/non-production first when feasible.",
                    "Monitor failure metrics and execution status after approved manual rollback.",
                ],
                safe_to_consider=not is_only_probable,
                target_file=target_file,
                proposed_patch=proposed_patch,
                patch_status="proposed_not_applied",
                impacted_components=list(ctx.impacted_components),
            )
        ]


class GuardedRetryRule:
    def applies(self, diagnosis_status: str, ctx: RecommendationContext) -> bool:
        return diagnosis_status in {"probable", "supported"}

    def build(self, ctx: RecommendationContext, next_id: Callable[[], str]) -> list[Recommendation]:
        return [
            Recommendation(
                recommendation_id=next_id(),
                category="retry_or_replay",
                title="Consider a manual retry only after confirming idempotency (recommendation only)",
                description="Only after the underlying issue is understood and addressed, a human engineer may consider re-running the failed job manually. Do not retry blindly.",
                target_component=ctx.target_component,
                rationale="Retrying before fixing the cause or confirming idempotency can duplicate records or corrupt downstream data.",
                supporting_evidence_ids=ctx.sup_ids,
                is_general_diagnostic_step=not bool(ctx.sup_ids),
                expected_outcome="Recover missed processing once the root condition is resolved.",
                risk="medium",
                risk_notes="WARNING: Duplicate processing and data-integrity risks are unknown unless idempotency/deduplication is confirmed by the component owner.",
                preconditions=[
                    "Confirm the underlying failure cause has been resolved or mitigated.",
                    "Verify job idempotency, transactional guarantees, and partial-write state.",
                    "Confirm downstream consumers can safely handle replay if partial output exists.",
                ],
                rollback_considerations="Capture pre-retry row counts/checkpoints so any unintended duplicates can be isolated.",
                verification_steps=[
                    "Validate record counts, schema conformance, and pipeline completion status in a non-production check first.",
                    "Confirm no duplicate keys or corrupted aggregates appear downstream.",
                ],
                safe_to_consider=False,
            )
        ]


DEFAULT_RECOMMENDATION_RULES: tuple[RecommendationRule, ...] = (
    InsufficientEvidenceRule(),
    ConflictingEvidenceRule(),
    NeedsReviewRule(),
    VerifyLeadingHypothesisRule(),
    ProposedChangeFixRule(),
    DependencyCheckRule(),
    EvidencedRollbackRule(),
    GuardedRetryRule(),
)


def generate_recommendations(
    incident: dict[str, Any],
    diagnosis: Diagnosis,
    evidence_records: list[dict[str, Any]],
    *,
    tool_policy: ToolPolicy | None = None,
    blast_radius: dict[str, Any] | None = None,
    rules: tuple[RecommendationRule, ...] = DEFAULT_RECOMMENDATION_RULES,
) -> list[Recommendation]:
    """Generate safe, non-executing remediation recommendations via Strategy rules."""
    policy = tool_policy if tool_policy is not None else ToolPolicy()
    if policy.mode != "read_only" or policy.remediation_execution_enabled:
        raise PolicyViolationError(
            "Recommendation engine requires read-only policy with remediation execution disabled."
        )

    record_by_id = {
        rec["evidence_id"]: rec
        for rec in evidence_records
        if isinstance(rec, dict) and isinstance(rec.get("evidence_id"), str)
    }
    valid_ids = set(record_by_id.keys())
    context = incident.get("context") if isinstance(incident.get("context"), dict) else {}
    raw_component = context.get("component")
    target_component = raw_component.strip() if isinstance(raw_component, str) and raw_component.strip() else "unknown_component"

    sup_ids = _filter_valid(diagnosis.supporting_evidence_ids, valid_ids)
    con_ids = _filter_valid(diagnosis.contradicting_evidence_ids, valid_ids)
    earliest_ids = [diagnosis.earliest_failure_evidence_id] if diagnosis.earliest_failure_evidence_id in valid_ids else []

    ctx = RecommendationContext(
        target_component=target_component,
        diagnosis=diagnosis,
        sup_ids=sup_ids,
        con_ids=con_ids,
        earliest_ids=earliest_ids,
        evidenced_change_ids=[eid for eid in sup_ids if record_by_id[eid].get("source_type") == "change_history"],
        evidenced_dep_ids=[eid for eid in sup_ids if record_by_id[eid].get("source_type") == "dependency_health"],
        evidenced_code_ids=[
            eid for eid, rec in record_by_id.items()
            if rec.get("source_type") == "source_code" and ((rec.get("metadata") or {}).get("file_path"))
        ],
        evidenced_config_ids=[
            eid for eid, rec in record_by_id.items()
            if rec.get("source_type") == "configuration"
        ],
        valid_ids=valid_ids,
        record_by_id=record_by_id,
        blast_radius=blast_radius,
    )

    recs: list[Recommendation] = []

    def next_id() -> str:
        return f"REC-{len(recs) + 1:03d}"

    for rule in rules:
        if rule.applies(diagnosis.status, ctx):
            recs.extend(rule.build(ctx, next_id))

    # Propagate traced downstream blast radius onto every recommendation honestly.
    if ctx.impacted_components:
        recs = [
            rec if rec.impacted_components else rec.model_copy(update={"impacted_components": list(ctx.impacted_components)})
            for rec in recs
        ]

    return recs
