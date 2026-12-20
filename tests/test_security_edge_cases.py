import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.adapters.bundle_adapter import BundleAdapter
from app.models.diagnosis import ConfidenceAssessment
from app.models.evidence import Evidence
from app.models.recommendation import Recommendation
from app.models.report import ApprovalInfo, SafetyInfo
from app.reporting.json_export import resolve_safe_output_path


def _write_manifest(bundle_dir: Path, sources: dict[str, str]) -> None:
    manifest = {
        "incident_id": "SEC-TEST",
        "signal": {
            "name": "test_signal",
            "source": "monitor",
            "timestamp": "2026-12-20T10:00:00Z",
        },
        "sources": sources,
    }
    (bundle_dir / "incident.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_symlink_escape_is_rejected_by_bundle_adapter(tmp_path):
    outside = tmp_path / "secret_outside.json"
    outside.write_text('{"secret":"top_secret"}', encoding="utf-8")

    bundle = tmp_path / "bundle"
    bundle.mkdir()
    link_path = bundle / "escape.json"
    link_path.symlink_to(outside)

    _write_manifest(bundle, {"metrics": "escape.json"})
    result = BundleAdapter(bundle).load_bundle()

    assert "metrics" not in result["sources"]
    assert "metrics" in result["source_errors"]
    assert "escapes" in result["source_errors"]["metrics"].lower()


def test_oversized_manifest_and_source_file_are_rejected(tmp_path):
    # Oversized manifest (> 1 MB)
    huge_manifest_dir = tmp_path / "huge_manifest"
    huge_manifest_dir.mkdir()
    (huge_manifest_dir / "incident.json").write_text(" " * (1024 * 1024 + 64), encoding="utf-8")
    with pytest.raises(ValueError, match="maximum allowed size"):
        BundleAdapter(huge_manifest_dir).load_bundle()

    # Oversized source file (> 5 MB)
    huge_source_dir = tmp_path / "huge_source"
    huge_source_dir.mkdir()
    (huge_source_dir / "big.txt").write_text("a" * (5 * 1024 * 1024 + 128), encoding="utf-8")
    _write_manifest(huge_source_dir, {"logs": "big.txt"})

    result = BundleAdapter(huge_source_dir).load_bundle()
    assert "logs" not in result["sources"]
    assert "logs" in result["source_errors"]
    assert "maximum allowed size" in result["source_errors"]["logs"].lower()


def test_absolute_path_unsupported_source_extension_and_bad_json(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "script.py").write_text("print('hi')", encoding="utf-8")
    (bundle / "broken.json").write_text("{not-json", encoding="utf-8")
    (bundle / "valid.json").write_text('{"metrics": []}', encoding="utf-8")

    _write_manifest(
        bundle,
        {
            "logs": str(bundle / "valid.json"),  # absolute path rejected
            "metrics": "broken.json",            # malformed JSON reported
            "execution_history": "script.py",    # disallowed extension rejected
            "shell_exec": "valid.json",          # unsupported source type rejected
        },
    )
    result = BundleAdapter(bundle).load_bundle()

    assert result["sources"] == {}
    assert set(result["source_errors"].keys()) == {
        "logs",
        "metrics",
        "execution_history",
        "shell_exec",
    }


def test_output_path_symlink_escape_is_rejected(tmp_path):
    outside_file = tmp_path / "outside.json"
    outside_file.write_text("{}", encoding="utf-8")

    out_dir = tmp_path / "outputs"
    out_dir.mkdir()
    (out_dir / "escape.json").symlink_to(outside_file)

    with pytest.raises(ValueError, match="escapes"):
        resolve_safe_output_path(out_dir, "escape.json", expected_suffix=".json")


def test_pydantic_models_enforce_safety_and_range_constraints():
    # Invalid source_type
    with pytest.raises(ValidationError):
        Evidence(
            evidence_id="EV-1",
            source_type="shell_output",  # type: ignore[arg-type]
            source_name="sh",
            observation="nope",
        )

    # Confidence score out of [0, 1]
    with pytest.raises(ValidationError):
        ConfidenceAssessment(score=1.5, level="high", rationale="invalid")

    # Cannot mark recommendation as applied or waive human approval
    with pytest.raises(ValidationError):
        Recommendation(
            recommendation_id="REC-1",
            category="inspect_verify",
            title="t",
            description="d",
            target_component="c",
            rationale="r",
            expected_outcome="e",
            risk="low",
            risk_notes="n",
            rollback_considerations="none",
            safe_to_consider=True,
            applied=True,  # type: ignore[arg-type]
        )

    with pytest.raises(ValidationError):
        Recommendation(
            recommendation_id="REC-1",
            category="inspect_verify",
            title="t",
            description="d",
            target_component="c",
            rationale="r",
            expected_outcome="e",
            risk="low",
            risk_notes="n",
            rollback_considerations="none",
            safe_to_consider=True,
            human_approval_required=False,  # type: ignore[arg-type]
        )

    # Cannot bypass ApprovalInfo or SafetyInfo literals
    with pytest.raises(ValidationError):
        ApprovalInfo(status="approved")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        SafetyInfo(mode="read_write")  # type: ignore[arg-type]


def test_app_contains_no_write_or_shell_execution_imports():
    app_root = Path(__file__).resolve().parents[1] / "app"
    forbidden = ("import subprocess", "from subprocess", "os.system(", "os.popen(")
    for py_file in app_root.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        for needle in forbidden:
            assert needle not in content, f"Forbidden token '{needle}' found in {py_file}"
