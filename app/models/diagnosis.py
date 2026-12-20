from typing import Any, Literal

from pydantic import BaseModel, Field

DiagnosisStatus = Literal[
    "supported",
    "probable",
    "insufficient_evidence",
    "conflicting_evidence",
    "needs_human_review",
]

HypothesisStatus = Literal[
    "supported",
    "probable",
    "unresolved",
    "contradicted",
    "rejected",
]

ConfidenceLevel = Literal["low", "medium", "high"]

FailureDomain = Literal[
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
]

RelationType = Literal[
    "direct_observation",
    "inferred_relationship",
    "unverified_gap",
]


class CausalChainStep(BaseModel):
    step_number: int = Field(ge=1)
    description: str
    evidence_ids: list[str] = Field(default_factory=list)
    relation_type: RelationType
    timestamp: str | None = None


class Hypothesis(BaseModel):
    hypothesis_id: str
    title: str
    description: str
    failure_domain: FailureDomain = "unknown"
    status: HypothesisStatus
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    evidence_relationship: Literal[
        "direct_observation",
        "temporal_correlation",
        "causal_candidate",
        "unsupported",
    ] = "unsupported"
    rationale: str


class ConfidenceAssessment(BaseModel):
    score: float | None = Field(default=None, ge=0.0, le=1.0)
    level: ConfidenceLevel
    rationale: str
    rubric_breakdown: dict[str, Any] = Field(default_factory=dict)
    is_calibrated_probability: bool = False


class Diagnosis(BaseModel):
    status: DiagnosisStatus
    failure_domain: FailureDomain = "unknown"
    observed_summary: str
    earliest_failure_evidence_id: str | None = None
    root_cause_hypothesis: str | None = None
    selected_hypothesis_id: str | None = None
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    causal_chain: list[CausalChainStep] = Field(default_factory=list)
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    evidence_to_confirm_or_disprove: list[str] = Field(default_factory=list)
    correlation_notes: list[str] = Field(default_factory=list)
    confidence: ConfidenceAssessment
    validation_warnings: list[str] = Field(default_factory=list)
