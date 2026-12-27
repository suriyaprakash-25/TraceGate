from typing import Any, Literal

from app.reporting.integrity import compute_package_sha256
from app.security.redaction import redact_text
from app.utils.time_utils import utc_now_iso

HumanDecision = Literal[
    "approved_for_manual_execution",
    "rejected",
    "request_more_investigation",
]

ALLOWED_HUMAN_DECISIONS: frozenset[str] = frozenset(
    {
        "approved_for_manual_execution",
        "rejected",
        "request_more_investigation",
    }
)


def record_human_decision(
    package_dict: dict[str, Any],
    *,
    decision: HumanDecision,
    reviewer: str,
    notes: str = "",
) -> dict[str, Any]:
    """
    Record an explicit human-in-the-loop gate decision without executing anything.

    Always preserves `applied=False`, `execution_status="not_executed"`,
    `safety.mode="read_only"`, and `safety.actions_executed=[]`.
    """
    if decision not in ALLOWED_HUMAN_DECISIONS:
        raise ValueError(f"Unsupported human decision: {decision}")
    clean_reviewer = redact_text((reviewer or "").strip()) or "unspecified_reviewer"
    clean_notes = redact_text((notes or "").strip())

    updated = dict(package_dict)
    pkg_sha256 = compute_package_sha256(package_dict)
    updated["approval"] = {
        "required": True,
        "status": decision,
        "approved_by": clean_reviewer,
        "approved_at": utc_now_iso(),
        "reviewer_notes": clean_notes,
        "package_sha256": pkg_sha256,
        "executed": False,
    }
    safety = dict(updated.get("safety") or {})
    safety["mode"] = "read_only"
    safety["actions_executed"] = []
    safety["remediation_execution_enabled"] = False
    updated["safety"] = safety
    return updated
