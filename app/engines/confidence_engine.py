from typing import Any

from app.models.diagnosis import ConfidenceAssessment, ConfidenceLevel
from app.utils.constants import (
    CONF_CAP_CONFLICTING,
    CONF_CAP_CORRELATIONAL,
    CONF_CAP_SYMPTOM_ONLY,
    CONF_PENALTY_CONTRADICTION_MAX,
    CONF_PENALTY_CONTRADICTION_UNIT,
    CONF_PENALTY_MISSING_MAX,
    CONF_PENALTY_MISSING_UNIT,
    CONF_THRESHOLD_HIGH,
    CONF_THRESHOLD_MEDIUM,
    CONF_WEIGHT_CAUSAL_CORRELATIONAL,
    CONF_WEIGHT_CAUSAL_STRONG,
    CONF_WEIGHT_CORROB_1,
    CONF_WEIGHT_CORROB_2,
    CONF_WEIGHT_CORROB_3PLUS,
    CONF_WEIGHT_QUALITY_FULL,
    CONF_WEIGHT_QUALITY_PARTIAL,
    CONF_WEIGHT_TIMELINE_ORDERED,
    CONF_WEIGHT_TIMELINE_PARTIAL,
)


def _apply_confidence_cap(
    score: float,
    *,
    diagnosis_status: str,
    contradicting_evidence_count: int,
    causal_evidence_strength: str,
) -> tuple[float, str | None]:
    if diagnosis_status == "conflicting_evidence" or contradicting_evidence_count > 0:
        if score > CONF_CAP_CONFLICTING:
            return CONF_CAP_CONFLICTING, "contradicting_evidence_cap"
    elif causal_evidence_strength == "none" or diagnosis_status == "insufficient_evidence":
        if score > CONF_CAP_SYMPTOM_ONLY:
            return CONF_CAP_SYMPTOM_ONLY, "symptom_only_no_causal_mechanism_cap"
    elif causal_evidence_strength == "correlational":
        if score > CONF_CAP_CORRELATIONAL:
            return CONF_CAP_CORRELATIONAL, "temporal_correlation_not_proof_cap"
    return score, None


def _score_to_level(score: float) -> ConfidenceLevel:
    if score < CONF_THRESHOLD_MEDIUM:
        return "low"
    if score < CONF_THRESHOLD_HIGH:
        return "medium"
    return "high"


def assess_confidence(
    *,
    supporting_source_types: list[str],
    supporting_evidence_count: int,
    contradicting_evidence_count: int,
    missing_sources: list[str],
    has_partial_sources: bool,
    has_ordered_timestamps: bool,
    causal_evidence_strength: str,
    diagnosis_status: str,
) -> ConfidenceAssessment:
    """
    Compute a transparent, rubric-based engineering confidence estimate.

    NOTE: NOT a statistically calibrated probability (`is_calibrated_probability=False`).
    """
    if supporting_evidence_count == 0:
        return ConfidenceAssessment(
            score=None,
            level="low",
            rationale=(
                "No supporting evidence is available to score a root-cause hypothesis. "
                "Confidence is intentionally left unset rather than fabricated."
            ),
            rubric_breakdown={
                "evidence_quality": 0.0,
                "independent_corroboration": 0.0,
                "causal_depth": 0.0,
                "temporal_ordering": 0.0,
                "contradiction_penalty": 0.0,
                "missing_source_penalty": 0.0,
                "cap_applied": "no_supporting_evidence",
            },
            is_calibrated_probability=False,
        )

    evidence_quality = CONF_WEIGHT_QUALITY_PARTIAL if has_partial_sources else CONF_WEIGHT_QUALITY_FULL

    unique_sources = len(set(supporting_source_types))
    if unique_sources >= 3:
        corroboration = CONF_WEIGHT_CORROB_3PLUS
    elif unique_sources == 2:
        corroboration = CONF_WEIGHT_CORROB_2
    elif unique_sources == 1:
        corroboration = CONF_WEIGHT_CORROB_1
    else:
        corroboration = 0.0

    if causal_evidence_strength == "strong":
        causal_depth = CONF_WEIGHT_CAUSAL_STRONG
    elif causal_evidence_strength == "correlational":
        causal_depth = CONF_WEIGHT_CAUSAL_CORRELATIONAL
    else:
        causal_depth = 0.0

    temporal_ordering = CONF_WEIGHT_TIMELINE_ORDERED if has_ordered_timestamps else CONF_WEIGHT_TIMELINE_PARTIAL
    contradiction_penalty = min(
        CONF_PENALTY_CONTRADICTION_MAX,
        CONF_PENALTY_CONTRADICTION_UNIT * contradicting_evidence_count,
    )
    missing_source_penalty = min(
        CONF_PENALTY_MISSING_MAX,
        CONF_PENALTY_MISSING_UNIT * len(missing_sources),
    )

    raw_score = (
        evidence_quality
        + corroboration
        + causal_depth
        + temporal_ordering
        - contradiction_penalty
        - missing_source_penalty
    )
    bounded = max(0.0, min(1.0, raw_score))
    capped, cap_applied = _apply_confidence_cap(
        bounded,
        diagnosis_status=diagnosis_status,
        contradicting_evidence_count=contradicting_evidence_count,
        causal_evidence_strength=causal_evidence_strength,
    )
    score = round(capped, 2)
    level = _score_to_level(score)

    parts = [
        f"Score {score:.2f} ({level}) from transparent rubric:",
        f"evidence quality {evidence_quality:.2f},",
        f"independent corroboration {corroboration:.2f} ({unique_sources} source type(s)),",
        f"causal depth {causal_depth:.2f} ({causal_evidence_strength}),",
        f"temporal ordering {temporal_ordering:.2f},",
        f"contradiction penalty -{contradiction_penalty:.2f},",
        f"missing-source penalty -{missing_source_penalty:.2f}.",
    ]
    cap_notes = {
        "symptom_only_no_causal_mechanism_cap": (
            f"Capped at {CONF_CAP_SYMPTOM_ONLY:.2f} because available evidence confirms failure "
            "symptoms but does not establish the underlying cause."
        ),
        "temporal_correlation_not_proof_cap": (
            f"Capped at {CONF_CAP_CORRELATIONAL:.2f} because temporal correlation alone does not prove causation."
        ),
        "contradicting_evidence_cap": (
            f"Capped at {CONF_CAP_CONFLICTING:.2f} due to contradicting evidence."
        ),
    }
    if cap_applied in cap_notes:
        parts.append(cap_notes[cap_applied])

    return ConfidenceAssessment(
        score=score,
        level=level,
        rationale=" ".join(parts),
        rubric_breakdown={
            "evidence_quality": evidence_quality,
            "independent_corroboration": corroboration,
            "unique_supporting_source_types": unique_sources,
            "causal_depth": causal_depth,
            "causal_evidence_strength": causal_evidence_strength,
            "temporal_ordering": temporal_ordering,
            "contradiction_penalty": contradiction_penalty,
            "missing_source_penalty": missing_source_penalty,
            "cap_applied": cap_applied,
        },
        is_calibrated_probability=False,
    )
