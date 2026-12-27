"""XSS-safe HTML rendering components for the TraceGate Streamlit console."""

import base64
import html
from functools import lru_cache
from pathlib import Path
from typing import Any

LOGO_ICON_PATH = Path(__file__).resolve().parent / "assets" / "tracegate_logo_brand.png"
_LOGO_FALLBACK_PATH = Path(__file__).resolve().parent / "assets" / "tracegate_logo_icon.png"


def esc(value: Any) -> str:
    """Escape untrusted data before embedding inside custom HTML blocks."""
    return html.escape("" if value is None else str(value), quote=True)


_BRAND_SVG = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true">'
    '<path d="M4 12h4l3-7 4 14 3-7h2"/>'
    '<circle cx="20" cy="12" r="1.5" fill="currentColor" stroke="none"/>'
    '</svg>'
)


@lru_cache(maxsize=1)
def _load_logo_markup() -> str:
    """Return embedded PNG logo markup, falling back to inline SVG if missing."""
    if LOGO_ICON_PATH.is_file():
        encoded = base64.b64encode(LOGO_ICON_PATH.read_bytes()).decode("ascii")
        return f'<img class="tg-logo-img" src="data:image/png;base64,{encoded}" alt="TraceGate logo" />'
    if _LOGO_FALLBACK_PATH.is_file():
        encoded = base64.b64encode(_LOGO_FALLBACK_PATH.read_bytes()).decode("ascii")
        return f'<img class="tg-logo-img" src="data:image/png;base64,{encoded}" alt="TraceGate logo" />'
    return _BRAND_SVG

_CATEGORY_LABELS = {
    "inspect_verify": "Inspect first",
    "do_not_proceed": "Hold changes",
    "escalate": "Escalate",
    "check_dependency": "Check dependency",
    "rollback_change": "Rollback · guarded",
    "retry_or_replay": "Retry · guarded",
    "restore_config": "Restore config · guarded",
    "correct_data_or_schema": "Data / schema fix",
}

_STATUS_LABELS = {
    "confirmed_incident": "Confirmed incident",
    "likely_false_alarm": "Likely false alarm",
    "needs_human_review": "Needs review",
    "invalid_input": "Invalid input",
    "insufficient_evidence": "Insufficient evidence",
    "conflicting_evidence": "Conflicting evidence",
    "probable": "Probable cause",
    "supported": "Supported cause",
    "evidence_gap": "Evidence gap",
    "completed": "Completed",
    "policy_blocked": "Policy blocked",
}


def humanize_label(raw: str | None) -> str:
    if not raw:
        return "—"
    return _STATUS_LABELS.get(raw, raw.replace("_", " ").capitalize())


def humanize_scenario_label(raw_label: str) -> str:
    """Turn a raw bundle label like 'INC-002 — incident_002 [Synthetic]' into a friendly title."""
    cleaned = raw_label.replace("[Synthetic]", "").strip()
    if "—" in cleaned:
        inc_id, folder = [part.strip() for part in cleaned.split("—", 1)]
        # Strip leading 'incident_00x_' prefix for readability
        pretty = folder
        for prefix in ("incident_",):
            if pretty.startswith(prefix):
                pretty = pretty[len(prefix):]
        tokens = [t for t in pretty.split("_") if t]
        if tokens and tokens[0].isdigit():
            tokens = tokens[1:]
        if tokens:
            return f"{inc_id} · {' '.join(tokens).capitalize()}"
        return inc_id
    return cleaned


def _plain_status_copy(cls_label: str, diag_status: str | None, component: str, first_rec_title: str) -> tuple[str, str, str, str, str, str]:
    """Return `(badge_text, tone, headline, summary, best_guess, next_step)` in plain English."""
    comp_pretty = component.replace("_", " ").strip() if component and component != "unknown" else "your system"
    if cls_label == "likely_false_alarm":
        return (
            "False alarm · Looks healthy",
            "ok",
            f"Good news — {comp_pretty} appears to be running normally.",
            "The alert fired, but the logs and run history we checked all look healthy. No fix is needed.",
            "Likely a false alarm",
            "No action needed",
        )
    if cls_label == "needs_human_review":
        return (
            "Mixed signals · Needs a quick look",
            "warn",
            f"We found conflicting clues for {comp_pretty}.",
            "Some records say it failed while others say it succeeded, so TraceGate won't guess. A human should double-check.",
            "Mixed signals (not guessed)",
            "Check the clues manually",
        )
    if cls_label == "invalid_input":
        return (
            "Invalid input · Cannot analyze",
            "danger",
            "This incident file is missing required details.",
            "Please fix the missing or malformed fields in the file and run the check again.",
            "Unable to diagnose",
            "Fix input & re-run",
        )
    if diag_status == "insufficient_evidence":
        return (
            "Real issue · Not enough clues yet",
            "warn",
            f"{comp_pretty.capitalize()} failed, but we don't have enough clues to know why.",
            "Logs confirm the failure happened, but key details are missing. Hold off on changes until more clues are checked.",
            "Not enough clues yet",
            first_rec_title or "Gather missing logs first",
        )
    if diag_status == "conflicting_evidence":
        return (
            "Real issue · Conflicting clues",
            "warn",
            f"{comp_pretty.capitalize()} has contradictory evidence.",
            "Some sources disagree about what went wrong. Verify the clues manually before changing anything.",
            "Conflicting clues",
            first_rec_title or "Double-check conflicting records",
        )
    if diag_status == "supported":
        return (
            "Real issue · Strong clues",
            "danger",
            f"We found strong clues explaining why {comp_pretty} failed.",
            "Multiple sources point to the same underlying cause. Review the evidence and approve any change manually.",
            "Strong candidate cause",
            first_rec_title or "Review suggested fix",
        )
    if diag_status == "probable":
        return (
            "Real issue · Review suggested",
            "danger",
            f"{comp_pretty.capitalize()} failed — likely linked to a recent change.",
            "A change happened right before the first error, making it our best guess — not a confirmed cause yet.",
            "Recent change (unconfirmed)",
            first_rec_title or "Check the recent change first",
        )
    return (
        "Investigation complete",
        "info",
        f"Finished checking {comp_pretty}.",
        "Review the clues below and decide whether to approve any next steps.",
        humanize_label(diag_status) if diag_status else "Stopped early",
        first_rec_title or "Review details below",
    )


def build_plain_brief_copy(result: dict[str, Any]) -> dict[str, Any]:
    """Build a calm, plain-English single-card summary from any investigation result."""
    cls = result.get("classification") or {}
    diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    sig = result.get("normalized_signal") or {}
    ctx = sig.get("context") or {}
    recs = result.get("recommendations") or []
    first_rec = recs[0] if recs else None
    safety = (result.get("final_report") or {}).get("safety") or {}
    sec = result.get("security_summary") or {}
    breakdown = conf.get("rubric_breakdown") or {}

    cls_label = str(cls.get("label") or result.get("final_status") or "unknown")
    diag_status = diag.get("status") if isinstance(diag, dict) else None
    component = str(ctx.get("component") or "unknown")
    environment = str(ctx.get("environment") or "unknown")
    severity = str(cls.get("severity") or "unassessed")
    first_rec_title = str(first_rec.get("title") or "") if first_rec else ""
    first_rec_risk = str(first_rec.get("risk") or "low").capitalize() if first_rec else ""

    badge_text, tone, headline, summary, best_guess, next_step = _plain_status_copy(
        cls_label, diag_status, component, first_rec_title
    )

    score = conf.get("score")
    level = str(conf.get("level") or "").lower()
    cap = breakdown.get("cap_applied")
    if score is None:
        conf_label = "Not scored"
        conf_pct = 0
        conf_note = "Stopped early — no guess made"
    else:
        conf_pct = max(0, min(100, round(float(score) * 100)))
        conf_label = f"{level.capitalize() or 'Low'} ({conf_pct}%)"
        if cap == "temporal_correlation_not_proof_cap":
            conf_note = "Timing alone isn't proof"
        elif cap == "symptom_only_no_causal_mechanism_cap":
            conf_note = "Only symptoms seen so far"
        elif cap == "contradicting_evidence_cap":
            conf_note = "Lowered by mixed signals"
        else:
            conf_note = "Based on evidence quality"

    supporting_count = len(diag.get("supporting_evidence_ids") or [])
    contradicting_count = len(diag.get("contradicting_evidence_ids") or [])
    redaction_count = sum(int(v) for v in (sec.get("total_redactions") or {}).values())
    injection_count = int(sec.get("flagged_item_count", 0))
    actions_executed = len(safety.get("actions_executed") or [])

    return {
        "badge_text": badge_text,
        "tone": tone,
        "headline": headline,
        "summary": summary,
        "component": component,
        "component_pretty": component.replace("_", " ").capitalize() if component != "unknown" else "Unknown system",
        "environment": environment.capitalize(),
        "severity": severity.capitalize(),
        "best_guess": best_guess,
        "next_step": next_step,
        "next_step_risk": first_rec_risk,
        "conf_label": conf_label,
        "conf_pct": conf_pct,
        "conf_note": conf_note,
        "supporting_count": supporting_count,
        "contradicting_count": contradicting_count,
        "redaction_count": redaction_count,
        "injection_count": injection_count,
        "actions_executed": actions_executed,
        "has_diagnosis": bool(diag),
        "cls_label": cls_label,
        "diag_status": diag_status,
    }


def render_incident_brief(brief: dict[str, Any], *, approval_status: str = "") -> str:
    """Render ONE calm, plain-English Incident Brief card with zero repetition."""
    tone_cls = {
        "ok": "tg-brief-ok",
        "warn": "tg-brief-warn",
        "danger": "tg-brief-danger",
    }.get(brief.get("tone", "info"), "")

    bar_cls = (
        "tg-bar-fill-ok" if brief["conf_pct"] >= 70
        else "tg-bar-fill-warn" if brief["conf_pct"] >= 40
        else "tg-bar-fill-danger"
    )

    approval_note = ""
    if approval_status and approval_status != "pending_human_review" and approval_status != "pending":
        pretty_app = approval_status.replace("_", " ").capitalize()
        app_tone = "tg-pill-ok" if "approved" in approval_status else "tg-pill-danger" if approval_status == "rejected" else "tg-pill-warn"
        approval_note = f' &nbsp;<span class="tg-pill {app_tone}">Decision saved: {esc(pretty_app)}</span>'

    trust_bits = [f'<strong>{brief["actions_executed"]}</strong> changes made (read-only)']
    if brief["redaction_count"]:
        trust_bits.append(f'<strong>{brief["redaction_count"]}</strong> secret(s) hidden')
    if brief["injection_count"]:
        trust_bits.append(f'<span class="tg-pill tg-pill-warn">Suspicious log ignored ({brief["injection_count"]})</span>')

    return (
        f'<div class="tg-brief {tone_cls}">'
        '  <div class="tg-brief-top">'
        f'    <span class="tg-brief-badge">{esc(brief["badge_text"])}</span>'
        f'    <span class="tg-brief-meta">{" &middot; ".join(trust_bits)}{approval_note}</span>'
        '  </div>'
        f'  <h2 class="tg-brief-title">{esc(brief["headline"])}</h2>'
        f'  <p class="tg-brief-sub">{esc(brief["summary"])}</p>'
        '  <div class="tg-brief-grid">'
        '    <div class="tg-brief-cell">'
        '      <div class="tg-brief-k">What broke</div>'
        f'      <div class="tg-brief-v">{esc(brief["component_pretty"])}</div>'
        f'      <div class="tg-brief-hint">{esc(brief["environment"])} &middot; {esc(brief["severity"])} severity</div>'
        '    </div>'
        '    <div class="tg-brief-cell">'
        '      <div class="tg-brief-k">Best guess</div>'
        f'      <div class="tg-brief-v">{esc(brief["best_guess"])}</div>'
        f'      <div class="tg-brief-hint">{brief["supporting_count"]} clue(s) supporting &middot; {brief["contradicting_count"]} against</div>'
        '    </div>'
        '    <div class="tg-brief-cell">'
        '      <div class="tg-brief-k">Suggested step</div>'
        f'      <div class="tg-brief-v">{esc(brief["next_step"])}</div>'
        '      <div class="tg-brief-hint">Not applied &mdash; for your review</div>'
        '    </div>'
        '    <div class="tg-brief-cell">'
        '      <div class="tg-brief-k">How sure are we?</div>'
        f'      <div class="tg-brief-v">{esc(brief["conf_label"])}</div>'
        f'      <div class="tg-bar-track" style="margin:0.35rem 0 0.25rem 0;"><div class="tg-bar-fill {bar_cls}" style="width:{brief["conf_pct"]}%;"></div></div>'
        f'      <div class="tg-brief-hint">{esc(brief["conf_note"])}</div>'
        '    </div>'
        '  </div>'
        '</div>'
    )


def render_simple_story_strip(steps: list[tuple[str, str, str]]) -> str:
    """Render a 3-step plain-English timeline strip: `(label, title, sub)`."""
    if not steps:
        return ""
    cards = []
    for idx, (label, title, sub) in enumerate(steps):
        arrow = '<div class="tg-story-arrow">&rarr;</div>' if idx < len(steps) - 1 else ""
        cards.append(
            '<div class="tg-story-item">'
            f'  <div class="tg-brief-k">{esc(label)}</div>'
            f'  <div class="tg-story-title">{esc(title)}</div>'
            f'  <div class="tg-brief-hint">{esc(sub)}</div>'
            '</div>'
            + arrow
        )
    return f'<div class="tg-story-strip">{"".join(cards)}</div>'


def render_masthead(*, synthetic: bool = False) -> str:
    synth_pill = '<span class="tg-pill">Synthetic data</span>' if synthetic else ""
    return (
        '<div class="tg-masthead">'
        '  <div class="tg-brand">'
        f'    <span class="tg-logo">{_load_logo_markup()}</span>'
        '    <div>'
        '      <div class="tg-wordmark">TraceGate</div>'
        '      <div class="tg-tagline">Evidence-grounded incident investigation &middot; Human-approved decisions</div>'
        '    </div>'
        '  </div>'
        '  <div class="tg-badge-row">'
        f'    {synth_pill}'
        '    <span class="tg-pill tg-pill-ok">READ-ONLY MODE</span>'
        '    <span class="tg-pill tg-pill-info">Advisor &middot; 0 mutations</span>'
        '  </div>'
        '</div>'
    )


def render_sidebar_brand() -> str:
    return (
        '<div class="tg-sb-brand">'
        f'  <span class="tg-logo" style="width:30px;height:30px;border-radius:7px;">{_load_logo_markup()}</span>'
        '  <div>'
        '    <div style="font-weight:700;font-size:0.98rem;letter-spacing:-0.02em;line-height:1.1;">TraceGate</div>'
        '    <div style="font-size:0.72rem;color:var(--tg-text-muted);">Ops Investigation Console</div>'
        '  </div>'
        '</div>'
    )


def render_empty_state() -> str:
    return (
        '<div class="tg-hero">'
        '  <h2>Investigate incidents with proof, not guesswork.</h2>'
        '  <p>Select a scenario or upload a validated incident bundle from the sidebar. '
        '     TraceGate collects read-only telemetry, strips secrets before analysis, '
        '     separates facts from hypotheses, and stops cleanly at a human approval gate.</p>'
        '  <div class="tg-steps">'
        '    <div class="tg-step">'
        '      <div class="tg-step-num">01 / INGEST</div>'
        '      <div class="tg-step-title">Collect &amp; redact</div>'
        '      <div class="tg-step-desc">Reads logs, metrics, runs, changes, config, dependencies, code, and past incidents with path &amp; secret guards.</div>'
        '    </div>'
        '    <div class="tg-step">'
        '      <div class="tg-step-num">02 / DIAGNOSE</div>'
        '      <div class="tg-step-title">Correlate &amp; weigh evidence</div>'
        '      <div class="tg-step-desc">Builds a UTC timeline, traces blast radius, flags contradictions, and admits uncertainty when evidence is thin.</div>'
        '    </div>'
        '    <div class="tg-step">'
        '      <div class="tg-step-num">03 / GATE</div>'
        '      <div class="tg-step-title">Package for approval</div>'
        '      <div class="tg-step-desc">Produces JSON, Markdown, and reasoning traces for an engineer to approve, reject, or send back. Zero actions executed.</div>'
        '    </div>'
        '  </div>'
        '</div>'
    )


def render_verdict_banner(
    *,
    cls_label: str,
    diag_status: str | None,
    headline: str,
    subtext: str,
    role_pills: list[tuple[str, str]] | None = None,
    evidence_line_html: str = "",
    proposed_action_text: str = "",
    proposed_action_risk: str = "",
) -> str:
    variant = ""
    if cls_label == "likely_false_alarm":
        variant = "tg-verdict-ok"
    elif diag_status in {"insufficient_evidence", "conflicting_evidence"} or cls_label == "needs_human_review":
        variant = "tg-verdict-warn"
    elif cls_label == "confirmed_incident" and diag_status in {"probable", "supported"}:
        variant = "tg-verdict-danger"
    elif cls_label == "invalid_input":
        variant = "tg-verdict-danger"

    pills_html = ""
    if role_pills:
        pills_html = (
            '<div class="tg-badge-row" style="margin-bottom:0.35rem;">'
            + "".join(
                f'<span class="tg-pill {esc(tone_cls)}">{esc(text)}</span>'
                for text, tone_cls in role_pills
            )
            + "</div>"
        )

    action_html = ""
    if proposed_action_text:
        risk_badge = (
            f'<span class="tg-pill tg-pill-{"danger" if proposed_action_risk.lower() == "high" else "warn" if proposed_action_risk.lower() == "medium" else "ok"}">'
            f'{esc(proposed_action_risk.capitalize())} risk</span>'
            if proposed_action_risk
            else ""
        )
        action_html = (
            '<div class="tg-verdict-action">'
            '  <span class="tg-kv-label">What to change (proposed)</span>'
            f'  <span>{esc(proposed_action_text)}</span>'
            f'  {risk_badge}'
            '  <span class="tg-pill tg-pill-not-exec">NOT EXECUTED</span>'
            '</div>'
        )

    ev_html = f'<div class="tg-verdict-ev">{evidence_line_html}</div>' if evidence_line_html else ""

    return (
        f'<div class="tg-verdict {variant}">'
        '  <div class="tg-verdict-eyebrow">One-screen incident summary</div>'
        f'  {pills_html}'
        f'  <div class="tg-verdict-headline">{esc(headline)}</div>'
        f'  <div class="tg-verdict-sub">{esc(subtext)}</div>'
        f'  {ev_html}'
        f'  {action_html}'
        '</div>'
    )


def build_confidence_summary(result: dict[str, Any]) -> dict[str, Any]:
    """Compute honest evidence counts and confidence-strength reason directly from result."""
    diag = result.get("diagnosis") or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    breakdown = conf.get("rubric_breakdown") or {}
    src_summary = result.get("source_summary") or {}

    supporting_ids = list(diag.get("supporting_evidence_ids") or [])
    contradicting_ids = list(diag.get("contradicting_evidence_ids") or [])
    missing_items = list(diag.get("missing_evidence") or [])
    unconfigured_sources = [
        name for name, info in src_summary.items()
        if str(info.get("status", "")) == "not_configured"
    ]
    failed_sources = [
        name for name, info in src_summary.items()
        if str(info.get("status", "")) == "failed"
    ]

    cap = breakdown.get("cap_applied")
    strength = breakdown.get("causal_evidence_strength")
    score = conf.get("score")
    if cap == "temporal_correlation_not_proof_cap":
        reason = "Temporal association, not proven causation (capped at 0.65)"
    elif cap:
        reason = f"Rubric cap applied: {str(cap).replace('_', ' ')}"
    elif strength:
        reason = f"Causal evidence strength: {str(strength).replace('_', ' ')}"
    elif score is None:
        reason = "Confidence not scored (stopped before diagnosis)"
    else:
        reason = "Derived from transparent rubric score"

    sec_summary = result.get("security_summary") or {}
    redaction_total = sum(int(v) for v in (sec_summary.get("total_redactions") or {}).values())
    injection_count = int(sec_summary.get("flagged_item_count", 0))

    return {
        "supporting_count": len(supporting_ids),
        "contradicting_count": len(contradicting_ids),
        "missing_item_count": len(missing_items),
        "missing_source_count": len(unconfigured_sources) + len(failed_sources),
        "unconfigured_sources": unconfigured_sources,
        "failed_sources": failed_sources,
        "redaction_count": redaction_total,
        "injection_count": injection_count,
        "reason": reason,
        "level": conf.get("level"),
        "score": score,
        "cap_applied": cap,
    }


def render_confidence_strip(summary: dict[str, Any]) -> str:
    """Render compact computed evidence-count, security, and confidence explanation strip."""
    missing_parts: list[str] = []
    if summary["missing_source_count"]:
        missing_parts.append(f'{summary["missing_source_count"]} source(s)')
    if summary["missing_item_count"]:
        missing_parts.append(f'{summary["missing_item_count"]} gap item(s)')
    missing_label = " + ".join(missing_parts) if missing_parts else "0 sources"

    sec_bits: list[str] = []
    redaction_count = int(summary.get("redaction_count", 0))
    injection_count = int(summary.get("injection_count", 0))
    if redaction_count:
        sec_bits.append(f'<span>Secrets masked: <strong>{redaction_count}</strong></span>')
    if injection_count:
        sec_bits.append(f'<span class="tg-pill tg-pill-warn">Injection text isolated: {injection_count}</span>')

    return (
        '<div class="tg-conf-strip">'
        f'  <span>Supporting evidence: <strong>{summary["supporting_count"]} record(s)</strong></span>'
        f'  <span>Contradictory evidence: <strong>{summary["contradicting_count"]} record(s)</strong></span>'
        f'  <span>Missing evidence: <strong>{esc(missing_label)}</strong></span>'
        f'  <span>Reason: <strong>{esc(summary["reason"])}</strong></span>'
        f'  {"".join(sec_bits)}'
        '</div>'
    )


def render_boundary_bar(
    *,
    title: str,
    subtitle: str,
    badges: list[tuple[str, str]],
) -> str:
    badge_html = "".join(
        f'<span class="tg-pill {esc(cls)}">{esc(text)}</span>'
        for text, cls in badges
    )
    return (
        '<div class="tg-boundary-bar">'
        '  <div>'
        f'    <div class="tg-boundary-title">{esc(title)}</div>'
        f'    <div class="tg-boundary-sub">{esc(subtitle)}</div>'
        '  </div>'
        f'  <div class="tg-badge-row">{badge_html}</div>'
        '</div>'
    )


def render_kv_card(title: str, pairs: list[tuple[str, str]]) -> str:
    items = "".join(
        f'<div><div class="tg-kv-label">{esc(k)}</div>'
        f'<div class="tg-kv-val">{esc(v)}</div></div>'
        for k, v in pairs
    )
    return (
        '<div class="tg-card">'
        f'  <div class="tg-card-title">{esc(title)}</div>'
        f'  <div class="tg-kv-grid">{items}</div>'
        '</div>'
    )


def render_bar_row(label: str, value_text: str, pct: float, tone: str = "accent") -> str:
    safe_pct = max(0.0, min(100.0, pct))
    fill_cls = {
        "ok": "tg-bar-fill-ok",
        "warn": "tg-bar-fill-warn",
        "danger": "tg-bar-fill-danger",
    }.get(tone, "")
    return (
        '<div class="tg-bar-row">'
        '  <div class="tg-bar-head">'
        f'    <span style="color:var(--tg-text);font-weight:500;">{esc(label)}</span>'
        f'    <span style="color:var(--tg-text-muted);font-family:var(--tg-mono);font-size:0.75rem;">{esc(value_text)}</span>'
        '  </div>'
        f'  <div class="tg-bar-track"><div class="tg-bar-fill {fill_cls}" style="width:{safe_pct:.1f}%;"></div></div>'
        '</div>'
    )


def render_timeline_html(events: list[dict[str, Any]]) -> str:
    rows: list[str] = ['<div class="tg-timeline">']
    for idx, ev in enumerate(events):
        delay_ms = min(idx * 45, 360)
        etype = str(ev.get("event_type", "observation"))
        dot_cls = {
            "failure": "tg-tl-dot-failure",
            "failed_run": "tg-tl-dot-failure",
            "dependency_degraded": "tg-tl-dot-failure",
            "warning": "tg-tl-dot-warning",
            "change_event": "tg-tl-dot-warning",
            "run_completed": "tg-tl-dot-ok",
        }.get(etype, "tg-tl-dot-neutral")
        pill_cls = {
            "failure": "tg-pill-danger",
            "failed_run": "tg-pill-danger",
            "dependency_degraded": "tg-pill-danger",
            "warning": "tg-pill-warn",
            "change_event": "tg-pill-warn",
            "run_completed": "tg-pill-ok",
        }.get(etype, "")

        ts = ev.get("timestamp") or "unknown-time"
        eids = "".join(
            f'<span class="tg-mono-id">{esc(eid)}</span>'
            for eid in ev.get("evidence_ids", [])
        )
        rows.append(
            f'<div class="tg-tl-item" style="animation-delay:{delay_ms}ms;">'
            f'  <span class="tg-tl-dot {dot_cls}"></span>'
            '  <div class="tg-tl-card">'
            '    <div class="tg-tl-meta">'
            f'      <span class="tg-tl-time">{esc(ts)}</span>'
            f'      <span class="tg-pill {pill_cls}">{esc(etype.replace("_", " "))}</span>'
            f'      {eids}'
            '    </div>'
            f'    <div class="tg-tl-desc">{esc(ev.get("description", ""))}</div>'
            '  </div>'
            '</div>'
        )
    rows.append("</div>")
    return "".join(rows)


def _render_compact_list(items: list[str] | None, empty_text: str = "None recorded") -> str:
    cleaned = [str(i).strip() for i in (items or []) if str(i).strip()]
    if not cleaned:
        return f'<div class="tg-card-muted">{esc(empty_text)}</div>'
    li_html = "".join(f"<li>{esc(item)}</li>" for item in cleaned)
    return f'<ul class="tg-action-list">{li_html}</ul>'


def render_recommendation_card(
    rec: dict[str, Any],
    *,
    approval_status: str = "pending_human_review",
) -> str:
    cat = str(rec.get("category", "inspect_verify"))
    cat_label = _CATEGORY_LABELS.get(cat, cat.replace("_", " ").capitalize())
    risk = str(rec.get("risk", "low")).lower()
    risk_pill = {
        "high": "tg-pill-danger",
        "medium": "tg-pill-warn",
        "low": "tg-pill-ok",
    }.get(risk, "")

    safe_flag = rec.get("safe_to_consider", False)
    safe_pill = (
        '<span class="tg-pill tg-pill-ok">Safe to consider</span>'
        if safe_flag
        else '<span class="tg-pill tg-pill-warn">Hold / verify first</span>'
    )

    approval_label = approval_status.replace("_", " ").capitalize()
    approval_tone = (
        "tg-pill-ok" if approval_status == "approved_for_manual_execution"
        else "tg-pill-danger" if approval_status == "rejected"
        else "tg-pill-warn"
    )

    refs = rec.get("supporting_evidence_ids") or []
    ref_html = (
        " ".join(f'<span class="tg-mono-id">{esc(r)}</span>' for r in refs)
        if refs
        else '<span class="tg-muted-note">General diagnostic step</span>'
    )

    preconditions_html = _render_compact_list(rec.get("preconditions"), "None required")
    verifications_html = _render_compact_list(rec.get("verification_steps"), "None recorded")
    rollback_text = rec.get("rollback_considerations") or "Not specified."
    risk_notes = rec.get("risk_notes") or ""
    exec_status = str(rec.get("execution_status") or "not_executed").replace("_", " ").upper()

    return (
        '<div class="tg-action-card">'
        '  <div class="tg-action-head">'
        '    <div style="flex:1 1 320px;">'
        f'      <div class="tg-action-title">{esc(rec.get("recommendation_id"))} &middot; {esc(rec.get("title"))}</div>'
        f'      <div class="tg-card-muted" style="margin-top:0.25rem;">{esc(rec.get("description"))}</div>'
        '    </div>'
        '    <div class="tg-badge-row">'
        f'      <span class="tg-pill tg-pill-info">{esc(cat_label)}</span>'
        f'      <span class="tg-pill {risk_pill}">{esc(risk.capitalize())} risk</span>'
        f'      {safe_pill}'
        f'      <span class="tg-pill {approval_tone}">Approval: {esc(approval_label)}</span>'
        f'      <span class="tg-pill tg-pill-not-exec">{esc(exec_status)}</span>'
        '    </div>'
        '  </div>'
        '  <div class="tg-action-grid">'
        f'    <div><div class="tg-kv-label">Why recommended</div><div class="tg-card-muted">{esc(rec.get("rationale"))}</div></div>'
        f'    <div><div class="tg-kv-label">Expected outcome</div><div class="tg-card-muted">{esc(rec.get("expected_outcome"))}</div></div>'
        f'    <div><div class="tg-kv-label">Preconditions</div>{preconditions_html}</div>'
        f'    <div><div class="tg-kv-label">Verification steps</div>{verifications_html}</div>'
        f'    <div><div class="tg-kv-label">Rollback considerations</div><div class="tg-card-muted">{esc(rollback_text)}</div></div>'
        f'    <div><div class="tg-kv-label">Risk notes &amp; citations</div><div class="tg-card-muted" style="margin-bottom:0.35rem;">{esc(risk_notes)}</div><div>{ref_html}</div></div>'
        '  </div>'
        '</div>'
    )


def render_evidence_pills(ids: list[str], tone: str = "neutral") -> str:
    if not ids:
        return '<span class="tg-muted-note">None</span>'
    pill_cls = {
        "ok": "tg-pill-ok",
        "danger": "tg-pill-danger",
        "warn": "tg-pill-warn",
    }.get(tone, "")
    return " ".join(f'<span class="tg-pill {pill_cls}" style="font-family:var(--tg-mono);">{esc(item)}</span>' for item in ids)


def _truncate_svg_label(text: str, limit: int = 20) -> str:
    cleaned = " ".join(str(text or "").split())
    return cleaned if len(cleaned) <= limit else f"{cleaned[:limit - 1]}…"


def render_blast_radius_svg(component: str, blast_radius: dict[str, Any] | None) -> str:
    """Render a vertical, XSS-safe SVG diagram showing upstream -> failing -> downstream spread."""
    blast = blast_radius or {}
    upstream = [str(c) for c in (blast.get("upstream_components") or [])][:4]
    downstream = [str(c) for c in (blast.get("downstream_components") or [])][:4]
    unhealthy_up = {str(c) for c in (blast.get("unhealthy_upstream") or [])}
    comp_name = str(component or "unknown")

    width = 480
    cx = width / 2.0
    pad_x = 24
    inner_w = width - pad_x * 2
    node_h = 52
    mid_h = 58

    up_lbl_y = 18
    up_y = 26
    mid_lbl_y = 118
    mid_y = 126
    dn_lbl_y = 224
    dn_y = 232
    height = dn_y + node_h + 16

    def _row_boxes(count: int) -> list[tuple[float, float]]:
        if count <= 1:
            return [(pad_x, inner_w)]
        gap = 12
        box_w = (inner_w - gap * (count - 1)) / count
        return [(pad_x + i * (box_w + gap), box_w) for i in range(count)]

    parts: list[str] = [
        '<div class="tg-svg-wrap">',
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
        'aria-label="Blast radius propagation graph">',
        '  <defs>',
        '    <marker id="tgArrowSolid" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">',
        '      <path d="M0,0 L8,4 L0,8 z" fill="var(--tg-border-strong)" />',
        '    </marker>',
        '    <marker id="tgArrowWarn" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">',
        '      <path d="M0,0 L8,4 L0,8 z" fill="var(--tg-warn)" />',
        '    </marker>',
        '    <marker id="tgArrowDown" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">',
        '      <path d="M0,0 L8,4 L0,8 z" fill="var(--tg-accent-text)" />',
        '    </marker>',
        '  </defs>',
    ]

    # Tier labels
    parts.append(f'<text x="{cx:.0f}" y="{up_lbl_y}" text-anchor="middle" style="font-family:var(--tg-mono);font-size:11px;font-weight:700;letter-spacing:0.08em;fill:var(--tg-text-muted);">UPSTREAM</text>')
    parts.append(f'<text x="{cx:.0f}" y="{mid_lbl_y}" text-anchor="middle" style="font-family:var(--tg-mono);font-size:11px;font-weight:700;letter-spacing:0.08em;fill:var(--tg-text-muted);">AFFECTED COMPONENT</text>')
    parts.append(f'<text x="{cx:.0f}" y="{dn_lbl_y}" text-anchor="middle" style="font-family:var(--tg-mono);font-size:11px;font-weight:700;letter-spacing:0.08em;fill:var(--tg-text-muted);">DOWNSTREAM ({len(blast.get("downstream_components") or [])})</text>')

    # Upstream nodes + downward edges
    if upstream:
        boxes = _row_boxes(len(upstream))
        max_chars = 36 if len(upstream) == 1 else max(14, int(boxes[0][1] / 8.5))
        for name, (bx, bw) in zip(upstream, boxes):
            bcx = bx + bw / 2.0
            is_bad = name in unhealthy_up
            stroke = "var(--tg-warn)" if is_bad else "var(--tg-ok)"
            fill = "var(--tg-warn-soft)" if is_bad else "var(--tg-ok-soft)"
            text_fill = "var(--tg-warn)" if is_bad else "var(--tg-ok)"
            marker = "url(#tgArrowWarn)" if is_bad else "url(#tgArrowSolid)"
            status_tag = "DEGRADED" if is_bad else "HEALTHY"
            parts.append(
                f'<line x1="{bcx:.1f}" y1="{up_y + node_h}" x2="{cx:.1f}" y2="{mid_lbl_y - 12}" '
                f'stroke="{stroke}" stroke-width="2" marker-end="{marker}" />'
            )
            parts.append(
                f'<rect x="{bx:.1f}" y="{up_y}" width="{bw:.1f}" height="{node_h}" rx="8" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.6" />'
                f'<text x="{bcx:.1f}" y="{up_y + 22}" text-anchor="middle" '
                f'style="font-family:var(--tg-font);font-size:15px;font-weight:700;fill:var(--tg-text);">{esc(_truncate_svg_label(name, max_chars))}</text>'
                f'<text x="{bcx:.1f}" y="{up_y + 40}" text-anchor="middle" '
                f'style="font-family:var(--tg-mono);font-size:11px;font-weight:700;letter-spacing:0.06em;fill:{text_fill};">{status_tag}</text>'
            )
    else:
        parts.append(
            f'<line x1="{cx:.1f}" y1="{up_y + node_h}" x2="{cx:.1f}" y2="{mid_lbl_y - 12}" '
            'stroke="var(--tg-border-strong)" stroke-width="1.6" stroke-dasharray="5 4" />'
            f'<rect x="{pad_x}" y="{up_y}" width="{inner_w}" height="{node_h}" rx="8" '
            'fill="var(--tg-surface-subtle)" stroke="var(--tg-border-strong)" stroke-dasharray="5 4" stroke-width="1.4" />'
            f'<text x="{cx:.1f}" y="{up_y + 31}" text-anchor="middle" '
            'style="font-family:var(--tg-font);font-size:14px;font-weight:500;fill:var(--tg-text-muted);">No upstream mapped</text>'
        )

    # Middle affected component node
    parts.append(
        f'<rect x="{pad_x}" y="{mid_y}" width="{inner_w}" height="{mid_h}" rx="10" '
        'fill="var(--tg-danger-soft)" stroke="var(--tg-danger)" stroke-width="2" />'
        f'<text x="{cx:.1f}" y="{mid_y + 26}" text-anchor="middle" '
        f'style="font-family:var(--tg-font);font-size:16.5px;font-weight:700;fill:var(--tg-text);">{esc(_truncate_svg_label(comp_name, 36))}</text>'
        f'<text x="{cx:.1f}" y="{mid_y + 45}" text-anchor="middle" '
        'style="font-family:var(--tg-mono);font-size:11px;font-weight:700;letter-spacing:0.06em;fill:var(--tg-danger);">SIGNAL ONSET</text>'
    )

    # Downstream nodes + downward dashed edges
    if downstream:
        boxes = _row_boxes(len(downstream))
        max_chars = 36 if len(downstream) == 1 else max(14, int(boxes[0][1] / 8.5))
        for name, (bx, bw) in zip(downstream, boxes):
            bcx = bx + bw / 2.0
            parts.append(
                f'<line x1="{cx:.1f}" y1="{mid_y + mid_h}" x2="{bcx:.1f}" y2="{dn_lbl_y - 12}" '
                'stroke="var(--tg-accent-text)" stroke-width="2" stroke-dasharray="5 3" marker-end="url(#tgArrowDown)" />'
            )
            parts.append(
                f'<rect x="{bx:.1f}" y="{dn_y}" width="{bw:.1f}" height="{node_h}" rx="8" '
                'fill="var(--tg-accent-soft)" stroke="var(--tg-accent)" stroke-width="1.6" />'
                f'<text x="{bcx:.1f}" y="{dn_y + 22}" text-anchor="middle" '
                f'style="font-family:var(--tg-font);font-size:15px;font-weight:700;fill:var(--tg-text);">{esc(_truncate_svg_label(name, max_chars))}</text>'
                f'<text x="{bcx:.1f}" y="{dn_y + 40}" text-anchor="middle" '
                'style="font-family:var(--tg-mono);font-size:11px;font-weight:700;letter-spacing:0.06em;fill:var(--tg-accent-text);">IMPACTED</text>'
            )
    else:
        parts.append(
            f'<line x1="{cx:.1f}" y1="{mid_y + mid_h}" x2="{cx:.1f}" y2="{dn_lbl_y - 12}" '
            'stroke="var(--tg-border-strong)" stroke-width="1.6" stroke-dasharray="5 4" />'
            f'<rect x="{pad_x}" y="{dn_y}" width="{inner_w}" height="{node_h}" rx="8" '
            'fill="var(--tg-surface-subtle)" stroke="var(--tg-border-strong)" stroke-dasharray="5 4" stroke-width="1.4" />'
            f'<text x="{cx:.1f}" y="{dn_y + 31}" text-anchor="middle" '
            'style="font-family:var(--tg-font);font-size:14px;font-weight:500;fill:var(--tg-text-muted);">None reported</text>'
        )

    parts.append('</svg></div>')
    return "".join(parts)


def render_causal_chain_svg(causal_chain: list[dict[str, Any]] | None) -> str:
    """Render an inline, XSS-safe horizontal SVG causal chain with dashed edges for inferred/gap steps."""
    steps = list(causal_chain or [])
    if not steps:
        return ""

    shown = steps[:6]
    box_w = 166
    box_h = 68
    gap = 30
    pad_x = 14
    width = pad_x * 2 + len(shown) * box_w + max(0, len(shown) - 1) * gap
    height = 104
    y_top = 18

    parts: list[str] = [
        '<div class="tg-svg-wrap">',
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
        'aria-label="Causal propagation chain diagram">',
        '  <defs>',
        '    <marker id="tgCausalSolid" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">',
        '      <path d="M0,0 L7,3.5 L0,7 z" fill="var(--tg-ok)" />',
        '    </marker>',
        '    <marker id="tgCausalDash" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">',
        '      <path d="M0,0 L7,3.5 L0,7 z" fill="var(--tg-warn)" />',
        '    </marker>',
        '  </defs>',
    ]

    for idx, step in enumerate(shown):
        x = pad_x + idx * (box_w + gap)
        rel = str(step.get("relation_type") or "direct_observation")
        eids = [str(e) for e in (step.get("evidence_ids") or [])][:2]
        desc = _truncate_svg_label(str(step.get("description") or ""), 28)
        desc_line2 = _truncate_svg_label(str(step.get("description") or "")[27:].lstrip(), 28) if len(str(step.get("description") or "")) > 28 else ""
        ev_label = ", ".join(eids) if eids else "no direct ID"

        if rel == "unverified_gap":
            fill, stroke, dash, tag, tag_color = "var(--tg-warn-soft)", "var(--tg-warn)", ' stroke-dasharray="5 3"', "UNVERIFIED GAP", "var(--tg-warn)"
        elif rel == "inferred_relationship":
            fill, stroke, dash, tag, tag_color = "var(--tg-accent-soft)", "var(--tg-accent)", ' stroke-dasharray="4 2"', "INFERRED LINK", "var(--tg-accent-text)"
        else:
            fill, stroke, dash, tag, tag_color = "var(--tg-ok-soft)", "var(--tg-ok)", "", "OBSERVED", "var(--tg-ok)"

        parts.append(
            f'<rect x="{x}" y="{y_top}" width="{box_w}" height="{box_h}" rx="8" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.4"{dash} />'
            f'<text x="{x + 10}" y="{y_top + 16}" fill="{tag_color}" class="tg-svg-sub-lbl">STEP {esc(step.get("step_number", idx + 1))} &middot; {tag}</text>'
            f'<text x="{x + 10}" y="{y_top + 33}" class="tg-svg-node-txt">{esc(desc)}</text>'
            + (f'<text x="{x + 10}" y="{y_top + 46}" class="tg-svg-muted-txt">{esc(desc_line2)}</text>' if desc_line2 else "")
            + f'<text x="{x + 10}" y="{y_top + 60}" class="tg-svg-mono-lbl">{esc(_truncate_svg_label(ev_label, 24))}</text>'
        )

        if idx < len(shown) - 1:
            next_rel = str(shown[idx + 1].get("relation_type") or "direct_observation")
            is_dashed = next_rel in {"inferred_relationship", "unverified_gap"} or rel == "unverified_gap"
            e_stroke = "var(--tg-warn)" if is_dashed else "var(--tg-ok)"
            e_dash = ' stroke-dasharray="4 3"' if is_dashed else ""
            marker = "url(#tgCausalDash)" if is_dashed else "url(#tgCausalSolid)"
            parts.append(
                f'<line x1="{x + box_w}" y1="{y_top + box_h / 2:.1f}" '
                f'x2="{x + box_w + gap - 4}" y2="{y_top + box_h / 2:.1f}" '
                f'stroke="{e_stroke}" stroke-width="1.6"{e_dash} marker-end="{marker}" />'
            )

    parts.append('</svg></div>')
    parts.append(
        '<div class="tg-muted-note" style="margin-top:0.2rem;">'
        'Legend: solid arrow = direct observation &middot; dashed arrow = inferred correlation or unverified gap.'
        '</div>'
    )
    return "".join(parts)


def render_falsification_box(diagnosis: dict[str, Any] | None) -> str:
    """Render a crisp falsification/disproof check showing what would disprove or confirm the hypothesis."""
    diag = diagnosis or {}
    checks = [str(x).strip() for x in (diag.get("evidence_to_confirm_or_disprove") or []) if str(x).strip()]
    missing = [str(x).strip() for x in (diag.get("missing_evidence") or []) if str(x).strip()]
    if not checks and not missing:
        return ""

    primary = checks[:2] if checks else []
    extra_missing = missing[:2]
    items_html = "".join(f"<li>{esc(item)}</li>" for item in primary)
    missing_html = (
        f'<div style="margin-top:0.35rem;"><span class="tg-kv-label">Missing evidence: </span>'
        f'{render_evidence_pills(extra_missing, "warn")}</div>'
        if extra_missing
        else ""
    )
    body = f'<ul class="tg-action-list" style="margin-top:0.25rem;">{items_html}</ul>' if items_html else ""
    return (
        '<div class="tg-falsify-box">'
        '  <div class="tg-verdict-eyebrow" style="color:var(--tg-accent-text);">Falsification check &middot; What would disprove or confirm this hypothesis?</div>'
        f'  {body}'
        f'  {missing_html}'
        '</div>'
    )


def render_proposed_change_preview(
    rec: dict[str, Any],
    *,
    approval_status: str = "pending",
) -> str:
    """
    Render the flagship Level 2 'Proposed Change Preview' card.

    Pure XSS-safe HTML matching TraceGate's 60:30:10 tokens across Light & Dark modes.
    Always emphasizes NOT APPLIED and zero autonomous execution.
    """
    risk = str(rec.get("risk") or "medium").lower()
    risk_cls = "tg-pill-danger" if risk == "high" else ("tg-pill-warn" if risk == "medium" else "tg-pill-ok")
    target = str(rec.get("target_file") or "").strip() or "No repository/config file identified in evidence"
    impacted = [str(c) for c in (rec.get("impacted_components") or []) if str(c).strip()]
    impact_html = (
        " ".join(f'<span class="tg-mono-id">{esc(c)}</span>' for c in impacted[:6])
        if impacted
        else '<span class="tg-card-muted">None traced</span>'
    )

    preconds = [str(p).strip() for p in (rec.get("preconditions") or []) if str(p).strip()]
    precond_html = "".join(f"<li>{esc(p)}</li>" for p in preconds[:4]) or "<li>Verify cited evidence with component owner.</li>"

    steps = [str(s).strip() for s in (rec.get("verification_steps") or []) if str(s).strip()]
    steps_html = "".join(f"<li>{esc(s)}</li>" for s in steps[:4]) or "<li>Run non-production validation check.</li>"

    rollback = str(rec.get("rollback_considerations") or "Preserve previous artifact before manual change.")
    status_label = approval_status.replace("_", " ").capitalize()
    status_cls = (
        "tg-pill-ok" if "approved" in approval_status
        else ("tg-pill-danger" if approval_status == "rejected" else "tg-pill-warn")
    )

    return (
        '<div class="tg-card" style="border-left:4px solid var(--tg-accent);margin-bottom:0.45rem;">'
        '  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.55rem;">'
        '    <div class="tg-verdict-eyebrow" style="margin:0;color:var(--tg-accent-text);">TRACEGATE &middot; PROPOSED REMEDIATION PREVIEW</div>'
        '    <div style="display:flex;flex-wrap:wrap;gap:0.35rem;">'
        '      <span class="tg-pill tg-pill-not-exec">NOT APPLIED</span>'
        f'      <span class="tg-pill {risk_cls}">Risk: {esc(risk.capitalize())}</span>'
        f'      <span class="tg-pill {status_cls}">Gate: {esc(status_label)}</span>'
        '    </div>'
        '  </div>'
        '  <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.55rem 0.7rem;margin-bottom:0.55rem;">'
        '    <div class="tg-kv-label" style="margin-bottom:0.15rem;">TARGET (FROM RETRIEVED EVIDENCE)</div>'
        f'    <div style="font-family:var(--tg-mono);font-size:0.86rem;font-weight:600;color:var(--tg-text);">{esc(target)}</div>'
        '  </div>'
        f'  <div class="tg-card-title" style="margin-bottom:0.2rem;">{esc(rec.get("title") or "Proposed change")}</div>'
        f'  <div class="tg-card-muted" style="color:var(--tg-text);margin-bottom:0.5rem;">{esc(rec.get("description") or "")}</div>'
        '  <div style="margin-bottom:0.55rem;">'
        '    <span class="tg-kv-label">Impacted components: </span>'
        f'    {impact_html}'
        '  </div>'
        '  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:0.55rem;">'
        '    <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.55rem 0.65rem;">'
        '      <div class="tg-kv-label" style="color:var(--tg-warn);margin-bottom:0.2rem;">RISK &amp; PRECONDITIONS</div>'
        f'      <div class="tg-card-muted" style="font-size:0.78rem;margin-bottom:0.25rem;">{esc(rec.get("risk_notes") or "")}</div>'
        f'      <ul class="tg-action-list" style="margin:0.15rem 0 0 1rem;font-size:0.78rem;">{precond_html}</ul>'
        '    </div>'
        '    <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.55rem 0.65rem;">'
        '      <div class="tg-kv-label" style="color:var(--tg-ok);margin-bottom:0.2rem;">VALIDATION PLAN</div>'
        f'      <ol class="tg-action-list" style="margin:0.15rem 0 0 1.1rem;font-size:0.78rem;">{steps_html}</ol>'
        '    </div>'
        '    <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.55rem 0.65rem;">'
        '      <div class="tg-kv-label" style="color:var(--tg-text);margin-bottom:0.2rem;">ROLLBACK CONSIDERATIONS</div>'
        f'      <div class="tg-card-muted" style="font-size:0.78rem;">{esc(rollback)}</div>'
        '    </div>'
        '  </div>'
        '  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;margin-top:0.55rem;padding-top:0.45rem;border-top:1px solid var(--tg-border);">'
        '    <span class="tg-card-muted" style="font-size:0.77rem;"><strong>Human decision required</strong> &middot; 0 changes executed &middot; Review in <em>Approve</em> tab</span>'
        f'    <span class="tg-mono-id">patch_status: {esc(rec.get("patch_status") or "proposed_not_applied")}</span>'
        '  </div>'
        '</div>'
    )


def render_manager_brief_card(brief_data: dict[str, Any]) -> str:
    """Render a 20-second executive Engineering Manager brief from the same immutable JSON package."""
    sev = str(brief_data.get("severity") or "unassessed").lower()
    sev_cls = "tg-pill-danger" if sev in {"critical", "high"} else ("tg-pill-warn" if sev == "medium" else "tg-pill-info")
    risk = str(brief_data.get("highest_risk") or "low").lower()
    risk_cls = "tg-pill-danger" if risk == "high" else ("tg-pill-warn" if risk == "medium" else "tg-pill-ok")
    status_label = str(brief_data.get("approval_status") or "pending").replace("_", " ").capitalize()

    return (
        '<div class="tg-card" style="border-left:4px solid var(--tg-ok);margin-bottom:0.65rem;">'
        '  <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.55rem;">'
        '    <div class="tg-verdict-eyebrow" style="margin:0;color:var(--tg-ok);">ENGINEERING MANAGER BRIEF &middot; 20-SECOND VIEW</div>'
        '    <div style="display:flex;flex-wrap:wrap;gap:0.35rem;">'
        f'      <span class="tg-pill {sev_cls}">Severity: {esc(sev.capitalize())}</span>'
        f'      <span class="tg-pill {risk_cls}">Peak risk: {esc(risk.capitalize())}</span>'
        '      <span class="tg-pill tg-pill-ok">0 changes executed</span>'
        '    </div>'
        '  </div>'
        f'  <div class="tg-card-title" style="font-size:1.05rem;margin-bottom:0.25rem;">{esc(brief_data.get("exec_decision"))}</div>'
        f'  <div class="tg-card-muted" style="margin-bottom:0.65rem;">Business impact: <strong>{esc(str(brief_data.get("business_impact")).replace("_", " "))}</strong> &middot; Gate status: <strong>{esc(status_label)}</strong></div>'
        '  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:0.5rem;">'
        '    <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.5rem 0.65rem;">'
        '      <div class="tg-kv-label">BLAST RADIUS</div>'
        f'      <div style="font-weight:700;font-size:0.95rem;color:var(--tg-text);">{esc(brief_data.get("downstream_count"))} system(s)</div>'
        f'      <div class="tg-card-muted" style="font-size:0.75rem;">{esc(brief_data.get("downstream_preview"))}</div>'
        '    </div>'
        '    <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.5rem 0.65rem;">'
        '      <div class="tg-kv-label">EVIDENCE STRENGTH</div>'
        f'      <div style="font-weight:700;font-size:0.95rem;color:var(--tg-text);">{esc(brief_data.get("confidence_text"))}</div>'
        f'      <div class="tg-card-muted" style="font-size:0.75rem;">Env: {esc(brief_data.get("environment"))}</div>'
        '    </div>'
        '    <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.5rem 0.65rem;">'
        '      <div class="tg-kv-label">PROPOSED TARGET</div>'
        f'      <div style="font-family:var(--tg-mono);font-size:0.78rem;font-weight:600;color:var(--tg-text);">{esc(brief_data.get("proposed_target"))}</div>'
        '      <div class="tg-card-muted" style="font-size:0.75rem;">NOT applied</div>'
        '    </div>'
        '    <div style="background:var(--tg-surface-subtle);border:1px solid var(--tg-border);border-radius:8px;padding:0.5rem 0.65rem;">'
        '      <div class="tg-kv-label">ROLLBACK POSTURE</div>'
        f'      <div class="tg-card-muted" style="font-size:0.75rem;">{esc(str(brief_data.get("rollback_summary"))[:130])}</div>'
        '    </div>'
        '  </div>'
        '</div>'
    )


def render_alert_storm_svg(groups: list[dict[str, Any]], total_alerts: int) -> str:
    """Render an inline, XSS-safe fan-in SVG showing noisy alerts collapsing into root groups."""
    if not groups:
        return ""

    left_items: list[tuple[str, int]] = []
    for g_idx, g in enumerate(groups):
        for aid in (g.get("alert_ids") or [])[:6]:
            left_items.append((str(aid), g_idx))

    row_h = 30
    gap_y = 8
    left_count = max(1, len(left_items))
    right_count = max(1, len(groups))
    height = max(150, max(left_count, right_count * 2) * (row_h + gap_y) + 46)
    width = 620

    parts: list[str] = [
        '<div class="tg-svg-wrap">',
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="Alert storm grouping fan-in diagram">',
        '  <defs>',
        '    <marker id="tgStormArr" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">',
        '      <path d="M0,0 L7,3.5 L0,7 z" fill="var(--tg-accent)" />',
        '    </marker>',
        '  </defs>',
        f'  <text x="108" y="20" text-anchor="middle" class="tg-svg-sub-lbl" fill="var(--tg-text-muted)">NOISY ALERTS ({esc(total_alerts)})</text>',
        f'  <text x="485" y="20" text-anchor="middle" class="tg-svg-sub-lbl" fill="var(--tg-text-muted)">GROUPED INCIDENTS ({esc(len(groups))})</text>',
    ]

    # Compute right-side group box vertical centers
    grp_h = 52
    grp_gap = 18
    total_grp_h = right_count * grp_h + max(0, right_count - 1) * grp_gap
    grp_start_y = max(34, (height - total_grp_h) / 2.0)
    grp_centers: dict[int, float] = {}
    for g_idx, g in enumerate(groups):
        gy = grp_start_y + g_idx * (grp_h + grp_gap)
        gcy = gy + grp_h / 2.0
        grp_centers[g_idx] = gcy
        is_primary = (g_idx == 0)
        fill = "var(--tg-accent-soft)" if is_primary else "var(--tg-surface-subtle)"
        stroke = "var(--tg-accent)" if is_primary else "var(--tg-border-strong)"
        parts.append(
            f'<rect x="370" y="{gy:.1f}" width="232" height="{grp_h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.6" />'
            f'<text x="384" y="{gy + 20:.1f}" class="tg-svg-node-txt">{esc(g.get("group_id"))} &middot; {esc(_truncate_svg_label(str(g.get("component")), 20))}</text>'
            f'<text x="384" y="{gy + 37:.1f}" class="tg-svg-mono-lbl">{esc(g.get("alert_count"))} alert(s) &middot; {esc(g.get("environment"))}</text>'
        )

    # Left alert pills + curved fan-in connectors
    total_left_h = left_count * row_h + max(0, left_count - 1) * gap_y
    left_start_y = max(34, (height - total_left_h) / 2.0)
    for idx, (aid, g_idx) in enumerate(left_items):
        ly = left_start_y + idx * (row_h + gap_y)
        lcy = ly + row_h / 2.0
        gcy = grp_centers.get(g_idx, lcy)
        stroke = "var(--tg-accent)" if g_idx == 0 else "var(--tg-border-strong)"
        dash = "" if g_idx == 0 else ' stroke-dasharray="4 3"'
        parts.append(
            f'<path d="M200,{lcy:.1f} C285,{lcy:.1f} 285,{gcy:.1f} 364,{gcy:.1f}" fill="none" stroke="{stroke}" stroke-width="1.5"{dash} marker-end="url(#tgStormArr)" />'
            f'<rect x="16" y="{ly:.1f}" width="184" height="{row_h}" rx="6" fill="var(--tg-surface-subtle)" stroke="var(--tg-border-strong)" stroke-width="1.2" />'
            f'<text x="108" y="{ly + 19:.1f}" text-anchor="middle" class="tg-svg-mono-lbl">{esc(_truncate_svg_label(aid, 22))}</text>'
        )

    parts.append('</svg></div>')
    return "".join(parts)
