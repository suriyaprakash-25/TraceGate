"""Final-Stage standout helpers: Investigation Replay Scrubber & Live Alert-Storm Collapser."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.engines.alert_grouping import group_related_alerts
from app.utils.time_utils import parse_utc_datetime


def build_replay_snapshot(result: dict[str, Any], step_index: int) -> dict[str, Any]:
    """
    Reconstruct what TraceGate knew at stage `step_index` (1-indexed) of the trace.

    Pure read-only projection over `result["trace"]` — never mutates state.
    """
    trace = list(result.get("trace") or [])
    if not trace:
        return {
            "step_index": 0,
            "total_steps": 0,
            "stage": "none",
            "outcome": "none",
            "detail": "No trace entries available.",
            "stage_ms": 0.0,
            "cumulative_ms": 0.0,
            "seen_stages": [],
            "clues_visible": 0,
            "redactions_visible": 0,
            "injections_visible": 0,
            "hypotheses_visible": 0,
            "hypotheses_rejected": 0,
            "confidence_visible": "Not scored yet",
            "loop_seen": False,
            "gate_locked": False,
            "actions_executed": 0,
        }

    clamped = max(1, min(int(step_index), len(trace)))
    prefix = trace[:clamped]
    current = prefix[-1]
    seen_stages = [str(item.get("stage") or "") for item in prefix]
    seen_set = set(seen_stages)
    cumulative_ms = round(sum(float(item.get("duration_ms", 0.0)) for item in prefix), 3)

    evidence = result.get("evidence_records") or []
    sec = result.get("security_summary") or {}
    diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
    hyps = list(diag.get("hypotheses") or [])
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}

    clues_visible = len(evidence) if "load_evidence" in seen_set else 0
    redactions_visible = (
        sum(int(v) for v in (sec.get("total_redactions") or {}).values())
        if "redact_evidence" in seen_set
        else 0
    )
    injections_visible = int(sec.get("flagged_item_count", 0)) if "redact_evidence" in seen_set else 0

    diag_done = "diagnose_root_cause" in seen_set
    hyps_visible = len(hyps) if diag_done else 0
    hyps_rejected = sum(1 for h in hyps if h.get("status") == "rejected") if diag_done else 0
    if diag_done and isinstance(conf.get("score"), (int, float)):
        conf_text = f"{conf['score']:.2f} ({conf.get('level', 'low')})"
    elif diag_done:
        conf_text = "Unset (honest uncertainty)"
    else:
        conf_text = "Not scored yet"

    return {
        "step_index": clamped,
        "total_steps": len(trace),
        "stage": str(current.get("stage") or "unknown"),
        "outcome": str(current.get("outcome") or "ok"),
        "detail": str(current.get("detail") or ""),
        "stage_ms": float(current.get("duration_ms", 0.0)),
        "cumulative_ms": cumulative_ms,
        "seen_stages": seen_stages,
        "clues_visible": clues_visible,
        "redactions_visible": redactions_visible,
        "injections_visible": injections_visible,
        "hypotheses_visible": hyps_visible,
        "hypotheses_rejected": hyps_rejected,
        "confidence_visible": conf_text,
        "loop_seen": seen_stages.count("investigate") > 1,
        "gate_locked": bool(seen_set & {"build_approval_package", "finalize_report"}),
        "actions_executed": 0,
    }


def run_alert_storm_demo(
    base_result: dict[str, Any],
    *,
    correlated_count: int = 5,
    include_unrelated: bool = True,
    window_minutes: int = 15,
) -> dict[str, Any]:
    """
    Feed a synthetic burst of cascading alerts into the real `group_related_alerts()` engine.

    Demonstrates selective noise reduction without blindly collapsing unrelated incidents.
    """
    signal_meta = base_result.get("normalized_signal") or {}
    base_id = str(signal_meta.get("incident_id") or "INC-ROOT")
    ctx = signal_meta.get("context") or {}
    sig = signal_meta.get("signal") or {}
    component = str(ctx.get("component") or "core_pipeline")
    env = str(ctx.get("environment") or "staging")
    anchor = parse_utc_datetime(sig.get("timestamp"))

    symptom_names = [
        str(sig.get("name") or "pipeline_execution_failed"),
        "downstream_latency_spike",
        "sla_freshness_breach",
        "retry_exhausted_alert",
        "dashboard_stale_warning",
        "queue_depth_high",
        "consumer_lag_spike",
        "webhook_timeout_alert",
    ]

    alerts: list[dict[str, Any]] = []
    count = max(2, min(int(correlated_count), 8))
    for i in range(count):
        ts_str = (
            (anchor + timedelta(minutes=i * 2)).isoformat().replace("+00:00", "Z")
            if anchor is not None
            else None
        )
        alerts.append(
            {
                "incident_id": base_id if i == 0 else f"{base_id}-DUP{i}",
                "signal": {
                    "name": symptom_names[i % len(symptom_names)],
                    "source": "monitoring_system",
                    "timestamp": ts_str,
                },
                "context": {
                    "component": component,
                    "environment": env,
                },
            }
        )

    if include_unrelated:
        ts_unrel = (
            (anchor + timedelta(minutes=3)).isoformat().replace("+00:00", "Z")
            if anchor is not None
            else None
        )
        alerts.append(
            {
                "incident_id": "UNREL-901",
                "signal": {
                    "name": "auth_certificate_expiring",
                    "source": "security_monitor",
                    "timestamp": ts_unrel,
                },
                "context": {
                    "component": "edge_tls_gateway",
                    "environment": "production",
                },
            }
        )

    groups = group_related_alerts(alerts, window_minutes=window_minutes)
    total = len(alerts)
    group_count = len(groups)
    noise_reduction_pct = round(((total - group_count) / total) * 100.0, 1) if total > 0 else 0.0
    return {
        "total_alerts": total,
        "group_count": group_count,
        "noise_reduction_pct": noise_reduction_pct,
        "groups": groups,
        "alerts": alerts,
    }
