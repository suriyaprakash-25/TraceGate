"""Safe in-memory parser turning raw Slack / PagerDuty / terminal alert text into a read-only bundle."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from app.main import run_investigation
from app.utils.time_utils import parse_optional_timestamp, utc_now_iso

_ISO_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?")
_FAIL_WORD_RE = re.compile(
    r"(?i)\b(error|exception|failed|failure|timeout|crash|critical|fatal|401|403|429|500|502|503|504|denied|oom)\b"
)
_WARN_WORD_RE = re.compile(r"(?i)\b(warn|warning|degraded|slow|retry|lag|spike)\b")
_COMP_HINT_RE = re.compile(r"(?i)(?:service|component|pipeline|job|table)[:=]\s*([A-Za-z0-9_.-]{3,48})")


def _to_iso_utc(raw_value: str) -> str | None:
    parsed = parse_optional_timestamp(raw_value.replace(" ", "T"))
    if parsed is None:
        return None
    if isinstance(parsed, datetime):
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return str(parsed)


def parse_raw_alert_text(
    raw_text: str,
    *,
    component_hint: str = "",
    environment: str = "staging",
    source_name: str = "pasted_alert",
) -> dict[str, Any]:
    """
    Convert messy raw alert / Slack / log text into structured incident inputs.

    NOTE: Raw lines are intentionally passed through into `preloaded_evidence`
    so the LangGraph `redact_evidence` stage applies secret masking, prompt-injection
    detection, and `<untrusted_evidence>` escaping through the exact same trust boundary.
    Nothing is ever written to disk.
    """
    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    if not lines:
        raise ValueError("Paste at least one alert or log line to investigate.")

    # Best-effort timestamp & component extraction (never fabricates files or causes)
    detected_ts: str | None = None
    detected_component = (component_hint or "").strip()
    for ln in lines:
        if detected_ts is None:
            m_ts = _ISO_TS_RE.search(ln)
            if m_ts:
                parsed = _to_iso_utc(m_ts.group(0))
                if parsed is not None:
                    detected_ts = parsed
        if not detected_component:
            m_comp = _COMP_HINT_RE.search(ln)
            if m_comp:
                detected_component = m_comp.group(1).strip()

    anchor_ts = detected_ts or utc_now_iso()
    component = detected_component or "pasted_signal_component"
    env = (environment or "staging").strip().lower()

    evidence_records: list[dict[str, Any]] = []
    failure_hits = 0
    for idx, line in enumerate(lines[:50], start=1):
        m_ts = _ISO_TS_RE.search(line)
        line_ts = _to_iso_utc(m_ts.group(0)) if m_ts else anchor_ts
        if _FAIL_WORD_RE.search(line):
            level = "ERROR"
            failure_hits += 1
        elif _WARN_WORD_RE.search(line):
            level = "WARN"
        else:
            level = "INFO"

        evidence_records.append(
            {
                "evidence_id": f"EV-{idx:04d}",
                "source_name": "logs",
                "source_type": "application_log",
                "timestamp": line_ts,
                "observation": line[:600],
                "relevance": "high" if level == "ERROR" else "medium",
                "retrieval_status": "success",
                "metadata": {
                    "level": level,
                    "component": component,
                    "source_provenance": source_name,
                    "record_number": idx,
                    "untrusted_content": True,
                },
            }
        )

    # Emit one minimal signal payload honestly reflecting pasted telemetry.
    raw_incident: dict[str, Any] = {
        "incident_id": "PASTE-LIVE",
        "synthetic_data": False,
        "signal": {
            "name": "raw_alert_intake" if failure_hits == 0 else "pasted_error_signal",
            "source": source_name,
            "timestamp": anchor_ts,
            "is_anomaly": True,
        },
        "context": {
            "component": component,
            "environment": env,
        },
        "sources": {
            "logs": "pasted_inline",
        },
    }

    source_summary: dict[str, dict[str, Any]] = {
        "logs": {
            "status": "success",
            "records_collected": len(evidence_records),
            "skipped_records": max(0, len(lines) - 50),
            "error_count": 0,
            "diagnostics": [],
        },
        "metrics": {"status": "not_configured", "records_collected": 0, "skipped_records": 0, "error_count": 0, "diagnostics": []},
        "execution_history": {"status": "not_configured", "records_collected": 0, "skipped_records": 0, "error_count": 0, "diagnostics": []},
        "configuration": {"status": "not_configured", "records_collected": 0, "skipped_records": 0, "error_count": 0, "diagnostics": []},
        "changes": {"status": "not_configured", "records_collected": 0, "skipped_records": 0, "error_count": 0, "diagnostics": []},
        "dependencies": {"status": "not_configured", "records_collected": 0, "skipped_records": 0, "error_count": 0, "diagnostics": []},
        "code": {"status": "not_configured", "records_collected": 0, "skipped_records": 0, "error_count": 0, "diagnostics": []},
        "past_incidents": {"status": "not_configured", "records_collected": 0, "skipped_records": 0, "error_count": 0, "diagnostics": []},
    }

    return {
        "raw_incident": raw_incident,
        "preloaded_evidence": evidence_records,
        "preloaded_source_summary": source_summary,
        "lines_parsed": len(evidence_records),
        "failure_lines_detected": failure_hits,
        "component": component,
    }


def run_raw_alert_investigation(
    raw_text: str,
    *,
    component_hint: str = "",
    environment: str = "staging",
    deterministic_mode: bool = True,
) -> dict[str, Any]:
    """Parse pasted alert text and run the full 12-stage read-only LangGraph pipeline in memory."""
    parsed = parse_raw_alert_text(
        raw_text,
        component_hint=component_hint,
        environment=environment,
    )
    result = run_investigation(
        raw_incident=parsed["raw_incident"],
        preloaded_evidence=parsed["preloaded_evidence"],
        preloaded_source_summary=parsed["preloaded_source_summary"],
        deterministic_mode=deterministic_mode,
    )
    result["raw_intake_meta"] = {
        "lines_parsed": parsed["lines_parsed"],
        "failure_lines_detected": parsed["failure_lines_detected"],
        "component": parsed["component"],
    }
    return result
