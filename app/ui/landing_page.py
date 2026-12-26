"""Cinematic scroll-driven public landing page for TraceGate (isolated from the console)."""

from __future__ import annotations

import base64
import html
from functools import lru_cache
from pathlib import Path
from typing import Any

_ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_LANDING_ASSETS_DIR = _ASSETS_DIR / "landing"
_LOGO_ICON_PATH = _ASSETS_DIR / "tracegate_logo_brand.png"
_LOGO_FALLBACK_PATH = _ASSETS_DIR / "tracegate_logo_icon.png"

LANDING_IMAGE_FILES: dict[str, str] = {
    "hero_network": "hero_network.jpg",
    "hero_crystal_3d": "hero_crystal_3d.png",
    "correlation_network": "correlation_network.jpg",
    "evidence_citations": "evidence_citations.jpg",
    "deterministic_engine": "deterministic_engine.jpg",
    "safety_allowlist": "safety_allowlist.jpg",
    "safety_redaction": "safety_redaction.jpg",
    "safety_human_gate": "safety_human_gate.jpg",
    "safety_upload_hardening": "safety_upload_hardening.jpg",
}

PIPELINE_STAGES: tuple[dict[str, str], ...] = (
    {"num": "01", "id": "normalize_signal", "label": "Normalize Signal", "desc": "Standardizes incoming alert payload and metadata."},
    {"num": "02", "id": "validate_signal", "label": "Validate Signal", "desc": "Checks required fields, types, and UTC timestamps."},
    {"num": "03", "id": "load_evidence", "label": "Load Evidence", "desc": "Reads 8 telemetry sources via read-only adapters."},
    {"num": "04", "id": "redact_evidence", "label": "Redact Evidence", "desc": "Masks secrets, tokens, keys, and PII before storage."},
    {"num": "05", "id": "classify_signal", "label": "Classify Signal", "desc": "Separates confirmed incidents from false alarms."},
    {"num": "06", "id": "build_timeline", "label": "Build Timeline", "desc": "Orders events chronologically in UTC."},
    {"num": "07", "id": "investigate", "label": "Investigate", "desc": "Traces blast radius and selects failure playbook."},
    {"num": "08", "id": "diagnose_root_cause", "label": "Diagnose Cause", "desc": "Produces evidence-cited hypothesis and rubric score."},
    {"num": "09", "id": "validate_diagnosis", "label": "Validate Diagnosis", "desc": "Strips ungrounded IDs; loops once if thin."},
    {"num": "10", "id": "recommend_remediation", "label": "Recommend Steps", "desc": "Orders safe, non-executing verification steps first."},
    {"num": "11", "id": "build_approval_package", "label": "Approval Package", "desc": "Builds JSON, Markdown, and reasoning trace."},
    {"num": "12", "id": "finalize_report", "label": "Finalize Report", "desc": "Locks read-only status with zero mutations."},
)


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _data_uri_for_file(path: Path) -> str:
    if not path.is_file():
        return ""
    suffix = path.suffix.lower()
    mime = "image/jpeg" if suffix in {".jpg", ".jpeg"} else "image/webp" if suffix == ".webp" else "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


@lru_cache(maxsize=16)
def _load_landing_image_uri(key: str) -> str:
    filename = LANDING_IMAGE_FILES.get(key)
    if not filename:
        return ""
    candidate = _LANDING_ASSETS_DIR / filename
    if candidate.is_file():
        return _data_uri_for_file(candidate)
    stem = candidate.stem
    for alt_ext in (".webp", ".jpg", ".jpeg", ".png"):
        alt = _LANDING_ASSETS_DIR / f"{stem}{alt_ext}"
        if alt.is_file():
            return _data_uri_for_file(alt)
    return ""


@lru_cache(maxsize=1)
def _load_logo_uri() -> str:
    return _data_uri_for_file(_LOGO_ICON_PATH) or _data_uri_for_file(_LOGO_FALLBACK_PATH)


def _build_hero_crystal_html(crystal_uri: str) -> str:
    """Return 4-layer borderless hero composition: ring-free stationary 3D crystal PNG + 3 sculpted independently rotating 3D metallic rings."""

    def orbit_ring_group(
        idx: int,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        deg: float,
        layer: str,
        side: str,
        prefix: str = "co",
    ) -> str:
        aspect = ry / rx
        clip_id = f"{prefix}Clip{idx}{layer}"
        clip_y = -rx - 44 if side == "top" else 0
        clip_h = rx + 44

        if idx == 1:
            # Orbit 1 (18s CW): wide horizontal frosted-silver & champagne-gold band with sculpted rotating clasps
            ring_body = (
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="url(#{prefix}BandSilver)" stroke-width="17"/>'
                f'<circle cx="0" cy="0" r="{rx + 8.5:g}" fill="none" stroke="#8C6E9B" stroke-opacity="0.52" stroke-width="1.2"/>'
                f'<circle cx="0" cy="0" r="{rx - 8.5:g}" fill="none" stroke="#FFFFFF" stroke-opacity="0.72" stroke-width="1.3"/>'
                f'<circle cx="0" cy="0" r="{rx + 4.0:g}" fill="none" stroke="#C89B4B" stroke-opacity="0.45" stroke-width="1"/>'
                f'<circle cx="0" cy="0" r="{rx - 4.0:g}" fill="none" stroke="#C89B4B" stroke-opacity="0.45" stroke-width="1"/>'
            )
            clasp_angles = (0, 120, 240)
            clasps = "".join(
                f'<g transform="rotate({ang}) translate({rx:g},0)">'
                f'  <rect x="-12" y="-15" width="24" height="30" rx="3" fill="url(#{prefix}GoldMetal)" stroke="#6B4A14" stroke-width="1.1"/>'
                f'  <line x1="-6" y1="-15" x2="-6" y2="15" stroke="#FFF2CC" stroke-opacity="0.7" stroke-width="1.1"/>'
                f'  <line x1="0" y1="-15" x2="0" y2="15" stroke="#6B4A14" stroke-opacity="0.65" stroke-width="1"/>'
                f'  <line x1="6" y1="-15" x2="6" y2="15" stroke="#FFF2CC" stroke-opacity="0.7" stroke-width="1.1"/>'
                f'  <circle cx="0" cy="-9" r="1.7" fill="#FFF7DE"/>'
                f'  <circle cx="0" cy="9" r="1.7" fill="#FFF7DE"/>'
                f'</g>'
                for ang in clasp_angles
            )
            ring_moving = (
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="transparent" stroke-width="1"/>'
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="url(#{prefix}GoldSweep)" stroke-width="4.2" '
                f'stroke-linecap="round" stroke-dasharray="190 765 160 795" filter="url(#{prefix}Glow)"/>'
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="rgba(122,82,22,0.58)" stroke-width="1.5" '
                f'stroke-dasharray="28 36"/>'
                f"{clasps}"
                f'<g transform="rotate(60)">'
                f'  <circle cx="{rx:g}" cy="0" r="12" fill="url(#{prefix}NodeGold)"/>'
                f'  <circle cx="{rx:g}" cy="0" r="4.8" fill="#F2B544" stroke="#6B4A14" stroke-width="1"/>'
                f'  <circle cx="{rx:g}" cy="0" r="2" fill="#FFF9E6"/>'
                f'</g>'
                f'<g transform="rotate(240) translate(0,0)">'
                f'  <circle cx="{rx:g}" cy="0" r="10.5" fill="url(#{prefix}NodeSilver)"/>'
                f'  <circle cx="{rx:g}" cy="0" r="4" fill="#E9EEF2" stroke="#493055" stroke-width="1"/>'
                f'  <circle cx="{rx:g}" cy="0" r="1.7" fill="#FFFFFF"/>'
                f'</g>'
            )
        elif idx == 2:
            # Orbit 2 (26s CCW): diagonal frosted-lavender glass track with silver-gold couplers
            ring_body = (
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="url(#{prefix}BandLavender)" stroke-width="13"/>'
                f'<circle cx="0" cy="0" r="{rx + 6.5:g}" fill="none" stroke="#5A3D6E" stroke-opacity="0.48" stroke-width="1.1"/>'
                f'<circle cx="0" cy="0" r="{rx - 6.5:g}" fill="none" stroke="#FFFFFF" stroke-opacity="0.74" stroke-width="1.2"/>'
            )
            clasp_angles = (45, 225)
            clasps = "".join(
                f'<g transform="rotate({ang}) translate({rx:g},0)">'
                f'  <rect x="-9" y="-12" width="18" height="24" rx="2.5" fill="url(#{prefix}SilverMetal)" stroke="#493055" stroke-width="1"/>'
                f'  <line x1="-3" y1="-12" x2="-3" y2="12" stroke="#FFFFFF" stroke-opacity="0.75" stroke-width="1"/>'
                f'  <circle cx="3" cy="0" r="2" fill="#F2B544"/>'
                f'</g>'
                for ang in clasp_angles
            )
            ring_moving = (
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="transparent" stroke-width="1"/>'
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="url(#{prefix}SilverSweep)" stroke-width="3.8" '
                f'stroke-linecap="round" stroke-dasharray="175 698 145 728" filter="url(#{prefix}Glow)"/>'
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="rgba(255,255,255,0.68)" stroke-width="1.3" '
                f'stroke-dasharray="22 44"/>'
                f"{clasps}"
                f'<g transform="rotate(135)">'
                f'  <circle cx="{rx:g}" cy="0" r="10.5" fill="url(#{prefix}NodeSilver)"/>'
                f'  <circle cx="{rx:g}" cy="0" r="4.2" fill="#D9C3EC" stroke="#35213F" stroke-width="0.95"/>'
                f'  <circle cx="{rx:g}" cy="0" r="1.7" fill="#FFFFFF"/>'
                f'</g>'
                f'<g transform="rotate(315)">'
                f'  <circle cx="{rx:g}" cy="0" r="9.5" fill="url(#{prefix}NodeGold)"/>'
                f'  <circle cx="{rx:g}" cy="0" r="3.8" fill="#F2B544" stroke="#6B4A14" stroke-width="0.95"/>'
                f'  <circle cx="{rx:g}" cy="0" r="1.5" fill="#FFF9E6"/>'
                f'</g>'
            )
        else:
            # Orbit 3 (34s CW): tall champagne-gold dual-rail gimbal with rotating truss cross-braces
            ring_body = (
                f'<circle cx="0" cy="0" r="{rx + 5:g}" fill="none" stroke="#8C631E" stroke-opacity="0.58" stroke-width="4.4"/>'
                f'<circle cx="0" cy="0" r="{rx + 5:g}" fill="none" stroke="url(#{prefix}GoldMetal)" stroke-width="2.6"/>'
                f'<circle cx="0" cy="0" r="{rx - 5:g}" fill="none" stroke="#8C631E" stroke-opacity="0.58" stroke-width="4.2"/>'
                f'<circle cx="0" cy="0" r="{rx - 5:g}" fill="none" stroke="url(#{prefix}GoldMetal)" stroke-width="2.4"/>'
            )
            brace_angles = (0, 90, 180, 270)
            braces = "".join(
                f'<g transform="rotate({ang}) translate({rx:g},0)">'
                f'  <rect x="-8.5" y="-11" width="17" height="22" rx="2.5" fill="url(#{prefix}GoldMetal)" stroke="#6B4A14" stroke-width="1"/>'
                f'  <line x1="-2.5" y1="-11" x2="-2.5" y2="11" stroke="#FFF4D2" stroke-opacity="0.8" stroke-width="1"/>'
                f'  <circle cx="2.5" cy="0" r="2" fill="#35213F"/>'
                f'</g>'
                for ang in brace_angles
            )
            ring_moving = (
                f'<circle cx="0" cy="0" r="{rx:g}" fill="none" stroke="transparent" stroke-width="1"/>'
                f'<circle cx="0" cy="0" r="{rx + 5:g}" fill="none" stroke="url(#{prefix}GoldSweep)" stroke-width="3.6" '
                f'stroke-linecap="round" stroke-dasharray="165 655 130 690" filter="url(#{prefix}Glow)"/>'
                f'<circle cx="0" cy="0" r="{rx - 5:g}" fill="none" stroke="rgba(255,244,210,0.75)" stroke-width="1.3" '
                f'stroke-dasharray="18 32"/>'
                f"{braces}"
                f'<g transform="rotate(45)">'
                f'  <circle cx="{rx + 5:g}" cy="0" r="10" fill="url(#{prefix}NodeGold)"/>'
                f'  <circle cx="{rx + 5:g}" cy="0" r="4" fill="#F2B544" stroke="#6B4A14" stroke-width="0.95"/>'
                f'  <circle cx="{rx + 5:g}" cy="0" r="1.6" fill="#FFF9E6"/>'
                f'</g>'
                f'<g transform="rotate(225)">'
                f'  <circle cx="{rx - 5:g}" cy="0" r="8.8" fill="url(#{prefix}NodeGold)"/>'
                f'  <circle cx="{rx - 5:g}" cy="0" r="3.4" fill="#F2B544" stroke="#6B4A14" stroke-width="0.9"/>'
                f'  <circle cx="{rx - 5:g}" cy="0" r="1.4" fill="#FFF9E6"/>'
                f'</g>'
            )

        return (
            f'<clipPath id="{clip_id}">'
            f'  <rect x="{-rx - 44:g}" y="{clip_y:g}" width="{(rx + 44) * 2:g}" height="{clip_h:g}"/>'
            f'</clipPath>'
            f'<g transform="translate({cx:g},{cy:g}) rotate({deg:g}) scale(1,{aspect:.5f})">'
            f'  <g clip-path="url(#{clip_id})">'
            f"    {ring_body}"
            f'    <g class="crystal-orbit-rot crystal-orbit-{idx}">'
            f"      {ring_moving}"
            f"    </g>"
            f"  </g>"
            f"</g>"
        )

    shared_defs = (
        '<defs>'
        '  <linearGradient id="coBandSilver" x1="0%" y1="0%" x2="100%" y2="100%">'
        '    <stop offset="0%" stop-color="#D7D2E2" stop-opacity="0.62"/>'
        '    <stop offset="48%" stop-color="#F6F7FB" stop-opacity="0.48"/>'
        '    <stop offset="100%" stop-color="#9A89B0" stop-opacity="0.56"/>'
        '  </linearGradient>'
        '  <linearGradient id="coBandLavender" x1="0%" y1="100%" x2="100%" y2="0%">'
        '    <stop offset="0%" stop-color="#9E87B8" stop-opacity="0.52"/>'
        '    <stop offset="50%" stop-color="#E7DEF2" stop-opacity="0.48"/>'
        '    <stop offset="100%" stop-color="#B99AC9" stop-opacity="0.55"/>'
        '  </linearGradient>'
        '  <linearGradient id="coGoldMetal" x1="0%" y1="0%" x2="100%" y2="100%">'
        '    <stop offset="0%" stop-color="#FFF0C7"/>'
        '    <stop offset="42%" stop-color="#E5B14B"/>'
        '    <stop offset="78%" stop-color="#B78329"/>'
        '    <stop offset="100%" stop-color="#F5CF79"/>'
        '  </linearGradient>'
        '  <linearGradient id="coSilverMetal" x1="0%" y1="0%" x2="100%" y2="100%">'
        '    <stop offset="0%" stop-color="#FFFFFF"/>'
        '    <stop offset="48%" stop-color="#CFC6DC"/>'
        '    <stop offset="100%" stop-color="#7B6B8E"/>'
        '  </linearGradient>'
        '  <linearGradient id="coGoldSweep" x1="0%" y1="0%" x2="100%" y2="100%">'
        '    <stop offset="0%" stop-color="#C98A1A" stop-opacity="0.18"/>'
        '    <stop offset="45%" stop-color="#E5A93A" stop-opacity="0.94"/>'
        '    <stop offset="72%" stop-color="#F2B544" stop-opacity="1"/>'
        '    <stop offset="100%" stop-color="#8A5608" stop-opacity="0.22"/>'
        '  </linearGradient>'
        '  <linearGradient id="coSilverSweep" x1="0%" y1="100%" x2="100%" y2="0%">'
        '    <stop offset="0%" stop-color="#493055" stop-opacity="0.18"/>'
        '    <stop offset="45%" stop-color="#7B5591" stop-opacity="0.88"/>'
        '    <stop offset="74%" stop-color="#D7C0EA" stop-opacity="0.95"/>'
        '    <stop offset="100%" stop-color="#F2B544" stop-opacity="0.34"/>'
        '  </linearGradient>'
        '  <radialGradient id="coNodeGold" cx="50%" cy="50%" r="50%">'
        '    <stop offset="0%" stop-color="#FFF9E6" stop-opacity="1"/>'
        '    <stop offset="42%" stop-color="#F2B544" stop-opacity="0.85"/>'
        '    <stop offset="100%" stop-color="#F2B544" stop-opacity="0"/>'
        '  </radialGradient>'
        '  <radialGradient id="coNodeSilver" cx="50%" cy="50%" r="50%">'
        '    <stop offset="0%" stop-color="#FFFFFF" stop-opacity="1"/>'
        '    <stop offset="45%" stop-color="#CBB6DE" stop-opacity="0.82"/>'
        '    <stop offset="100%" stop-color="#CBB6DE" stop-opacity="0"/>'
        '  </radialGradient>'
        '  <filter id="coGlow" x="-25%" y="-25%" width="150%" height="150%">'
        '    <feGaussianBlur stdDeviation="2.0" result="blur"/>'
        '    <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>'
        '  </filter>'
        '</defs>'
    )

    # Rear halves sit strictly behind the stationary ring-free crystal artwork (z-index: 1)
    back_svg = (
        '<svg class="crystal-orbit-svg crystal-orbit-back" viewBox="0 0 1000 613" preserveAspectRatio="xMidYMid meet" aria-hidden="true">'
        f"{shared_defs}"
        f'{orbit_ring_group(1, 499, 308, 304, 154, -1.5, "Back", "top", "co")}'
        f'{orbit_ring_group(2, 499, 304, 278, 122, -34.0, "Back", "top", "co")}'
        f'{orbit_ring_group(3, 499, 304, 256, 180, -81.0, "Back", "bottom", "co")}'
        '</svg>'
    )

    front_defs = shared_defs.replace('id="co', 'id="cof').replace('url(#co', 'url(#cof')

    # Front halves pass cleanly in front of the central translucent purple crystal (z-index: 3)
    front_svg = (
        '<svg class="crystal-orbit-svg crystal-orbit-front" viewBox="0 0 1000 613" preserveAspectRatio="xMidYMid meet" aria-hidden="true">'
        f"{front_defs}"
        f'{orbit_ring_group(1, 499, 308, 304, 154, -1.5, "Front", "bottom", "cof")}'
        f'{orbit_ring_group(2, 499, 304, 278, 122, -34.0, "Front", "bottom", "cof")}'
        f'{orbit_ring_group(3, 499, 304, 256, 180, -81.0, "Front", "top", "cof")}'
        '</svg>'
    )

    if crystal_uri:
        artwork_el = (
            f'<img class="hero-crystal-img" src="{crystal_uri}" '
            'alt="3D translucent purple computational crystal surrounded by three rotating metallic orbital rings, server stacks, database cylinders, security shields, and floating glass network nodes" '
            'width="1100" height="674" loading="eager" decoding="sync" />'
        )
    else:
        artwork_el = '<div class="artwork-placeholder" role="img" aria-label="TraceGate computational crystal"></div>'

    return (
        '<div class="hero-visual-panel">'
        '<div class="hero-crystal-stage" id="heroFrame">'
        '  <div class="hero-crystal-float">'
        f"    {back_svg}"
        f"    {artwork_el}"
        f"    {front_svg}"
        "  </div>"
        "</div>"
        "</div>"
    )


def build_landing_page_html(context: dict[str, Any]) -> str:
    """Return the complete, self-contained HTML/CSS/JS for the redesigned TraceGate landing page."""
    policy = context.get("policy") or {}
    allowed_tools = policy.get("allowed_tools") or []
    playbook_classes = context.get("playbook_classes") or []

    scenario_count = int(context.get("scenario_count", 11))
    adapter_count = len(allowed_tools)
    playbook_count = len(playbook_classes) + 1  # registered failure classes + generic fallback
    mutations_count = 0

    logo_uri = _load_logo_uri()
    if logo_uri:
        brand_mark = f'<img class="brand-logo-img" src="{logo_uri}" alt="TraceGate logo" width="32" height="32" />'
    else:
        brand_mark = (
            '<span class="brand-logo-fallback" aria-hidden="true">'
            '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M4 12h4l3-7 4 14 3-7h2"/>'
            '</svg></span>'
        )

    hero_crystal_uri = _load_landing_image_uri("hero_crystal_3d")
    hero_cube_html = _build_hero_crystal_html(hero_crystal_uri)
    corr_img = _load_landing_image_uri("correlation_network")
    ev_img = _load_landing_image_uri("evidence_citations")
    det_img = _load_landing_image_uri("deterministic_engine")
    allow_img = _load_landing_image_uri("safety_allowlist")
    redact_img = _load_landing_image_uri("safety_redaction")
    human_img = _load_landing_image_uri("safety_human_gate")
    upload_img = _load_landing_image_uri("safety_upload_hardening")

    def img_tag(uri: str, alt: str, *, eager: bool = False, cls: str = "") -> str:
        decoding = "sync" if eager else "async"
        if uri:
            return (
                f'<img class="{_esc(cls)}" src="{uri}" alt="{_esc(alt)}" '
                f'width="1200" height="900" loading="eager" decoding="{decoding}" />'
            )
        return (
            f'<div class="artwork-placeholder" role="img" aria-label="{_esc(alt)}">'
            '<div class="placeholder-grid"></div>'
            '</div>'
        )

    tool_items = "".join(f'<span class="tool-item mono">{_esc(tool)}</span>' for tool in allowed_tools)

    stage_items_html = []
    for idx, st_item in enumerate(PIPELINE_STAGES):
        side = "left" if idx % 2 == 0 else "right"
        if idx == 0:
            node_badge_html = ""
        else:
            node_badge_html = (
                f'<div class="wf-zz-node" data-wf-node-idx="{idx}" aria-hidden="true">'
                f'  <span class="wf-node-num mono">{_esc(st_item["num"])}</span>'
                f'</div>'
            )
        stage_items_html.append(
            f'<div class="wf-zz-row wf-side-{side}" data-wf-index="{idx}">'
            f'  {node_badge_html}'
            f'  <article class="wf-node" data-wf-index="{idx}">'
            f'    <div class="wf-card">'
            f'      <div class="wf-card-head">'
            f'        <span class="wf-step-index mono">{_esc(st_item["num"])}</span>'
            f'        <div class="wf-id mono">{_esc(st_item["id"])}</div>'
            f'      </div>'
            f'      <h3 class="wf-title">{_esc(st_item["label"])}</h3>'
            f'      <p class="wf-desc">{_esc(st_item["desc"])}</p>'
            f'    </div>'
            f'  </article>'
            f'</div>'
        )
    workflow_nodes_html = "".join(stage_items_html)

    arrow_svg = (
        '<svg class="btn-arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>'
        '</svg>'
    )

    eyebrow_text = "EVIDENCE-GROUNDED INCIDENT INVESTIGATION"
    eyebrow_words_html = []
    char_idx = 0
    for w_i, word in enumerate(eyebrow_text.split(" ")):
        chars = []
        for ch in word:
            chars.append(f'<span class="eyebrow-char" style="--c:{char_idx};">{_esc(ch)}</span>')
            char_idx += 1
        if w_i > 0:
            eyebrow_words_html.append('<span class="eyebrow-space" aria-hidden="true"> </span>')
            char_idx += 1
        eyebrow_words_html.append(f'<span class="eyebrow-word" aria-hidden="true">{"".join(chars)}</span>')
    hero_eyebrow_html = "".join(eyebrow_words_html)


    assets_dir = Path(__file__).parent / "assets" / "landing"
    html_tpl = (assets_dir / "landing_template.html").read_text(encoding="utf-8").rstrip("\n") + "\n"
    css_text = (assets_dir / "landing_styles.css").read_text(encoding="utf-8").rstrip("\n")
    js_text = (assets_dir / "landing_script.js").read_text(encoding="utf-8").rstrip("\n")

    replacements = {
        "__TG_LANDING_CSS__": css_text,
        "__TG_LANDING_JS__": js_text,
        "__TG_ADAPTER_COUNT__": str(adapter_count),
        "__TG_ARROW_SVG__": arrow_svg,
        "__TG_BRAND_MARK__": brand_mark,
        "__TG_HERO_CUBE_HTML__": hero_cube_html,
        "__TG_HERO_EYEBROW_HTML__": hero_eyebrow_html,
        "__TG_MUTATIONS_COUNT__": str(mutations_count),
        "__TG_PLAYBOOK_COUNT__": str(playbook_count),
        "__TG_SCENARIO_COUNT__": str(scenario_count),
        "__TG_TOOL_ITEMS__": tool_items,
        "__TG_WORKFLOW_NODES_HTML__": workflow_nodes_html,
        "__TG_IMG_CORR__": img_tag(corr_img, "Interconnected optical cables in deep aubergine and marigold representing multi-source correlation", cls="feat-img"),
        "__TG_IMG_EV__": img_tag(ev_img, "Translucent frosted glass prisms linked by aubergine and marigold optical threads representing verified evidence citations", cls="feat-img"),
        "__TG_IMG_DET__": img_tag(det_img, "Precision geometric glass light rails in deep aubergine and marigold representing deterministic offline analysis and guarded Gemini fallback", cls="feat-img"),
        "__TG_IMG_ALLOW__": img_tag(allow_img, "Minimalist network gateway with aubergine and marigold indicator lines representing an immutable read-only tool allowlist", cls="artwork-img"),
        "__TG_IMG_REDACT__": img_tag(redact_img, "Steel and frosted-glass padlock on an aluminum keyboard representing secret redaction and prompt-injection isolation", cls="artwork-img"),
        "__TG_IMG_HUMAN__": img_tag(human_img, "Two software engineers reviewing system diagrams together representing mandatory human approval before changes", cls="artwork-img"),
        "__TG_IMG_UPLOAD__": img_tag(upload_img, "Modern enterprise server room cabinets with aubergine and ice-silver lighting representing hardened upload isolation", cls="artwork-img"),
    }
    rendered = html_tpl
    for token, value in replacements.items():
        rendered = rendered.replace(token, value)
    return rendered
