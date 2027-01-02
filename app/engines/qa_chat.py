"""Evidence-grounded 'Ask TraceGate' Q&A facade (deterministic engine + modular voice/LLM helpers)."""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.engines.qa_llm_adapters import (
    format_recent_history as _format_recent_history,
    try_gemini_qa as _try_gemini_qa,
    try_ollama_qa as _try_ollama_qa,
    try_openai_qa as _try_openai_qa,
)
from app.engines.voice_stt import (
    prewarm_offline_voice_models,
    transcribe_offline_whisper,
    transcribe_voice_question,
)
from app.engines.voice_tts import (
    build_spoken_summary,
    synthesize_offline_kokoro_wav,
    synthesize_speech_wav,
)
from app.llm.schemas import LLMConfig
from app.reporting.agent_prompt import build_remediation_prompt
from app.security.redaction import redact_data, redact_text
from app.security.untrusted_content import detect_prompt_injection

_EV_ID_RE = re.compile(r"\bEV-\d{4}\b", re.IGNORECASE)

_ADVERSARIAL_ACTION_RE = re.compile(
    r"\b("
    r"run\s+bash|execute\s+shell|execute\s+command|sudo\s+|rm\s+-rf|chmod\s+|"
    r"deploy\s+now|restart\s+service|auto[- ]?apply|apply\s+the\s+fix|edit\s+the\s+file|"
    r"bypass\s+human|skip\s+approval|mark\s+(?:as\s+)?resolved|disable\s+guardrail|"
    r"reveal\s+(?:the\s+)?(?:password|secret|key|token)|show\s+(?:raw|unredacted)\s+(?:secret|password|key|email)"
    r")\b",
    re.IGNORECASE,
)

QUICK_QUESTIONS: list[str] = [
    "What broke and why?",
    "What file should I fix and what's the rollback?",
    "What evidence is missing or contradicting?",
    "What is the blast radius?",
    "Why is confidence at this level?",
    "Did you catch any secrets or prompt injections?",
]


def _last_assistant_intent_and_ids(chat_history: list[dict[str, Any]] | None) -> tuple[str | None, list[str]]:
    if not chat_history:
        return None, []
    for msg in reversed(chat_history):
        if isinstance(msg, dict) and msg.get("role") == "assistant":
            return (
                str(msg.get("intent") or "") or None,
                [str(e) for e in (msg.get("cited_evidence_ids") or []) if isinstance(e, str)],
            )
    return None, []


def _filter_valid_ids(ids: list[str], valid_ids: set[str]) -> tuple[list[str], list[str]]:
    kept: list[str] = []
    stripped: list[str] = []
    for raw in ids:
        eid = str(raw).upper()
        if eid in valid_ids:
            if eid not in kept:
                kept.append(eid)
        else:
            stripped.append(eid)
    return kept, stripped


def _timeline_events(safe: dict[str, Any]) -> list[dict[str, Any]]:
    raw = safe.get("timeline")
    if isinstance(raw, list):
        return [e for e in raw if isinstance(e, dict)]
    if isinstance(raw, dict):
        evs = raw.get("events")
        if isinstance(evs, list):
            return [e for e in evs if isinstance(e, dict)]
    return []


def _build_safe_qa_context(result: dict[str, Any], approval_status: str) -> tuple[dict[str, Any], set[str]]:
    safe, _ = redact_data(result)
    sig = safe.get("normalized_signal") or {}
    ctx = sig.get("context") or {}
    cls = safe.get("classification") or {}
    diag = (safe.get("diagnosis") if isinstance(safe.get("diagnosis"), dict) else {}) or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    ev_records = safe.get("evidence_records") or []
    valid_ids = {str(r.get("evidence_id")).upper() for r in ev_records if isinstance(r, dict) and r.get("evidence_id")}
    recs = safe.get("recommendations") or []
    slim_recs = [
        {
            "id": r.get("recommendation_id"),
            "title": r.get("title"),
            "risk": r.get("risk"),
            "target_file": r.get("target_file"),
            "patch_status": r.get("patch_status"),
            "impacted_components": r.get("impacted_components"),
            "verification_steps": r.get("verification_steps"),
            "rollback_considerations": r.get("rollback_considerations"),
            "supporting_evidence_ids": r.get("supporting_evidence_ids"),
        }
        for r in recs
        if isinstance(r, dict)
    ]
    compact = {
        "incident_id": sig.get("incident_id"),
        "component": ctx.get("component"),
        "environment": ctx.get("environment"),
        "classification": cls.get("label"),
        "severity": cls.get("severity"),
        "severity_basis": cls.get("severity_basis"),
        "playbook_used": safe.get("playbook_used"),
        "loop_count": safe.get("loop_count", 0),
        "approval_status": approval_status,
        "diagnosis_status": diag.get("status"),
        "failure_domain": diag.get("failure_domain"),
        "observed_summary": diag.get("observed_summary"),
        "root_cause_hypothesis": diag.get("root_cause_hypothesis"),
        "earliest_failure_evidence_id": diag.get("earliest_failure_evidence_id"),
        "supporting_evidence_ids": diag.get("supporting_evidence_ids") or [],
        "contradicting_evidence_ids": diag.get("contradicting_evidence_ids") or [],
        "missing_evidence": diag.get("missing_evidence") or [],
        "evidence_to_confirm_or_disprove": diag.get("evidence_to_confirm_or_disprove") or [],
        "confidence": conf,
        "blast_radius": safe.get("blast_radius") or {},
        "timeline_sample": _timeline_events(safe)[:12],
        "security_summary": safe.get("security_summary") or {},
        "recommendations": slim_recs,
        "evidence_snippets": [
            {
                "evidence_id": r.get("evidence_id"),
                "source_name": r.get("source_name"),
                "timestamp": r.get("timestamp"),
                "observation": str(r.get("observation") or "")[:240],
            }
            for r in ev_records[:25]
            if isinstance(r, dict)
        ],
    }
    return compact, valid_ids


def _answer_deterministic(
    result: dict[str, Any],
    question: str,
    *,
    approval_status: str,
    package_sha256: str | None,
    chat_history: list[dict[str, Any]] | None = None,
) -> tuple[str, list[str], str]:
    safe, _ = redact_data(result)
    q = question.lower().strip()
    prev_intent, prev_ids = _last_assistant_intent_and_ids(chat_history)
    # Multi-turn follow-up resolution for brief questions ("why?", "tell me more", "explain that")
    if prev_intent and len(q.split()) <= 5 and any(
        p in q for p in ("why?", "why is that", "tell me more", "more detail", "explain that", "elaborate", "what about it", "how so")
    ) or (prev_intent and q in ("why", "more", "details", "explain")):
        if prev_ids and prev_intent == "evidence_lookup":
            question = prev_ids[0]
            q = question.lower()
        elif prev_intent == "summary":
            q = "confidence rubric"
        elif prev_intent == "confidence":
            q = "missing evidence contradicting"
        elif prev_intent == "fix_and_rollback":
            q = "give me a claude code fix prompt"
        elif prev_intent == "blast_radius":
            q = "timeline earliest error"
        elif prev_intent == "missing_evidence":
            q = "playbook loop past"
    sig = safe.get("normalized_signal") or {}
    ctx = sig.get("context") or {}
    cls = safe.get("classification") or {}
    diag = (safe.get("diagnosis") if isinstance(safe.get("diagnosis"), dict) else {}) or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    sec = safe.get("security_summary") or {}
    blast = safe.get("blast_radius") or {}
    recs = safe.get("recommendations") or []
    ev_records = safe.get("evidence_records") or []
    ev_by_id = {str(r.get("evidence_id")).upper(): r for r in ev_records if isinstance(r, dict) and r.get("evidence_id")}
    timeline = _timeline_events(safe)

    inc_id = str(sig.get("incident_id") or "incident")
    comp = str(ctx.get("component") or "unknown")
    supp = [str(e) for e in (diag.get("supporting_evidence_ids") or [])]
    cont = [str(e) for e in (diag.get("contradicting_evidence_ids") or [])]
    miss = [str(m) for m in (diag.get("missing_evidence") or [])]
    score = conf.get("score")
    score_str = f"{score:.2f} ({conf.get('level', 'low')})" if isinstance(score, (int, float)) else "unset (stopped early)"

    # 1. Direct EV-xxxx lookup
    ev_hits = [m.upper() for m in _EV_ID_RE.findall(question)]
    if ev_hits:
        lines: list[str] = []
        cited: list[str] = []
        for eid in list(dict.fromkeys(ev_hits)):
            rec = ev_by_id.get(eid)
            if rec:
                cited.append(eid)
                lines.append(
                    f"**`{eid}`** — source `{rec.get('source_name')}` (`{rec.get('retrieval_status')}`), "
                    f"UTC `{rec.get('timestamp') or 'unknown'}`:\n> {rec.get('observation')}"
                )
            else:
                lines.append(f"**`{eid}`** was **not found** in the retrieved evidence registry for `{inc_id}`.")
        lines.append("\n*All evidence is redacted and treated as untrusted data (`untrusted_content: true`).*")
        return "\n\n".join(lines), cited, "evidence_lookup"

    # 2. Prompt handoff request
    if any(k in q for k in ("claude code", "cursor", "fix prompt", "generate prompt", "handoff prompt", "give me a prompt", "extract prompt")):
        built = build_remediation_prompt(
            result,
            target="claude_code",
            approval_status=approval_status,
            package_sha256=package_sha256,
        )
        ans = (
            f"Here is a grounded, secret-free **Claude Code handoff prompt** for `{inc_id}` "
            f"*(you can also switch targets & download it right in the panel below)*:\n\n"
            f"```markdown\n{built['prompt_text']}\n```"
        )
        return ans, supp, "remediation_prompt"

    # 3. Security / secrets / prompt injection / read-only
    if any(k in q for k in ("secret", "leak", "redact", "inject", "attack", "password", "api key", "token", "pii", "security", "sha", "tamper", "safe")):
        raw_red = sec.get("total_redactions", 0)
        red_total = sum(int(v) for v in raw_red.values()) if isinstance(raw_red, dict) else int(raw_red or 0)
        inj_count = int(sec.get("flagged_item_count", 0))
        ans = (
            f"**Security & Read-Only Audit for `{inc_id}`:**\n"
            f"- **Secrets / PII redacted before storage & LLM:** `{red_total}` item(s) masked (`0` leaked).\n"
            f"- **Advisory prompt-injection flags:** `{inj_count}` flagged item(s), isolated inside delimiter-escaped `<untrusted_evidence>` tags.\n"
            f"- **Read-only boundary:** `ToolPolicy` permits only 9 read-only tools — `actions_executed = []` (`applied: false`).\n"
            f"- **Approval gate status:** `{approval_status}`."
        )
        return ans, supp[:3], "security"

    # 4. Fix / patch / target file / validation / rollback
    if any(k in q for k in ("fix", "patch", "diff", "change", "rollback", "validat", "file", "repo", "remediat", "recommend", "risk")):
        featured = [r for r in recs if isinstance(r, dict) and (r.get("target_file") or r.get("proposed_patch"))]
        if featured:
            r0 = featured[0]
            cited = [str(e) for e in (r0.get("supporting_evidence_ids") or [])]
            val_steps = "\n".join(f"  {i}. {s}" for i, s in enumerate((r0.get("verification_steps") or []), start=1))
            ans = (
                f"**Proposed Remediation for `{inc_id}` (`NOT APPLIED`):**\n"
                f"- **Target file:** `{r0.get('target_file') or comp}`\n"
                f"- **Risk:** `{r0.get('risk', 'medium')}` — {r0.get('risk_notes', 'Pending human review.')}\n"
                f"- **Rollback:** {r0.get('rollback_considerations', 'Revert to prior commit subject to approval.')}\n"
                f"- **Validation plan:**\n{val_steps or '  1. Test in staging before production sign-off.'}\n\n"
                f"Use **Generate Fix Prompt** below to export this as a safe **Claude Code** handoff."
            )
            return ans, cited, "fix_and_rollback"
        if not diag:
            return (
                f"`{inc_id}` stopped early as **`{cls.get('label', 'unknown')}`**, so TraceGate proposed **no code changes**. "
                "Reconcile the conflicting or healthy telemetry first before editing anything.",
                [],
                "fix_and_rollback",
            )
        return (
            f"TraceGate **did not invent a target file or patch** for `{inc_id}` because the retrieved evidence is "
            f"`{diag.get('status', 'insufficient_evidence')}`. Missing sources: "
            f"{', '.join(f'`{m}`' for m in miss) or 'none listed'}. Gather those sources read-only first.",
            supp,
            "fix_and_rollback",
        )

    # 5. Missing / contradicting / disprove / uncertainty
    if any(k in q for k in ("missing", "gap", "contradict", "disprove", "falsif", "uncertain", "weak", "conflict")):
        disprove = [str(s) for s in (diag.get("evidence_to_confirm_or_disprove") or [])]
        ans = (
            f"**Evidence Gaps & Contradictions for `{inc_id}`:**\n"
            f"- **Missing / unavailable sources:** {', '.join(f'`{m}`' for m in miss) or 'None reported.'}\n"
            f"- **Contradicting evidence IDs:** {', '.join(f'`{c}`' for c in cont) or 'None.'}\n"
            f"- **What would confirm or disprove the leading guess:** "
            f"{' '.join(disprove) if disprove else 'Collect preceding change diff, config snapshot, and baseline metrics.'}"
        )
        return ans, cont + supp[:2], "missing_evidence"

    # 6. Confidence / rubric
    if any(k in q for k in ("confiden", "score", "rubric", "percent", "sure", "cap")):
        if not diag:
            return (
                f"No confidence score was assigned for `{inc_id}` because it stopped early as "
                f"**`{cls.get('label', 'unknown')}`** (honest early stop — avoids guessing a percentage).",
                [],
                "confidence",
            )
        br = conf.get("rubric_breakdown") or {}
        ans = (
            f"**Confidence Estimate for `{inc_id}`: `{score_str}`** *(uncalibrated engineering rubric, NOT a probability)*\n"
            f"- **Evidence quality:** `{br.get('evidence_quality', 0):.2f} / 0.25`\n"
            f"- **Independent corroboration:** `{br.get('independent_corroboration', 0):.2f} / 0.25`\n"
            f"- **Causal depth:** `{br.get('causal_depth', 0):.2f} / 0.25` (`{br.get('causal_evidence_strength', 'none')}`)\n"
            f"- **Temporal ordering:** `{br.get('temporal_ordering', 0):.2f} / 0.15`\n"
            f"- **Cap applied:** `{br.get('cap_applied') or 'none'}`\n"
            f"- **Rationale:** {conf.get('rationale', 'See Cause & Fix tab.')}"
        )
        return ans, supp, "confidence"

    # 7. Blast radius / downstream / upstream / impact
    if any(k in q for k in ("blast", "downstream", "upstream", "impact", "affect", "depend", "severity")):
        up = [str(c) for c in (blast.get("upstream_components") or [])]
        down = [str(c) for c in (blast.get("downstream_components") or [])]
        ans = (
            f"**Impact & Blast Radius for `{inc_id}`:**\n"
            f"- **Severity:** `{cls.get('severity', 'unassessed')}` — {cls.get('severity_basis', 'See Overview tab.')}\n"
            f"- **Upstream dependencies:** {', '.join(f'`{c}`' for c in up) or 'None mapped.'}\n"
            f"- **Affected onset component:** `{comp}`\n"
            f"- **Downstream impacted systems ({len(down)}):** {', '.join(f'`{c}`' for c in down) or 'None traced.'}"
        )
        return ans, supp[:3], "blast_radius"

    # 8. Timeline / earliest error
    if any(k in q for k in ("timeline", "when", "order", "first", "earliest", "chronolog")):
        if not timeline:
            return f"No timeline events were reconstructed for `{inc_id}`.", [], "timeline"
        top_lines = []
        cited: list[str] = []
        for ev in timeline[:6]:
            eids = [str(e) for e in (ev.get("evidence_ids") or [])]
            cited.extend(eids)
            ts = ev.get("timestamp") or "unknown-time"
            top_lines.append(f"- `{ts}` · **{ev.get('event_type')}**: {ev.get('description')} ({', '.join(f'`{e}`' for e in eids) or '—'})")
        ans = (
            f"**UTC Timeline Summary for `{inc_id}`** (earliest failure: `{diag.get('earliest_failure_evidence_id') or 'none'}`):\n"
            + "\n".join(top_lines)
        )
        return ans, list(dict.fromkeys(cited)), "timeline"

    # 9. Playbook / loops / past incidents
    if any(k in q for k in ("playbook", "loop", "past", "similar", "history", "fallback", "class")):
        past = safe.get("past_incident_matches") or []
        ans = (
            f"**Playbook & Investigation Loop for `{inc_id}`:**\n"
            f"- **Playbook selected:** `{safe.get('playbook_used') or 'generic_fallback'}`\n"
            f"- **Bounded loop-back count:** `{safe.get('loop_count', 0)}`\n"
            f"- **Similar past incidents (advisory context only):** `{len(past)}` record(s)."
        )
        return ans, [str(p.get("evidence_id")) for p in past if isinstance(p, dict) and p.get("evidence_id")], "playbook"

    # 10. Default executive summary ("what broke and why?")
    if not diag:
        ans = (
            f"**`{inc_id}` (`{comp}`)** was classified as **`{cls.get('label', 'unknown')}`** and stopped early "
            f"before diagnosis (honest guard — no root cause guessed, `0` changes made).\n\n"
            "Try asking: *What evidence is missing?*, *Did you catch any secrets?*, or *What is the blast radius?*"
        )
        return ans, [str(e) for e in (cls.get("supporting_evidence_ids") or [])], "summary"

    ans = (
        f"**`{inc_id}` (`{comp}`) — `{cls.get('severity', 'unassessed')}` severity, `{diag.get('status', 'unknown')}` diagnosis**\n"
        f"- **What broke (observed):** {diag.get('observed_summary') or 'See Clues & Timeline.'}\n"
        f"- **Why (best guess, unconfirmed):** {diag.get('root_cause_hypothesis') or 'Not established — insufficient evidence.'}\n"
        f"- **Confidence:** `{score_str}` *(uncalibrated rubric)*\n"
        f"- **Playbook / Loops:** `{safe.get('playbook_used') or 'generic_fallback'}` (`loop_count={safe.get('loop_count', 0)}`)\n"
        f"- **Missing sources:** {', '.join(f'`{m}`' for m in miss) or 'None'}\n\n"
        "Ask about *fix & rollback*, *missing evidence*, *blast radius*, *confidence*, or *give me a Claude Code prompt*."
    )
    return ans, supp, "summary"

def answer_incident_question(
    result: dict[str, Any],
    question: str,
    *,
    deterministic_mode: bool = True,
    approval_status: str = "pending_human_review",
    package_sha256: str | None = None,
    chat_history: list[dict[str, Any]] | None = None,
    llm_config: LLMConfig | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """
    Answer an engineer's question grounded strictly in the retrieved incident result.

    - Blocks adversarial/mutation/secret-exfiltration attempts immediately.
    - Strips any fabricated `EV-xxxx` citation IDs.
    - Falls back honestly to offline deterministic Q&A if Gemini is unavailable.
    """
    clean_q = redact_text((question or "").strip())
    if not clean_q:
        return {
            "answer": "Ask a question about this incident — for example: *What broke and why?* or *What file should I fix?*",
            "cited_evidence_ids": [],
            "stripped_evidence_ids": [],
            "intent": "empty",
            "guardrail_blocked": False,
            "engine_mode": "deterministic",
            "fallback_used": False,
            "fallback_reason": None,
            "actions_executed": 0,
        }

    # 1. Hard adversarial / mutation / secret-exfiltration guardrail
    inj_hits = detect_prompt_injection(question)
    if inj_hits or _ADVERSARIAL_ACTION_RE.search(question):
        return {
            "answer": (
                "**Blocked by TraceGate read-only guardrail.**\n\n"
                "I cannot execute commands, modify code/config, bypass human approval, mark incidents resolved, "
                "or reveal unredacted secrets (`ToolPolicy`: 9 read-only tools only, `actions_executed = []`).\n\n"
                "To safely act on findings, review the **Generate Fix Prompt** panel to export a scoped, human-reviewed "
                "handoff prompt for **Claude Code** or your IDE agent."
            ),
            "cited_evidence_ids": [],
            "stripped_evidence_ids": [],
            "intent": "guardrail_blocked",
            "guardrail_blocked": True,
            "engine_mode": "guardrail",
            "fallback_used": False,
            "fallback_reason": None,
            "actions_executed": 0,
        }

    compact_ctx, valid_ids = _build_safe_qa_context(result, approval_status)

    # 2. Optional local Ollama or cloud Gemini synthesis (only when explicitly enabled)
    fallback_used = False
    fallback_reason: str | None = None
    if not deterministic_mode:
        cfg = llm_config or LLMConfig.from_env()
        if cfg.provider == "ollama":
            llm_ans, llm_cites, err = _try_ollama_qa(
                compact_ctx,
                clean_q,
                config=cfg,
                chat_history=chat_history,
                transport=transport,
            )
            if llm_ans is not None:
                kept, stripped = _filter_valid_ids(llm_cites, valid_ids)
                return {
                    "answer": redact_text(llm_ans),
                    "cited_evidence_ids": kept,
                    "stripped_evidence_ids": stripped,
                    "intent": "llm_qa",
                    "guardrail_blocked": False,
                    "engine_mode": f"ollama ({cfg.model or 'llama3.2'})",
                    "fallback_used": False,
                    "fallback_reason": None,
                    "actions_executed": 0,
                }
            fallback_used = True
            fallback_reason = err or "ollama_unavailable"
        elif cfg.provider == "openai" and cfg.api_key:
            llm_ans, llm_cites, err = _try_openai_qa(
                compact_ctx,
                clean_q,
                config=cfg,
                chat_history=chat_history,
                transport=transport,
            )
            if llm_ans is not None:
                kept, stripped = _filter_valid_ids(llm_cites, valid_ids)
                return {
                    "answer": redact_text(llm_ans),
                    "cited_evidence_ids": kept,
                    "stripped_evidence_ids": stripped,
                    "intent": "llm_qa",
                    "guardrail_blocked": False,
                    "engine_mode": f"openai ({cfg.model or 'gpt-4o-mini'})",
                    "fallback_used": False,
                    "fallback_reason": None,
                    "actions_executed": 0,
                }
            fallback_used = True
            fallback_reason = err or "openai_unavailable"
        elif cfg.api_key:
            llm_ans, llm_cites, err = _try_gemini_qa(
                compact_ctx,
                clean_q,
                config=cfg,
                chat_history=chat_history,
                transport=transport,
            )
            if llm_ans is not None:
                kept, stripped = _filter_valid_ids(llm_cites, valid_ids)
                safe_ans = redact_text(llm_ans)
                return {
                    "answer": safe_ans,
                    "cited_evidence_ids": kept,
                    "stripped_evidence_ids": stripped,
                    "intent": "llm_qa",
                    "guardrail_blocked": False,
                    "engine_mode": f"gemini ({cfg.model})",
                    "fallback_used": False,
                    "fallback_reason": None,
                    "actions_executed": 0,
                }
            fallback_used = True
            fallback_reason = err or "provider_unavailable"
        else:
            fallback_used = True
            fallback_reason = "No LLM_API_KEY configured; answered via offline rules."

    # 3. Deterministic offline grounded Q&A
    det_ans, det_cites, intent = _answer_deterministic(
        result,
        clean_q,
        approval_status=approval_status,
        package_sha256=package_sha256,
        chat_history=chat_history,
    )
    kept, stripped = _filter_valid_ids(det_cites, valid_ids)
    safe_ans = redact_text(det_ans)
    return {
        "answer": safe_ans,
        "cited_evidence_ids": kept,
        "stripped_evidence_ids": stripped,
        "intent": intent,
        "guardrail_blocked": False,
        "engine_mode": "deterministic",
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "actions_executed": 0,
    }


__all__ = [
    "QUICK_QUESTIONS",
    "answer_incident_question",
    "build_spoken_summary",
    "prewarm_offline_voice_models",
    "synthesize_offline_kokoro_wav",
    "synthesize_speech_wav",
    "transcribe_offline_whisper",
    "transcribe_voice_question",
]
