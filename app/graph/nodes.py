from datetime import datetime, timezone
from typing import Any

from app.graph.state import IncidentState


def normalize_signal(state: IncidentState) -> dict[str, Any]:
    """Normalize the incoming incident without inventing information."""
    raw = state.get("raw_incident", {})
    signal = raw.get("signal", {})
    context = raw.get("context", {})

    normalized = {
        "incident_id": raw.get("incident_id"),
        "signal": signal,
        "context": context,
        "sources": raw.get("sources", {}),
        "received_at": datetime.now(timezone.utc).isoformat(),
    }

    return {"normalized_incident": normalized}


def validate_incident(state: IncidentState) -> dict[str, Any]:
    """Validate the minimum required incident information."""
    incident = state.get("normalized_incident", {})
    signal = incident.get("signal", {})

    errors = []

    if not incident.get("incident_id"):
        errors.append("Missing incident_id")

    if not isinstance(signal, dict):
        errors.append("Signal must be an object")
    else:
        if not signal.get("name"):
            errors.append("Missing signal name")
        if not signal.get("source"):
            errors.append("Missing signal source")
        if not signal.get("timestamp"):
            errors.append("Missing signal timestamp")

    return {"validation_errors": errors}


def detect_incident(state: IncidentState) -> dict[str, Any]:
    """
    Initial detection baseline.

    This node uses an explicit detection result when supplied.
    It does not assume that an unfamiliar signal is an incident.
    """
    signal = state.get("normalized_incident", {}).get("signal", {})
    supplied_result = signal.get("is_anomaly")

    if isinstance(supplied_result, bool):
        return {
            "is_incident": supplied_result,
            "incident_status": "confirmed" if supplied_result else "false_alarm",
        }

    return {
        "is_incident": None,
        "incident_status": "needs_review",
    }


def classify_incident(state: IncidentState) -> dict[str, Any]:
    """
    Preserve supplied classifications.
    Never invent a failure domain or severity.
    """
    incident = state.get("normalized_incident", {})
    context = incident.get("context", {})

    failure_domain = context.get("failure_domain", "unknown")
    severity = context.get("severity", "unassessed")

    return {
        "failure_domain": failure_domain,
        "severity": severity,
    }


def create_assessment(state: IncidentState) -> dict[str, Any]:
    """Create the initial structured assessment."""
    assessment = {
        "incident_id": state.get("normalized_incident", {}).get("incident_id"),
        "status": state.get("incident_status", "unknown"),
        "is_incident": state.get("is_incident"),
        "failure_domain": state.get("failure_domain", "unknown"),
        "severity": state.get("severity", "unassessed"),
        "validation_errors": state.get("validation_errors", []),
        "diagnosis_status": "not_started",
        "root_cause": None,
        "evidence": [],
        "message": (
            "Initial incident assessment completed. "
            "Root cause investigation has not yet started."
        ),
    }

    return {"assessment": assessment}


def create_validation_failure(state: IncidentState) -> dict[str, Any]:
    """Produce an explicit result for invalid input."""
    return {
        "assessment": {
            "status": "invalid_input",
            "is_incident": None,
            "diagnosis_status": "not_started",
            "validation_errors": state.get("validation_errors", []),
            "root_cause": None,
            "evidence": [],
        }
    }
