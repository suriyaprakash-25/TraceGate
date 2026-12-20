from typing import Any

from app.security.redaction import redact_text
from app.utils.time_utils import parse_optional_timestamp

parse_change_timestamp = parse_optional_timestamp


def read_changes_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Convert validated change-history records into redacted evidence observations.

    Diagnostic messages never echo raw untrusted text or secret values.
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Change history source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data", {})
    if isinstance(data, list):
        changes = data
    elif isinstance(data, dict):
        changes = data.get("changes")
        if not isinstance(changes, list):
            return {
                "observations": [],
                "skipped_count": 0,
                "diagnostics": ["Change history source 'data.changes' must be a list"],
                "status": "failed",
            }
    else:
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Change history source 'data' must be a list or object with 'changes'"],
            "status": "failed",
        }

    observations: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    skipped_count = 0

    for index, change in enumerate(changes, start=1):
        if not isinstance(change, dict):
            skipped_count += 1
            diagnostics.append(f"Change record #{index} skipped: expected object")
            continue

        change_id = change.get("change_id") or change.get("id")
        if not isinstance(change_id, str) or not change_id.strip():
            skipped_count += 1
            diagnostics.append(f"Change record #{index} skipped: missing or invalid 'change_id'")
            continue

        raw_ts = change.get("timestamp")
        parsed_ts = parse_change_timestamp(raw_ts)
        if raw_ts is not None and parsed_ts is None:
            diagnostics.append(f"Change record #{index}: invalid 'timestamp' ignored")

        change_type = change.get("change_type") or change.get("type") or "change"
        change_type = str(change_type).strip() if isinstance(change_type, str) and change_type.strip() else "change"
        component = change.get("component") if isinstance(change.get("component"), str) else None
        version = change.get("version") if isinstance(change.get("version"), str) else None
        previous_version = (
            change.get("previous_version") if isinstance(change.get("previous_version"), str) else None
        )
        raw_summary = change.get("summary") or change.get("description") or ""
        safe_summary = redact_text(str(raw_summary).strip()) if isinstance(raw_summary, str) else ""
        safe_author = (
            redact_text(change["author"].strip())
            if isinstance(change.get("author"), str) and change["author"].strip()
            else None
        )

        parts = [f"Change '{change_id}' ({change_type})"]
        if component:
            parts.append(f"on component '{component}'")
        if previous_version and version:
            parts.append(f"version {previous_version} -> {version}")
        elif version:
            parts.append(f"version {version}")
        observation = " ".join(parts)
        if safe_summary:
            observation = f"{observation}: {safe_summary}"

        observations.append(
            {
                "source_type": "change_history",
                "timestamp": parsed_ts,
                "observation": observation,
                "relevance": "high",
                "metadata": {
                    "change_id": change_id,
                    "change_type": change_type,
                    "component": component,
                    "version": version,
                    "previous_version": previous_version,
                    "author": safe_author,
                    "source_provenance": source.get("source_name"),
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


def read_changes(source: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert validated change-history records into evidence observations."""
    return read_changes_with_diagnostics(source)["observations"]
