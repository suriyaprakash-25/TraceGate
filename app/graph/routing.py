from app.graph.state import InvestigationState


def route_after_normalize_signal(state: InvestigationState) -> str:
    """Abort immediately if a caller attempts to bypass read-only policy."""
    if state.get("policy_error"):
        return "policy_error"
    return "validate_signal"


def route_after_validate_signal(state: InvestigationState) -> str:
    """Stop immediately on safety-policy violation or invalid input."""
    if state.get("policy_error"):
        return "policy_error"
    if state.get("validation_errors"):
        return "invalid"
    return "load_evidence"


def route_after_load_evidence(state: InvestigationState) -> str:
    """Abort safely on policy failure; otherwise always redact before classification."""
    if state.get("policy_error"):
        return "policy_error"
    return "redact_evidence"


def route_after_classify_signal(state: InvestigationState) -> str:
    """
    Route based on deterministic classification label:
    - `confirmed_incident` -> continue full investigation
    - `likely_false_alarm` -> false-alarm report, stop
    - `needs_human_review` -> uncertainty report, stop
    - `invalid_input`      -> validation report, stop
    """
    if state.get("policy_error"):
        return "policy_error"

    label = (state.get("classification") or {}).get("label")
    if label == "confirmed_incident":
        return "investigate_confirmed"
    return "stop_early"


def route_after_validate_diagnosis(state: InvestigationState) -> str:
    """
    Enforce policy gate and bounded investigation loop-back (PDF p.1):
    When diagnosis is `insufficient_evidence` and loop budget remains, loop
    back once to `investigate` and record the loop explicitly.
    """
    if state.get("policy_error"):
        return "policy_error"

    diag = state.get("diagnosis") or {}
    loop_count = int(state.get("loop_count", 0))
    max_loops = int(state.get("max_loops", 1))
    if diag.get("status") == "insufficient_evidence" and loop_count < max_loops:
        return "loop_investigate"
    return "recommend_remediation"
