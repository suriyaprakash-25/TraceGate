from datetime import datetime, timezone
from typing import Any

from app.security.redaction import redact_text
from app.utils.constants import (
    FAILED_RUN_STATUSES,
    FAILURE_LOG_LEVELS,
    HEALTHY_RUN_STATUSES,
    UNHEALTHY_DEP_STATUSES,
    WARNING_LOG_LEVELS,
)
from app.utils.time_utils import format_utc_iso, parse_iso_datetime

_FAILURE_LOG_LEVELS = FAILURE_LOG_LEVELS
_WARNING_LOG_LEVELS = WARNING_LOG_LEVELS
_FAILED_RUN_STATUSES = FAILED_RUN_STATUSES
_HEALTHY_RUN_STATUSES = HEALTHY_RUN_STATUSES
_parse_datetime = parse_iso_datetime
_format_utc_iso = format_utc_iso


def _classify_event_type(record: dict[str, Any]) -> str:
    """Classify an evidence event using structured metadata only."""
    source_type = str(record.get("source_type", "unknown"))
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}

    if source_type == "application_log":
        level = str(metadata.get("level", "")).upper()
        if level in _FAILURE_LOG_LEVELS:
            return "failure"
        if level in _WARNING_LOG_LEVELS:
            return "warning"
        return "observation"

    if source_type == "execution_history":
        status = str(metadata.get("status", "")).upper()
        if status in _FAILED_RUN_STATUSES:
            return "failed_run"
        if status in _HEALTHY_RUN_STATUSES:
            return "run_completed"
        return "observation"

    if source_type == "metric":
        return "metric_observation"

    if source_type == "change_history":
        return "change_event"

    if source_type == "dependency_health":
        dep_status = str(metadata.get("dependency_status", "")).upper()
        if dep_status in UNHEALTHY_DEP_STATUSES:
            return "dependency_degraded"
        return "dependency_status"

    return "observation"


def _detect_metric_changes(
    ordered_events: list[dict[str, Any]],
    record_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Identify value changes across sequential observations of the same metric.

    Marked explicitly as `inferred_relationship` (temporal change, not proof of cause).
    """
    last_seen: dict[str, dict[str, Any]] = {}
    changes: list[dict[str, Any]] = []

    for event in ordered_events:
        if event["event_type"] != "metric_observation":
            continue
        eid = event["evidence_ids"][0]
        record = record_by_id.get(eid, {})
        metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
        metric_name = metadata.get("metric_name")
        value = metadata.get("value")

        if not isinstance(metric_name, str) or isinstance(value, bool):
            continue
        if not isinstance(value, (int, float)):
            continue

        previous = last_seen.get(metric_name)
        if previous is not None and previous["value"] != value:
            changes.append(
                {
                    "metric_name": metric_name,
                    "previous_value": previous["value"],
                    "current_value": value,
                    "delta": value - previous["value"],
                    "from_timestamp": previous["timestamp"],
                    "to_timestamp": event["timestamp"],
                    "evidence_ids": [previous["evidence_id"], eid],
                    "relation_type": "inferred_relationship",
                    "description": (
                        f"Metric '{metric_name}' changed from {previous['value']} "
                        f"to {value} between observations"
                    ),
                }
            )

        last_seen[metric_name] = {
            "evidence_id": eid,
            "value": value,
            "timestamp": event["timestamp"],
        }

    return changes


def build_timeline(evidence_records: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Build a chronologically ordered, evidence-grounded incident timeline.

    - Aware timestamps (including mixed timezone offsets) are sorted by UTC instant.
    - Naive timestamps are preserved without inventing a timezone offset and sorted
      after aware timestamps with an explicit note.
    - Missing/invalid timestamps remain `None` and are sorted last.
    - Direct observations are kept distinct from inferred relationships.
    """
    sortable_rows: list[tuple[tuple[Any, ...], dict[str, Any], datetime | None, str]] = []
    record_by_id: dict[str, dict[str, Any]] = {}
    by_source: dict[str, list[str]] = {}
    by_component: dict[str, list[str]] = {}

    timestamped_count = 0
    untimestamped_count = 0
    naive_count = 0

    for record in evidence_records:
        if not isinstance(record, dict):
            continue

        evidence_id = record.get("evidence_id")
        if not isinstance(evidence_id, str) or not evidence_id.strip():
            continue

        record_by_id[evidence_id] = record
        parsed_dt, ts_status = _parse_datetime(record.get("timestamp"))

        if ts_status == "aware" and parsed_dt is not None:
            utc_dt = parsed_dt.astimezone(timezone.utc)
            sort_key: tuple[Any, ...] = (0, utc_dt, evidence_id)
            formatted_ts: str | None = _format_utc_iso(parsed_dt)
            timestamp_note: str | None = None
            timestamped_count += 1
        elif ts_status == "naive" and parsed_dt is not None:
            sort_key = (1, parsed_dt, evidence_id)
            formatted_ts = parsed_dt.isoformat()
            timestamp_note = "timezone_missing"
            timestamped_count += 1
            naive_count += 1
            utc_dt = None
        else:
            sort_key = (2, datetime.max.replace(tzinfo=timezone.utc), evidence_id)
            formatted_ts = None
            timestamp_note = "timestamp_missing"
            untimestamped_count += 1
            utc_dt = None

        source_name = str(record.get("source_name") or "unknown")
        source_type = str(record.get("source_type") or "unknown")
        metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
        component = (
            metadata.get("component")
            if isinstance(metadata.get("component"), str) and metadata.get("component").strip()
            else "unknown"
        )

        by_source.setdefault(source_name, []).append(evidence_id)
        by_component.setdefault(component, []).append(evidence_id)

        event_type = _classify_event_type(record)
        description = redact_text(str(record.get("observation", "")))

        event: dict[str, Any] = {
            "timestamp": formatted_ts,
            "description": description,
            "evidence_ids": [evidence_id],
            "event_type": event_type,
            "relation_type": "direct_observation",
            "source_name": source_name,
            "source_type": source_type,
            "component": component,
        }
        if timestamp_note is not None:
            event["timestamp_note"] = timestamp_note

        sortable_rows.append((sort_key, event, utc_dt, ts_status))

    sortable_rows.sort(key=lambda item: item[0])

    events = [item[1] for item in sortable_rows]
    utc_by_eid: dict[str, datetime | None] = {
        item[1]["evidence_ids"][0]: item[2] for item in sortable_rows
    }

    # Identify first observed failure (prefer earliest aware timestamped failure).
    failure_events = [
        ev for ev in events if ev["event_type"] in {"failure", "failed_run"}
    ]
    first_failure = failure_events[0] if failure_events else None
    first_failure_utc = (
        utc_by_eid.get(first_failure["evidence_ids"][0]) if first_failure else None
    )

    preceding_warnings: list[dict[str, Any]] = []
    subsequent_effects: list[dict[str, Any]] = []
    failed_runs = [ev for ev in events if ev["event_type"] == "failed_run"]

    if first_failure is not None and first_failure_utc is not None:
        first_failure_id = first_failure["evidence_ids"][0]
        for ev in events:
            ev_id = ev["evidence_ids"][0]
            if ev_id == first_failure_id:
                continue
            ev_utc = utc_by_eid.get(ev_id)
            if ev_utc is None:
                continue
            if ev["event_type"] == "warning" and ev_utc < first_failure_utc:
                preceding_warnings.append(ev)
            elif ev_utc > first_failure_utc:
                subsequent_effects.append(ev)

    metric_changes = _detect_metric_changes(events, record_by_id)

    summary_lines: list[str] = []
    for ev in events:
        ts_label = ev["timestamp"] if ev["timestamp"] is not None else "unknown-time"
        eids = ", ".join(ev["evidence_ids"])
        summary_lines.append(f"[{ts_label}] ({ev['event_type']}) {ev['description']} [{eids}]")

    notes: list[str] = []
    if untimestamped_count > 0:
        notes.append(
            f"{untimestamped_count} evidence record(s) lacked valid timestamps and were placed last without inventing times."
        )
    if naive_count > 0:
        notes.append(
            f"{naive_count} evidence record(s) had timestamps without timezone offsets; exact UTC ordering cannot be guaranteed."
        )

    return {
        "events": events,
        "highlights": {
            "first_observed_failure": first_failure,
            "preceding_warnings": preceding_warnings,
            "related_metric_changes": metric_changes,
            "failed_runs": failed_runs,
            "subsequent_effects": subsequent_effects,
        },
        "inferred_relationships": metric_changes,
        "groups": {
            "by_source": by_source,
            "by_component": by_component,
        },
        "coverage": {
            "total_evidence": len(events),
            "timestamped_evidence": timestamped_count,
            "untimestamped_evidence": untimestamped_count,
            "naive_timestamp_evidence": naive_count,
            "valid_evidence_id_count": len(record_by_id),
        },
        "summary": summary_lines,
        "notes": notes,
    }


def validate_timeline_evidence_ids(
    timeline: dict[str, Any],
    valid_evidence_ids: set[str],
) -> list[str]:
    """Return any evidence IDs referenced in a timeline that do not exist in the registry."""
    missing: set[str] = set()

    for ev in timeline.get("events", []):
        for eid in ev.get("evidence_ids", []):
            if eid not in valid_evidence_ids:
                missing.add(eid)

    for rel in timeline.get("inferred_relationships", []):
        for eid in rel.get("evidence_ids", []):
            if eid not in valid_evidence_ids:
                missing.add(eid)

    for group_map in timeline.get("groups", {}).values():
        if isinstance(group_map, dict):
            for id_list in group_map.values():
                for eid in id_list:
                    if eid not in valid_evidence_ids:
                        missing.add(eid)

    return sorted(missing)
