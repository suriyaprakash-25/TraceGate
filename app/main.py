import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from app.core.dependencies import InvestigationDependencies
from app.graph.workflow import build_investigation_workflow, investigation_graph
from app.models.report import ApprovalPackage
from app.reporting import (
import utils.transport
import utils.session
    build_reasoning_trace,
    export_approval_package,
    export_reasoning_trace,
    resolve_safe_output_path,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)


def run_investigation(
    *,
    bundle_path: str | Path | None = None,
    raw_incident: dict[str, Any] | None = None,
    preloaded_evidence: list[dict[str, Any]] | None = None,
    preloaded_source_summary: dict[str, dict[str, Any]] | None = None,
    reference_time: str | None = None,
    max_signal_age_hours: float = 24.0,
    seen_signal_keys: list[str] | None = None,
    deterministic_mode: bool = True,
    policy_override: dict[str, Any] | None = None,
    max_loops: int = 1,
    seed: int = 0,
    export_dir: str | Path | None = None,
    dependencies: InvestigationDependencies | None = None,
) -> dict[str, Any]:
    """
    Execute the full read-only LangGraph investigation workflow.

    Optionally exports `approval_package.json`, `approval_package.md`, and
    standalone `reasoning_trace.json` safely inside `export_dir`.
    """
    initial_state: dict[str, Any] = {
        "bundle_path": str(bundle_path) if bundle_path is not None else None,
        "reference_time": reference_time,
        "max_signal_age_hours": max_signal_age_hours,
        "deterministic_mode": deterministic_mode,
        "max_loops": max(0, max_loops),
        "loop_count": 0,
        "seed": seed,
    }
    if raw_incident is not None:
        initial_state["raw_incident"] = raw_incident
    if preloaded_evidence is not None:
        initial_state["preloaded_evidence"] = preloaded_evidence
    if preloaded_source_summary is not None:
        initial_state["preloaded_source_summary"] = preloaded_source_summary
    if seen_signal_keys is not None:
        initial_state["seen_signal_keys"] = seen_signal_keys
    if policy_override is not None:
        initial_state["policy_override"] = policy_override

    graph = build_investigation_workflow(dependencies) if dependencies is not None else investigation_graph
    result = graph.invoke(initial_state)
    reasoning_trace = build_reasoning_trace(result)
    result["reasoning_trace"] = reasoning_trace

    if export_dir is not None:
        inc_id = str(
            (result.get("normalized_signal") or {}).get("incident_id")
            or (result.get("approval_package") or {}).get("incident_id")
            or "UNKNOWN"
        )
        target_dir = Path(export_dir) / inc_id
        exported: dict[str, str] = {}

        if isinstance(result.get("approval_package"), dict):
            package = ApprovalPackage.model_validate(result["approval_package"])
            for key, path in export_approval_package(package, target_dir).items():
                exported[key] = str(path)
        else:
            early_path = resolve_safe_output_path(target_dir, "approval_package.json", expected_suffix=".json")
            early_path.write_text(json.dumps(result.get("final_report", {}), indent=2) + "\n", encoding="utf-8")
            exported["json"] = str(early_path)

        trace_path = export_reasoning_trace(reasoning_trace, target_dir)
        exported["trace"] = str(trace_path)
        result["exported_paths"] = exported

    return result
