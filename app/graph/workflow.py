from langgraph.graph import END, START, StateGraph

from app.core.dependencies import InvestigationDependencies
from app.graph.investigation_nodes import make_investigation_nodes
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

def build_investigation_workflow(dependencies: InvestigationDependencies | None = None):
    """Build and compile the full read-only TraceGate investigation graph with DI support."""
    nodes = make_investigation_nodes(dependencies)
    builder = StateGraph(InvestigationState)

    for node_name, node_fn in nodes.items():
        builder.add_node(node_name, node_fn)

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
