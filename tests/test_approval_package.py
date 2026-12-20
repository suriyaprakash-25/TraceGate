import json
from pathlib import Path

import pytest

from app.adapters.bundle_adapter import BundleAdapter
from app.engines.classification_engine import classify_incident_signal
from app.engines.diagnosis_engine import diagnose_incident
from app.engines.evidence_collector import collect_evidence
from app.engines.recommendation_engine import generate_recommendations
from app.engines.timeline_engine import build_timeline
from app.reporting import (
    build_approval_package,
    export_approval_package,
    export_approval_package_json,
    export_approval_package_markdown,
    render_approval_package_markdown,
    validate_approval_package,
    validate_safe_filename,
)
from app.security.policy import READ_ONLY_MODE_LABEL


def _build_package_for_bundle(bundle_dir: str):
    bundle = BundleAdapter(Path("data/practice_incidents") / bundle_dir).load_bundle()
    ev_res = collect_evidence(bundle)
    evidence = ev_res["evidence"]
    timeline = build_timeline(evidence)
    classification = classify_incident_signal(
        bundle["incident"], evidence, ev_res["source_summary"]
    )
    diagnosis = diagnose_incident(
        bundle["incident"],
        evidence,
        timeline=timeline,
        classification=classification,
        source_summary=ev_res["source_summary"],
    )
    recommendations = generate_recommendations(bundle["incident"], diagnosis, evidence)
    package = build_approval_package(
        incident=bundle["incident"],
        evidence_records=evidence,
        timeline=timeline,
        classification=classification,
        diagnosis=diagnosis,
        recommendations=recommendations,
        investigation_id=f"INV-TEST-{bundle_dir.upper()}",
        generated_at="2026-12-20T12:00:00Z",
    )
    valid_ids = {item["evidence_id"] for item in evidence}
    return package, valid_ids


def test_approval_package_schema_and_safety_for_both_bundles(tmp_path):
    for bundle_name in ("incident_001", "incident_002"):
        package, valid_ids = _build_package_for_bundle(bundle_name)

        assert package.schema_version == "1.0"
        assert package.approval.required is True
        assert package.approval.status == "pending"
        assert package.approval.approved_by is None
        assert package.approval.approved_at is None
        assert package.safety.mode == "read_only"
        assert package.safety.actions_executed == []
        assert package.safety.remediation_execution_enabled is False
        assert validate_approval_package(package, valid_ids) == []

        paths = export_approval_package(package, tmp_path / bundle_name)
        assert paths["json"].exists()
        assert paths["markdown"].exists()

        loaded = json.loads(paths["json"].read_text(encoding="utf-8"))
        required_fields = {
            "schema_version",
            "investigation_id",
            "incident_id",
            "generated_at",
            "classification",
            "impact_assessment",
            "timeline",
            "root_cause",
            "confidence",
            "supporting_evidence",
            "contradicting_evidence",
            "missing_evidence",
            "recommendations",
            "approval",
            "safety",
            "limitations",
            "run_metadata",
        }
        assert required_fields.issubset(loaded.keys())


def test_markdown_contains_all_required_sections_and_readonly_banner():
    package, _ = _build_package_for_bundle("incident_002")
    md = render_approval_package_markdown(package)

    assert READ_ONLY_MODE_LABEL in md
    for heading in (
        "## 1. Incident Summary",
        "## 2. Classification and Reasons",
        "## 3. Severity and Impact Estimate",
        "## 4. Timeline",
        "## 5. Root-Cause Hypothesis and Causal Chain",
        "## 6. Confidence Assessment",
        "## 7. Supporting and Contradicting Evidence",
        "## 8. Missing Evidence",
        "## 9. Recommended Next Steps & 10. Risk, Preconditions, Rollback, Verification",
        "## 11. Human Approval Status",
        "## 12. Read-Only Guarantee",
        "## 13. Model, Run Metadata and Limitations",
    ):
        assert heading in md
    assert "Synthetic practice data" in md


def test_exports_contain_no_secrets_even_with_raw_secret_input(tmp_path):
    package, _ = _build_package_for_bundle("incident_002")
    paths = export_approval_package(package, tmp_path)
    json_text = paths["json"].read_text(encoding="utf-8")
    md_text = paths["markdown"].read_text(encoding="utf-8")

    for forbidden in ("SYNTHETIC_TEST_PASSWORD_DO_NOT_LEAK", "release-bot@example.com"):
        assert forbidden not in json_text
        assert forbidden not in md_text


def test_output_filename_traversal_and_invalid_extensions_are_rejected(tmp_path):
    package, _ = _build_package_for_bundle("incident_001")

    for bad_name in ("../escape.json", "sub/file.json", "bad\\name.json", "bad.txt", "..", ""):
        with pytest.raises(ValueError):
            validate_safe_filename(bad_name, expected_suffix=".json")

    with pytest.raises(ValueError):
        export_approval_package_json(package, tmp_path, filename="../escape.json")

    with pytest.raises(ValueError):
        export_approval_package_markdown(package, tmp_path, filename="wrong.json")


def test_validate_approval_package_flags_unresolved_evidence_ids():
    package, _ = _build_package_for_bundle("incident_001")
    errors = validate_approval_package(package, valid_evidence_ids={"EV-9999"})
    assert errors
    assert any("Unresolved" in err for err in errors)
