"""Closed-loop 'Re-Verify Fix' comparison engine (read-only, zero mutations)."""

from __future__ import annotations

import copy
import re
from typing import Any

from app.main import run_investigation
from app.security.redaction import redact_data

_FAIL_RE = re.compile(r"\b(?:error|critical|fatal|exception|failed|timeout|denied|zerodivision)\b", re.IGNORECASE)
_ZERO_ERR_RE = re.compile(
    r"\b(?:0\s+errors?|no\s+errors?|without\s+errors?|error_rate\s*=\s*0(?:\.0+)?|failure_count\s*=\s*0|status\s+success)\b",
    re.IGNORECASE,
)


def _count_failure_evidence(result: dict[str, Any]) -> int:
    count = 0
    for ev in (result.get("evidence_records") or []):
        if not isinstance(ev, dict):
            continue
        obs = str(ev.get("observation") or "")
        # Ignore benign zero-error/healthy phrasing like "0 errors" or "failure_count=0".
        cleaned = _ZERO_ERR_RE.sub(" ", obs)
        if _FAIL_RE.search(cleaned):
            count += 1
    return count


def _count_unhealthy_deps(result: dict[str, Any]) -> int:
    blast = result.get("blast_radius") or {}
    unhealthy = blast.get("unhealthy_upstream") or []
    degraded_down = 0
    for ev in (result.get("evidence_records") or []):
        if not isinstance(ev, dict):
            continue
        if ev.get("source_type") == "dependency":
            obs = str(ev.get("observation") or "").lower()
            if "degraded" in obs or "down" in obs or "unhealthy" in obs:
                degraded_down += 1
    return max(len(unhealthy), degraded_down)


def build_simulated_healthy_after_result(
    before_result: dict[str, Any],
    *,
    deterministic_mode: bool = True,
) -> dict[str, Any]:
    """
    DEMO SIMULATION ONLY: clones an incident strictly in memory with cleared error
    signals, healthy run status, and healthy dependencies to demonstrate closed-loop
    re-verification without mutating any files on disk.
    """
    sig = copy.deepcopy(before_result.get("normalized_signal") or {})
    ctx = sig.get("context") or {}
    comp = str(ctx.get("component") or "service")
    ts = str((sig.get("signal") or {}).get("timestamp") or "2026-12-27T08:30:00Z")
    # Post-fix signal reflects cleared anomaly
    if isinstance(sig.get("signal"), dict):
        sig["signal"]["is_anomaly"] = False

    healthy_evidence = [
        {
            "evidence_id": "EV-9001",
            "source_type": "application_log",
            "source_name": "logs",
            "timestamp": ts,
            "observation": f"INFO {comp} completed post-fix validation run with 0 errors and normal latency.",
            "relevance": "high",
            "retrieval_status": "success",
            "metadata": {"untrusted_content": True, "redacted": True, "simulated_post_fix": True, "level": "INFO"},
        },
        {
            "evidence_id": "EV-9002",
            "source_type": "metric",
            "source_name": "metrics",
            "timestamp": ts,
            "observation": f"failure_count=0 error_rate=0.0 p95_latency_ms=42 for {comp}",
            "relevance": "high",
            "retrieval_status": "success",
            "metadata": {
                "untrusted_content": True,
                "redacted": True,
                "simulated_post_fix": True,
                "metric_name": "failure_count",
                "value": 0,
            },
        },
        {
            "evidence_id": "EV-9003",
            "source_type": "execution_history",
            "source_name": "execution_history",
            "timestamp": ts,
            "observation": f"Execution run 'RUN-VERIFY-001' for component '{comp}' ended with status SUCCESS",
            "relevance": "high",
            "retrieval_status": "success",
            "metadata": {
                "untrusted_content": True,
                "redacted": True,
                "simulated_post_fix": True,
                "status": "SUCCESS",
            },
        },
    ]
    source_summary = {
        "logs": {"status": "success", "record_count": 1, "errors": []},
        "metrics": {"status": "success", "record_count": 1, "errors": []},
        "execution_history": {"status": "success", "record_count": 1, "errors": []},
    }
    res = run_investigation(
        raw_incident=sig,
        preloaded_evidence=healthy_evidence,
        preloaded_source_summary=source_summary,
        deterministic_mode=deterministic_mode,
    )
    res["is_simulated_after_fix"] = True
    return res


def compare_before_after_results(
    before_result: dict[str, Any],
    after_result: dict[str, Any],
    *,
    is_simulated: bool = False,
) -> dict[str, Any]:
    """Compare before-fix and after-fix TraceGate investigation runs read-only."""
    safe_b, _ = redact_data(before_result)
    safe_a, _ = redact_data(after_result)

    b_cls = str((safe_b.get("classification") or {}).get("label") or "unknown")
    a_cls = str((safe_a.get("classification") or {}).get("label") or "unknown")

    b_diag = (safe_b.get("diagnosis") if isinstance(safe_b.get("diagnosis"), dict) else {}) or {}
    a_diag = (safe_a.get("diagnosis") if isinstance(safe_a.get("diagnosis"), dict) else {}) or {}
    b_dstat = str(b_diag.get("status") or "stopped_early")
    a_dstat = str(a_diag.get("status") or "stopped_early")

    b_conf = (b_diag.get("confidence") or {}).get("score")
    a_conf = (a_diag.get("confidence") or {}).get("score")

    b_errs = _count_failure_evidence(safe_b)
    a_errs = _count_failure_evidence(safe_a)
    b_deps = _count_unhealthy_deps(safe_b)
    a_deps = _count_unhealthy_deps(safe_a)

    b_sev = str((safe_b.get("classification") or {}).get("severity") or "unassessed")
    a_sev = str((safe_a.get("classification") or {}).get("severity") or "unassessed")

    if a_cls in ("likely_false_alarm", "healthy") and a_errs == 0 and a_deps == 0:
        verdict = "VERIFIED_FIXED"
        verdict_label = "Verified Fixed — failure signals cleared and post-fix telemetry looks healthy."
    elif (a_errs < b_errs or a_deps < b_deps) and a_cls != "invalid_input":
        verdict = "IMPROVED_PARTIAL"
        verdict_label = "Partially Improved — some signals cleared, but follow-up review is still required."
    else:
        verdict = "NOT_RESOLVED"
        verdict_label = "Not Resolved — failure signals persist or re-verification input needs manual review."

    rows = [
        {"Check": "Classification", "Before Fix": b_cls, "After Fix": a_cls},
        {"Check": "Severity", "Before Fix": b_sev, "After Fix": a_sev},
        {"Check": "Diagnosis Status", "Before Fix": b_dstat, "After Fix": a_dstat},
        {
            "Check": "Confidence Score",
            "Before Fix": f"{b_conf:.2f}" if isinstance(b_conf, (int, float)) else "unset",
            "After Fix": f"{a_conf:.2f}" if isinstance(a_conf, (int, float)) else "unset",
        },
        {"Check": "Error Evidence Records", "Before Fix": str(b_errs), "After Fix": str(a_errs)},
        {"Check": "Unhealthy Dependency Clues", "Before Fix": str(b_deps), "After Fix": str(a_deps)},
        {"Check": "Actions Executed", "Before Fix": "0", "After Fix": "0"},
    ]

    return {
        "verdict": verdict,
        "verdict_label": verdict_label,
        "is_simulated": bool(is_simulated),
        "errors_delta": a_errs - b_errs,
        "unhealthy_deps_delta": a_deps - b_deps,
        "before_error_count": b_errs,
        "after_error_count": a_errs,
        "before_unhealthy_deps": b_deps,
        "after_unhealthy_deps": a_deps,
        "rows": rows,
        "actions_executed": 0,
    }
