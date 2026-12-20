from typing import Any

from app.utils.constants import FAILURE_LOG_LEVELS
from app.utils.time_utils import parse_optional_timestamp

# Preserved alias for backward compatibility.
parse_timestamp = parse_optional_timestamp


def read_logs_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Convert validated JSONL log records into observations with safe diagnostics.

    Diagnostic messages never echo raw untrusted log text.
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Log source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data", [])
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        records = data.get("records")
        if not isinstance(records, list):
            return {
                "observations": [],
                "skipped_count": 0,
                "diagnostics": ["Log source 'data.records' must be a list"],
                "status": "failed",
            }
    else:
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Log source 'data' must be a list or object with 'records'"],
            "status": "failed",
        }

    observations: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    skipped_count = 0

    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            skipped_count += 1
            diagnostics.append(f"Log record #{index} skipped: expected object")
            continue

        message = record.get("message")
        if not isinstance(message, str) or not message.strip():
            skipped_count += 1
            diagnostics.append(f"Log record #{index} skipped: missing or invalid 'message'")
            continue

        raw_timestamp = record.get("timestamp")
        parsed_timestamp = parse_timestamp(raw_timestamp)
        if raw_timestamp is not None and parsed_timestamp is None:
            diagnostics.append(f"Log record #{index}: invalid 'timestamp' ignored")

        raw_level = record.get("level")
        level = raw_level.strip() if isinstance(raw_level, str) and raw_level.strip() else "UNKNOWN"
        component = record.get("component")
        if component is not None and not isinstance(component, str):
            component = None
            diagnostics.append(f"Log record #{index}: non-string 'component' ignored")

        observations.append(
            {
                "source_type": "application_log",
                "timestamp": parsed_timestamp,
                "observation": message,
                "relevance": (
                    "high"
                    if level.upper() in FAILURE_LOG_LEVELS
                    else "medium"
                ),
                "metadata": {
                    "level": level,
                    "component": component,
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


def read_logs(source: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert validated JSONL log records into observations."""
    return read_logs_with_diagnostics(source)["observations"]
