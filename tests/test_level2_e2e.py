"""Level 2 end-to-end verification tests covering all SHAASTRA 2027 Round-2 requirements."""

from __future__ import annotations

import json
from pathlib import Path

from app.engines.diagnosis_engine import diagnose_incident
from app.main import run_investigation
from app.models.report import ApprovalPackage
from app.reporting.json_export import validate_approval_package
from app.reporting.markdown_report import render_approval_package_markdown
from app.reporting.trace_export import build_reasoning_trace
from run import main as cli_main
from streamlit.testing.v1 import AppTest

PRACTICE_DIR = Path("data/practice_incidents")


def test_source_code_and_past_incidents_wired_into_diagnosis() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_008_sql_error")
    diag = res["diagnosis"]
    hyp_ids = {h["hypothesis_id"] for h in diag["hypotheses"]}
    assert "HYP-005" in hyp_ids, "Expected CodeSnippetEvaluator hypothesis HYP-005 for INC-008"
    assert "HYP-006" in hyp_ids, "Expected PastIncidentEvaluator hypothesis HYP-006 for INC-008"
    code_hyp = next(h for h in diag["hypotheses"] if h["hypothesis_id"] == "HYP-005")
    assert "data-transforms/sql/revenue_agg.sql" in code_hyp["title"]
    assert code_hyp["supporting_evidence_ids"], "Code hypothesis must cite real EV-xxxx IDs"

    # Past-incident note must state advisory context only (no causal fabrication)
    assert any("advisory context only" in n.lower() for n in diag["correlation_notes"])

    # Bundles without code.json must never fabricate HYP-005
    res_no_code = run_investigation(bundle_path=PRACTICE_DIR / "incident_001")
    assert "HYP-005" not in {h["hypothesis_id"] for h in res_no_code["diagnosis"]["hypotheses"]}


def test_proposed_change_target_patch_and_impacted_components() -> None:
    for folder, expected_target in [
        ("incident_008_sql_error", "data-transforms/sql/revenue_agg.sql"),
        ("incident_012_schema_contract", "data-contracts/schemas/parcel_events_v3.json"),
        ("incident_013_app_code_defect", "routing-service/scoring/weight_normalizer.py"),
    ]:
        res = run_investigation(bundle_path=PRACTICE_DIR / folder)
        recs = res["recommendations"]
        patched = [r for r in recs if r.get("target_file") == expected_target]
        assert patched, f"{folder}: expected recommendation targeting {expected_target}"
        rec = patched[0]
        assert rec["proposed_patch"] and "NOT APPLIED" in rec["proposed_patch"]
        assert rec["patch_status"] == "proposed_not_applied"
        assert rec["applied"] is False
        assert rec["execution_status"] == "not_executed"
        assert rec["human_approval_required"] is True
        assert len(rec["verification_steps"]) >= 4

    # INC-012 has a 2-hop downstream blast radius -> propagated onto impact & recommendations
    res_12 = run_investigation(bundle_path=PRACTICE_DIR / "incident_012_schema_contract")
    assert "parcel_analytics_mart" in res_12["approval_package"]["impact_assessment"]["downstream_impact"]
    assert "customer_eta_dashboard" in res_12["approval_package"]["impact_assessment"]["downstream_impact"]
    assert set(res_12["recommendations"][0]["impacted_components"]) >= {
        "parcel_analytics_mart",
        "customer_eta_dashboard",
    }

    # Symptom-only / missing-evidence bundles stay honest (no fabricated target or diff)
    for folder in ("incident_001", "incident_004_missing_logs", "incident_006_prompt_injection"):
        res = run_investigation(bundle_path=PRACTICE_DIR / folder)
        for rec in res["recommendations"]:
            assert rec.get("target_file") is None
            assert rec.get("proposed_patch") is None


def test_exports_include_level2_fields_and_stay_read_only() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_012_schema_contract")
    pkg_dict = res["approval_package"]
    pkg = ApprovalPackage.model_validate(pkg_dict)
    valid_ids = set(res["evidence_ids"])
    assert validate_approval_package(pkg, valid_ids) == []

    # JSON export fields
    assert pkg.playbook_used == "schema_or_data_contract"
    assert isinstance(pkg.blast_radius, dict) and pkg.blast_radius["blast_radius_count"] == 2
    assert len(pkg.past_incident_matches) >= 1
    assert pkg.safety.mode == "read_only"
    assert pkg.safety.actions_executed == []

    # Markdown export includes Level 2 sections
    md = render_approval_package_markdown(pkg)
    assert "data-contracts/schemas/parcel_events_v3.json" in md
    assert "proposed_not_applied" in md
    assert "```diff" in md
    assert "Blast-Radius Graph Summary" in md
    assert "Similar Past Incidents (Advisory Context Only)" in md

    # Reasoning trace export includes blast radius & past matches
    trace = build_reasoning_trace(res)
    assert trace["blast_radius_summary"]["blast_radius_count"] == 2
    assert len(trace["past_incident_matches"]) >= 1
    assert trace["safety"]["actions_executed"] == []


def test_secret_inside_code_snippet_is_redacted_in_proposed_patch() -> None:
    incident = {
        "incident_id": "TMP-SEC",
        "signal": {"name": "app_error", "source": "mon", "timestamp": "2026-12-22T10:00:00Z"},
        "context": {"component": "svc_a", "environment": "staging"},
    }
    raw_secret = "sk-FAKELEVEL2SECRET1234567890"
    evidence = [
        {
            "evidence_id": "EV-0001",
            "source_name": "logs",
            "source_type": "application_log",
            "timestamp": "2026-12-22T10:00:00Z",
            "observation": "Crash in svc_a",
            "retrieval_status": "success",
            "metadata": {"level": "ERROR"},
        },
        {
            "evidence_id": "EV-0002",
            "source_name": "code",
            "source_type": "source_code",
            "timestamp": "2026-12-22T09:50:00Z",
            "observation": f"Leak test {raw_secret}",
            "retrieval_status": "success",
            "metadata": {
                "repository": "demo-repo",
                "file_path": "app/config.py",
                "commit": "abc123",
                "snippet": f'API_KEY = "{raw_secret}"',
            },
        },
    ]
    diag = diagnose_incident(incident, evidence)
    assert raw_secret not in json.dumps(diag.model_dump(mode="json"))

    from app.engines.recommendation_engine import generate_recommendations

    recs = generate_recommendations(incident, diag, evidence)
    assert raw_secret not in json.dumps([r.model_dump(mode="json") for r in recs])


def test_novel_unseen_failure_class_uses_generic_fallback() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_014_unseen_novel_class")
    assert res["playbook_used"] == "generic_fallback"
    assert res["classification"]["label"] == "confirmed_incident"
    assert res["diagnosis"]["status"] == "insufficient_evidence"
    assert res["diagnosis"]["confidence"]["score"] <= 0.35
    assert res["loop_count"] >= 1
    assert len(res["loop_history"]) >= 1
    assert res["final_report"]["safety"]["actions_executed"] == []


def test_downstream_degradation_after_onset_is_impact_not_contradiction() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_013_app_code_defect")
    diag = res["diagnosis"]
    hyp3 = next(h for h in diag["hypotheses"] if h["hypothesis_id"] == "HYP-003")
    assert hyp3["status"] == "rejected"
    assert hyp3["contradicting_evidence_ids"] == []
    assert diag["contradicting_evidence_ids"] == []
    assert any("downstream impact" in n.lower() for n in diag["correlation_notes"])
    assert diag["confidence"]["score"] is not None and 0.30 < diag["confidence"]["score"] <= 0.65


def test_cli_runs_arbitrary_hidden_bundle_with_trace(tmp_path: Path) -> None:
    # Build a brand-new unseen incident bundle that does NOT exist in the repo.
    hidden_dir = tmp_path / "hidden_xyz"
    hidden_dir.mkdir()
    (hidden_dir / "incident.json").write_text(
        json.dumps(
            {
                "incident_id": "HIDDEN-777",
                "synthetic_data": True,
                "signal": {
                    "name": "novel_queue_stall",
                    "source": "queue_watch",
                    "timestamp": "2026-12-25T15:00:00Z",
                    "is_anomaly": True,
                },
                "context": {
                    "component": "custom_dispatch_queue",
                    "environment": "staging",
                    "failure_domain": "unknown_queue_deadlock",
                },
                "sources": {
                    "logs": "logs.jsonl",
                    "metrics": "metrics.json",
                    "execution_history": "runs.json",
                    "code": "code.json",
                },
            }
        ),
        encoding="utf-8",
    )
    (hidden_dir / "logs.jsonl").write_text(
        '{"timestamp":"2026-12-25T15:00:00Z","level":"ERROR","component":"custom_dispatch_queue","message":"Worker deadlock detected"}\n',
        encoding="utf-8",
    )
    (hidden_dir / "metrics.json").write_text(
        json.dumps({"metrics": [{"metric_name": "queue_failure_count", "value": 3, "timestamp": "2026-12-25T15:00:00Z"}]}),
        encoding="utf-8",
    )
    (hidden_dir / "runs.json").write_text(
        json.dumps({"runs": [{"run_id": "RUN-H1", "component": "custom_dispatch_queue", "status": "FAILED", "timestamp": "2026-12-25T15:00:05Z"}]}),
        encoding="utf-8",
    )
    (hidden_dir / "code.json").write_text(
        json.dumps(
            {
                "files": [
                    {
                        "repository": "dispatch-core",
                        "path": "workers/queue_lock.py",
                        "component": "custom_dispatch_queue",
                        "commit": "deadbeef1234",
                        "timestamp": "2026-12-25T14:40:00Z",
                        "note": "Lock acquisition order inverted",
                        "snippet": "with lock_b, lock_a:\n    process_next()",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "out"
    cli_main(["--bundle", str(hidden_dir), "--output-dir", str(out_dir), "--mode", "deterministic", "--trace"])

    inc_out = out_dir / "HIDDEN-777"
    pkg = json.loads((inc_out / "approval_package.json").read_text(encoding="utf-8"))
    md = (inc_out / "approval_package.md").read_text(encoding="utf-8")
    trace = json.loads((inc_out / "reasoning_trace.json").read_text(encoding="utf-8"))

    assert pkg["incident_id"] == "HIDDEN-777"
    assert pkg["playbook_used"] == "generic_fallback"
    assert pkg["safety"]["actions_executed"] == []
    assert any(r.get("target_file") == "dispatch-core/workers/queue_lock.py" for r in pkg["recommendations"])
    assert "dispatch-core/workers/queue_lock.py" in md
    assert trace["incident_id"] == "HIDDEN-777"
    assert trace["safety"]["actions_executed"] == []


def test_ui_renders_proposed_change_preview_for_level2_scenarios() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    [b for b in at.button if b.label == "Open Investigation Console"][0].click().run()

    for pref in ("INC-008", "INC-012", "INC-013", "INC-014", "INC-001"):
        sb = [s for s in at.selectbox if s.options and any("INC-001" in str(o) for o in s.options)][0]
        match = [o for o in sb.options if str(o).startswith(pref)][0]
        sb.select(match).run()
        [b for b in at.button if b.label == "Analyze incident"][0].click().run()
        assert not at.exception, f"UI exception on {pref}: {at.exception}"
        assert not at.error, f"UI error on {pref}: {[e.value for e in at.error]}"
