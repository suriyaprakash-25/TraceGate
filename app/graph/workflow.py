from langgraph.graph import END, START, StateGraph

from app.graph.investigation_nodes import (
    build_approval_package_node,
    build_timeline_node,
    classify_signal_node,
    diagnose_root_cause_node,
    finalize_report_node,
    investigate_node,
    load_evidence_node,
    normalize_signal_node,
    recommend_remediation_node,
    redact_evidence_node,
    safe_error_report_node,
    validate_diagnosis_node,
    validate_signal_node,
)
from app.graph.nodes import (
    classify_incident,
    create_assessment,
    create_validation_failure,
    detect_incident,
    normalize_signal,
    validate_incident,
)
from app.graph.routing import (
    route_after_classify_signal,
    route_after_load_evidence,
    route_after_normalize_signal,
    route_after_validate_diagnosis,
    route_after_validate_signal,
)
from app.graph.state import IncidentState, InvestigationState


# ---------------------------------------------------------------------------
# Milestone 01 workflow (preserved for backward compatibility)
# ---------------------------------------------------------------------------

def route_after_validation(state: IncidentState) -> str:
    if state.get("validation_errors"):
        return "invalid"
    return "valid"


def route_after_detection(state: IncidentState) -> str:
    status = state.get("incident_status")

    if status == "false_alarm":
        return "report"

    if status == "needs_review":
        return "report"

    return "classify"


def build_workflow():
    """Build and compile the initial Milestone 01 TraceGate graph."""
    builder = StateGraph(IncidentState)

    builder.add_node("normalize", normalize_signal)
    builder.add_node("validate", validate_incident)
    builder.add_node("detect", detect_incident)
    builder.add_node("classify", classify_incident)
    builder.add_node("report", create_assessment)
    builder.add_node("invalid", create_validation_failure)

    builder.add_edge(START, "normalize")
    builder.add_edge("normalize", "validate")
    builder.add_conditional_edges(
        "validate",
        route_after_validation,
        {
            "valid": "detect",
            "invalid": "invalid",
        },
    )
    builder.add_conditional_edges(
        "detect",
        route_after_detection,
        {
            "classify": "classify",
            "report": "report",
        },
    )
    builder.add_edge("classify", "report")
    builder.add_edge("report", END)
    builder.add_edge("invalid", END)

    return builder.compile()


incident_graph = build_workflow()


# ---------------------------------------------------------------------------
# Phase 9 full 12-stage orchestrated investigation workflow
# ---------------------------------------------------------------------------

def build_investigation_workflow():
    """Build and compile the full read-only TraceGate investigation graph."""
    builder = StateGraph(InvestigationState)

    builder.add_node("normalize_signal", normalize_signal_node)
    builder.add_node("validate_signal", validate_signal_node)
    builder.add_node("load_evidence", load_evidence_node)
    builder.add_node("redact_evidence", redact_evidence_node)
    builder.add_node("classify_signal", classify_signal_node)
    builder.add_node("build_timeline", build_timeline_node)
    builder.add_node("investigate", investigate_node)
    builder.add_node("diagnose_root_cause", diagnose_root_cause_node)
    builder.add_node("validate_diagnosis", validate_diagnosis_node)
    builder.add_node("recommend_remediation", recommend_remediation_node)
    builder.add_node("build_approval_package", build_approval_package_node)
    builder.add_node("finalize_report", finalize_report_node)
    builder.add_node("safe_error_report", safe_error_report_node)

    builder.add_edge(START, "normalize_signal")
    builder.add_conditional_edges(
        "normalize_signal",
        route_after_normalize_signal,
        {
            "policy_error": "safe_error_report",
            "validate_signal": "validate_signal",
        },
    )

    builder.add_conditional_edges(
        "validate_signal",
        route_after_validate_signal,
        {
            "policy_error": "safe_error_report",
            "invalid": "finalize_report",
            "load_evidence": "load_evidence",
        },
    )

    builder.add_conditional_edges(
        "load_evidence",
        route_after_load_evidence,
        {
            "policy_error": "safe_error_report",
            "redact_evidence": "redact_evidence",
        },
    )

    builder.add_edge("redact_evidence", "classify_signal")

    builder.add_conditional_edges(
        "classify_signal",
        route_after_classify_signal,
        {
            "policy_error": "safe_error_report",
            "investigate_confirmed": "build_timeline",
            "stop_early": "finalize_report",
        },
    )

    builder.add_edge("build_timeline", "investigate")
    builder.add_edge("investigate", "diagnose_root_cause")
    builder.add_edge("diagnose_root_cause", "validate_diagnosis")

    builder.add_conditional_edges(
        "validate_diagnosis",
        route_after_validate_diagnosis,
        {
            "policy_error": "safe_error_report",
            "loop_investigate": "investigate",
            "recommend_remediation": "recommend_remediation",
        },
    )

    builder.add_edge("recommend_remediation", "build_approval_package")
    builder.add_edge("build_approval_package", "finalize_report")
    builder.add_edge("finalize_report", END)
    builder.add_edge("safe_error_report", END)

    return builder.compile()


investigation_graph = build_investigation_workflow()
