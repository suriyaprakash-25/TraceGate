from datetime import timedelta
from typing import Any

from app.utils.time_utils import parse_utc_datetime


def group_related_alerts(
    alerts: list[dict[str, Any]],
    *,
    window_minutes: int = 15,
) -> list[dict[str, Any]]:
    """
    Deterministically group related alerts into unified incident clusters
    (PDF Responsibility 1: 'groups related alerts into one incident').

    Alerts are grouped when they share `(component, environment)` within
    `window_minutes` of the cluster's anchor UTC timestamp.
    """
    window = timedelta(minutes=max(1, window_minutes))
    normalized: list[tuple[Any, dict[str, Any]]] = []

    for idx, alert in enumerate(alerts):
        if not isinstance(alert, dict):
            continue
        signal = alert.get("signal") if isinstance(alert.get("signal"), dict) else {}
        ts = parse_utc_datetime(signal.get("timestamp"))
        normalized.append((ts, alert))

    # Sort chronologically; untimestamped alerts grouped at end by component/env.
    normalized.sort(key=lambda item: (item[0] is None, str(item[0] or ""), str(item[1].get("incident_id", ""))))

    groups: list[dict[str, Any]] = []
    for ts, alert in normalized:
        context = alert.get("context") if isinstance(alert.get("context"), dict) else {}
        component = str(context.get("component") or "unknown")
        environment = str(context.get("environment") or "unknown")
        alert_id = str(alert.get("incident_id") or f"ALERT-{len(groups) + 1}")

        matched_group: dict[str, Any] | None = None
        for group in groups:
            if group["component"] != component or group["environment"] != environment:
                continue
            anchor = group["_anchor_ts"]
            if ts is not None and anchor is not None and abs(ts - anchor) <= window:
                matched_group = group
                break
            if ts is None and anchor is None:
                matched_group = group
                break

        if matched_group is None:
            groups.append(
                {
                    "group_id": f"GRP-{len(groups) + 1:03d}",
                    "primary_incident_id": alert_id,
                    "component": component,
                    "environment": environment,
                    "alert_ids": [alert_id],
                    "alert_count": 1,
                    "alerts": [alert],
                    "_anchor_ts": ts,
                }
            )
        else:
            matched_group["alert_ids"].append(alert_id)
            matched_group["alert_count"] += 1
            matched_group["alerts"].append(alert)

    for group in groups:
        group.pop("_anchor_ts", None)
    return groups
