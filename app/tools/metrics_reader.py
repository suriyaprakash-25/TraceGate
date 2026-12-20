import math
from typing import Any

from app.utils.time_utils import parse_optional_timestamp

parse_metric_timestamp = parse_optional_timestamp


def _is_valid_metric_number(value: Any) -> bool:
    """Accept finite int/float values and explicitly reject booleans."""
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def read_metrics_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Convert validated metric records into observations with safe diagnostics.

    Rejects booleans, non-numeric values, and non-finite numbers for metric values.
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Metrics source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data", {})
    if not isinstance(data, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Metrics source 'data' must be an object"],
            "status": "failed",
        }

    metrics = data.get("metrics")
    if not isinstance(metrics, list):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Metrics source 'data.metrics' must be a list"],
            "status": "failed",
        }

    observations: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    skipped_count = 0

    for index, metric in enumerate(metrics, start=1):
        if not isinstance(metric, dict):
            skipped_count += 1
            diagnostics.append(f"Metric record #{index} skipped: expected object")
            continue

        name = metric.get("name") if metric.get("name") is not None else metric.get("metric")
        if not isinstance(name, str) or not name.strip():
            skipped_count += 1
            diagnostics.append(f"Metric record #{index} skipped: missing or invalid 'name'")
            continue

        value = metric.get("value")
        if not _is_valid_metric_number(value):
            skipped_count += 1
            diagnostics.append(
                f"Metric record #{index} skipped: 'value' must be a finite number (booleans rejected)"
            )
            continue

        raw_timestamp = metric.get("timestamp")
        parsed_timestamp = parse_metric_timestamp(raw_timestamp)
        if raw_timestamp is not None and parsed_timestamp is None:
            diagnostics.append(f"Metric record #{index}: invalid 'timestamp' ignored")

        unit = metric.get("unit")
        if unit is not None and not isinstance(unit, str):
            unit = None
            diagnostics.append(f"Metric record #{index}: non-string 'unit' ignored")

        metadata: dict[str, Any] = {
            "metric_name": name,
            "value": value,
            "record_number": index,
            "untrusted_content": True,
        }
        if unit:
            metadata["unit"] = unit

        observations.append(
            {
                "source_type": "metric",
                "timestamp": parsed_timestamp,
                "observation": f"Metric '{name}' recorded value {value}",
                "relevance": "medium",
                "metadata": metadata,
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


def read_metrics(source: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert validated metric records into evidence observations."""
    return read_metrics_with_diagnostics(source)["observations"]
