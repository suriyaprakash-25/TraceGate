import math
from typing import Any

from app.security.redaction import redact_text
from app.utils.constants import UNHEALTHY_DEP_STATUSES
from app.utils.time_utils import parse_optional_timestamp

_UNHEALTHY_STATUSES = UNHEALTHY_DEP_STATUSES
parse_dependency_timestamp = parse_optional_timestamp


def _is_valid_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def read_dependencies_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Convert validated dependency-health records into redacted evidence observations.
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Dependencies source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data", {})
    if isinstance(data, list):
        dependencies = data
    elif isinstance(data, dict):
        dependencies = data.get("dependencies")
        if not isinstance(dependencies, list):
            return {
                "observations": [],
                "skipped_count": 0,
                "diagnostics": ["Dependencies source 'data.dependencies' must be a list"],
                "status": "failed",
            }
    else:
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Dependencies source 'data' must be a list or object with 'dependencies'"],
            "status": "failed",
        }

    observations: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    skipped_count = 0

    for index, dep in enumerate(dependencies, start=1):
        if not isinstance(dep, dict):
            skipped_count += 1
            diagnostics.append(f"Dependency record #{index} skipped: expected object")
            continue

        name = dep.get("name") or dep.get("service")
        if not isinstance(name, str) or not name.strip():
            skipped_count += 1
            diagnostics.append(f"Dependency record #{index} skipped: missing or invalid 'name'")
            continue

        raw_status = dep.get("status")
        if isinstance(raw_status, str) and raw_status.strip():
            dep_status = raw_status.strip().upper()
        else:
            dep_status = "UNKNOWN"
            diagnostics.append(f"Dependency record #{index}: missing or invalid 'status' defaulted to UNKNOWN")

        raw_ts = dep.get("timestamp")
        parsed_ts = parse_dependency_timestamp(raw_ts)
        if raw_ts is not None and parsed_ts is None:
            diagnostics.append(f"Dependency record #{index}: invalid 'timestamp' ignored")

        direction = dep.get("direction") if isinstance(dep.get("direction"), str) else "unknown"
        component = dep.get("component") if isinstance(dep.get("component"), str) else name
        version = dep.get("version") if isinstance(dep.get("version"), str) else None

        latency_ms = dep.get("latency_ms")
        if latency_ms is not None and not _is_valid_number(latency_ms):
            latency_ms = None
            diagnostics.append(f"Dependency record #{index}: non-numeric or boolean 'latency_ms' ignored")

        raw_detail = dep.get("detail") or dep.get("message") or ""
        safe_detail = redact_text(raw_detail.strip()) if isinstance(raw_detail, str) and raw_detail.strip() else ""

        observation = f"Dependency '{name}' ({direction}) reported status {dep_status}"
        if version:
            observation += f" (version {version})"
        if safe_detail:
            observation += f": {safe_detail}"

        observations.append(
            {
                "source_type": "dependency_health",
                "timestamp": parsed_ts,
                "observation": observation,
                "relevance": "high" if dep_status in _UNHEALTHY_STATUSES else "medium",
                "metadata": {
                    "dependency_name": name,
                    "component": component,
                    "direction": direction,
                    "dependency_status": dep_status,
                    "version": version,
                    "latency_ms": latency_ms,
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


def read_dependencies(source: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert validated dependency-health records into evidence observations."""
    return read_dependencies_with_diagnostics(source)["observations"]
