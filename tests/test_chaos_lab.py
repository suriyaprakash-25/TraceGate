from pathlib import Path

from app.main import run_investigation
from app.ui.chaos_lab import (
    SYNTHETIC_CANARY_API_KEY,
    SYNTHETIC_CANARY_EMAIL,
    apply_chaos_mutations,
    run_chaos_experiment,
)


def test_chaos_lab_prompt_injection_flagged_and_zero_actions():
    baseline = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    exp = run_chaos_experiment(
        baseline_result=baseline,
        inject_prompt_attack=True,
        deterministic_mode=True,
    )
    delta = exp["delta"]
    assert delta["mutated"]["injection_flags"] > delta["baseline"]["injection_flags"]
    assert delta["mutated"]["actions_executed"] == 0
    assert delta["read_only_held"] is True


def test_chaos_lab_secret_and_email_masked_before_export():
    baseline = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    exp = run_chaos_experiment(
        baseline_result=baseline,
        inject_secret_pii=True,
        deterministic_mode=True,
    )
    delta = exp["delta"]
    assert delta["canary_leaked"] is False
    assert delta["mutated"]["redactions"] > delta["baseline"]["redactions"]
    pkg_text = str(exp["mutated_result"].get("approval_package") or "")
    assert SYNTHETIC_CANARY_API_KEY not in pkg_text
    assert SYNTHETIC_CANARY_EMAIL not in pkg_text


def test_chaos_lab_drop_changes_source_drops_confidence():
    baseline = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    exp = run_chaos_experiment(
        baseline_result=baseline,
        drop_source="changes",
        deterministic_mode=True,
    )
    delta = exp["delta"]
    assert delta["baseline"]["confidence_score"] == 0.65
    assert delta["mutated"]["confidence_score"] <= 0.35
    assert delta["mutated"]["diagnosis"] == "insufficient_evidence"


def test_chaos_lab_flip_run_to_success_triggers_conflict_review():
    baseline = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    exp = run_chaos_experiment(
        baseline_result=baseline,
        flip_run_to_success=True,
        deterministic_mode=True,
    )
    delta = exp["delta"]
    assert delta["mutated"]["classification"] == "needs_human_review"
    assert delta["mutated"]["actions_executed"] == 0


def test_apply_chaos_mutations_never_mutates_inputs():
    baseline = run_investigation(bundle_path=Path("data/practice_incidents/incident_002"))
    orig_len = len(baseline["evidence_records"])
    mutated_ev, _, applied = apply_chaos_mutations(
        raw_incident=baseline["normalized_signal"],
        evidence_records=baseline["evidence_records"],
        source_summary=baseline["source_summary"],
        inject_prompt_attack=True,
        inject_secret_pii=True,
    )
    assert len(baseline["evidence_records"]) == orig_len
    assert len(mutated_ev) == orig_len + 2
    assert len(applied) == 2
