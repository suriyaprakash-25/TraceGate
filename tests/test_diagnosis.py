from pathlib import Path

from app.adapters.bundle_adapter import BundleAdapter
from app.engines.classification_engine import classify_incident_signal
from app.engines.diagnosis_engine import (
    diagnose_incident,
    validate_diagnosis_evidence_ids,
)
from app.engines.evidence_collector import collect_evidence
from app.engines.timeline_engine import build_timeline
from app.models.diagnosis import (
    CausalChainStep,
    ConfidenceAssessment,
    Diagnosis,
    Hypothesis,
)


def _sample_incident():
    return {
        "incident_id": "INC-SYNTH",
        "signal": {
            "name": "pipeline_execution_failed",
            "source": "monitoring_system",
            "timestamp": "2026-12-20T10:42:00Z",
            "is_anomaly": True,
        },
        "context": {"component": "customer_etl", "environment": "staging"},
    }


def test_incident_001_returns_insufficient_evidence_honestly():
    bundle = BundleAdapter(Path("data/practice_incidents/incident_001")).load_bundle()
    evidence_result = collect_evidence(bundle)
    evidence = evidence_result["evidence"]
    valid_ids = {item["evidence_id"] for item in evidence}

    timeline = build_timeline(evidence)
    classification = classify_incident_signal(
        bundle["incident"], evidence, evidence_result["source_summary"]
    )
    diagnosis = diagnose_incident(
        bundle["incident"],
        evidence,
        timeline=timeline,
        classification=classification,
        source_summary=evidence_result["source_summary"],
    )

    assert diagnosis.status == "insufficient_evidence"
    assert diagnosis.root_cause_hypothesis is None
    assert diagnosis.failure_domain == "unknown"
    assert diagnosis.earliest_failure_evidence_id == "EV-0003"
    assert "EV-0003" in diagnosis.supporting_evidence_ids
    assert "EV-0008" in diagnosis.supporting_evidence_ids
    assert "configuration" in diagnosis.missing_evidence
    assert "changes" in diagnosis.missing_evidence
    assert "dependencies" in diagnosis.missing_evidence
    assert diagnosis.confidence.level == "low"
    assert diagnosis.confidence.score is not None and diagnosis.confidence.score <= 0.35
    assert diagnosis.confidence.is_calibrated_probability is False
    assert diagnosis.validation_warnings == []

    assert any(step.relation_type == "direct_observation" for step in diagnosis.causal_chain)
    assert any(step.relation_type == "unverified_gap" for step in diagnosis.causal_chain)
    for eid in diagnosis.supporting_evidence_ids + diagnosis.contradicting_evidence_ids:
        assert eid in valid_ids
    for step in diagnosis.causal_chain:
        for eid in step.evidence_ids:
            assert eid in valid_ids


def test_conflicting_evidence_produces_conflicting_status():
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Transformation execution failed",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "timestamp": "2026-12-20T10:42:05Z",
            "observation": "Run succeeded",
            "metadata": {"status": "SUCCESS"},
        },
    ]

    diagnosis = diagnose_incident(_sample_incident(), evidence)

    assert diagnosis.status == "conflicting_evidence"
    assert diagnosis.root_cause_hypothesis is None
    assert "EV-0001" in diagnosis.supporting_evidence_ids
    assert "EV-0002" in diagnosis.contradicting_evidence_ids
    assert diagnosis.confidence.level == "low"
    assert diagnosis.confidence.score is not None and diagnosis.confidence.score <= 0.30


def test_misleading_post_failure_change_is_rejected():
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Execution failed",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "change_history",
            "source_name": "changes",
            "timestamp": "2026-12-20T10:50:00Z",  # AFTER failure!
            "observation": "Config patch deployed at 10:50",
            "metadata": {"change_id": "CHG-99"},
        },
    ]

    diagnosis = diagnose_incident(_sample_incident(), evidence)

    assert diagnosis.status == "insufficient_evidence"
    assert diagnosis.root_cause_hypothesis is None
    change_hyp = [h for h in diagnosis.hypotheses if h.hypothesis_id == "HYP-002"]
    assert len(change_hyp) == 1
    assert change_hyp[0].status == "rejected"
    assert "EV-0002" in change_hyp[0].contradicting_evidence_ids
    assert "EV-0002" in diagnosis.contradicting_evidence_ids


def test_preceding_change_is_marked_temporal_correlation_not_certain_proof():
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "change_history",
            "source_name": "changes",
            "timestamp": "2026-12-20T10:35:00Z",  # BEFORE failure
            "observation": "Deployment v2.4.1 rolled out",
            "metadata": {"change_id": "CHG-10"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Execution failed",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0003",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "timestamp": "2026-12-20T10:42:05Z",
            "observation": "Run failed",
            "metadata": {"status": "FAILED"},
        },
    ]

    diagnosis = diagnose_incident(_sample_incident(), evidence)

    assert diagnosis.status == "probable"
    assert diagnosis.selected_hypothesis_id == "HYP-002"
    assert diagnosis.confidence.score is not None and diagnosis.confidence.score <= 0.65
    assert diagnosis.confidence.level != "high"
    assert any("temporal association" in note.lower() for note in diagnosis.correlation_notes)
    assert "EV-0001" in diagnosis.supporting_evidence_ids


def test_empty_evidence_returns_insufficient_with_unset_confidence_score():
    diagnosis = diagnose_incident(_sample_incident(), [])

    assert diagnosis.status == "insufficient_evidence"
    assert diagnosis.root_cause_hypothesis is None
    assert diagnosis.confidence.score is None
    assert diagnosis.confidence.level == "low"
    assert diagnosis.supporting_evidence_ids == []


def test_validate_diagnosis_strips_fabricated_ids_and_downgrades():
    fabricated = Diagnosis(
        status="supported",
        failure_domain="data_pipeline",
        observed_summary="Summary",
        earliest_failure_evidence_id="EV-FAKE-1",
        root_cause_hypothesis="Invented cause",
        selected_hypothesis_id="HYP-1",
        hypotheses=[
            Hypothesis(
                hypothesis_id="HYP-1",
                title="Fabricated",
                description="No real evidence",
                status="supported",
                supporting_evidence_ids=["EV-FAKE-2"],
                evidence_relationship="causal_candidate",
                rationale="Made up",
            )
        ],
        causal_chain=[
            CausalChainStep(
                step_number=1,
                description="Fake step",
                evidence_ids=["EV-FAKE-3"],
                relation_type="direct_observation",
            )
        ],
        supporting_evidence_ids=["EV-FAKE-2"],
        confidence=ConfidenceAssessment(
            score=0.95,
            level="high",
            rationale="Unverified",
        ),
    )

    validated = validate_diagnosis_evidence_ids(fabricated, {"EV-0001"})

    assert validated.status == "insufficient_evidence"
    assert validated.root_cause_hypothesis is None
    assert validated.selected_hypothesis_id is None
    assert validated.earliest_failure_evidence_id is None
    assert validated.supporting_evidence_ids == []
    assert validated.hypotheses[0].status == "rejected"
    assert validated.causal_chain == []
    assert validated.confidence.score is None
    assert validated.confidence.level == "low"
    assert len(validated.validation_warnings) >= 4


def test_false_alarm_healthy_evidence_needs_human_review():
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Run succeeded",
            "metadata": {"status": "SUCCESS"},
        }
    ]
    diagnosis = diagnose_incident(
        _sample_incident(),
        evidence,
        classification={"label": "likely_false_alarm"},
    )
    assert diagnosis.status == "needs_human_review"
    assert diagnosis.root_cause_hypothesis is None
    assert diagnosis.confidence.level == "low"


def test_preceding_change_with_explicit_causal_detail_exceeds_correlational_cap():
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_type": "change_history",
            "source_name": "changes",
            "timestamp": "2026-12-20T10:30:00Z",
            "observation": "Config updated before incident",
            "metadata": {"change_type": "config_change"},
        },
        {
            "evidence_id": "EV-0002",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": "2026-12-20T10:42:00Z",
            "observation": "Execution failed with explicit schema mismatch",
            "metadata": {"level": "ERROR", "error_detail": "Missing required column 'order_total'"},
        },
        {
            "evidence_id": "EV-0003",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "timestamp": "2026-12-20T10:42:05Z",
            "observation": "Run failed",
            "metadata": {"status": "FAILED"},
        },
    ]

    diagnosis = diagnose_incident(_sample_incident(), evidence)

    assert diagnosis.status == "supported"
    assert diagnosis.selected_hypothesis_id == "HYP-002"
    assert diagnosis.confidence.rubric_breakdown["causal_evidence_strength"] == "strong"
    assert diagnosis.confidence.rubric_breakdown["cap_applied"] is None
    assert diagnosis.confidence.score is not None and diagnosis.confidence.score > 0.65
    assert "EV-0001" in diagnosis.supporting_evidence_ids
