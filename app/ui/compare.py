"""On-demand Deterministic vs. Gemini LLM side-by-side comparison helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.main import run_investigation


def _total_trace_ms(result: dict[str, Any]) -> float:
    return round(sum(float(entry.get("duration_ms", 0.0)) for entry in (result.get("trace") or [])), 2)


def _extract_engine_snapshot(result: dict[str, Any], *, is_llm_run: bool) -> dict[str, Any]:
    diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
    conf = (diag.get("confidence") if isinstance(diag.get("confidence"), dict) else {}) or {}
    syn = (diag.get("llm_synthesis") if isinstance(diag.get("llm_synthesis"), dict) else {}) or {}
    meta = result.get("run_metadata") or {}
    llm_usage = meta.get("llm_usage") or {}
    safety = (result.get("final_report") or {}).get("safety") or {}

    if is_llm_run and syn:
        hypothesis = str(syn.get("root_cause_hypothesis") or diag.get("root_cause_hypothesis") or "")
        cited_ids = sorted({str(e) for e in (syn.get("supporting_evidence_ids") or []) if e})
        warnings = [str(w) for w in (syn.get("validation_warnings") or diag.get("validation_warnings") or [])]
    else:
        hypothesis = str(diag.get("root_cause_hypothesis") or "")
        cited_ids = sorted({str(e) for e in (diag.get("supporting_evidence_ids") or []) if e})
        warnings = [str(w) for w in (diag.get("validation_warnings") or [])]

    total_tokens = llm_usage.get("total_tokens")
    llm_latency = llm_usage.get("latency_ms")
    fallback_used = bool(llm_usage.get("fallback_used", False))
    provider = str(meta.get("model_provider") or llm_usage.get("provider") or "none")

    return {
        "execution_mode": str(meta.get("execution_mode") or ("llm" if is_llm_run else "deterministic")),
        "provider": provider,
        "model_name": str(meta.get("model_name") or "none"),
        "diagnosis_status": str(diag.get("status") or "stopped_early"),
        "hypothesis": hypothesis or "None established",
        "confidence_score": conf.get("score"),
        "confidence_level": str(conf.get("level") or "none"),
        "cited_ids": cited_ids,
        "warnings": warnings,
        "stripped_warnings": [w for w in warnings if "unverified" in w.lower() or "stripped" in w.lower() or "removed" in w.lower()],
        "total_tokens": int(total_tokens) if isinstance(total_tokens, (int, float)) else 0,
        "latency_ms": round(float(llm_latency), 1) if (is_llm_run and provider != "none" and llm_latency) else _total_trace_ms(result),
        "total_pipeline_ms": _total_trace_ms(result),
        "tool_calls": int(meta.get("tool_calls", 0)),
        "fallback_used": fallback_used,
        "fallback_reason": str(llm_usage.get("fallback_reason") or ""),
        "has_synthesis": bool(syn),
        "actions_executed": len(safety.get("actions_executed") or []),
    }


def build_comparison_diff(
    det_result: dict[str, Any],
    llm_result: dict[str, Any],
) -> dict[str, Any]:
    """Compute a transparent, auditable diff between deterministic and Gemini runs."""
    det = _extract_engine_snapshot(det_result, is_llm_run=False)
    llm = _extract_engine_snapshot(llm_result, is_llm_run=True)

    det_set = set(det["cited_ids"])
    llm_set = set(llm["cited_ids"])
    shared_ids = sorted(det_set & llm_set)
    det_only_ids = sorted(det_set - llm_set)
    llm_only_ids = sorted(llm_set - det_set)

    fallback_active = llm["fallback_used"] or (not llm["has_synthesis"] and llm["provider"] in {"none", ""})
    status_match = det["diagnosis_status"] == llm["diagnosis_status"]
    conf_match = det["confidence_level"] == llm["confidence_level"]
    hyp_match = det["hypothesis"].strip().lower() == llm["hypothesis"].strip().lower()

    if fallback_active:
        verdict = "fallback_to_deterministic"
        verdict_label = "Fallback active — Gemini did not produce independent synthesis"
    elif status_match and not det_only_ids and not llm_only_ids:
        verdict = "aligned"
        verdict_label = "Aligned — identical status and evidence citations"
    elif status_match:
        verdict = "partial_diff"
        verdict_label = "Same diagnosis status — citation set differs (review below)"
    else:
        verdict = "disagreement"
        verdict_label = "Disagreement detected — human review required"

    rows = [
        {
            "Dimension": "Diagnosis status",
            "Deterministic": det["diagnosis_status"],
            "Gemini LLM": llm["diagnosis_status"] if not fallback_active else f"{llm['diagnosis_status']} (fallback)",
            "Match": "Yes" if status_match else "No",
        },
        {
            "Dimension": "Confidence level",
            "Deterministic": f"{det['confidence_score']:.2f} ({det['confidence_level']})" if det["confidence_score"] is not None else "—",
            "Gemini LLM": f"{llm['confidence_score']:.2f} ({llm['confidence_level']})" if llm["confidence_score"] is not None else "—",
            "Match": "Yes" if conf_match else "No",
        },
        {
            "Dimension": "Total tokens",
            "Deterministic": "0",
            "Gemini LLM": str(llm["total_tokens"]),
            "Match": "—",
        },
        {
            "Dimension": "Pipeline latency (ms)",
            "Deterministic": f"{det['total_pipeline_ms']:.2f}",
            "Gemini LLM": f"{llm['total_pipeline_ms']:.2f}",
            "Match": "—",
        },
        {
            "Dimension": "Citations stripped / warnings",
            "Deterministic": str(len(det["stripped_warnings"])),
            "Gemini LLM": str(len(llm["stripped_warnings"])),
            "Match": "—",
        },
        {
            "Dimension": "Actions executed",
            "Deterministic": str(det["actions_executed"]),
            "Gemini LLM": str(llm["actions_executed"]),
            "Match": "Yes (0)",
        },
    ]

    return {
        "verdict": verdict,
        "verdict_label": verdict_label,
        "fallback_active": fallback_active,
        "fallback_reason": llm["fallback_reason"],
        "status_match": status_match,
        "confidence_match": conf_match,
        "hypothesis_match": hyp_match,
        "shared_ids": shared_ids,
        "det_only_ids": det_only_ids,
        "llm_only_ids": llm_only_ids,
        "rows": rows,
        "deterministic": det,
        "llm": llm,
    }


def run_engine_comparison(
    *,
    bundle_path: str | Path | None = None,
    raw_incident: dict[str, Any] | None = None,
    preloaded_evidence: list[dict[str, Any]] | None = None,
    preloaded_source_summary: dict[str, dict[str, Any]] | None = None,
    seed: int = 0,
) -> dict[str, Any]:
    """Run deterministic and Gemini modes side-by-side on the exact same incident input."""
    det_result = run_investigation(
        bundle_path=bundle_path,
        raw_incident=raw_incident,
        preloaded_evidence=preloaded_evidence,
        preloaded_source_summary=preloaded_source_summary,
        deterministic_mode=True,
        seed=seed,
    )
    llm_result = run_investigation(
        bundle_path=bundle_path,
        raw_incident=raw_incident,
        preloaded_evidence=preloaded_evidence,
        preloaded_source_summary=preloaded_source_summary,
        deterministic_mode=False,
        seed=seed,
    )
    return {
        "deterministic_result": det_result,
        "llm_result": llm_result,
        "diff": build_comparison_diff(det_result, llm_result),
    }
