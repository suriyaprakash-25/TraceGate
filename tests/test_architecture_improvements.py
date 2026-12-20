from pathlib import Path

import pytest

from app.adapters.bundle_adapter import BundleAdapter
from app.core.interfaces import IncidentAdapter, LLMProvider, SourceReader
from app.engines.diagnosis_engine import diagnose_incident
from app.engines.evidence_collector import collect_evidence
from app.engines.recommendation_engine import generate_recommendations
from app.llm import GeminiClient, LLMClientFactory, LLMConfig, LLMDiagnosisSynthesis, LLMUsage
from app.llm.client import synthesize_diagnosis_safely
from app.main import run_investigation
from app.models.diagnosis import Hypothesis
from app.models.recommendation import Recommendation
from app.tools.log_reader import read_logs_with_diagnostics
from app.tools.registry import ReaderRegistry, build_default_reader_registry
from app.utils import (
    AsyncInvestigationDispatcher,
    BoundedTTLCache,
    CircuitBreaker,
    InvestigationEventBus,
    format_utc_iso,
    paginate,
    parse_iso_datetime,
    parse_utc_datetime,
)


def test_time_utils_handles_aware_naive_and_invalid():
    dt, status = parse_iso_datetime("2026-12-20T16:12:00+05:30")
    assert status == "aware" and dt is not None
    assert format_utc_iso(dt) == "2026-12-20T10:42:00Z"

    _, naive_status = parse_iso_datetime("2026-12-20T10:42:00")
    assert naive_status == "naive"
    assert parse_utc_datetime("2026-12-20T10:42:00") is None

    _, missing_status = parse_iso_datetime("not-a-date")
    assert missing_status == "missing"
    assert parse_iso_datetime(None) == (None, "missing")


def test_protocol_conformance_for_core_components():
    adapter = BundleAdapter(Path("data/practice_incidents/incident_001"))
    assert isinstance(adapter, IncidentAdapter)
    assert isinstance(read_logs_with_diagnostics, SourceReader)
    client = GeminiClient(LLMConfig(provider="gemini", model="gemini-2.5-flash", api_key="k"))
    assert isinstance(client, LLMProvider)


def test_reader_registry_supports_ocp_custom_reader_extension():
    registry = build_default_reader_registry()
    assert set(registry.supported_sources()) == {
        "logs",
        "metrics",
        "execution_history",
        "configuration",
        "changes",
        "dependencies",
        "code",
        "past_incidents",
    }

    def custom_reader(source):
        return {
            "observations": [
                {
                    "source_type": "unknown",
                    "observation": f"Custom signal: {source.get('data')}",
                    "relevance": "low",
                    "metadata": {"custom": True},
                }
            ],
            "skipped_count": 0,
            "diagnostics": [],
            "status": "success",
        }

    registry.register("custom_telemetry", custom_reader)
    result = collect_evidence(
        {"sources": {"custom_telemetry": {"status": "success", "data": "ok"}}},
        registry=registry,
    )
    assert result["evidence_count"] == 1
    assert result["source_summary"]["custom_telemetry"]["status"] == "success"


def test_llm_factory_supports_custom_provider_and_circuit_breaker():
    class StubProvider:
        def generate_diagnosis_synthesis(self, system_prompt, user_prompt):
            return (
                LLMDiagnosisSynthesis(
                    observed_summary="Stub summary",
                    root_cause_hypothesis=None,
                    supporting_evidence_ids=["EV-0001"],
                    rationale="Stub ok",
                ),
                LLMUsage(provider="stub", model="stub-v1", prompt_version="test", deterministic_mode=False),
            )

    factory = LLMClientFactory()
    factory.register("stub", lambda cfg, transport: StubProvider())

    synthesis, usage, warnings = synthesize_diagnosis_safely(
        incident={"incident_id": "INC-1"},
        evidence_records=[{"evidence_id": "EV-0001", "source_type": "application_log", "source_name": "logs", "observation": "err"}],
        config=LLMConfig(provider="stub", model="stub-v1", api_key="dummy", deterministic_mode=False),
        factory=factory,
    )
    assert synthesis is not None and usage.provider == "stub" and warnings == []

    # Circuit breaker opens after threshold and recovers after TTL.
    now = [0.0]
    breaker = CircuitBreaker(failure_threshold=2, recovery_seconds=10.0, clock=lambda: now[0])
    assert breaker.allow_request() is True
    breaker.record_failure()
    breaker.record_failure()
    assert breaker.state == "open"
    assert breaker.allow_request() is False

    # While open, synthesize_diagnosis_safely falls back immediately.
    _, cb_usage, cb_warnings = synthesize_diagnosis_safely(
        incident={"incident_id": "INC-1"},
        evidence_records=[],
        config=LLMConfig(provider="stub", model="stub-v1", api_key="dummy", deterministic_mode=False),
        factory=factory,
        circuit_breaker=breaker,
    )
    assert cb_usage.fallback_used is True
    assert "circuit breaker" in (cb_usage.fallback_reason or "").lower()
    assert cb_warnings

    now[0] = 15.0
    assert breaker.state == "half_open"
    assert breaker.allow_request() is True
    breaker.record_success()
    assert breaker.state == "closed"


def test_bounded_ttl_cache_lru_expiry_and_bundle_adapter_caching():
    now = [100.0]
    cache: BoundedTTLCache[dict] = BoundedTTLCache(max_entries=2, ttl_seconds=10.0, clock=lambda: now[0])
    cache.set("a", {"v": 1})
    cache.set("b", {"v": 2})
    assert cache.get("a") == {"v": 1}  # promotes 'a'
    cache.set("c", {"v": 3})           # evicts 'b'
    assert cache.get("b") is None
    assert cache.get("a") == {"v": 1}
    now[0] = 115.0
    assert cache.get("a") is None      # expired
    assert cache.stats()["misses"] == 2

    bundle_cache: BoundedTTLCache[dict] = BoundedTTLCache(max_entries=4, ttl_seconds=60.0)
    adapter = BundleAdapter(Path("data/practice_incidents/incident_001"), cache=bundle_cache)
    first = adapter.load_bundle()
    second = adapter.load_bundle()
    assert first == second
    assert bundle_cache.stats()["hits"] == 1
    assert bundle_cache.stats()["misses"] == 1


def test_paginate_bounds_and_validation():
    page1 = paginate(list(range(120)), page=1, page_size=50)
    assert len(page1["items"]) == 50
    assert page1["total_pages"] == 3
    assert page1["has_prev"] is False and page1["has_next"] is True

    page3 = paginate(list(range(120)), page=3, page_size=50)
    assert len(page3["items"]) == 20
    assert page3["has_prev"] is True and page3["has_next"] is False

    empty = paginate([], page=1, page_size=50)
    assert empty["items"] == [] and empty["total_pages"] == 1

    with pytest.raises(ValueError):
        paginate([1, 2], page=0, page_size=10)
    with pytest.raises(ValueError):
        paginate([1, 2], page=1, page_size=9999)


def test_event_bus_observer_and_async_dispatcher():
    seen: list[dict] = []
    bus = InvestigationEventBus()
    bus.subscribe(lambda ev: seen.append(ev))
    bus.subscribe(lambda ev: (_ for _ in ()).throw(RuntimeError("sink down")))
    bus.emit({"stage": "load_evidence", "outcome": "ok"})
    assert len(seen) == 1
    assert bus.observer_errors == 1

    with AsyncInvestigationDispatcher(max_workers=2) as dispatcher:
        f1 = dispatcher.submit(run_investigation, bundle_path=Path("data/practice_incidents/incident_001"))
        f2 = dispatcher.submit(run_investigation, bundle_path=Path("data/practice_incidents/incident_002"))
        r1, r2 = f1.result(), f2.result()
    assert r1["final_status"] == "evidence_gap"
    assert r2["final_status"] == "completed"


def test_custom_hypothesis_evaluator_and_recommendation_rule_ocp():
    class CustomEvaluator:
        def evaluate(self, ctx):
            return (
                [
                    Hypothesis(
                        hypothesis_id="HYP-CUSTOM",
                        title="Custom check",
                        description="Plugin evaluator executed",
                        status="unresolved",
                        rationale="Verified OCP extension",
                    )
                ],
                ["Custom note"],
                [],
            )

    diag = diagnose_incident({"incident_id": "X"}, [], evaluators=(CustomEvaluator(),))
    assert any(h.hypothesis_id == "HYP-CUSTOM" for h in diag.hypotheses)
    assert "Custom note" in diag.correlation_notes

    class CustomRule:
        def applies(self, diagnosis_status, ctx):
            return True

        def build(self, ctx, next_id):
            return [
                Recommendation(
                    recommendation_id=next_id(),
                    category="inspect_verify",
                    title="Custom check",
                    description="Plugin recommendation",
                    target_component=ctx.target_component,
                    rationale="OCP test",
                    expected_outcome="ok",
                    risk="low",
                    risk_notes="none",
                    rollback_considerations="n/a",
                    safe_to_consider=True,
                )
            ]

    recs = generate_recommendations({"incident_id": "X", "context": {"component": "svc"}}, diag, [], rules=(CustomRule(),))
    assert len(recs) == 1 and recs[0].recommendation_id == "REC-001"
