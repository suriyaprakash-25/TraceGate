from typing import Literal

from pydantic import BaseModel, Field

RecommendationCategory = Literal[
    "inspect_verify",
    "retry_or_replay",
    "restore_config",
    "rollback_change",
    "check_dependency",
    "correct_data_or_schema",
    "escalate",
    "do_not_proceed",
]

RiskLevel = Literal["low", "medium", "high"]


class Recommendation(BaseModel):
    recommendation_id: str
    category: RecommendationCategory
    title: str
    description: str
    target_component: str
    rationale: str
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    is_general_diagnostic_step: bool = False
    expected_outcome: str
    risk: RiskLevel
    risk_notes: str
    preconditions: list[str] = Field(default_factory=list)
    rollback_considerations: str
    verification_steps: list[str] = Field(default_factory=list)
    safe_to_consider: bool
    target_file: str | None = None
    proposed_patch: str | None = None
    patch_status: Literal["proposed_not_applied"] = "proposed_not_applied"
    impacted_components: list[str] = Field(default_factory=list)
    human_approval_required: Literal[True] = True
    execution_status: Literal["not_executed"] = "not_executed"
    applied: Literal[False] = False
