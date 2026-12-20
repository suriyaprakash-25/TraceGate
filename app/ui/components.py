"""XSS-safe HTML rendering components for the TraceGate Streamlit console."""

import base64
import html
from functools import lru_cache
from pathlib import Path
from typing import Any

LOGO_ICON_PATH = Path(__file__).resolve().parent / "assets" / "tracegate_logo_icon.png"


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

    return (
        f'<div class="tg-verdict {variant}">'
        '  <div class="tg-verdict-eyebrow">Investigation verdict</div>'
        f'  <div class="tg-verdict-headline">{esc(headline)}</div>'
        f'  <div class="tg-verdict-sub">{esc(subtext)}</div>'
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


def render_recommendation_card(rec: dict[str, Any]) -> str:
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

    refs = rec.get("supporting_evidence_ids") or []
    ref_html = (
        " ".join(f'<span class="tg-mono-id">{esc(r)}</span>' for r in refs)
        if refs
        else '<span class="tg-muted-note">General diagnostic step</span>'
    )

    preconditions = "; ".join(rec.get("preconditions") or []) or "None"
    verifications = "; ".join(rec.get("verification_steps") or []) or "None"

    return (
        '<div class="tg-action-card">'
        '  <div class="tg-action-head">'
        '    <div>'
        f'      <div class="tg-action-title">{esc(rec.get("recommendation_id"))} &middot; {esc(rec.get("title"))}</div>'
        f'      <div class="tg-card-muted" style="margin-top:0.25rem;">{esc(rec.get("description"))}</div>'
        '    </div>'
        '    <div class="tg-badge-row">'
        f'      <span class="tg-pill tg-pill-info">{esc(cat_label)}</span>'
        f'      <span class="tg-pill {risk_pill}">{esc(risk.capitalize())} risk</span>'
        f'      {safe_pill}'
        '      <span class="tg-pill">Not executed</span>'
        '    </div>'
        '  </div>'
        '  <div class="tg-action-grid">'
        f'    <div><div class="tg-kv-label">Rationale</div><div class="tg-card-muted">{esc(rec.get("rationale"))}</div></div>'
        f'    <div><div class="tg-kv-label">Expected outcome</div><div class="tg-card-muted">{esc(rec.get("expected_outcome"))}</div></div>'
        f'    <div><div class="tg-kv-label">Preconditions</div><div class="tg-card-muted">{esc(preconditions)}</div></div>'
        f'    <div><div class="tg-kv-label">Risk &amp; rollback</div><div class="tg-card-muted">{esc(rec.get("risk_notes"))} {esc(rec.get("rollback_considerations"))}</div></div>'
        f'    <div><div class="tg-kv-label">Verification</div><div class="tg-card-muted">{esc(verifications)}</div></div>'
        f'    <div><div class="tg-kv-label">Evidence citations</div><div style="margin-top:0.2rem;">{ref_html}</div></div>'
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
