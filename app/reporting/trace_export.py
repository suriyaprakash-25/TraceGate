import json
from pathlib import Path
from typing import Any

from app.reporting.json_export import resolve_safe_output_path
from app.security.policy import READ_ONLY_MODE_LABEL
from app.security.redaction import redact_data
from app.utils.time_utils import utc_now_iso


def build_reasoning_trace(result: dict[str, Any]) -> dict[str, Any]:
    """
    Build a standalone, secret-free reasoning trace (PDF Deliverable 4).

    Records tools called, evidence returned, hypotheses opened/closed,
    investigation loops, stage timings, seed, and safety invariants.
    """
    meta = result.get("run_metadata") or {}
    diag = result.get("diagnosis") or {}
    signal = result.get("normalized_signal") or {}
    src_summary = result.get("source_summary") or {}
    safety = (result.get("final_report") or {}).get("safety") or {
        "mode": "read_only",
        "label": READ_ONLY_MODE_LABEL,
        "actions_executed": [],
    }

    tools_called = [
        {"tool": f"read_{name}", "status": info.get("status"), "records_collected": info.get("records_collected", 0)}
        for name, info in src_summary.items()
        if isinstance(info, dict) and info.get("status") != "not_configured"
    ]

    evidence_returned = [
        {
            "evidence_id": rec.get("evidence_id"),
            "source_name": rec.get("source_name"),
            "source_type": rec.get("source_type"),
            "retrieval_status": rec.get("retrieval_status"),
        }
        for rec in result.get("evidence_records", [])
        if isinstance(rec, dict)
    ]

    hypotheses_log = []
    for hyp in (diag.get("hypotheses") or []) if isinstance(diag, dict) else []:
        status = hyp.get("status")
        lifecycle = "closed_rejected" if status == "rejected" else (
            "closed_probable" if status in {"supported", "probable"} else "open_unresolved"
        )
        hypotheses_log.append(
            {
                "hypothesis_id": hyp.get("hypothesis_id"),
                "title": hyp.get("title"),
                "status": status,
                "lifecycle": lifecycle,
                "supporting_evidence_ids": hyp.get("supporting_evidence_ids", []),
                "contradicting_evidence_ids": hyp.get("contradicting_evidence_ids", []),
                "rationale": hyp.get("rationale"),
            }
        )

    raw_trace = {
        "schema_version": "1.0",
        "investigation_id": meta.get("investigation_id"),
        "incident_id": signal.get("incident_id") or "UNKNOWN",
        "generated_at": utc_now_iso(),
        "final_status": result.get("final_status"),
        "execution_mode": meta.get("execution_mode", "deterministic"),
        "model_provider": meta.get("model_provider", "none"),
        "model_name": meta.get("model_name", "none (deterministic rules)"),
        "prompt_version": meta.get("prompt_version", "none"),
        "seed": meta.get("seed", 0),
        "playbook_used": meta.get("playbook_used", "generic_fallback"),
        "tools_called_count": meta.get("tool_calls", len(tools_called)),
        "tools_called": tools_called,
        "evidence_returned": evidence_returned,
        "hypotheses_opened_and_closed": hypotheses_log,
        "loop_count": result.get("loop_count", 0),
        "loop_history": result.get("loop_history", []),
        "blast_radius_summary": result.get("blast_radius"),
        "past_incident_matches": result.get("past_incident_matches", []),
        "stage_trace": result.get("trace", []),
        "warnings": result.get("warnings", []),
        "safety": safety,
    }
    safe_trace, _ = redact_data(raw_trace)
    return safe_trace


def export_reasoning_trace(
    trace_data: dict[str, Any],
    output_dir: str | Path,
    filename: str = "reasoning_trace.json",
) -> Path:
    """Write `reasoning_trace.json` safely inside `output_dir`."""
    target = resolve_safe_output_path(output_dir, filename, expected_suffix=".json")
    target.write_text(json.dumps(trace_data, indent=2) + "\n", encoding="utf-8")
    return target
