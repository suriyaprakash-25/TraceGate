"""Tamper-evident, redacted, plain-English Activity History (audit ledger) for TraceGate."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.security.redaction import redact_data, redact_text

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_LOG_PATH = _PROJECT_ROOT / "outputs" / "audit_log.jsonl"
_GENESIS_HASH = "0" * 64
_LOCK = threading.Lock()
_MEMORY_FALLBACK: list[dict[str, Any]] = []

EVENT_CATEGORIES: dict[str, str] = {
    "investigation_run": "Incident check",
    "human_decision": "Team decision",
    "security_event": "Safety protection",
    "chat_and_voice": "Question & voice",
    "prompt_export": "Fix prompt export",
    "ecosystem_action": "Connected workflow",
    "mcp_tool_call": "Connected tool check",
    "chaos_lab_run": "Safety stress test",
}

FILTER_GROUPS: dict[str, list[str] | None] = {
    "Everything": None,
    "Incident Checks": ["investigation_run"],
    "Approvals & Rejections": ["human_decision"],
    "Safety Protections": ["security_event", "chaos_lab_run"],
    "Questions & Voice": ["chat_and_voice", "prompt_export"],
    "Other Tools": ["ecosystem_action", "mcp_tool_call"],
}

DEFAULT_OPERATOR = "On-Call Engineer (Local)"


def _resolve_log_path(log_path: Path | None = None) -> Path:
    if log_path is not None:
        return log_path
    env_override = os.getenv("TRACEGATE_AUDIT_LOG_PATH", "").strip()
    if env_override:
        return Path(env_override)
    return _DEFAULT_LOG_PATH


def _compute_entry_hash(entry_without_hash: dict[str, Any]) -> str:
    canonical = json.dumps(entry_without_hash, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                raw = line.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                    if isinstance(obj, dict):
                        entries.append(obj)
                except json.JSONDecodeError:
                    # Preserve corrupted row marker so integrity checker catches tampering.
                    entries.append({"_corrupt_line": raw[:200], "entry_hash": "CORRUPT", "prev_hash": ""})
    except OSError:
        return []
    return entries


def _clean_details(details: dict[str, Any] | None) -> dict[str, Any]:
    if not details:
        return {}
    safe, _ = redact_data(details)
    return safe if isinstance(safe, dict) else {"value": str(safe)}


def load_audit_events(log_path: Path | None = None) -> list[dict[str, Any]]:
    """Return all recorded audit entries in chronological order."""
    path = _resolve_log_path(log_path)
    with _LOCK:
        disk_entries = _read_jsonl(path)
        if disk_entries or path.is_file():
            return disk_entries
        return list(_MEMORY_FALLBACK)


def record_audit_event(
    *,
    event_type: str,
    summary: str,
    actor: str = "",
    incident_id: str | None = None,
    status_tone: str = "accent",
    details: dict[str, Any] | None = None,
    log_path: Path | None = None,
    timestamp_utc: str | None = None,
) -> dict[str, Any]:
    """
    Append one redacted, hash-chained audit record.

    Always sets `actions_executed = 0` to match TraceGate's read-only guarantee.
    Falls back cleanly to memory if disk storage is unavailable (e.g., read-only cloud).
    """
    safe_event_type = event_type if event_type in EVENT_CATEGORIES else "ecosystem_action"
    safe_actor = redact_text((actor or "").strip()) or DEFAULT_OPERATOR
    safe_summary = redact_text((summary or "").strip()) or EVENT_CATEGORIES[safe_event_type]
    safe_incident = redact_text(str(incident_id).strip()) if incident_id else ""
    safe_tone = status_tone if status_tone in ("ok", "accent", "warn", "danger", "neutral") else "accent"
    safe_details = _clean_details(details)
    ts = timestamp_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")

    path = _resolve_log_path(log_path)
    with _LOCK:
        existing = _read_jsonl(path) if path.is_file() else list(_MEMORY_FALLBACK)
        seq = len(existing) + 1
        prev_hash = str(existing[-1].get("entry_hash") or _GENESIS_HASH) if existing else _GENESIS_HASH

        payload: dict[str, Any] = {
            "seq": seq,
            "timestamp_utc": ts,
            "actor": safe_actor[:80],
            "event_type": safe_event_type,
            "category_label": EVENT_CATEGORIES[safe_event_type],
            "incident_id": safe_incident[:64],
            "status_tone": safe_tone,
            "summary": safe_summary[:400],
            "actions_executed": 0,
            "details": safe_details,
            "prev_hash": prev_hash,
        }
        entry = dict(payload)
        entry["entry_hash"] = _compute_entry_hash(payload)

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            _MEMORY_FALLBACK.append(entry)
    return entry


def verify_audit_chain(entries: list[dict[str, Any]] | None = None, *, log_path: Path | None = None) -> dict[str, Any]:
    """Verify the tamper-evident SHA-256 hash chain across all entries."""
    rows = entries if entries is not None else load_audit_events(log_path=log_path)
    if not rows:
        return {"valid": True, "count": 0, "broken_seq": None, "message": "No activity recorded yet."}

    expected_prev = _GENESIS_HASH
    for idx, row in enumerate(rows, start=1):
        if "_corrupt_line" in row:
            return {
                "valid": False,
                "count": len(rows),
                "broken_seq": idx,
                "message": f"Entry #{idx} could not be read — the saved file was altered or corrupted.",
            }
        actual_prev = str(row.get("prev_hash") or "")
        actual_hash = str(row.get("entry_hash") or "")
        if actual_prev != expected_prev:
            return {
                "valid": False,
                "count": len(rows),
                "broken_seq": row.get("seq", idx),
                "message": f"Entry #{row.get('seq', idx)} does not link to the previous fingerprint — the saved file was edited.",
            }
        body = {k: v for k, v in row.items() if k != "entry_hash"}
        recomputed = _compute_entry_hash(body)
        if actual_hash != recomputed:
            return {
                "valid": False,
                "count": len(rows),
                "broken_seq": row.get("seq", idx),
                "message": f"Entry #{row.get('seq', idx)} does not match its fingerprint — someone edited this record.",
            }
        expected_prev = actual_hash

    return {
        "valid": True,
        "count": len(rows),
        "broken_seq": None,
        "message": f"All {len(rows)} entries are intact and unedited since they were recorded.",
    }


def clear_audit_log(log_path: Path | None = None) -> None:
    """Explicitly clear the activity log (used only behind a user confirmation checkbox)."""
    path = _resolve_log_path(log_path)
    with _LOCK:
        _MEMORY_FALLBACK.clear()
        try:
            if path.is_file():
                path.unlink()
        except OSError:
            pass


def filter_audit_events(
    entries: list[dict[str, Any]],
    *,
    search: str = "",
    group_label: str = "Everything",
    actor: str = "Anyone",
    time_window: str = "All time",
    now_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """Filter activity records using plain-English UI selections."""
    allowed_types = FILTER_GROUPS.get(group_label)
    needle = search.strip().lower()
    now = now_utc or datetime.now(timezone.utc)
    out: list[dict[str, Any]] = []

    for row in entries:
        if allowed_types is not None and row.get("event_type") not in allowed_types:
            continue
        if actor != "Anyone" and str(row.get("actor") or "") != actor:
            continue
        if time_window != "All time":
            ts = _parse_utc(row.get("timestamp_utc"))
            if ts is not None:
                if time_window == "Today" and ts.date() != now.date():
                    continue
                if time_window == "Last 7 days" and ts < (now - timedelta(days=7)):
                    continue
        if needle:
            haystack = " ".join(
                [
                    str(row.get("summary") or ""),
                    str(row.get("actor") or ""),
                    str(row.get("incident_id") or ""),
                    str(row.get("category_label") or ""),
                    json.dumps(row.get("details") or {}),
                ]
            ).lower()
            if needle not in haystack:
                continue
        out.append(row)
    return out


def summarize_audit_metrics(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute plain-English summary totals and live Usage Declaration figures."""
    checks_total = 0
    checks_offline = 0
    checks_ai = 0
    approved = 0
    rejected = 0
    more_info = 0
    keys_hidden = 0
    attacks_stopped = 0
    stress_tests = 0
    total_tokens = 0
    total_tool_calls = 0
    models_seen: set[str] = set()
    auto_actions = 0

    for row in entries:
        etype = row.get("event_type")
        det = row.get("details") if isinstance(row.get("details"), dict) else {}
        auto_actions += int(row.get("actions_executed", 0) or 0)

        if etype == "investigation_run":
            checks_total += 1
            mode = str(det.get("engine_mode") or "deterministic")
            if "gemini" in mode.lower() or "llm" in mode.lower():
                checks_ai += 1
            else:
                checks_offline += 1
            total_tokens += int(det.get("tokens_used", 0) or 0)
            total_tool_calls += int(det.get("tool_calls", 0) or 0)
            keys_hidden += int(det.get("redactions", 0) or 0)
            if det.get("model"):
                models_seen.add(str(det["model"]))
        elif etype == "human_decision":
            dec = str(det.get("decision") or "").lower()
            if "approved" in dec:
                approved += 1
            elif "reject" in dec:
                rejected += 1
            elif "more" in dec or "request" in dec:
                more_info += 1
        elif etype == "security_event":
            attacks_stopped += 1
            keys_hidden += int(det.get("redactions", 0) or 0)
        elif etype == "chaos_lab_run":
            stress_tests += 1
        elif etype == "chat_and_voice":
            total_tokens += int(det.get("tokens_used", 0) or 0)
            if det.get("model"):
                models_seen.add(str(det["model"]))
        elif etype == "prompt_export":
            keys_hidden += int(det.get("redactions", 0) or 0)
        elif etype == "mcp_tool_call":
            total_tool_calls += 1

    return {
        "total_events": len(entries),
        "checks_total": checks_total,
        "checks_offline": checks_offline,
        "checks_ai": checks_ai,
        "decisions_total": approved + rejected + more_info,
        "approved": approved,
        "rejected": rejected,
        "more_info": more_info,
        "keys_hidden": keys_hidden,
        "attacks_stopped": attacks_stopped,
        "risks_stopped_total": keys_hidden + attacks_stopped,
        "stress_tests": stress_tests,
        "total_tokens": total_tokens,
        "total_tool_calls": total_tool_calls,
        "models_seen": sorted(models_seen),
        "auto_actions": auto_actions,
    }


def export_audit_csv(entries: list[dict[str, Any]]) -> str:
    """Export filtered audit entries as a clean spreadsheet-friendly CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["#", "Time (UTC)", "Person", "Category", "Incident", "Summary", "Auto-Changes", "Fingerprint (SHA-256)"])
    for row in entries:
        writer.writerow(
            [
                row.get("seq", ""),
                row.get("timestamp_utc", ""),
                row.get("actor", ""),
                row.get("category_label", ""),
                row.get("incident_id", ""),
                row.get("summary", ""),
                row.get("actions_executed", 0),
                row.get("entry_hash", ""),
            ]
        )
    return buf.getvalue()


def export_usage_summary_md(entries: list[dict[str, Any]]) -> str:
    """Generate a live Deliverable #6 Usage Declaration Markdown report from actual logs."""
    m = summarize_audit_metrics(entries)
    chain = verify_audit_chain(entries)
    models_str = ", ".join(f"`{x}`" for x in m["models_seen"]) if m["models_seen"] else "Offline deterministic rules only"
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        "# TraceGate — Live Usage & Safety Summary",
        "",
        f"Generated: `{generated}`  ",
        f"Record integrity: **{'Verified untouched' if chain['valid'] else 'WARNING — altered'}** ({chain['count']} entries)",
        "",
        "## At a Glance",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| Incident checks run | {m['checks_total']} ({m['checks_offline']} offline, {m['checks_ai']} with Gemini AI) |",
        f"| Team decisions recorded | {m['decisions_total']} ({m['approved']} approved, {m['rejected']} rejected, {m['more_info']} needs more info) |",
        f"| Passwords / keys hidden | {m['keys_hidden']} |",
        f"| Unsafe requests stopped | {m['attacks_stopped']} |",
        f"| Safety stress tests run | {m['stress_tests']} |",
        f"| Recorded tool calls | {m['total_tool_calls']} |",
        f"| Recorded Gemini tokens | {m['total_tokens']} |",
        f"| **Automatic changes executed** | **{m['auto_actions']} (Read-only)** |",
        "",
        "## Models Observed",
        f"- {models_str}",
        "",
        "## Safety Guarantee",
        "- All entries pass through secret redaction before being hashed or saved.",
        "- Every entry is linked in a SHA-256 fingerprint chain for tamper detection.",
        "- Operator names are self-entered for demo tracking (production deployments use SSO/OIDC).",
        "",
    ]
    return "\n".join(lines)


def _parse_utc(raw: Any) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def format_friendly_time(timestamp_utc: Any, *, now_local: datetime | None = None) -> tuple[str, str]:
    """Return `(day_group_label, clock_label)` in local friendly format."""
    dt_utc = _parse_utc(timestamp_utc)
    if dt_utc is None:
        return ("Earlier", str(timestamp_utc or ""))
    local_dt = dt_utc.astimezone()
    ref = now_local or datetime.now().astimezone()
    clock = local_dt.strftime("%I:%M %p").lstrip("0")
    if local_dt.date() == ref.date():
        return ("Today", clock)
    if local_dt.date() == (ref.date() - timedelta(days=1)):
        return ("Yesterday", clock)
    return (local_dt.strftime("%b %d, %Y"), clock)
