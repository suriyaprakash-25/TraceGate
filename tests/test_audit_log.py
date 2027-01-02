"""Tests for the tamper-evident, redacted Activity History ledger and sidebar UI page."""

from __future__ import annotations

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.core.audit_log import (
    clear_audit_log,
    export_audit_csv,
    export_usage_summary_md,
    filter_audit_events,
    load_audit_events,
    record_audit_event,
    summarize_audit_metrics,
    verify_audit_chain,
)


def test_audit_chain_verifies_and_detects_tampering(tmp_path: Path) -> None:
    log_file = tmp_path / "audit_log.jsonl"
    record_audit_event(
        event_type="investigation_run",
        actor="Priya",
        incident_id="INC-012",
        summary="Priya checked INC-012 using Offline rules.",
        details={"engine_mode": "deterministic", "duration_ms": 6.2, "tool_calls": 4, "redactions": 1},
        log_path=log_file,
    )
    record_audit_event(
        event_type="human_decision",
        actor="Priya",
        incident_id="INC-012",
        status_tone="ok",
        summary="Priya approved the suggested fix for manual work.",
        details={"decision": "approved_for_manual_execution", "applied": False},
        log_path=log_file,
    )

    events = load_audit_events(log_path=log_file)
    assert len(events) == 2
    assert all(e["actions_executed"] == 0 for e in events)
    check = verify_audit_chain(log_path=log_file)
    assert check["valid"] is True
    assert check["count"] == 2

    # Tamper 1 character inside entry #1
    raw = log_file.read_text(encoding="utf-8")
    tampered = raw.replace("Priya checked INC-012", "Mallory checked INC-012", 1)
    log_file.write_text(tampered, encoding="utf-8")
    bad = verify_audit_chain(log_path=log_file)
    assert bad["valid"] is False
    assert bad["broken_seq"] == 1


def test_audit_log_redacts_secrets_before_writing(tmp_path: Path) -> None:
    log_file = tmp_path / "audit_log.jsonl"
    record_audit_event(
        event_type="chat_and_voice",
        actor="dev@example.com",
        incident_id="INC-002",
        summary="Asked about api_key=sk-SECRETKEY123456789012345678 and password=supersecretvalue",
        details={"note": "contact ops-secret@example.com with token=sk-TOK999999999999999999"},
        log_path=log_file,
    )
    disk_text = log_file.read_text(encoding="utf-8")
    assert "sk-SECRETKEY123456789012345678" not in disk_text
    assert "sk-TOK999999999999999999" not in disk_text
    assert "supersecretvalue" not in disk_text
    assert "ops-secret@example.com" not in disk_text
    assert "dev@example.com" not in disk_text
    # Chain stays valid over redacted content
    assert verify_audit_chain(log_path=log_file)["valid"] is True


def test_corrupt_line_caught_by_chain_verifier(tmp_path: Path) -> None:
    log_file = tmp_path / "audit_log.jsonl"
    record_audit_event(event_type="security_event", summary="Blocked unsafe command.", log_path=log_file)
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write("{not valid json\n")
    res = verify_audit_chain(log_path=log_file)
    assert res["valid"] is False
    assert res["broken_seq"] == 2


def test_filters_metrics_exports_and_clear(tmp_path: Path) -> None:
    log_file = tmp_path / "audit_log.jsonl"
    record_audit_event(
        event_type="investigation_run",
        actor="Asha",
        incident_id="INC-008",
        summary="Checked SQL error",
        details={"engine_mode": "gemini", "model": "gemini-3.5-flash-lite", "tokens_used": 1500, "tool_calls": 5, "redactions": 2},
        log_path=log_file,
    )
    record_audit_event(
        event_type="human_decision",
        actor="Vikram",
        incident_id="INC-008",
        status_tone="ok",
        summary="Approved fix",
        details={"decision": "approved_for_manual_execution"},
        log_path=log_file,
    )
    record_audit_event(
        event_type="security_event",
        actor="TraceGate Guardrail",
        incident_id="INC-006",
        status_tone="danger",
        summary="Blocked prompt injection",
        details={"redactions": 1},
        log_path=log_file,
    )

    events = load_audit_events(log_path=log_file)
    metrics = summarize_audit_metrics(events)
    assert metrics["checks_total"] == 1
    assert metrics["checks_ai"] == 1
    assert metrics["approved"] == 1
    assert metrics["keys_hidden"] == 3
    assert metrics["attacks_stopped"] == 1
    assert metrics["total_tokens"] == 1500
    assert metrics["auto_actions"] == 0

    only_approvals = filter_audit_events(events, group_label="Approvals & Rejections")
    assert len(only_approvals) == 1 and only_approvals[0]["actor"] == "Vikram"

    only_asha = filter_audit_events(events, actor="Asha")
    assert len(only_asha) == 1 and only_asha[0]["incident_id"] == "INC-008"

    csv_text = export_audit_csv(events)
    assert "Vikram" in csv_text and "Auto-Changes" in csv_text

    md_text = export_usage_summary_md(events)
    assert "Live Usage & Safety Summary" in md_text
    assert "gemini-3.5-flash-lite" in md_text
    assert "**0 (Read-only)**" in md_text

    clear_audit_log(log_path=log_file)
    assert load_audit_events(log_path=log_file) == []


def test_ui_sidebar_switcher_and_activity_history_end_to_end(tmp_path: Path, monkeypatch) -> None:
    log_file = tmp_path / "ui_audit.jsonl"
    monkeypatch.setenv("TRACEGATE_AUDIT_LOG_PATH", str(log_file))

    app_path = str(Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py")
    at = AppTest.from_file(app_path, default_timeout=45)
    at.run()
    assert not at.exception and not at.error

    # Enter console, verify Activity History empty state first
    [b for b in at.button if b.label == "Open Investigation Console"][0].click().run()
    nav = [r for r in at.sidebar.radio if r.options and "Activity History" in r.options][0]
    nav.set_value("Activity History").run()
    assert not at.exception and not at.error
    assert any("No activity yet" in m.value for m in at.markdown)

    # Go back to Investigate Incidents, enter operator name (with XSS probe), run INC-012, approve
    [b for b in at.button if b.label == "Go run a check"][0].click().run()
    op_box = [t for t in at.sidebar.text_input if "Your name" in (t.label or "")][0]
    op_box.set_value("Priya <script>alert(1)</script>").run()

    sb = [s for s in at.selectbox if s.options and any("INC-012" in str(o) for o in s.options)][0]
    sb.select([o for o in sb.options if str(o).startswith("INC-012")][0]).run()
    [b for b in at.button if b.label == "Analyze incident"][0].click().run()
    [b for b in at.button if b.label == "Approve manual fix"][0].click().run()
    assert not at.exception and not at.error

    # Switch to Activity History and verify recorded check + approval + XSS escaped + integrity check
    nav = [r for r in at.sidebar.radio if r.options and "Activity History" in r.options][0]
    nav.set_value("Activity History").run()
    assert not at.exception and not at.error
    all_md = "\n".join(m.value for m in at.markdown)
    assert "INC-012" in all_md
    assert "approved the suggested fix" in all_md
    assert "<script>alert(1)</script>" not in all_md
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in all_md

    # Click integrity check button
    [b for b in at.button if b.label == "Check if untouched"][0].click().run()
    assert not at.exception and not at.error
    assert any("Untouched & verified" in s.value for s in at.success)

    # Guard against Streamlit auto-discovering app/ui/pages/ as an empty multipage script
    assert not (Path(__file__).resolve().parents[1] / "app" / "ui" / "pages").exists()

    # Verify JSONL file on disk is valid and chained
    events = json.loads("[" + ",".join(log_file.read_text(encoding="utf-8").strip().splitlines()) + "]")
    assert len(events) >= 2
    assert verify_audit_chain(log_path=log_file)["valid"] is True
