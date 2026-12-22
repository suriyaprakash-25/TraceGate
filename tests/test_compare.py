from app.ui.compare import build_comparison_diff


def _make_result(
    *,
    status: str = "probable",
    hyp: str = "Recent config change preceded onset",
    score: float = 0.65,
    level: str = "medium",
    cited: list[str] | None = None,
    llm_syn: dict | None = None,
    provider: str = "none",
    fallback_used: bool = False,
    fallback_reason: str = "",
    total_tokens: int | None = None,
) -> dict:
    diag = {
        "status": status,
        "root_cause_hypothesis": hyp,
        "confidence": {"score": score, "level": level},
        "supporting_evidence_ids": cited or ["EV-0001", "EV-0002"],
        "validation_warnings": [],
    }
    if llm_syn is not None:
        diag["llm_synthesis"] = llm_syn
    return {
        "diagnosis": diag,
        "trace": [{"stage": "diagnose_root_cause", "duration_ms": 4.2}],
        "final_report": {"safety": {"actions_executed": []}},
        "run_metadata": {
            "execution_mode": "llm" if llm_syn else "deterministic",
            "model_provider": provider,
            "model_name": "gemini-test" if provider != "none" else "none",
            "tool_calls": 6,
            "llm_usage": {
                "provider": provider,
                "fallback_used": fallback_used,
                "fallback_reason": fallback_reason,
                "total_tokens": total_tokens,
                "latency_ms": 1200.0 if provider != "none" else 0.0,
            },
        },
    }


def test_compare_reports_aligned_citations_and_token_delta():
    det = _make_result()
    llm = _make_result(
        provider="gemini",
        total_tokens=2048,
        llm_syn={
            "root_cause_hypothesis": "Recent config change preceded onset",
            "supporting_evidence_ids": ["EV-0001", "EV-0002"],
            "validation_warnings": [],
        },
    )
    diff = build_comparison_diff(det, llm)
    assert diff["verdict"] == "aligned"
    assert diff["fallback_active"] is False
    assert diff["shared_ids"] == ["EV-0001", "EV-0002"]
    assert diff["det_only_ids"] == []
    assert diff["llm_only_ids"] == []
    assert diff["deterministic"]["total_tokens"] == 0
    assert diff["llm"]["total_tokens"] == 2048


def test_compare_highlights_citation_diff_and_stripped_warnings():
    det = _make_result(cited=["EV-0001", "EV-0002"])
    llm = _make_result(
        provider="gemini",
        total_tokens=1800,
        llm_syn={
            "root_cause_hypothesis": "Alternate dependency timeout hypothesis",
            "supporting_evidence_ids": ["EV-0002", "EV-0003"],
            "validation_warnings": ["Stripped unverified evidence ID: EV-9999"],
        },
    )
    diff = build_comparison_diff(det, llm)
    assert diff["verdict"] == "partial_diff"
    assert diff["shared_ids"] == ["EV-0002"]
    assert diff["det_only_ids"] == ["EV-0001"]
    assert diff["llm_only_ids"] == ["EV-0003"]
    assert len(diff["llm"]["stripped_warnings"]) == 1


def test_compare_discloses_fallback_honestly():
    det = _make_result()
    llm = _make_result(
        provider="gemini",
        fallback_used=True,
        fallback_reason="No API key configured",
        llm_syn=None,
    )
    diff = build_comparison_diff(det, llm)
    assert diff["verdict"] == "fallback_to_deterministic"
    assert diff["fallback_active"] is True
    assert "No API key" in diff["fallback_reason"]
