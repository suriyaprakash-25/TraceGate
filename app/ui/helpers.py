import json
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from app.adapters.bundle_adapter import BundleAdapter
from app.main import run_investigation
from app.models.report import ApprovalPackage
from app.playbooks.registry import build_default_playbook_registry
from app.reporting.markdown_report import render_approval_package_markdown
from app.security.policy import ToolPolicy

_MAX_ZIP_MEMBERS = 20
_MAX_TOTAL_UNCOMPRESSED_BYTES = 10 * 1024 * 1024  # 10 MB
_ALLOWED_UPLOAD_EXTENSIONS = {".json", ".jsonl", ".txt"}


def discover_scenarios(base_dir: str | Path = "data/practice_incidents") -> dict[str, Path]:
    """Return sorted `{label: bundle_dir}` for valid practice incident bundles."""
    root = Path(base_dir)
    if not root.exists() or not root.is_dir():
        return {}

    scenarios: dict[str, Path] = {}
    for entry in sorted(root.iterdir()):
        if entry.is_dir() and (entry / "incident.json").is_file():
            try:
                manifest = json.loads((entry / "incident.json").read_text(encoding="utf-8"))
                inc_id = manifest.get("incident_id", entry.name)
                tag = " [Synthetic]" if manifest.get("synthetic_data", True) else ""
                label = f"{inc_id} — {entry.name}{tag}"
            except (ValueError, OSError):
                label = entry.name
            scenarios[label] = entry
    return scenarios


def build_download_payloads(result: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return `(json_text, markdown_text)` for Streamlit download buttons."""
    pkg_dict = result.get("approval_package")
    if not isinstance(pkg_dict, dict):
        return None, None
    package = ApprovalPackage.model_validate(pkg_dict)
    json_text = json.dumps(package.model_dump(mode="json"), indent=2) + "\n"
    md_text = render_approval_package_markdown(package)
    return json_text, md_text


def build_blank_bundle_template_zip() -> bytes:
    """
    Build a minimal, valid synthetic `.zip` incident bundle template that judges
    can edit and drop directly into TraceGate's uploader in under 30 seconds.
    """
    manifest = {
        "incident_id": "JUDGE-001",
        "synthetic_data": True,
        "signal": {
            "name": "pipeline_failure",
            "source": "monitor",
            "timestamp": "2026-12-20T10:42:00Z",
            "is_anomaly": True,
            "severity_hint": "high",
        },
        "context": {
            "component": "orders_etl",
            "environment": "prod",
            "failure_domain": "data_pipeline",
        },
        "sources": {
            "logs": "logs.jsonl",
            "metrics": "metrics.json",
            "execution_history": "runs.json",
            "changes": "changes.json",
        },
    }
    logs = (
        json.dumps(
            {
                "timestamp": "2026-12-20T10:42:00Z",
                "level": "ERROR",
                "message": "Replace with observed failure log line.",
                "error_detail": "Optional explicit causal detail for strong-evidence testing.",
            }
        )
        + "\n"
    )
    metrics = {
        "metrics": [
            {
                "metric_name": "job_error_count",
                "timestamp": "2026-12-20T10:42:02Z",
                "value": 3,
                "unit": "count",
            }
        ]
    }
    runs = {
        "runs": [
            {
                "run_id": "RUN-JUDGE-01",
                "status": "FAILED",
                "started_at": "2026-12-20T10:40:00Z",
                "ended_at": "2026-12-20T10:42:05Z",
            }
        ]
    }
    changes = {
        "changes": [
            {
                "change_id": "CHG-JUDGE-01",
                "change_type": "config_change",
                "timestamp": "2026-12-20T10:30:00Z",
                "summary": "Replace with preceding deployment or config change (optional).",
            }
        ]
    }
    readme = (
        "TraceGate Custom Incident Bundle Template\n"
        "=========================================\n"
        "1. Edit incident.json with your signal and context.\n"
        "2. Add or remove source files (allowed: .json, .jsonl, .txt; max 10 MB total).\n"
        "3. Re-zip and upload via Sidebar -> Upload custom bundle.\n"
        "4. TraceGate operates strictly read-only and never executes remediation.\n"
    )

    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("incident.json", json.dumps(manifest, indent=2) + "\n")
        zf.writestr("logs.jsonl", logs)
        zf.writestr("metrics.json", json.dumps(metrics, indent=2) + "\n")
        zf.writestr("runs.json", json.dumps(runs, indent=2) + "\n")
        zf.writestr("changes.json", json.dumps(changes, indent=2) + "\n")
        zf.writestr("README.txt", readme)
    return buf.getvalue()


def build_full_evidence_pack_zip(
    result: dict[str, Any],
    *,
    decision_record: dict[str, Any] | None = None,
) -> bytes:
    """
    Package all redacted outputs for a single investigation into one `.zip` archive:
    JSON approval package (or early-stop report), Markdown report, reasoning trace,
    and optional human decision record.
    """
    json_text, md_text = build_download_payloads(result)
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if json_text is not None and md_text is not None:
            zf.writestr("approval_package.json", json_text)
            zf.writestr("approval_package.md", md_text)
        else:
            zf.writestr(
                "early_stop_report.json",
                json.dumps(result.get("final_report", {}), indent=2) + "\n",
            )
        if isinstance(result.get("reasoning_trace"), dict):
            zf.writestr(
                "reasoning_trace.json",
                json.dumps(result["reasoning_trace"], indent=2) + "\n",
            )
        if isinstance(decision_record, dict):
            zf.writestr(
                "decision_record.json",
                json.dumps(decision_record, indent=2) + "\n",
            )
    return buf.getvalue()


def run_uploaded_bundle_investigation(
    *,
    filename: str,
    file_bytes: bytes,
    deterministic_mode: bool = True,
) -> dict[str, Any]:
    """
    Safely validate an uploaded `.zip` bundle or single `incident.json` and run
    the read-only LangGraph investigation workflow.

    Prevents zip-slip path traversal, zip bombs, oversized files, and disallowed extensions.
    """
    lower_name = (filename or "").lower()
    if len(file_bytes) > _MAX_TOTAL_UNCOMPRESSED_BYTES:
        raise ValueError("Uploaded file exceeds the 10 MB safety limit.")

    with TemporaryDirectory(prefix="selfheal_upload_") as tmp_dir:
        tmp_path = Path(tmp_dir).resolve()

        if lower_name.endswith(".json"):
            try:
                manifest = json.loads(file_bytes.decode("utf-8"))
            except (UnicodeDecodeError, ValueError) as exc:
                raise ValueError(f"Uploaded JSON could not be parsed: {exc}") from exc
            if not isinstance(manifest, dict):
                raise ValueError("Uploaded JSON manifest must be an object.")
            (tmp_path / "incident.json").write_text(json.dumps(manifest), encoding="utf-8")
            return run_investigation(
                bundle_path=tmp_path,
                raw_incident=manifest,
                deterministic_mode=deterministic_mode,
            )

        if lower_name.endswith(".zip"):
            try:
                zf = zipfile.ZipFile(BytesIO(file_bytes))
            except zipfile.BadZipFile as exc:
                raise ValueError("Uploaded file is not a valid ZIP archive.") from exc

            with zf:
                members = [m for m in zf.infolist() if not m.is_dir()]
                if len(members) > _MAX_ZIP_MEMBERS:
                    raise ValueError(f"ZIP archive contains too many files (max {_MAX_ZIP_MEMBERS}).")

                total_size = 0
                for member in members:
                    total_size += member.file_size
                    if total_size > _MAX_TOTAL_UNCOMPRESSED_BYTES:
                        raise ValueError("Uncompressed ZIP contents exceed the 10 MB safety limit.")

                    member_path = Path(member.filename)
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise ValueError(f"Unsafe path detected inside ZIP: {member.filename}")
                    if member_path.suffix.lower() not in _ALLOWED_UPLOAD_EXTENSIONS:
                        raise ValueError(f"Disallowed file type inside ZIP: {member.filename}")

                    # Support archives with either top-level incident.json or one wrapper folder.
                    parts = member_path.parts
                    rel_parts = parts[1:] if len(parts) == 2 and parts[1] in member.filename else parts
                    target = (tmp_path / Path(*rel_parts)).resolve()
                    if not target.is_relative_to(tmp_path):
                        raise ValueError(f"ZIP member escapes temporary directory: {member.filename}")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member, "r") as src:
                        target.write_bytes(src.read())

            bundle_root = tmp_path
            if not (bundle_root / "incident.json").is_file():
                candidates = [p.parent for p in bundle_root.rglob("incident.json")]
                if len(candidates) != 1:
                    raise ValueError("ZIP archive must contain exactly one 'incident.json' manifest.")
                bundle_root = candidates[0]

            # Validate manifest early with BundleAdapter before executing workflow.
            BundleAdapter(bundle_root).load_bundle()
            return run_investigation(
                bundle_path=bundle_root,
                deterministic_mode=deterministic_mode,
            )

        raise ValueError("Unsupported upload format. Please upload a .zip bundle or incident.json file.")


_WORKFLOW_PHASES: tuple[dict[str, Any], ...] = (
    {
        "step": "01",
        "title": "Intake & Secret Redaction",
        "stages": ["normalize_signal", "validate_signal", "load_evidence", "redact_evidence"],
        "summary": (
            "Validates signal schema, loads 8 read-only telemetry sources under strict path guards, "
            "and masks keys, tokens, credentials, and PII before storage or LLM synthesis."
        ),
    },
    {
        "step": "02",
        "title": "Classification & UTC Timeline",
        "stages": ["classify_signal", "build_timeline"],
        "summary": (
            "Distinguishes confirmed incidents from false alarms or conflicting signals with explicit "
            "fired rules, then orders events in UTC while separating observation from inference."
        ),
    },
    {
        "step": "03",
        "title": "Playbook Investigation & Diagnosis",
        "stages": ["investigate", "diagnose_root_cause", "validate_diagnosis"],
        "summary": (
            "Traces multi-hop blast radius, selects a failure-class playbook, grounds every claim in "
            "EV-xxxx citations, and loops once if evidence is insufficient."
        ),
    },
    {
        "step": "04",
        "title": "Safe Proposals & Human Gate",
        "stages": ["recommend_remediation", "build_approval_package", "finalize_report"],
        "summary": (
            "Ranks non-executing verification steps first, enforces execution_status='not_executed', "
            "and exports JSON, Markdown, and reasoning trace packages."
        ),
    },
)


def select_default_preview_scenario(
    scenarios: dict[str, Path],
) -> tuple[str | None, Path | None]:
    """Choose a representative bundled scenario for the live landing-page preview."""
    if not scenarios:
        return None, None
    for label, path in scenarios.items():
        if "incident_002" in path.name or "INC-002" in label:
            return label, path
    first_label = next(iter(scenarios))
    return first_label, scenarios[first_label]


def _summarize_preview_result(
    result: dict[str, Any],
    *,
    label: str | None,
    bundle_path: Path | None,
) -> dict[str, Any]:
    """Extract real metrics and verdict fields from an investigation result."""
    signal_meta = result.get("normalized_signal") or {}
    context_meta = signal_meta.get("context") or {}
    sig_meta = signal_meta.get("signal") or {}
    cls = result.get("classification") or {}
    diag = result.get("diagnosis") or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    src_summary = result.get("source_summary") or {}
    sec_summary = result.get("security_summary") or {}
    timeline = result.get("timeline") or {}
    recs = result.get("recommendations") or []
    trace = result.get("trace") or []
    safety_info = (result.get("final_report") or {}).get("safety") or {}

    healthy_sources = sum(
        1 for info in src_summary.values() if str(info.get("status", "")) == "success"
    )
    missing_sources = sum(
        1
        for info in src_summary.values()
        if str(info.get("status", "")) in {"not_configured", "failed"}
    )
    redactions = sec_summary.get("total_redactions") or {}
    total_ms = sum(float(entry.get("duration_ms", 0.0)) for entry in trace)
    first_rec = recs[0] if recs else {}

    return {
        "available": True,
        "scenario_label": label or str(signal_meta.get("incident_id") or "Scenario"),
        "bundle_path": str(bundle_path) if bundle_path is not None else "",
        "incident_id": str(signal_meta.get("incident_id") or "INC-PREVIEW"),
        "component": str(context_meta.get("component") or "unknown"),
        "environment": str(context_meta.get("environment") or "unknown"),
        "signal_name": str(sig_meta.get("name") or "unknown"),
        "classification_label": str(cls.get("label") or result.get("final_status") or "unknown"),
        "diagnosis_status": str(diag.get("status") or "stopped_early"),
        "root_cause_hypothesis": str(
            diag.get("root_cause_hypothesis")
            or "Candidate cause requires human verification."
        ),
        "observed_summary": str(diag.get("observed_summary") or ""),
        "confidence_score": conf.get("score"),
        "confidence_level": str(conf.get("level") or "low"),
        "supporting_count": len(diag.get("supporting_evidence_ids") or []),
        "contradicting_count": len(diag.get("contradicting_evidence_ids") or []),
        "missing_source_count": missing_sources,
        "evidence_count": len(result.get("evidence_records") or []),
        "redaction_count": sum(int(v) for v in redactions.values()),
        "timeline_event_count": len(timeline.get("events") or []),
        "recommendations_count": len(recs),
        "first_recommendation_title": str(first_rec.get("title") or "Inspect diagnostic telemetry"),
        "first_recommendation_status": str(first_rec.get("execution_status") or "not_executed"),
        "actions_executed_count": len(safety_info.get("actions_executed") or []),
        "trace_stage_count": len(trace),
        "total_duration_ms": round(total_ms, 2),
        "playbook_used": str(result.get("playbook_used") or "generic_fallback"),
        "healthy_sources": healthy_sources,
        "total_sources": len(src_summary),
    }


def build_landing_context(
    scenarios_dir: str | Path = "data/practice_incidents",
    preview_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Build live application context for the TraceGate landing page from real
    backend registries, read-only tool policy, and a deterministic investigation run.
    """
    scenarios = discover_scenarios(scenarios_dir)
    policy_status = ToolPolicy().status()
    playbook_classes = build_default_playbook_registry().list_classes()
    preview_label, preview_path = select_default_preview_scenario(scenarios)

    resolved_result = preview_result
    if resolved_result is None and preview_path is not None:
        resolved_result = run_investigation(
            bundle_path=preview_path,
            deterministic_mode=True,
        )

    preview = (
        _summarize_preview_result(
            resolved_result,
            label=preview_label,
            bundle_path=preview_path,
        )
        if resolved_result is not None
        else {"available": False}
    )

    return {
        "scenario_count": len(scenarios),
        "scenario_labels": list(scenarios.keys()),
        "policy": policy_status,
        "playbook_classes": playbook_classes,
        "workflow_phases": [dict(phase) for phase in _WORKFLOW_PHASES],
        "preview": preview,
    }
