from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    evidence_id: str
    source_type: Literal[
        "application_log",
        "metric",
        "execution_history",
        "configuration",
        "change_history",
        "dependency_health",
        "source_code",
        "past_incident",
        "unknown",
    ]
    source_name: str
    timestamp: datetime | None = None
    observation: str
    relevance: Literal[
        "high",
        "medium",
        "low",
        "unknown",
    ] = "unknown"
    retrieval_status: Literal[
        "success",
        "partial",
        "failed",
    ] = "success"
    metadata: dict[str, Any] = Field(default_factory=dict)
