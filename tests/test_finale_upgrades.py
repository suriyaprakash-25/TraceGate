"""Tests for Grand Finale upgrades: Patch Dry-Run, Fix Trade-Offs, Blind Test, OpenAI Client & Tamper Demo."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

from app.core.audit_log import verify_audit_chain
from app.engines.patch_dryrun import (
    build_fix_tradeoff_matrix,
    generate_unseen_blind_incident,
    run_patch_dry_run,
)
from app.engines.qa_chat import answer_incident_question
from app.llm import (
    LLMConfig,
    OpenAIClient,
    build_default_llm_factory,
    synthesize_diagnosis_safely,
)
from app.main import run_investigation
from app.ui.raw_alert_parser import run_raw_alert_investigation


def test_patch_dry_run_validates_python_sql_json_and_secrets() -> None:
    py_rec = {
        "target_file": "routing-service/scoring/weight_normalizer.py",
        "proposed_patch": "+if total == 0:\n+    return 0.0\n",
        "rollback_considerations": "Revert previous deploy.",
        "verification_steps": ["Run unit tests."],
    }
    py_rep = run_patch_dry_run(py_rec)
    assert py_rep["applied"] is False
    assert py_rep["overall_status"] == "pass"
    assert any("AST" in c["check"] and c["status"] == "pass" for c in py_rep["checks"])

    bad_sql = {
        "target_file": "warehouse/agg.sql",
        "proposed_patch": "+DROP TABLE orders;\n",
        "rollback_considerations": "Restore backup.",
        "verification_steps": ["Verify row counts."],
    }
    sql_rep = run_patch_dry_run(bad_sql)
    assert sql_rep["overall_status"] == "fail"
    assert any("SQL safety" in c["check"] and c["status"] == "fail" for c in sql_rep["checks"])

    leaky = {
        "target_file": "config/settings.json",
        "proposed_patch": '+{"api_key": "sk-LEAKTEST0000000000000000000000"}\n',
        "rollback_considerations": "Revert config.",
        "verification_steps": ["Smoke test."],
    }
    leak_rep = run_patch_dry_run(leaky)
    assert leak_rep["overall_status"] == "fail"
    assert any("Secret scan" in c["check"] and c["status"] == "fail" for c in leak_rep["checks"])


def test_tradeoff_matrix_and_blind_test_generator() -> None:
    res = run_investigation(bundle_path=Path("data/practice_incidents/incident_012_schema_contract"), deterministic_mode=True)
    rec = [r for r in res["recommendations"] if r.get("target_file")][0]
    rows = build_fix_tradeoff_matrix(res, rec)
    assert len(rows) == 3
    assert any("Do nothing" in r["Option"] for r in rows)
    assert any("Rollback" in r["Option"] for r in rows)
    assert any("Minimal patch" in r["Option"] for r in rows)

    blind = generate_unseen_blind_incident(seed=42)
    b_res = run_raw_alert_investigation(blind["alert_text"], component_hint=blind["component"], deterministic_mode=True)
    blob = json.dumps(b_res.get("evidence_records") or []) + json.dumps(b_res.get("final_report") or {})
    assert "sk-BLINDTEST0000000000000001" not in blob
    assert "sk-BLINDTEST0000000000000002" not in blob
    assert "ops-blind@example.com" not in blob


def test_openai_client_factory_diagnosis_and_qa(monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    cfg = LLMConfig.from_env(deterministic_mode_override=False)
    assert cfg.provider == "openai" and cfg.model == "gpt-4o-mini"

    factory = build_default_llm_factory()
    assert set(factory.supported_providers()) >= {"gemini", "ollama", "openai"}
    assert isinstance(factory.create(cfg), OpenAIClient)

    def ok_openai(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        content = json.dumps(
            {
                "observed_summary": "Schema drift broke loader.",
                "root_cause_hypothesis": "Column dropped upstream.",
                "supporting_evidence_ids": ["EV-0002", "EV-9999"],
                "contradicting_evidence_ids": [],
                "missing_evidence": [],
                "rationale": "Grounded in EV-0002.",
                "requested_tools": [],
            }
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 200, "completion_tokens": 50, "total_tokens": 250},
            },
        )

    syn, usage, warns = synthesize_diagnosis_safely(
        incident={"incident_id": "INC-012"},
        evidence_records=[{"evidence_id": "EV-0002"}],
        config=cfg,
        transport=httpx.MockTransport(ok_openai),
    )
    assert syn is not None and syn.supporting_evidence_ids == ["EV-0002"]
    assert any("EV-9999" in w for w in warns)
    assert usage.provider == "openai" and usage.total_tokens == 250

    res = run_investigation(bundle_path=Path("data/practice_incidents/incident_012_schema_contract"), deterministic_mode=True)
    qa_out = answer_incident_question(
        res,
        "What broke?",
        deterministic_mode=False,
        llm_config=cfg,
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={"choices": [{"message": {"content": json.dumps({"answer": "Check EV-0002.", "cited_evidence_ids": ["EV-0002", "EV-9999"]})}}]},
            )
        ),
    )
    assert qa_out["engine_mode"] == "openai (gpt-4o-mini)"
    assert qa_out["cited_evidence_ids"] == ["EV-0002"]
    assert qa_out["stripped_evidence_ids"] == ["EV-9999"]


def test_ui_blind_test_patch_dry_run_and_tamper_demo(tmp_path: Path, monkeypatch) -> None:
    log_file = tmp_path / "finale_audit.jsonl"
    monkeypatch.setenv("TRACEGATE_AUDIT_LOG_PATH", str(log_file))

    app_path = str(Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py")
    at = AppTest.from_file(app_path, default_timeout=45)
    at.run()
    [b for b in at.button if b.label == "Open Investigation Console"][0].click().run()

    # 1. Judge Blind Test runs live unseen case safely
    [b for b in at.button if "Judge Blind Test" in b.label][0].click().run()
    assert not at.exception and not at.error
    all_md = "\n".join(m.value for m in at.markdown)
    assert "sk-BLINDTEST0000000000000001" not in all_md
    assert "sk-BLINDTEST0000000000000002" not in all_md

    # 2. Load INC-012 and run Static Patch Dry-Run Check
    sb = [s for s in at.selectbox if s.options and any("INC-012" in str(o) for o in s.options)][0]
    sb.select([o for o in sb.options if str(o).startswith("INC-012")][0]).run()
    [b for b in at.button if b.label == "Analyze incident"][0].click().run()
    dry_btns = [b for b in at.button if "Preview Patch Checks" in b.label]
    assert dry_btns, "Missing Preview Patch Checks button"
    dry_btns[0].click().run()
    assert not at.exception and not at.error
    assert at.session_state["tg_last_dryrun"]["report"]["applied"] is False

    # 3. Switch to Activity History and run 1-click in-memory Tamper Demo (disk stays intact!)
    nav = [r for r in at.sidebar.radio if r.options and "Activity History" in r.options][0]
    nav.set_value("Activity History").run()
    [c for c in at.checkbox if "Simulate 1-char edit" in (c.label or "")][0].set_value(True).run()
    [b for b in at.button if b.label == "Check if untouched"][0].click().run()
    assert not at.exception
    assert any("Record may have been edited" in e.value for e in at.error)
    assert verify_audit_chain(log_path=log_file)["valid"] is True
