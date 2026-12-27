"""Tests for the 3 Final-Stage bonus features: What-If Confidence, Live Playbook Registration, and Dual-Lens Brief."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.main import run_investigation
from app.ui.bonus_features import (
    build_manager_brief_data,
    register_runtime_playbook_and_rerun,
    simulate_confidence_what_if,
)
from app.ui.components import render_manager_brief_card

PRACTICE_DIR = Path("data/practice_incidents")


def test_what_if_confidence_simulator_uses_real_rubric() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_002")
    diag = res["diagnosis"]
    assert diag["confidence"]["score"] == 0.65

    # Upgrading to strong causal diff + resolving missing sources lifts the 0.65 cap.
    lifted = simulate_confidence_what_if(
        diag,
        causal_strength_override="strong",
        resolved_missing_sources=2,
    )
    assert lifted["is_simulation_only"] is True
    assert lifted["simulated_score"] > 0.65
    assert lifted["delta"] > 0

    # Adding a contradicting record forces the <= 0.30 contradiction cap.
    contradicted = simulate_confidence_what_if(diag, extra_contradictions=1)
    assert contradicted["simulated_score"] <= 0.30
    assert contradicted["simulated_cap"] == "contradicting_evidence_cap"

    # Original diagnosis dict remains completely unmutated.
    assert diag["confidence"]["score"] == 0.65


def test_live_playbook_registration_switches_from_fallback_without_editing_files() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_014_unseen_novel_class")
    assert res["playbook_used"] == "generic_fallback"

    outcome = register_runtime_playbook_and_rerun(
        result=res,
        failure_class="kafka_consumer_rebalance_storm",
        display_name="Kafka Consumer Rebalance Storm",
        description="Custom streaming rebalance investigation template.",
        recommended_sources=["logs", "metrics", "execution_history"],
        diagnostic_check="Check consumer poll interval and coordinator generation churn.",
        safe_verification_step="Inspect consumer group offsets read-only.",
        escalation_guidance="Escalate to Streaming Platform on-call.",
    )
    assert outcome["before_playbook"] == "generic_fallback"
    assert outcome["after_playbook"] == "kafka_consumer_rebalance_storm"
    assert outcome["actions_executed"] == []

    with pytest.raises(ValueError):
        register_runtime_playbook_and_rerun(
            result=res,
            failure_class="../bad id!",
            display_name="Bad",
            description="Bad",
            recommended_sources=[],
            diagnostic_check="x",
            safe_verification_step="y",
            escalation_guidance="z",
        )


def test_dual_lens_manager_brief_is_xss_safe_and_matches_package() -> None:
    res = run_investigation(bundle_path=PRACTICE_DIR / "incident_012_schema_contract")
    brief = build_manager_brief_data(res, approval_status="pending")
    assert brief["incident_id"] == "INC-012"
    assert brief["severity"] == "critical"
    assert brief["downstream_count"] == 2
    assert brief["proposed_target"] == "data-contracts/schemas/parcel_events_v3.json"
    assert brief["actions_executed"] == 0

    card_html = render_manager_brief_card(brief)
    assert "ENGINEERING MANAGER BRIEF" in card_html
    assert "parcel_events_v3.json" in card_html
    assert "<script" not in card_html.lower()


def test_ui_exercises_all_three_bonus_features_cleanly() -> None:
    app_path = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    [b for b in at.button if b.label == "Open Investigation Console"][0].click().run()
    sb = [s for s in at.selectbox if s.options and any("INC-014" in str(o) for o in s.options)][0]
    sb.select([o for o in sb.options if str(o).startswith("INC-014")][0]).run()
    [b for b in at.button if b.label == "Analyze incident"][0].click().run()
    assert not at.exception and not at.error

    # Dual-Lens toggle
    lens_radio = [r for r in at.radio if r.options and "Engineering Manager" in r.options][0]
    lens_radio.set_value("Engineering Manager").run()
    assert not at.exception and not at.error
    assert any("ENGINEERING MANAGER BRIEF" in m.value for m in at.markdown)

    # Lab -> Add Playbook
    lab_radio = [r for r in at.radio if r.options and "Add Playbook" in r.options][0]
    lab_radio.set_value("Add Playbook").run()
    assert not at.exception and not at.error
    [b for b in at.button if "Register Playbook" in b.label][0].click().run()
    assert not at.exception and not at.error
    assert any("Playbook switched live" in s.value for s in at.success)
