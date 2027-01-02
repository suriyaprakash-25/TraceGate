"""Tests for local Ollama LLM provider integration (diagnosis + Q&A + safe fallbacks)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.engines.qa_chat import answer_incident_question
from app.llm import (
    LLMConfig,
    OllamaClient,
    build_default_llm_factory,
    synthesize_diagnosis_safely,
)
from app.llm.schemas import DEFAULT_OLLAMA_BASE_URL, DEFAULT_OLLAMA_MODEL
from app.main import run_investigation


def test_ollama_config_defaults_and_factory_registration(monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)

    cfg = LLMConfig.from_env(deterministic_mode_override=False)
    assert cfg.provider == "ollama"
    assert cfg.model == DEFAULT_OLLAMA_MODEL
    assert cfg.base_url == DEFAULT_OLLAMA_BASE_URL
    assert cfg.api_key == ""

    factory = build_default_llm_factory()
    assert "gemini" in factory.supported_providers()
    assert "ollama" in factory.supported_providers()
    client = factory.create(cfg)
    assert isinstance(client, OllamaClient)


def test_ollama_diagnosis_synthesis_keyless_validation_and_guardrails() -> None:
    captured: dict = {}

    def ok_ollama(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content.decode("utf-8"))
        content = json.dumps(
            {
                "observed_summary": "Schema drift broke parcel_events_loader.",
                "root_cause_hypothesis": "Missing field in parcel_events_v3.json",
                "supporting_evidence_ids": ["EV-0002", "EV-9999"],
                "contradicting_evidence_ids": [],
                "missing_evidence": ["staging backfill verification"],
                "rationale": "Grounded directly in EV-0002.",
                "requested_tools": ["bash_exec"],
            }
        )
        return httpx.Response(
            200,
            json={
                "model": "llama3.2",
                "message": {"role": "assistant", "content": content},
                "prompt_eval_count": 320,
                "eval_count": 88,
            },
        )

    cfg = LLMConfig(
        provider="ollama",
        model="llama3.2",
        base_url="http://localhost:11434",
        api_key="",
        deterministic_mode=False,
    )
    synthesis, usage, warnings = synthesize_diagnosis_safely(
        incident={"incident_id": "INC-012"},
        evidence_records=[{"evidence_id": "EV-0002", "source": "logs"}],
        config=cfg,
        transport=httpx.MockTransport(ok_ollama),
    )

    assert captured["url"] == "http://localhost:11434/api/chat"
    assert captured["body"]["format"] == "json"
    assert captured["body"]["stream"] is False
    assert synthesis is not None
    assert synthesis.supporting_evidence_ids == ["EV-0002"]
    assert "EV-9999" not in synthesis.supporting_evidence_ids
    assert synthesis.requested_tools == []
    assert any("EV-9999" in w for w in warnings)
    assert any("bash_exec" in w for w in warnings)
    assert usage.provider == "ollama"
    assert usage.model == "llama3.2"
    assert usage.input_tokens == 320
    assert usage.output_tokens == 88
    assert usage.total_tokens == 408
    assert usage.fallback_used is False
    assert usage.live_platform_accessed is False


def test_ollama_offline_and_invalid_url_fall_back_safely() -> None:
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    cfg_down = LLMConfig(
        provider="ollama",
        model="qwen2.5",
        base_url="http://localhost:11434",
        deterministic_mode=False,
        max_retries=0,
    )
    syn, usage, warnings = synthesize_diagnosis_safely(
        incident={"incident_id": "INC-001"},
        evidence_records=[{"evidence_id": "EV-0001"}],
        config=cfg_down,
        transport=httpx.MockTransport(refused),
    )
    assert syn is None
    assert usage.fallback_used is True
    assert "Ollama" in str(usage.fallback_reason)
    assert warnings

    cfg_bad = LLMConfig(
        provider="ollama",
        model="llama3.2",
        base_url="file:///etc/passwd",
        deterministic_mode=False,
        max_retries=0,
    )
    syn2, usage2, _ = synthesize_diagnosis_safely(
        incident={"incident_id": "INC-001"},
        evidence_records=[{"evidence_id": "EV-0001"}],
        config=cfg_bad,
    )
    assert syn2 is None
    assert usage2.fallback_used is True
    assert "Invalid OLLAMA_BASE_URL" in str(usage2.fallback_reason)


def test_ollama_qa_chat_strips_fabricated_ids_and_falls_back() -> None:
    res = run_investigation(
        bundle_path=Path("data/practice_incidents/incident_012_schema_contract"),
        deterministic_mode=True,
    )
    cfg = LLMConfig(
        provider="ollama",
        model="llama3.2",
        base_url="http://localhost:11434",
        api_key="",
        deterministic_mode=False,
    )

    def ok_chat(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://localhost:11434/api/chat"
        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": json.dumps(
                        {
                            "answer": "Schema drift broke parcel_events_loader.",
                            "cited_evidence_ids": ["EV-0002", "EV-9999"],
                        }
                    ),
                }
            },
        )

    out_ok = answer_incident_question(
        res,
        "What broke?",
        deterministic_mode=False,
        llm_config=cfg,
        transport=httpx.MockTransport(ok_chat),
    )
    assert out_ok["fallback_used"] is False
    assert out_ok["engine_mode"] == "ollama (llama3.2)"
    assert "EV-0002" in out_ok["cited_evidence_ids"]
    assert "EV-9999" in out_ok["stripped_evidence_ids"]
    assert out_ok["actions_executed"] == 0

    out_fb = answer_incident_question(
        res,
        "What broke?",
        deterministic_mode=False,
        llm_config=cfg,
        transport=httpx.MockTransport(lambda req: httpx.Response(503)),
    )
    assert out_fb["fallback_used"] is True
    assert out_fb["engine_mode"] == "deterministic"
