"""Wave 2 standout helpers: Citation Provenance Drawer & Platform Fleet Radar / ROI Estimator."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from app.main import run_investigation
from app.ui.helpers import discover_scenarios


def get_citation_provenance(
    evidence_records: list[dict[str, Any]],
    evidence_id: str,
) -> dict[str, Any] | None:
    """Return full redacted provenance for one cited `EV-xxxx` record."""
    target = (evidence_id or "").strip()
    if not target:
        return None
    for rec in evidence_records:
        if isinstance(rec, dict) and str(rec.get("evidence_id") or "") == target:
            meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
            red_counts = meta.get("redaction_counts") or {}
            return {
                "evidence_id": target,
                "source_name": str(rec.get("source_name") or "unknown"),
                "source_type": str(rec.get("source_type") or "unknown"),
                "timestamp": str(rec.get("timestamp") or "unknown-time"),
                "retrieval_status": str(rec.get("retrieval_status") or "unknown"),
                "relevance": str(rec.get("relevance") or "medium"),
                "observation": str(rec.get("observation") or ""),
                "file_path": meta.get("file_path"),
                "repository": meta.get("repository"),
                "commit": meta.get("commit"),
                "redacted": bool(meta.get("redacted", True)),
                "redaction_total": sum(int(v) for v in red_counts.values()) if isinstance(red_counts, dict) else 0,
                "untrusted_content": bool(meta.get("untrusted_content", True)),
                "metadata": meta,
            }
    return None


def collect_cited_evidence_ids(result: dict[str, Any]) -> list[str]:
    """Return deduplicated `EV-xxxx` IDs cited in diagnosis & recommendations (plus all evidence fallback)."""
    diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
    cited: list[str] = []
    for eid in (diag.get("supporting_evidence_ids") or []) + (diag.get("contradicting_evidence_ids") or []):
        if isinstance(eid, str) and eid:
            cited.append(eid)
    for hyp in (diag.get("hypotheses") or []):
        if isinstance(hyp, dict):
            for eid in (hyp.get("supporting_evidence_ids") or []) + (hyp.get("contradicting_evidence_ids") or []):
                if isinstance(eid, str) and eid:
                    cited.append(eid)
    for rec in (result.get("recommendations") or []):
        if isinstance(rec, dict):
            for eid in (rec.get("supporting_evidence_ids") or []):
                if isinstance(eid, str) and eid:
                    cited.append(eid)
    # Include any remaining retrieved records so every clue is inspectable.
    for ev in (result.get("evidence_records") or []):
        if isinstance(ev, dict) and isinstance(ev.get("evidence_id"), str):
            cited.append(ev["evidence_id"])
    return list(dict.fromkeys(cited))


def build_fleet_radar_summary(
    scenarios_dir: str | Path = "data/practice_incidents",
) -> dict[str, Any]:
    """Aggregate outcome, failure-domain, playbook, and component stats across all discovered bundles."""
    scenarios = discover_scenarios(scenarios_dir)
    domain_counts: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()
    component_counts: Counter[str] = Counter()
    playbook_counts: Counter[str] = Counter()
    rows: list[dict[str, Any]] = []
    total_ms = 0.0
    total_calls = 0

    for label, bpath in scenarios.items():
        res = run_investigation(bundle_path=bpath, deterministic_mode=True)
        sig = res.get("normalized_signal") or {}
        ctx = sig.get("context") or {}
        cls = res.get("classification") or {}
        diag = (res.get("diagnosis") if isinstance(res.get("diagnosis"), dict) else {}) or {}
        meta = res.get("run_metadata") or {}
        ms = round(sum(float(t.get("duration_ms", 0.0)) for t in (res.get("trace") or [])), 2)
        tc = int(meta.get("tool_calls", 0))

        domain = str(diag.get("failure_domain") or cls.get("failure_domain") or "unknown")
        outcome = str(diag.get("status") or cls.get("label") or res.get("final_status") or "unknown")
        comp = str(ctx.get("component") or "unknown")
        pb = str(res.get("playbook_used") or "generic_fallback")

        domain_counts[domain] += 1
        outcome_counts[outcome] += 1
        component_counts[comp] += 1
        playbook_counts[pb] += 1
        total_ms += ms
        total_calls += tc

        rows.append(
            {
                "Incident": str(sig.get("incident_id") or bpath.name),
                "Component": comp,
                "Domain": domain,
                "Outcome": outcome,
                "Playbook": pb,
                "Confidence": ((diag.get("confidence") or {}).get("score")) if diag else None,
                "ms": ms,
            }
        )

    n = max(1, len(rows))
    return {
        "bundle_count": len(rows),
        "avg_ms": round(total_ms / n, 2),
        "avg_tool_calls": round(total_calls / n, 1),
        "domain_counts": dict(domain_counts.most_common()),
        "outcome_counts": dict(outcome_counts.most_common()),
        "component_counts": dict(component_counts.most_common()),
        "playbook_counts": dict(playbook_counts.most_common()),
        "rows": rows,
    }


def estimate_mttr_roi(
    *,
    alerts_per_day: int,
    manual_triage_mins: float,
    tracegate_review_mins: float,
    engineer_hourly_usd: float,
) -> dict[str, Any]:
    """
    Illustrative capacity-planning model (clearly NOT measured customer ROI).
    """
    alerts = max(0, int(alerts_per_day))
    saved_per_alert_mins = max(0.0, float(manual_triage_mins) - float(tracegate_review_mins))
    monthly_hours_saved = round((alerts * 30.0 * saved_per_alert_mins) / 60.0, 1)
    annual_hours_saved = round(monthly_hours_saved * 12.0, 1)
    annual_usd_saved = round(annual_hours_saved * max(0.0, float(engineer_hourly_usd)), 0)
    reduction_pct = round((saved_per_alert_mins / manual_triage_mins) * 100.0, 1) if manual_triage_mins > 0 else 0.0
    return {
        "saved_per_alert_mins": round(saved_per_alert_mins, 1),
        "triage_time_reduction_pct": reduction_pct,
        "monthly_hours_saved": monthly_hours_saved,
        "annual_hours_saved": annual_hours_saved,
        "annual_usd_saved": int(annual_usd_saved),
        "is_illustrative_estimate": True,
    }
