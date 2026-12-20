from typing import Any, TypedDict


class IncidentState(TypedDict, total=False):
    # Original incident input (Milestone 01 workflow)
    raw_incident: dict[str, Any]

    # Normalized incident information
    normalized_incident: dict[str, Any]

    # Input validation
    validation_errors: list[str]

    # Detection results
    is_incident: bool | None
    incident_status: str

    # Classification results
    failure_domain: str
    severity: str

    # Final assessment
    assessment: dict[str, Any]


class TraceEntry(TypedDict):
    stage: str
    outcome: str
    detail: str
    duration_ms: float


class InvestigationState(TypedDict, total=False):
    # Input configuration
    bundle_path: str | None
    raw_incident: dict[str, Any]
    preloaded_evidence: list[dict[str, Any]]
    preloaded_source_summary: dict[str, dict[str, Any]]
    reference_time: str | None
    max_signal_age_hours: float
    seen_signal_keys: list[str]
    policy_override: dict[str, Any] | None
    deterministic_mode: bool

    # Normalized signal (redacted)
    normalized_signal: dict[str, Any]
    validation_errors: list[str]

    # Safety & policy boundary
    policy_error: str | None
    security_summary: dict[str, Any]
    llm_evidence_bundle: dict[str, Any]

    # Evidence collection (redacted only — never unredacted raw payloads)
    source_summary: dict[str, dict[str, Any]]
    source_errors: dict[str, Any]
    evidence_records: list[dict[str, Any]]
    evidence_ids: list[str]

    # Classification
    classification: dict[str, Any]

    # Timeline, blast radius, playbook & investigation loops
    timeline: dict[str, Any]
    blast_radius: dict[str, Any]
    past_incident_matches: list[dict[str, Any]]
    playbook_used: str
    investigation_context: dict[str, Any]
    loop_count: int
    max_loops: int
    loop_history: list[dict[str, Any]]
    seed: int

    # Diagnosis & confidence
    hypotheses: list[dict[str, Any]]
    diagnosis: dict[str, Any]
    confidence: dict[str, Any]

    # Recommendations & approval package
    recommendations: list[dict[str, Any]]
    approval_package: dict[str, Any]
    package_validation_errors: list[str]

    # Terminal outcome & audit metadata
    final_status: str
    final_report: dict[str, Any]
    warnings: list[str]
    limitations: list[str]
    trace: list[TraceEntry]
    run_metadata: dict[str, Any]
