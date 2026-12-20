from pydantic import BaseModel, Field


class FailureClassPlaybook(BaseModel):
    """Reusable investigation template for a failure class (PDF Rule 5)."""

    failure_class: str
    display_name: str
    description: str
    recommended_sources: list[str] = Field(default_factory=list)
    diagnostic_checks: list[str] = Field(default_factory=list)
    safe_verification_steps: list[str] = Field(default_factory=list)
    escalation_guidance: str
    is_generic_fallback: bool = False


class PlaybookRegistry:
    """
    Open/Closed registry of failure-class playbooks with automatic generic fallback.

    To add a new failure class without rewriting the agent, call `register()` with
    a new `FailureClassPlaybook` instance.
    """

    def __init__(self, fallback: FailureClassPlaybook) -> None:
        self._fallback = fallback
        self._playbooks: dict[str, FailureClassPlaybook] = {}

    def register(self, playbook: FailureClassPlaybook) -> None:
        self._playbooks[playbook.failure_class] = playbook

    def get(self, failure_class: str | None) -> FailureClassPlaybook:
        if failure_class and failure_class in self._playbooks:
            return self._playbooks[failure_class]
        return self._fallback

    def list_classes(self) -> list[str]:
        return sorted(self._playbooks.keys())


GENERIC_FALLBACK_PLAYBOOK = FailureClassPlaybook(
    failure_class="generic_fallback",
    display_name="Generic Unseen Failure Investigation",
    description="Evidence-first fallback strategy for unknown or novel failure classes.",
    recommended_sources=["logs", "metrics", "execution_history", "changes", "configuration", "dependencies", "code", "past_incidents"],
    diagnostic_checks=[
        "Verify signal corroboration across at least two independent sources.",
        "Identify earliest observed failure timestamp and preceding events.",
        "Compare recent changes, configuration diffs, and upstream/downstream health.",
        "Check historical incidents for recurring structural patterns without forcing a match.",
    ],
    safe_verification_steps=[
        "Gather missing telemetry or stack traces in read-only mode before proposing changes.",
        "Confirm blast radius across connected components.",
    ],
    escalation_guidance="Escalate to the owning service team when root cause remains unverified.",
    is_generic_fallback=True,
)


def build_default_playbook_registry() -> PlaybookRegistry:
    """Register playbooks for all 9 SHAASTRA 2027 PDF failure classes + generic fallback."""
    registry = PlaybookRegistry(fallback=GENERIC_FALLBACK_PLAYBOOK)

    playbooks = [
        FailureClassPlaybook(
            failure_class="data_pipeline",
            display_name="Data Pipeline Failures",
            description="Stalled, aborted, or failed batch/streaming pipeline runs.",
            recommended_sources=["logs", "metrics", "execution_history", "changes", "dependencies"],
            diagnostic_checks=["Confirm run failure status and stage", "Check preceding deployments/retries", "Trace upstream inputs and downstream table freshness"],
            safe_verification_steps=["Verify input availability and idempotency before any manual replay"],
            escalation_guidance="Escalate to Data Engineering on-call if data SLA is impacted.",
        ),
        FailureClassPlaybook(
            failure_class="schema_or_data_contract",
            display_name="Schema or Data-Contract Changes",
            description="Breaking column, type, nullability, or payload-contract drift.",
            recommended_sources=["logs", "changes", "configuration", "code", "past_incidents"],
            diagnostic_checks=["Compare producer vs consumer schema expectations", "Inspect recent contract/migration changes", "Identify downstream consumers impacted"],
            safe_verification_steps=["Validate contract diff against staging sample data (read-only)"],
            escalation_guidance="Escalate to upstream producer and schema governance owners.",
        ),
        FailureClassPlaybook(
            failure_class="sql_or_transformation",
            display_name="SQL or Transformation Errors",
            description="Syntax, type-cast, join explosion, or logical transformation failures.",
            recommended_sources=["logs", "code", "execution_history", "changes"],
            diagnostic_checks=["Inspect failing SQL/transformation snippet", "Correlate with recent repo commits", "Verify input row counts and nulls"],
            safe_verification_steps=["Dry-run proposed SQL fix in non-production sandbox"],
            escalation_guidance="Escalate to analytics engineering owner.",
        ),
        FailureClassPlaybook(
            failure_class="gcp_service_or_cloud",
            display_name="GCP Service Degradation or Misconfiguration",
            description="Cloud platform outage, quota exhaustion, or misconfigured cloud resource.",
            recommended_sources=["logs", "metrics", "configuration", "changes", "dependencies"],
            diagnostic_checks=["Check service error codes/quota telemetry", "Compare resource config against last known-good snapshot", "Verify regional/service health status"],
            safe_verification_steps=["Inspect cloud status and quotas before changing resource limits"],
            escalation_guidance="Escalate to Cloud Platform / SRE team.",
        ),
        FailureClassPlaybook(
            failure_class="auth_permissions_connectivity",
            display_name="Authentication, Permissions, or Connectivity",
            description="Expired credentials, IAM denials, DNS, firewall, or network timeouts.",
            recommended_sources=["logs", "configuration", "changes", "dependencies"],
            diagnostic_checks=["Check 401/403/timeout patterns (with secrets redacted)", "Inspect IAM/policy/network change history", "Verify certificate/token expiry metadata"],
            safe_verification_steps=["Verify least-privilege permissions and network reachability read-only"],
            escalation_guidance="Escalate to Security / IAM / Network owner (never relax policies broadly).",
        ),
        FailureClassPlaybook(
            failure_class="infrastructure_or_config",
            display_name="Infrastructure or Configuration Changes",
            description="Failures correlated with deployments, env vars, or resource-limit changes.",
            recommended_sources=["changes", "configuration", "logs", "metrics", "execution_history"],
            diagnostic_checks=["Confirm change timestamp strictly precedes failure onset", "Diff current vs previous config/version", "Assess rollback safety & backward compatibility"],
            safe_verification_steps=["Validate change diff in staging before approving manual rollback"],
            escalation_guidance="Escalate to release owner before any rollback.",
        ),
        FailureClassPlaybook(
            failure_class="api_or_dependency",
            display_name="API Failures, Rate Limits, or Dependency Issues",
            description="External/internal API 5xx, 429 throttling, latency spikes, or outages.",
            recommended_sources=["dependencies", "logs", "metrics", "execution_history"],
            diagnostic_checks=["Confirm upstream degradation precedes local failure", "Trace downstream blast radius", "Check retry/backoff behavior"],
            safe_verification_steps=["Verify dependency health recovery before manual rerun"],
            escalation_guidance="Escalate to upstream API/service owner.",
        ),
        FailureClassPlaybook(
            failure_class="data_quality",
            display_name="Data-Quality or Unexpected Source-Data Conditions",
            description="Unexpected nulls, duplicates, range anomalies, or stale source partitions.",
            recommended_sources=["metrics", "logs", "execution_history", "past_incidents"],
            diagnostic_checks=["Inspect anomaly metrics and partition freshness", "Compare with historical baseline incidents", "Trace affected downstream dashboards"],
            safe_verification_steps=["Quarantine/inspect suspect batch read-only before correcting"],
            escalation_guidance="Escalate to data steward / upstream source owner.",
        ),
        FailureClassPlaybook(
            failure_class="application_code",
            display_name="Framework or Application-Code Defects",
            description="Unhandled exceptions, regressions, dependency version bugs, or memory defects.",
            recommended_sources=["code", "changes", "logs", "execution_history", "past_incidents"],
            diagnostic_checks=["Inspect stack trace and relevant repo file snippet", "Correlate with recent commit/release", "Check similar past incidents"],
            safe_verification_steps=["Reproduce in unit/staging test; propose minimal non-applied diff"],
            escalation_guidance="Escalate to application repository maintainer.",
        ),
    ]
    for pb in playbooks:
        registry.register(pb)
    return registry
