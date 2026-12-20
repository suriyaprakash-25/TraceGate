from typing import Any

from app.utils.constants import FAILED_RUN_STATUSES
from app.utils.time_utils import parse_optional_timestamp

parse_history_timestamp = parse_optional_timestamp


def read_execution_history_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Convert validated execution-history records into observations with safe diagnostics.
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Execution history source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data", {})
    if not isinstance(data, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Execution history source 'data' must be an object"],
            "status": "failed",
        }

    runs = data.get("runs")
    if not isinstance(runs, list):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Execution history source 'data.runs' must be a list"],
            "status": "failed",
        }

    observations: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    skipped_count = 0

    for index, run in enumerate(runs, start=1):
        if not isinstance(run, dict):
            skipped_count += 1
            diagnostics.append(f"Execution record #{index} skipped: expected object")
            continue

        run_id = run.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            skipped_count += 1
            diagnostics.append(f"Execution record #{index} skipped: missing or invalid 'run_id'")
            continue

        raw_status = run.get("status")
        if isinstance(raw_status, str) and raw_status.strip():
            status_text = raw_status.strip()
        elif raw_status is None:
            status_text = "UNKNOWN"
            diagnostics.append(f"Execution record #{index}: missing 'status' defaulted to UNKNOWN")
        else:
            status_text = "UNKNOWN"
            diagnostics.append(f"Execution record #{index}: non-string 'status' defaulted to UNKNOWN")

        component = run.get("component")
        if component is not None and not isinstance(component, str):
            component = None
            diagnostics.append(f"Execution record #{index}: non-string 'component' ignored")

        started_at = run.get("started_at")
        ended_at = run.get("ended_at")
        timestamp_raw = ended_at if ended_at is not None else started_at
        parsed_timestamp = parse_history_timestamp(timestamp_raw)
        if timestamp_raw is not None and parsed_timestamp is None:
            diagnostics.append(f"Execution record #{index}: invalid timestamp ignored")

        if component:
            observation = (
                f"Execution run '{run_id}' for component '{component}' "
                f"ended with status {status_text}"
            )
        else:
            observation = f"Execution run '{run_id}' ended with status {status_text}"

        observations.append(
            {
                "source_type": "execution_history",
                "timestamp": parsed_timestamp,
                "observation": observation,
                "relevance": (
                    "high"
                    if status_text.upper() in FAILED_RUN_STATUSES
                    else "medium"
                ),
                "metadata": {
                    "run_id": run_id,
                    "component": component,
                    "status": status_text,
                    "started_at": started_at if isinstance(started_at, str) else None,
                    "ended_at": ended_at if isinstance(ended_at, str) else None,
                    "record_number": index,
                    "untrusted_content": True,
                },
            }
        )

    if not observations and (skipped_count > 0 or diagnostics):
        status = "failed"
    elif skipped_count > 0 or diagnostics:
        status = "partial"
    else:
        status = "success"

    return {
        "observations": observations,
        "skipped_count": skipped_count,
        "diagnostics": diagnostics,
        "status": status,
    }


def read_execution_history(source: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert validated execution-history records into evidence observations."""
    return read_execution_history_with_diagnostics(source)["observations"]
