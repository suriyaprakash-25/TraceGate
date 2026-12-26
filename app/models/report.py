from typing import Any, Literal

from pydantic import BaseModel, Field

from app.security.policy import READ_ONLY_MODE_LABEL


class ApprovalInfo(BaseModel):
    required: Literal[True] = True
    status: Literal["pending"] = "pending"
    approved_by: str | None = None
    approved_at: str | None = None


class SafetyInfo(BaseModel):
    mode: Literal["read_only"] = "read_only"
    label: str = READ_ONLY_MODE_LABEL
    actions_executed: list[str] = Field(default_factory=list)
    remediation_execution_enabled: Literal[False] = False


class ImpactAssessment(BaseModel):
    severity: str = "unassessed"
    basis: str
    caveat: str
    affected_component: str = "unknown"
    environment: str = "unknown"
    downstream_impact: str = "not_assessed"


class ApprovalPackage(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    investigation_id: str
    incident_id: str
    generated_at: str
    incident_summary: dict[str, Any] = Field(default_factory=dict)
    classification: dict[str, Any] = Field(default_factory=dict)
    impact_assessment: ImpactAssessment
    timeline: list[dict[str, Any]] = Field(default_factory=list)
    root_cause: dict[str, Any] = Field(default_factory=dict)
    confidence: dict[str, Any] = Field(default_factory=dict)
    supporting_evidence: list[dict[str, Any]] = Field(default_factory=list)
    contradicting_evidence: list[dict[str, Any]] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    blast_radius: dict[str, Any] | None = None
    past_incident_matches: list[dict[str, Any]] = Field(default_factory=list)
    playbook_used: str = "generic_fallback"
    loop_history: list[dict[str, Any]] = Field(default_factory=list)
    approval: ApprovalInfo = Field(default_factory=ApprovalInfo)
    safety: SafetyInfo = Field(default_factory=SafetyInfo)
    limitations: list[str] = Field(default_factory=list)
    run_metadata: dict[str, Any] = Field(default_factory=dict)
