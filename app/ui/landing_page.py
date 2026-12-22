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

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>TraceGate — Evidence-Grounded Incident Investigation</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Playfair+Display:ital,wght@0,500;0,600;1,400;1,500;1,600&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap" rel="stylesheet" />
<style>
  :root {{
    /* 60 : 30 : 10 Brand System — Ice Silver / Deep Aubergine / Marigold */
    --bg: #E9EEF2;
    --surface: #F8F9FB;
    --surface-silver: #DFE6EC;
    --aubergine: #35213F;
    --aubergine-deep: #25172D;
    --aubergine-mid: #493055;
    --aubergine-soft: #EFEAF2;
    --marigold: #F2B544;
    --marigold-hover: #E0A332;
    --marigold-bright: #F2B544;
    --marigold-ink: #855006;
    --marigold-soft: #FDF3DF;
    --primary: var(--marigold);
    --primary-hover: var(--marigold-hover);
    --navy: var(--aubergine);
    --secondary: var(--aubergine-mid);
    --surface-blue: var(--aubergine-soft);
    --text: #35213F;
    --muted: #584462;
    --border: #C9D2DC;
    --border-strong: #AEBAC7;
    --success: #0F7A5A;
    --success-soft: #E6F5F0;
    --shadow-sm: 0 1px 2px rgba(37, 23, 45, 0.05), 0 4px 12px rgba(37, 23, 45, 0.04);
    --shadow-md: 0 10px 28px rgba(37, 23, 45, 0.09), 0 2px 6px rgba(37, 23, 45, 0.05);
    --shadow-lg: 0 24px 54px rgba(37, 23, 45, 0.14), 0 8px 20px rgba(53, 33, 63, 0.09);
    --radius-lg: 16px;
    --radius-md: 12px;
    --ease: cubic-bezier(0.22, 1, 0.36, 1);
    --font: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    --font-display: 'Plus Jakarta Sans', 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    --font-editorial: 'Playfair Display', Georgia, 'Times New Roman', serif;
    --mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
  }}

  /* Initial hairline Marigold page-load sweep */
  .page-loader {{
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 3px;
    z-index: 9999;
    pointer-events: none;
    background: linear-gradient(90deg, var(--aubergine) 0%, var(--marigold-bright) 55%, var(--marigold) 100%);
    transform-origin: left center;
    animation: pageLoadSweep 760ms var(--ease) forwards;
  }}

  *, *::before, *::after {{ box-sizing: border-box; }}

  html {{
    scroll-behavior: smooth;
    font-family: var(--font);
    background: var(--bg);
    color: var(--text);
    -webkit-font-smoothing: antialiased;
  }}

  body {{
    margin: 0;
    padding: 0;
    background: var(--bg);
    color: var(--text);
    overflow-x: hidden;
  }}

  .mono {{ font-family: var(--mono); }}

  .container {{
    width: min(1220px, calc(100% - 2.5rem));
    margin-inline: auto;
  }}

  /* Anchor offset so sticky navbar never hides section headings */
  #top, #product, #workflow, #safety {{
    scroll-margin-top: 84px;
  }}

  /* ---------- Sticky Navigation Bar (Deep Aubergine Anchor) ---------- */
  .nav-wrap {{
    position: sticky;
    top: 0;
    z-index: 100;
    background: rgba(53, 33, 63, 0.96);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border-bottom: 1px solid rgba(233, 238, 242, 0.1);
    transition: box-shadow 260ms var(--ease), background-color 260ms var(--ease);
    animation: fadeDown 500ms var(--ease) both;
  }}

  .nav-wrap.scrolled {{
    background: rgba(37, 23, 45, 0.98);
    box-shadow: 0 8px 28px rgba(24, 15, 29, 0.28);
  }}

  .nav {{
    display: flex;
    align-items: center;
    justify-content: flex-start;
    height: 70px;
    gap: 1.75rem;
  }}

  .brand {{
    display: inline-flex;
    align-items: center;
    gap: 0.65rem;
    text-decoration: none;
    color: var(--aubergine);
    font-weight: 800;
    font-size: 1.12rem;
    letter-spacing: -0.025em;
  }}

  .nav-wrap .brand {{
    color: #E9EEF2;
  }}

  .brand-logo-img {{
    width: 32px;
    height: 32px;
    border-radius: 8px;
    object-fit: cover;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
    border: 1px solid rgba(242, 181, 68, 0.38);
  }}

  .brand-logo-fallback {{
    width: 32px;
    height: 32px;
    border-radius: 8px;
    background: var(--aubergine);
    color: var(--marigold-bright);
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }}

  .nav-links {{
    display: flex;
    align-items: center;
    gap: 1.85rem;
    margin-left: auto;
    margin-right: 0.4rem;
  }}

  .nav-link {{
    position: relative;
    text-decoration: none;
    color: var(--muted);
    font-size: 0.92rem;
    font-weight: 500;
    padding: 0.3rem 0;
    transition: color 220ms ease;
    cursor: pointer;
  }}

  .nav-wrap .nav-link {{
    color: rgba(233, 238, 242, 0.84);
  }}

  .nav-link::after {{
    content: "";
    position: absolute;
    left: 0;
    bottom: -1px;
    width: 100%;
    height: 2px;
    background: var(--marigold);
    transform: scaleX(0);
    transform-origin: left center;
    transition: transform 260ms var(--ease);
  }}

  .nav-link:hover, .nav-link:focus-visible {{
    color: var(--marigold-ink);
    outline: none;
  }}

  .nav-wrap .nav-link:hover, .nav-wrap .nav-link:focus-visible {{
    color: var(--marigold);
    outline: none;
  }}

  .nav-link:hover::after, .nav-link:focus-visible::after {{
    transform: scaleX(1);
  }}

  .nav-actions {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-left: 0.25rem;
  }}

  .mobile-toggle {{
    display: none;
    width: 40px;
    height: 40px;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    background: rgba(255, 255, 255, 0.06);
    color: #F3F5F8;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }}

  .mobile-menu {{
    display: none;
    flex-direction: column;
    gap: 0.65rem;
    padding: 0.85rem 1.25rem 1.15rem;
    border-top: 1px solid rgba(233, 238, 242, 0.12);
    background: #25172D;
  }}

  .mobile-menu.open {{
    display: flex;
  }}

  /* ---------- Buttons ---------- */
  .btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    border-radius: 10px;
    font-family: var(--font);
    font-weight: 600;
    font-size: 0.92rem;
    padding: 0.72rem 1.25rem;
    cursor: pointer;
    text-decoration: none;
    border: 1px solid transparent;
    transition:
      transform 180ms var(--ease),
      background-color 200ms ease,
      border-color 200ms ease,
      box-shadow 220ms var(--ease),
      color 200ms ease;
    white-space: nowrap;
  }}

  .btn:focus-visible {{
    outline: 3px solid rgba(242, 181, 68, 0.55);
    outline-offset: 2px;
  }}

  .btn:active {{
    transform: translateY(0) scale(0.98);
  }}

  .btn-primary {{
    background: var(--marigold);
    color: var(--aubergine);
    border-color: var(--marigold-hover);
    box-shadow: 0 6px 18px rgba(242, 181, 68, 0.24);
  }}

  .btn-primary:hover {{
    background: var(--marigold-hover);
    border-color: var(--marigold-hover);
    color: var(--aubergine-deep);
    transform: translateY(-2px);
    box-shadow: 0 10px 24px rgba(242, 181, 68, 0.34);
  }}

  .btn-secondary {{
    background: var(--surface);
    color: var(--aubergine);
    border-color: var(--border-strong);
    box-shadow: var(--shadow-sm);
  }}

  .btn-secondary:hover {{
    border-color: var(--aubergine);
    background: var(--aubergine-soft);
    transform: translateY(-2px);
    box-shadow: var(--shadow-md);
  }}

  .btn-sm {{
    padding: 0.56rem 1rem;
    font-size: 0.86rem;
    border-radius: 9px;
  }}

  .btn-arrow {{
    transition: transform 220ms var(--ease);
  }}

  .btn:hover .btn-arrow {{
    transform: translateX(3px);
  }}

  /* ---------- Clean Typographic Labels & Metadata (No Pills/Ovals) ---------- */
  .eyebrow {{
    display: inline-block;
    font-family: var(--font-display);
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--marigold-ink);
  }}

  .cta-eyebrow {{
    color: var(--marigold-bright);
  }}

  .meta-item {{
    display: inline-block;
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--aubergine);
    line-height: 1.4;
    padding-right: 0.95rem;
    border-right: 1px solid var(--border-strong);
  }}

  .meta-item:last-child {{
    padding-right: 0;
    border-right: none;
  }}

  .safety-label {{
    display: inline-block;
    font-size: 0.82rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    color: var(--success);
    border-left: 3px solid var(--success);
    padding-left: 0.65rem;
  }}

  .tool-item {{
    display: inline-block;
    font-size: 0.86rem;
    font-weight: 500;
    color: var(--aubergine);
    line-height: 1.5;
    padding-bottom: 0.1rem;
    border-bottom: 1px solid var(--border-strong);
  }}

  /* ---------- Hero Section ---------- */
  .hero {{
    position: relative;
    padding: 4.1rem 0 3.75rem;
    background:
      radial-gradient(circle at 82% 30%, rgba(242, 181, 68, 0.10) 0%, rgba(233, 238, 242, 0) 44%),
      radial-gradient(circle at 22% 18%, rgba(53, 33, 63, 0.055) 0%, rgba(233, 238, 242, 0) 52%),
      linear-gradient(180deg, #F3F6F9 0%, var(--bg) 100%);
    overflow: hidden;
  }}

  .hero-grid-bg {{
    position: absolute;
    inset: 0;
    background-image:
      linear-gradient(to right, rgba(53, 33, 63, 0.05) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(53, 33, 63, 0.05) 1px, transparent 1px);
    background-size: 56px 56px;
    mask-image: radial-gradient(ellipse 75% 75% at 50% 35%, #000 20%, transparent 78%);
    -webkit-mask-image: radial-gradient(ellipse 75% 75% at 50% 35%, #000 20%, transparent 78%);
    pointer-events: none;
  }}

  .hero-inner {{
    position: relative;
    display: grid;
    grid-template-columns: 1.05fr 0.95fr;
    align-items: center;
    gap: 3.5rem;
    padding-left: 2.6rem;
  }}

  /* UNBOT-inspired vertical hairline rail, single luminous Marigold node & EXPLORE anchor */
  .hero-rail {{
    position: absolute;
    left: 0.25rem;
    top: 0.35rem;
    bottom: 0.35rem;
    width: 18px;
    display: flex;
    flex-direction: column;
    align-items: center;
    pointer-events: none;
  }}

  .hero-rail-line {{
    position: relative;
    width: 1px;
    flex: 1 1 auto;
    background: linear-gradient(180deg, rgba(53, 33, 63, 0) 0%, rgba(53, 33, 63, 0.26) 14%, rgba(53, 33, 63, 0.16) 82%, rgba(53, 33, 63, 0) 100%);
  }}

  .hero-rail-node {{
    position: absolute;
    top: 17%;
    left: 50%;
    width: 7px;
    height: 7px;
    margin-left: -3.5px;
    border-radius: 50%;
    background: var(--marigold);
    box-shadow: 0 0 0 4px rgba(242, 181, 68, 0.22), 0 0 12px rgba(242, 181, 68, 0.55);
  }}

  .hero-rail-explore {{
    pointer-events: auto;
    margin-top: 0.85rem;
    writing-mode: vertical-rl;
    transform: rotate(180deg);
    font-size: 0.66rem;
    font-weight: 600;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--muted);
    text-decoration: none;
    transition: color 200ms ease;
  }}

  .hero-rail-explore:hover,
  .hero-rail-explore:focus-visible {{
    color: var(--marigold-ink);
    outline: none;
  }}

  .hero-eyebrow {{
    display: inline-block;
    line-height: 1.35;
  }}

  .eyebrow-word {{
    display: inline-block;
    overflow: hidden;
    vertical-align: bottom;
    white-space: nowrap;
    padding-bottom: 0.06em;
  }}

  .eyebrow-space {{
    display: inline-block;
    width: 0.36em;
  }}

  .eyebrow-char {{
    display: inline-block;
    opacity: 0;
    transform: translateY(115%);
    animation: eyebrowCharRise 440ms var(--ease) forwards;
    animation-delay: calc(80ms + var(--c) * 24ms);
    will-change: transform, opacity;
  }}

  .hero-title {{
    font-family: var(--font-editorial);
    font-style: italic;
    font-size: clamp(2.35rem, 3.8vw, 3.55rem);
    font-weight: 500;
    line-height: 1.12;
    letter-spacing: -0.015em;
    color: var(--aubergine-deep);
    margin: 0.9rem 0 1.25rem;
  }}

  .hero-word {{
    display: inline-block;
    opacity: 0;
    transform: translateY(18px);
    animation: wordRise 620ms var(--ease) forwards;
    animation-delay: calc(160ms + var(--w) * 70ms);
  }}

  .hero-title-accent {{
    color: var(--aubergine-mid);
  }}

  .hero-copy {{
    font-family: var(--font);
    font-style: normal;
    font-size: 1.02rem;
    font-weight: 400;
    line-height: 1.7;
    color: #4A3D52;
    max-width: 50ch;
    margin: 0 0 1.95rem;
    animation: fadeUp 600ms var(--ease) 540ms both;
  }}

  .hero-ctas {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.9rem;
    animation: fadeUp 600ms var(--ease) 680ms both;
  }}

  .hero-visual {{
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    animation: heroImgEnter 850ms var(--ease) 260ms both;
  }}

  /* Borderless open stage hosting the stationary 3D purple crystal PNG + 3 independently rotating orbital rings */
  .hero-visual-panel {{
    position: relative;
    width: 100%;
    max-width: 580px;
    padding: 0;
    background: transparent;
    border: none;
    border-radius: 0;
    box-shadow: none;
    overflow: visible;
  }}

  .hero-crystal-stage {{
    position: relative;
    width: 100%;
    aspect-ratio: 1000 / 613;
    background: transparent;
    border: none;
    box-shadow: none;
    transform: translate3d(0, var(--hero-parallax, 0px), 0);
    will-change: transform;
  }}

  /* Gentle continuous GPU levitation moving the entire crystal + orbital ring assembly together */
  .hero-crystal-float {{
    position: relative;
    width: 100%;
    height: 100%;
    animation: crystalFloat 6.2s ease-in-out infinite;
    will-change: transform;
  }}

  /* Layer 1: completely stationary transparent PNG (crystal, servers, databases, shields, nodes) */
  .hero-crystal-img {{
    position: relative;
    z-index: 2;
    display: block;
    width: 100%;
    height: 100%;
    object-fit: contain;
    background: transparent;
    border: none;
    box-shadow: none;
    pointer-events: none;
    user-select: none;
  }}

  /* Layers 2–4: back/front split SVGs so orbital rings pass behind and in front of the central crystal */
  .crystal-orbit-svg {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    overflow: visible;
    pointer-events: none;
  }}

  .crystal-orbit-back {{ z-index: 1; }}
  .crystal-orbit-front {{ z-index: 3; }}

  .crystal-orbit-rot {{
    transform-box: fill-box;
    transform-origin: center center;
    will-change: transform;
  }}

  /* Independent continuous linear rotations: Orbit 1 (18s CW), Orbit 2 (26s CCW), Orbit 3 (34s CW) */
  .crystal-orbit-1 {{ animation: crystalOrbitCW 18s linear infinite; }}
  .crystal-orbit-2 {{ animation: crystalOrbitCCW 26s linear infinite; }}
  .crystal-orbit-3 {{ animation: crystalOrbitCW 34s linear infinite; }}

  .hero-cube-aura {{
    position: absolute;
    width: 320px;
    height: 320px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(242, 181, 68, 0.28) 0%, rgba(53, 33, 63, 0.14) 48%, transparent 72%);
    filter: blur(22px);
    pointer-events: none;
    animation: hcAuraPulse 6.4s ease-in-out infinite;
  }}

  .hero-cube-float {{
    position: relative;
    width: 0;
    height: 0;
    transform-style: preserve-3d;
    animation: hcMainFloat 6.4s ease-in-out infinite;
  }}

  .hero-cube-rot {{
    position: relative;
    width: 0;
    height: 0;
    transform-style: preserve-3d;
    transform: rotateX(-24deg) rotateY(36deg) rotateZ(-2deg);
    animation: hcMainOrbit 13s ease-in-out infinite;
    transition: transform 420ms var(--ease);
  }}

  .hero-visual:hover .hero-cube-rot {{
    animation-play-state: paused;
  }}

  .hc-core-light {{
    position: absolute;
    width: 146px;
    height: 146px;
    margin-left: -73px;
    margin-top: -73px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(242, 181, 68, 0.92) 0%, rgba(224, 163, 50, 0.64) 45%, transparent 76%);
    filter: blur(13px);
    transform: translateZ(0px);
    pointer-events: none;
  }}

  .hc-block,
  .hc-sat,
  .hc-sat-wrap,
  .hc-sat-bob {{
    position: absolute;
    width: 0;
    height: 0;
    transform-style: preserve-3d;
  }}

  .hc-sat-bob {{
    animation: hcMiniFloat 5.6s ease-in-out infinite;
  }}

  .hc-face {{
    position: absolute;
    width: var(--s);
    height: var(--s);
    margin-left: calc(var(--s) * -0.5);
    margin-top: calc(var(--s) * -0.5);
    border-radius: 5px;
    backface-visibility: hidden;
    box-sizing: border-box;
    border: 1px solid rgba(255, 255, 255, 0.22);
  }}

  .hc-sat .hc-face {{
    border-radius: 3px;
    border-color: rgba(255, 255, 255, 0.32);
  }}

  /* Variant: glossy Deep Aubergine / Plum */
  .hc-blue .hc-top    {{ background: linear-gradient(135deg, #8F6F9E 0%, #493055 100%); }}
  .hc-blue .hc-front  {{ background: linear-gradient(160deg, #493055 0%, #35213F 100%); }}
  .hc-blue .hc-right  {{ background: linear-gradient(160deg, #35213F 0%, #25172D 100%); }}
  .hc-blue .hc-left   {{ background: linear-gradient(160deg, #5C3D6B 0%, #35213F 100%); }}
  .hc-blue .hc-back   {{ background: linear-gradient(160deg, #25172D 0%, #180F1D 100%); }}
  .hc-blue .hc-bottom {{ background: linear-gradient(160deg, #180F1D 0%, #35213F 100%); }}

  /* Variant: brushed Ice Silver */
  .hc-silver .hc-top    {{ background: linear-gradient(135deg, #FFFFFF 0%, #DFE6EC 100%); border-color: rgba(255, 255, 255, 0.85); }}
  .hc-silver .hc-front  {{ background: linear-gradient(160deg, #E9EEF2 0%, #C2CBD5 100%); border-color: rgba(255, 255, 255, 0.58); }}
  .hc-silver .hc-right  {{ background: linear-gradient(160deg, #8F8396 0%, #493055 100%); }}
  .hc-silver .hc-left   {{ background: linear-gradient(160deg, #D8DFE6 0%, #968B9E 100%); }}
  .hc-silver .hc-back   {{ background: linear-gradient(160deg, #584462 0%, #25172D 100%); }}
  .hc-silver .hc-bottom {{ background: linear-gradient(160deg, #35213F 0%, #6C5D74 100%); }}

  /* Variant: Obsidian Deep Aubergine */
  .hc-navy .hc-top    {{ background: linear-gradient(135deg, #6A497A 0%, #35213F 100%); }}
  .hc-navy .hc-front  {{ background: linear-gradient(160deg, #35213F 0%, #25172D 100%); }}
  .hc-navy .hc-right  {{ background: linear-gradient(160deg, #25172D 0%, #180F1D 100%); }}
  .hc-navy .hc-left   {{ background: linear-gradient(160deg, #493055 0%, #25172D 100%); }}
  .hc-navy .hc-back   {{ background: linear-gradient(160deg, #1E1325 0%, #120B17 100%); }}
  .hc-navy .hc-bottom {{ background: linear-gradient(160deg, #180F1D 0%, #35213F 100%); }}

  /* Variant: Marigold micro-circuit glowing Aubergine panels */
  .hc-circuit .hc-face {{
    border-color: rgba(242, 181, 68, 0.48);
    box-shadow: inset 0 0 12px rgba(242, 181, 68, 0.22);
  }}
  .hc-circuit .hc-top {{
    background:
      radial-gradient(rgba(253, 224, 152, 0.9) 1px, transparent 1px) 0 0 / 8px 8px,
      linear-gradient(135deg, #6F4780 0%, #35213F 100%);
  }}
  .hc-circuit .hc-front {{
    background:
      radial-gradient(rgba(242, 181, 68, 0.78) 1px, transparent 1px) 2px 2px / 7px 7px,
      linear-gradient(160deg, #493055 0%, #25172D 100%);
  }}
  .hc-circuit .hc-right {{
    background:
      radial-gradient(rgba(242, 181, 68, 0.65) 1px, transparent 1px) 1px 1px / 8px 8px,
      linear-gradient(160deg, #35213F 0%, #180F1D 100%);
  }}
  .hc-circuit .hc-left {{
    background:
      radial-gradient(rgba(242, 181, 68, 0.72) 1px, transparent 1px) 0 0 / 8px 8px,
      linear-gradient(160deg, #543762 0%, #25172D 100%);
  }}
  .hc-circuit .hc-back {{
    background: linear-gradient(160deg, #25172D 0%, #180F1D 100%);
  }}
  .hc-circuit .hc-bottom {{
    background: linear-gradient(160deg, #180F1D 0%, #3E2849 100%);
  }}

  /* Glowing Marigold center core */
  .hc-glow .hc-face {{
    background: linear-gradient(135deg, #FDE3A7 0%, #F2B544 55%, #E0A332 100%);
    border-color: rgba(254, 243, 199, 0.85);
    box-shadow: 0 0 24px rgba(242, 181, 68, 0.72);
  }}

  .hero-cube-shadow {{
    position: absolute;
    bottom: 22px;
    width: 240px;
    height: 28px;
    border-radius: 50%;
    background: radial-gradient(ellipse at center, rgba(53, 33, 63, 0.28) 0%, rgba(242, 181, 68, 0.14) 48%, transparent 72%);
    filter: blur(8px);
    pointer-events: none;
    animation: hcShadowPulse 6.4s ease-in-out infinite;
  }}

  .artwork-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center;
    display: block;
    transition: transform 640ms var(--ease);
  }}

  .artwork-frame:hover .artwork-img,
  .hero-visual:hover .artwork-img {{
    transform: scale(1.03);
  }}

  .artwork-placeholder {{
    width: 100%;
    height: 100%;
    background: linear-gradient(135deg, var(--aubergine-soft), #E4E8EE);
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  .placeholder-grid {{
    width: 72%;
    height: 72%;
    border-radius: 12px;
    background-image:
      linear-gradient(to right, rgba(45, 22, 54, 0.12) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(45, 22, 54, 0.12) 1px, transparent 1px);
    background-size: 28px 28px;
  }}

  /* ---------- Metrics Strip ---------- */
  .metrics-section {{
    padding: 1.5rem 0 3.25rem;
  }}

  .metrics-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    align-items: stretch;
    gap: 1.15rem;
  }}

  .metric-card {{
    position: relative;
    display: flex;
    flex-direction: column;
    height: 100%;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.25rem 1.3rem 1.15rem;
    box-shadow: var(--shadow-sm);
    opacity: 0;
    transform: translateY(10px);
    transition:
      opacity 460ms var(--ease),
      transform 460ms var(--ease),
      border-color 220ms ease,
      box-shadow 220ms ease;
  }}

  .metric-card::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 16px;
    right: 16px;
    height: 2px;
    border-radius: 0 0 2px 2px;
    background: linear-gradient(90deg, var(--aubergine) 0%, var(--marigold) 100%);
    opacity: 0;
    transition: opacity 220ms ease;
    pointer-events: none;
  }}

  .metric-card:hover::before {{
    opacity: 1;
  }}

  .metric-card::after {{
    content: "";
    position: absolute;
    right: 12px;
    bottom: 12px;
    width: 9px;
    height: 9px;
    border-right: 1.5px solid rgba(53, 33, 63, 0.14);
    border-bottom: 1.5px solid rgba(53, 33, 63, 0.14);
    pointer-events: none;
    transition: border-color 220ms ease;
  }}

  .metric-card:hover::after {{
    border-color: var(--marigold);
  }}

  .metric-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    margin-bottom: 0.95rem;
  }}

  .metric-index {{
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--muted);
  }}

  .metric-card.visible {{
    opacity: 1;
    transform: translateY(0);
  }}

  .metric-card:hover {{
    transform: translateY(-3px);
    border-color: rgba(242, 181, 68, 0.65);
    box-shadow: var(--shadow-md);
  }}

  /* ---------- Deterministic Signal Classification Funnel (UNBOT frame_08 motif) ---------- */
  .funnel-section {{
    padding: 0 0 4.25rem;
    background: var(--bg);
  }}

  .funnel-card {{
    position: relative;
    border-radius: 20px;
    padding: 3.1rem 3rem 2.75rem;
    background:
      radial-gradient(ellipse 74% 46% at 50% 0%, rgba(242, 181, 68, 0.18) 0%, rgba(73, 48, 85, 0.34) 44%, transparent 74%),
      linear-gradient(175deg, #35213F 0%, #25172D 100%);
    color: #E9EEF2;
    border: 1px solid rgba(242, 181, 68, 0.24);
    box-shadow: var(--shadow-lg);
    overflow: hidden;
  }}

  .funnel-card::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 12%;
    right: 12%;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(242, 181, 68, 0.65), transparent);
    pointer-events: none;
  }}

  .funnel-head {{
    text-align: center;
    max-width: 62ch;
    margin: 0 auto 2.5rem;
  }}

  .funnel-title {{
    font-family: var(--font-editorial);
    font-style: italic;
    font-size: clamp(1.85rem, 2.9vw, 2.5rem);
    font-weight: 500;
    letter-spacing: -0.012em;
    line-height: 1.16;
    color: #E9EEF2;
    margin: 0.6rem 0 0.55rem;
  }}

  .funnel-sub {{
    font-size: 0.96rem;
    line-height: 1.6;
    color: rgba(233, 238, 242, 0.8);
    margin: 0;
  }}

  .funnel-grid {{
    display: grid;
    grid-template-columns: 1.02fr 0.98fr;
    align-items: center;
    gap: 3rem;
  }}

  .funnel-copy-title {{
    font-size: 1.18rem;
    font-weight: 700;
    color: #E9EEF2;
    margin: 0 0 0.65rem;
    letter-spacing: -0.015em;
  }}

  .funnel-copy-desc {{
    font-size: 0.92rem;
    line-height: 1.62;
    color: rgba(233, 238, 242, 0.78);
    margin: 0 0 1.45rem;
  }}

  .funnel-copy-desc code {{
    font-family: var(--mono);
    font-size: 0.84em;
    color: var(--marigold);
    background: rgba(233, 238, 242, 0.08);
    border: 1px solid rgba(233, 238, 242, 0.14);
    border-radius: 4px;
    padding: 0.06rem 0.34rem;
  }}

  .funnel-outcomes {{
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }}

  .funnel-outcome {{
    display: grid;
    grid-template-columns: 10px 1fr;
    gap: 0.85rem;
    align-items: start;
    padding: 0.75rem 0.95rem;
    border-radius: 10px;
    border: 1px solid rgba(233, 238, 242, 0.12);
    background: rgba(233, 238, 242, 0.04);
  }}

  .funnel-swatch {{
    width: 10px;
    height: 10px;
    margin-top: 0.32rem;
    border-radius: 2px;
  }}

  .funnel-swatch-confirmed {{ background: #F2B544; }}
  .funnel-swatch-false {{ background: #E9EEF2; }}
  .funnel-swatch-review {{ background: #B9A3C4; }}

  .funnel-outcome-code {{
    font-family: var(--mono);
    font-size: 0.82rem;
    font-weight: 600;
    color: #E9EEF2;
  }}

  .funnel-outcome-desc {{
    display: block;
    font-size: 0.82rem;
    line-height: 1.48;
    color: rgba(233, 238, 242, 0.74);
    margin-top: 0.18rem;
  }}

  .funnel-disclaimer {{
    margin-top: 1.25rem;
    padding-top: 0.95rem;
    border-top: 1px solid rgba(233, 238, 242, 0.12);
    font-size: 0.8rem;
    line-height: 1.5;
    color: rgba(233, 238, 242, 0.68);
  }}

  .funnel-stage {{
    position: relative;
    background: rgba(24, 15, 29, 0.42);
    border: 1px solid rgba(233, 238, 242, 0.12);
    border-radius: 16px;
    padding: 0.85rem 0.95rem 0.95rem;
  }}

  .funnel-canvas {{
    display: block;
    width: 100%;
    height: 310px;
  }}

  .funnel-bins {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.45rem;
    margin-top: 0.5rem;
  }}

  .funnel-bin-label {{
    text-align: center;
    font-family: var(--mono);
    font-size: 0.68rem;
    line-height: 1.25;
    color: rgba(233, 238, 242, 0.86);
    padding: 0.35rem 0.25rem;
    border-top: 2px solid rgba(233, 238, 242, 0.2);
    word-break: break-word;
  }}

  .funnel-bin-confirmed {{ border-top-color: #F2B544; color: #F2B544; }}
  .funnel-bin-false {{ border-top-color: #E9EEF2; }}
  .funnel-bin-review {{ border-top-color: #B9A3C4; color: #DACBE2; }}

  .metric-icon {{
    width: 36px;
    height: 36px;
    border-radius: 9px;
    background: var(--aubergine-soft);
    color: var(--aubergine);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}

  .metric-stat-row {{
    display: flex;
    align-items: baseline;
    gap: 0.65rem;
    margin-bottom: 0.85rem;
  }}

  .metric-val {{
    font-family: var(--font-display);
    font-size: 2.15rem;
    font-weight: 700;
    line-height: 1;
    letter-spacing: -0.03em;
    color: var(--aubergine-deep);
    font-variant-numeric: tabular-nums;
    flex-shrink: 0;
  }}

  .metric-label {{
    font-family: var(--font-display);
    font-size: 0.92rem;
    font-weight: 600;
    color: var(--aubergine);
    line-height: 1.25;
  }}

  .metric-note {{
    margin-top: auto;
    padding-top: 0.72rem;
    border-top: 1px solid var(--border);
    font-size: 0.79rem;
    line-height: 1.45;
    color: var(--muted);
  }}

  /* ---------- Scroll-Driven Orbital Feature Story ("#product") ---------- */
  .story-section {{
    position: relative;
    height: 810vh;
    background: var(--surface);
    border-top: 1px solid var(--border);
    border-bottom: 1px solid var(--border);
  }}

  .story-sticky-viewport {{
    position: sticky;
    top: 70px;
    height: calc(100vh - 70px);
    min-height: 580px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}

  .story-bg {{
    position: absolute;
    inset: 0;
    background:
      radial-gradient(circle at 50% 62%, rgba(239, 234, 242, 0.85) 0%, rgba(248, 249, 251, 0) 64%),
      linear-gradient(180deg, #F8F9FB 0%, #E9EEF2 100%);
    pointer-events: none;
    z-index: 0;
  }}

  .story-shell {{
    position: relative;
    z-index: 1;
    flex: 1 1 auto;
    display: flex;
    flex-direction: column;
    padding-top: 1.35rem;
    padding-bottom: 1.15rem;
  }}

  .story-head {{
    position: relative;
    z-index: 3;
    text-align: center;
    flex: 0 0 auto;
    margin-bottom: 0.45rem;
  }}

  .section-title {{
    font-family: var(--font-editorial);
    font-style: italic;
    font-size: clamp(1.95rem, 3.2vw, 2.8rem);
    font-weight: 500;
    letter-spacing: -0.014em;
    line-height: 1.16;
    color: var(--aubergine-deep);
    margin: 0.65rem 0 0.5rem;
  }}

  .section-sub {{
    font-size: 1.02rem;
    line-height: 1.6;
    color: var(--muted);
    max-width: 60ch;
    margin: 0 auto;
  }}

  .story-stage {{
    position: relative;
    flex: 1 1 auto;
    width: 100%;
    min-height: 410px;
  }}

  .feat-slide {{
    position: absolute;
    inset: 0;
    z-index: 1;
    will-change: transform, opacity;
    pointer-events: none;
  }}

  .feat-slide.is-active {{
    pointer-events: auto;
  }}

  /* Text container: display:contents on desktop so only .feat-kicker orbits while .feat-body stays fixed/horizontal */
  .feat-text-col {{
    display: contents;
  }}

  /* Only the numbered subheading revolves along the outer circular guide */
  .feat-kicker {{
    position: absolute;
    top: 0;
    left: 0;
    z-index: 4;
    font-size: 0.8rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--marigold-ink);
    white-space: nowrap;
    line-height: 1.25;
    margin: 0;
    pointer-events: none;
    will-change: transform, opacity;
  }}

  /* Heading + paragraph + meta never orbit or rotate; revealed strictly beneath the settled subheading */
  .feat-body {{
    position: absolute;
    top: 0;
    left: 0;
    z-index: 3;
    width: min(500px, 45%);
    background: rgba(248, 249, 251, 0.96);
    border: 1px solid var(--border);
    border-left: 3px solid var(--marigold);
    border-radius: 14px;
    padding: 1.25rem 1.45rem;
    box-shadow: 0 14px 34px rgba(30, 14, 36, 0.08), 0 2px 8px rgba(45, 22, 54, 0.06);
    visibility: hidden;
    opacity: 0;
    will-change: transform, opacity;
  }}

  .story-h3 {{
    font-family: var(--font-display);
    font-size: clamp(1.28rem, 1.85vw, 1.68rem);
    font-weight: 600;
    letter-spacing: -0.02em;
    line-height: 1.24;
    color: var(--aubergine-deep);
    margin: 0 0 0.55rem;
  }}

  .story-desc {{
    font-size: 0.95rem;
    line-height: 1.56;
    color: var(--muted);
    margin: 0 0 0.8rem;
    max-width: 52ch;
  }}

  .story-meta {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem 0.85rem;
    margin-top: 0.1rem;
  }}

  /* Single continuous image + subtle outer circular orbital guide */
  .feat-media-layer {{
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
  }}

  .feat-orbit-guide {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    overflow: visible;
    pointer-events: none;
    will-change: opacity;
  }}

  .feat-orbit-halo {{
    fill: none;
    stroke: rgba(53, 33, 63, 0.09);
    stroke-width: 1;
  }}

  .feat-orbit-circle {{
    fill: none;
    stroke: rgba(53, 33, 63, 0.24);
    stroke-width: 1.3;
    stroke-dasharray: 5 7;
  }}

  .feat-orbit-progress {{
    fill: none;
    stroke: var(--marigold);
    stroke-width: 2;
    stroke-linecap: round;
    opacity: 0.88;
  }}

  .feat-img-box {{
    position: absolute;
    top: 0;
    left: 0;
    overflow: hidden;
    background: var(--aubergine-soft);
    border: 1px solid rgba(45, 22, 54, 0.18);
    box-shadow: 0 22px 48px rgba(30, 14, 36, 0.16), 0 6px 18px rgba(45, 22, 54, 0.1);
    will-change: transform, width, height, border-radius;
    pointer-events: auto;
  }}

  .feat-img-box::after {{
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(145deg, rgba(255, 255, 255, 0.12) 0%, rgba(30, 14, 36, 0.05) 100%);
    pointer-events: none;
  }}

  .feat-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center;
    display: block;
  }}

  /* ---------- 12-Stage Sequential Zigzag Hand-Drawn Workflow ("#workflow") ---------- */
  .workflow-section {{
    position: relative;
    padding: 4.5rem 0 5.5rem;
    background: var(--bg);
  }}

  .section-head-center {{
    text-align: center;
    margin-bottom: 3rem;
  }}

  .wf-zigzag-wrap {{
    position: relative;
    max-width: 1040px;
    margin-inline: auto;
    padding: 0.75rem 0 1.25rem;
  }}

  .wf-drawing-overlay {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 3;
    overflow: visible;
  }}

  .wf-pen-path {{
    fill: none;
    stroke: #35213F;
    stroke-width: 1.9;
    stroke-linecap: round;
    stroke-linejoin: round;
    visibility: hidden;
    will-change: stroke-dashoffset;
  }}

  .wf-pen-node {{
    stroke-width: 1.8;
  }}

  .wf-pen-outline {{
    stroke-width: 1.8;
  }}

  .wf-pen-conn {{
    stroke-width: 1.75;
  }}

  .wf-zigzag {{
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    gap: 2.35rem;
  }}

  .wf-zz-row {{
    position: relative;
    display: flex;
    align-items: stretch;
  }}

  .wf-side-left {{
    justify-content: flex-start;
  }}

  .wf-side-right {{
    justify-content: flex-end;
  }}

  .wf-zz-node {{
    position: absolute;
    top: 22px;
    width: 44px;
    height: 44px;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 4;
    pointer-events: none;
  }}

  .wf-side-right .wf-zz-node {{
    left: calc(59% - 68px);
  }}

  .wf-side-left .wf-zz-node {{
    left: calc(41% + 24px);
  }}

  .wf-node-num {{
    font-size: 0.8rem;
    font-weight: 800;
    letter-spacing: 0.03em;
    color: var(--navy);
    line-height: 1;
    visibility: hidden;
    opacity: 0;
  }}

  .wf-node {{
    position: relative;
    width: 41%;
  }}

  /* Completely invisible initially: revealed strictly after each box's SVG outline completes */
  .wf-card {{
    background: var(--surface);
    border: 1px solid transparent;
    border-radius: var(--radius-md);
    padding: 1.05rem 1.2rem;
    box-shadow: var(--shadow-sm);
    visibility: hidden;
    opacity: 0;
    pointer-events: none;
    clip-path: inset(0 100% 0 0);
    will-change: clip-path, opacity;
  }}

  .wf-side-right .wf-card {{
    clip-path: inset(0 0 0 100%);
  }}

  .wf-card.is-revealed {{
    pointer-events: auto;
  }}

  .wf-card-head {{
    display: flex;
    align-items: baseline;
    gap: 0.6rem;
    margin-bottom: 0.35rem;
  }}

  .wf-step-index {{
    display: inline-block;
    font-size: 0.8rem;
    font-weight: 800;
    letter-spacing: 0.04em;
    color: var(--marigold-ink);
  }}

  .wf-id {{
    font-size: 0.72rem;
    color: var(--aubergine-mid);
  }}

  .wf-title {{
    font-size: 0.98rem;
    font-weight: 700;
    color: var(--navy);
    margin: 0 0 0.35rem;
  }}

  .wf-desc {{
    font-size: 0.85rem;
    line-height: 1.52;
    color: var(--muted);
    margin: 0;
  }}

  /* ---------- Safety Guarantees Editorial Section ("#safety") ---------- */
  .safety-section {{
    padding: 5.5rem 0;
    background: var(--surface);
    border-top: 1px solid var(--border);
    border-bottom: 1px solid var(--border);
    overflow-x: clip;
  }}

  .safety-stack {{
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 6.25rem;
  }}

  .safety-row {{
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: 1fr 1fr;
    align-items: center;
    gap: 3.5rem;
    opacity: 0;
    transform: translate3d(-64px, 10px, 0);
    transition: opacity 680ms var(--ease), transform 680ms var(--ease);
  }}

  .safety-row.flip {{
    transform: translate3d(64px, 10px, 0);
  }}

  .safety-row.in-view {{
    opacity: 1;
    transform: translate3d(0, 0, 0);
  }}

  .safety-copy {{
    position: relative;
    overflow: hidden;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.7rem 1.9rem;
    box-shadow: var(--shadow-sm);
    transition: border-color 240ms ease, box-shadow 260ms var(--ease);
  }}

  .safety-copy::before {{
    content: "";
    position: absolute;
    inset: 0;
    background: radial-gradient(360px circle at var(--mx, 50%) var(--my, 12%), rgba(242, 181, 68, 0.16), rgba(53, 33, 63, 0.04) 48%, transparent 74%);
    opacity: 0;
    pointer-events: none;
    transition: opacity 280ms ease;
    z-index: 0;
  }}

  .safety-copy.is-lit {{
    border-color: rgba(242, 181, 68, 0.55);
    box-shadow: var(--shadow-md);
  }}

  .safety-copy.is-lit::before {{
    opacity: 1;
  }}

  .safety-copy::after {{
    content: "";
    position: absolute;
    right: 14px;
    top: 14px;
    width: 12px;
    height: 12px;
    border-top: 1.5px solid rgba(53, 33, 63, 0.18);
    border-right: 1.5px solid rgba(53, 33, 63, 0.18);
    pointer-events: none;
    z-index: 1;
  }}

  .safety-copy > * {{
    position: relative;
    z-index: 1;
  }}

  .safety-head-meta {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
  }}

  .safety-index {{
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--muted);
  }}

  .safety-row.flip .safety-media {{
    order: 2;
  }}

  .safety-row.flip .safety-copy {{
    order: 1;
  }}

  .safety-media {{
    perspective: 1200px;
  }}

  .artwork-frame {{
    aspect-ratio: 4 / 3;
    border-radius: var(--radius-lg);
    overflow: hidden;
    background: var(--surface-blue);
    border: 1px solid var(--border);
    box-shadow: var(--shadow-lg);
    will-change: transform;
    transition: transform 480ms var(--ease), box-shadow 420ms var(--ease), border-color 300ms ease;
  }}

  .artwork-frame.tilt-left {{ transform: rotateY(-8deg) rotateZ(-1.5deg); }}
  .artwork-frame.tilt-right {{ transform: rotateY(8deg) rotateZ(1.5deg); }}
  .safety-row.in-view .artwork-frame.tilt-left,
  .safety-row.in-view .artwork-frame.tilt-right {{
    transform: rotateY(0deg) rotateZ(0deg);
  }}

  .artwork-frame:hover {{
    border-color: var(--marigold);
    box-shadow: 0 24px 54px rgba(30, 14, 36, 0.16), 0 8px 22px rgba(229, 155, 27, 0.14);
    transform: translateY(-4px) scale(1.015) !important;
  }}

  .safety-tools {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.48rem 1.2rem;
    margin-top: 1.15rem;
  }}

  /* ---------- Final Dark Feature Section (Deep Aubergine + Ice Silver + Marigold) ---------- */
  .cta-section {{
    padding: 5.25rem 0 4.5rem;
    background: var(--bg);
  }}

  .cta-box {{
    position: relative;
    background:
      radial-gradient(ellipse 68% 58% at 50% 0%, rgba(73, 48, 85, 0.62) 0%, transparent 72%),
      linear-gradient(155deg, #35213F 0%, #25172D 62%, #180F1D 100%);
    color: #E9EEF2;
    border: 1px solid rgba(242, 181, 68, 0.24);
    border-radius: 18px;
    padding: 4.5rem 2.5rem;
    text-align: center;
    overflow: hidden;
    box-shadow: var(--shadow-lg);
  }}

  .cta-box::before {{
    content: "";
    position: absolute;
    inset: -30% 10% auto;
    height: 260px;
    background: radial-gradient(ellipse, rgba(242, 181, 68, 0.14), transparent 70%);
    pointer-events: none;
    z-index: 0;
  }}

  .cta-box::after {{
    content: "";
    position: absolute;
    inset: auto 0 0 0;
    height: 150px;
    background: linear-gradient(180deg, transparent 0%, rgba(242, 181, 68, 0.10) 100%);
    pointer-events: none;
    z-index: 0;
  }}

  .cta-perspective-grid {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 0;
  }}

  .cta-cyber-layer {{
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 1;
    overflow: hidden;
  }}

  .cta-cyber-side {{
    position: absolute;
    top: 0;
    bottom: 0;
    height: 100%;
    width: min(320px, 30%);
    display: block;
  }}

  .cta-cyber-left {{
    left: 0;
  }}

  .cta-cyber-right {{
    right: 0;
  }}

  .cta-doodle {{
    fill: none;
    stroke: rgba(233, 238, 242, 0.24);
    stroke-width: 1.25;
    stroke-linecap: round;
    stroke-linejoin: round;
  }}

  .cta-doodle-cyan {{
    stroke: rgba(242, 181, 68, 0.34);
  }}

  .cta-doodle-glow {{
    filter: drop-shadow(0 0 6px rgba(242, 181, 68, 0.28));
  }}

  .cta-binary {{
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.18em;
    fill: rgba(233, 238, 242, 0.15);
    user-select: none;
  }}

  .cta-float-a {{
    animation: ctaFloatA 9s ease-in-out infinite;
    transform-box: fill-box;
    transform-origin: center;
  }}

  .cta-float-b {{
    animation: ctaFloatB 11s ease-in-out infinite;
    transform-box: fill-box;
    transform-origin: center;
  }}

  .cta-node-pulse {{
    fill: rgba(242, 181, 68, 0.72);
    animation: ctaNodePulse 4.6s ease-in-out infinite;
    transform-box: fill-box;
    transform-origin: center;
  }}

  .cta-signal {{
    fill: none;
    stroke: rgba(242, 181, 68, 0.72);
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-dasharray: 28 180;
    animation: ctaSignalFlow 8.5s linear infinite;
  }}

  .cta-eyebrow,
  .cta-title,
  .cta-sub,
  .cta-box .btn {{
    position: relative;
    z-index: 2;
  }}

  .cta-title {{
    font-family: var(--font-editorial);
    font-style: italic;
    font-size: clamp(2.15rem, 3.7vw, 3.15rem);
    font-weight: 500;
    line-height: 1.15;
    letter-spacing: -0.015em;
    margin: 0.85rem 0 1rem;
    color: #F3F5F8;
  }}

  .cta-sub {{
    font-size: 1.04rem;
    line-height: 1.6;
    color: rgba(232, 236, 242, 0.8);
    max-width: 52ch;
    margin: 0 auto 2rem;
  }}

  /* ---------- Bordered Architectural Footer (UNBOT frame_22 motif) ---------- */
  .footer {{
    background: var(--bg);
    padding: 0 0 3.25rem;
  }}

  .footer-frame {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 1.9rem 2.25rem;
    box-shadow: var(--shadow-sm);
  }}

  .footer-inner {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 1.25rem;
  }}

  .footer-links {{
    display: flex;
    align-items: center;
    gap: 1.4rem;
    flex-wrap: wrap;
  }}

  .footer-note {{
    font-size: 0.84rem;
    color: var(--muted);
  }}

  /* ---------- Keyframes ---------- */
  @keyframes pageLoadSweep {{
    0% {{ transform: scaleX(0); opacity: 1; }}
    72% {{ transform: scaleX(1); opacity: 1; }}
    100% {{ transform: scaleX(1); opacity: 0; }}
  }}

  @keyframes fadeDown {{
    from {{ opacity: 0; transform: translateY(-10px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}

  @keyframes fadeUp {{
    from {{ opacity: 0; transform: translateY(18px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}

  @keyframes eyebrowCharRise {{
    from {{ opacity: 0; transform: translateY(115%); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}

  @keyframes ctaFloatA {{
    0%, 100% {{ transform: translateY(0); }}
    50% {{ transform: translateY(-7px); }}
  }}

  @keyframes ctaFloatB {{
    0%, 100% {{ transform: translateY(0); }}
    50% {{ transform: translateY(6px); }}
  }}

  @keyframes ctaNodePulse {{
    0%, 100% {{ opacity: 0.32; transform: scale(0.92); }}
    50% {{ opacity: 0.92; transform: scale(1.22); }}
  }}

  @keyframes ctaSignalFlow {{
    from {{ stroke-dashoffset: 208; }}
    to {{ stroke-dashoffset: 0; }}
  }}

  @keyframes wordRise {{
    from {{ opacity: 0; transform: translateY(20px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}

  @keyframes heroImgEnter {{
    from {{ opacity: 0; transform: translateX(34px) scale(0.96); }}
    to {{ opacity: 1; transform: translateX(0) scale(1); }}
  }}

  @keyframes crystalFloat {{
    0%, 100% {{ transform: translate3d(0, 0, 0); }}
    50% {{ transform: translate3d(0, -11px, 0); }}
  }}

  @keyframes crystalOrbitCW {{
    from {{ transform: rotate(0deg); }}
    to {{ transform: rotate(360deg); }}
  }}

  @keyframes crystalOrbitCCW {{
    from {{ transform: rotate(360deg); }}
    to {{ transform: rotate(0deg); }}
  }}

  @keyframes hcMainFloat {{
    0%, 100% {{ transform: translateY(0px); }}
    50% {{ transform: translateY(-16px); }}
  }}

  @keyframes hcMainOrbit {{
    0%, 100% {{ transform: rotateX(-24deg) rotateY(32deg) rotateZ(-2deg); }}
    50% {{ transform: rotateX(-16deg) rotateY(54deg) rotateZ(2deg); }}
  }}

  @keyframes hcMiniFloat {{
    0%, 100% {{ transform: translateY(0px) rotateX(0deg) rotateY(0deg); }}
    50% {{ transform: translateY(-12px) rotateX(12deg) rotateY(-18deg); }}
  }}

  @keyframes hcShadowPulse {{
    0%, 100% {{ transform: scale(1); opacity: 0.9; }}
    50% {{ transform: scale(0.84); opacity: 0.52; }}
  }}

  @keyframes hcAuraPulse {{
    0%, 100% {{ transform: scale(0.95); opacity: 0.85; }}
    50% {{ transform: scale(1.06); opacity: 1; }}
  }}

  @keyframes subtleFloat {{
    0%, 100% {{ transform: rotateY(-5deg) rotateZ(-2deg) translate3d(0, var(--hero-parallax, 0px), 0); }}
    50% {{ transform: rotateY(-4deg) rotateZ(-1.5deg) translate3d(0, calc(var(--hero-parallax, 0px) - 7px), 0); }}
  }}

  /* ---------- Responsive Breakpoints ---------- */
  @media (max-width: 1024px) {{
    .hero-inner {{ grid-template-columns: 1fr; gap: 2.5rem; padding-left: 2.2rem; }}
    .metrics-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .funnel-grid {{ grid-template-columns: 1fr; gap: 2rem; }}
    .funnel-card {{ padding: 2.5rem 2rem; }}
    .wf-node {{ width: 43%; }}
    .wf-side-right .wf-zz-node {{ left: calc(57% - 58px); }}
    .wf-side-left .wf-zz-node {{ left: calc(43% + 14px); }}
    .wf-zz-node {{ width: 40px; height: 40px; }}
    .safety-row {{ gap: 2.25rem; }}
    .feat-body {{ width: min(410px, 46%); padding: 1.05rem 1.2rem; }}
    .feat-kicker {{ font-size: 0.74rem; }}
    .story-h3 {{ font-size: clamp(1.22rem, 2.1vw, 1.55rem); margin-bottom: 0.5rem; }}
    .story-desc {{ font-size: 0.9rem; line-height: 1.55; margin-bottom: 0.75rem; }}
  }}

  /* Mobile: stack features vertically with zero overflow, simplified curved entrance + circle-to-rect morph */
  @media (max-width: 820px) {{
    .nav-links, .nav-desktop-cta {{ display: none; }}
    .nav-actions {{ margin-left: auto; }}
    .mobile-toggle {{ display: inline-flex; }}
    .cta-cyber-layer {{ opacity: 0.52; }}
    .hero-inner {{ padding-left: 0; }}
    .hero-rail {{ display: none; }}
    .funnel-card {{ padding: 2.2rem 1.25rem; border-radius: 16px; }}
    .funnel-canvas {{ height: 270px; }}
    .footer-frame {{ padding: 1.5rem 1.35rem; }}

    .story-section {{
      height: auto !important;
      padding: 3.5rem 0;
      overflow-x: clip;
    }}
    .workflow-section {{
      padding: 4rem 0 4.5rem;
      overflow-x: clip;
    }}
    .wf-zigzag {{
      gap: 4.1rem;
    }}
    .wf-node {{
      width: 84%;
    }}
    .wf-zz-node {{
      top: -46px;
      width: 38px;
      height: 38px;
    }}
    .wf-side-right .wf-zz-node {{
      left: 16%;
    }}
    .wf-side-left .wf-zz-node {{
      left: auto;
      right: 16%;
    }}
    .story-sticky-viewport {{
      position: static;
      height: auto;
      min-height: 0;
      overflow: visible;
    }}
    .story-stage {{
      height: auto !important;
      min-height: 0;
      display: flex;
      flex-direction: column;
      gap: 3rem;
      margin-top: 2rem;
    }}
    .feat-slide {{
      position: static;
      display: flex;
      flex-direction: column;
      gap: 1.35rem;
      opacity: 1 !important;
      transform: none !important;
      pointer-events: auto;
    }}
    .feat-media-layer {{
      position: relative;
      inset: auto;
      order: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      width: 100%;
      max-width: 440px;
      aspect-ratio: 4 / 3;
      margin: 0 auto;
    }}
    .feat-orbit-guide {{
      display: none;
    }}
    .feat-img-box {{
      position: relative;
      width: 100%;
      max-width: 440px;
      height: 100%;
      border-radius: 14px;
      transform: none;
      transform-origin: center center;
    }}
    .feat-text-col {{
      display: flex;
      flex-direction: column;
      gap: 0.65rem;
      order: 2;
      width: 100%;
    }}
    .feat-kicker {{
      position: static;
      white-space: normal;
      opacity: 1;
      transform: none;
    }}
    .feat-body {{
      position: static;
      width: 100% !important;
      padding: 1.25rem 1.35rem;
      visibility: visible;
      opacity: 1;
      transform: none;
    }}

    .safety-stack {{
      gap: 4.25rem;
    }}
    .safety-row {{
      grid-template-columns: 1fr;
      gap: 1.5rem;
      transform: translate3d(-28px, 10px, 0);
    }}
    .safety-row.flip {{
      transform: translate3d(28px, 10px, 0);
    }}
    .safety-copy {{
      padding: 1.35rem 1.35rem;
    }}
    .safety-copy::before {{
      display: none;
    }}
    .safety-row.flip .safety-media,
    .safety-row.flip .safety-copy {{
      order: initial;
    }}
    .artwork-frame.tilt-left,
    .artwork-frame.tilt-right,
    .hero-frame {{
      transform: none !important;
      animation: none !important;
    }}
    .hero-crystal-stage {{
      max-width: 520px;
      margin-inline: auto;
    }}
    .cta-box {{ padding: 3rem 1.5rem; }}
    .cta-perspective-grid {{ opacity: 0.55; }}
  }}

  @media (max-width: 560px) {{
    .container {{ width: calc(100% - 1.5rem); }}
    .hero {{ padding: 2.75rem 0 2.5rem; }}
    .hero-crystal-stage {{
      max-width: 100%;
    }}
    .metrics-grid {{ grid-template-columns: 1fr; }}
    .wf-node {{ width: 88%; }}
    .wf-side-right .wf-zz-node {{ left: 12%; }}
    .wf-side-left .wf-zz-node {{ right: 12%; }}
    .hero-ctas .btn {{ width: 100%; }}
  }}

  /* ---------- Reduced Motion ---------- */
  @media (prefers-reduced-motion: reduce) {{
    html {{ scroll-behavior: auto; }}
    *, *::before, *::after {{
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
    }}
    .hero-word, .eyebrow-char, .metric-card, .wf-node, .safety-row {{
      opacity: 1 !important;
      transform: none !important;
    }}
    .cta-float-a, .cta-float-b, .cta-node-pulse, .cta-signal,
    .hero-cube-float, .hero-cube-rot, .hero-cube-shadow, .hero-cube-aura, .hc-sat-bob,
    .page-loader {{
      animation: none !important;
      opacity: 0;
    }}
    .crystal-orbit-rot,
    .hero-crystal-float {{
      animation: none !important;
      opacity: 1 !important;
      transform: none !important;
    }}
    .safety-copy::before {{ display: none !important; }}
    .wf-pen-path {{ stroke-dashoffset: 0 !important; visibility: visible !important; }}
    .wf-card {{ visibility: visible !important; opacity: 1 !important; clip-path: none !important; pointer-events: auto !important; }}
    .wf-node-num {{ visibility: visible !important; opacity: 1 !important; }}
    .workflow-section {{ padding: 4.5rem 0; }}
    .hero-frame, .artwork-frame {{ transform: none !important; }}
    .story-section {{ height: auto !important; padding: 4rem 0; }}
    .story-sticky-viewport {{ position: static; height: auto; min-height: 0; overflow: visible; }}
    .story-stage {{ height: auto !important; display: flex; flex-direction: column; gap: 3.5rem; margin-top: 2rem; }}
    .feat-slide {{
      position: static;
      display: grid;
      grid-template-columns: 1fr 1fr;
      align-items: center;
      gap: 2.5rem;
      opacity: 1 !important;
      transform: none !important;
      pointer-events: auto;
    }}
    .feat-slide[data-side="left"] .feat-media-layer {{ order: 1; }}
    .feat-slide[data-side="left"] .feat-text-col {{ order: 2; }}
    .feat-slide[data-side="right"] .feat-media-layer {{ order: 2; }}
    .feat-slide[data-side="right"] .feat-text-col {{ order: 1; }}
    .feat-media-layer {{ position: relative; inset: auto; }}
    .feat-orbit-guide {{ display: none; }}
    .feat-img-box {{ position: relative; width: 100% !important; height: auto !important; aspect-ratio: 4 / 3; border-radius: 14px !important; transform: none !important; }}
    .feat-text-col {{ display: flex; flex-direction: column; gap: 0.7rem; }}
    .feat-kicker {{ position: static; white-space: normal; opacity: 1 !important; transform: none !important; }}
    .feat-body {{ position: static; width: 100% !important; visibility: visible !important; opacity: 1 !important; transform: none !important; }}
  }}
</style>
</head>
<body>
  <div class="page-loader" aria-hidden="true"></div>
  <!-- Sticky Navigation Bar -->
  <header class="nav-wrap" id="navbar">
    <div class="container nav">
      <a href="#top" class="brand" aria-label="TraceGate home">
        {brand_mark}
        <span>TraceGate</span>
      </a>
      <nav class="nav-links" aria-label="Primary navigation">
        <a class="nav-link" href="#product">Product</a>
        <a class="nav-link" href="#workflow">Workflow</a>
        <a class="nav-link" href="#safety">Safety</a>
      </nav>
      <div class="nav-actions">
        <button type="button" class="btn btn-primary btn-sm nav-desktop-cta" data-open-console="true">
          Open Investigation Console {arrow_svg}
        </button>
        <button type="button" class="mobile-toggle" id="mobileMenuBtn" aria-label="Toggle navigation menu" aria-expanded="false">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
            <path d="M4 7h16"/><path d="M4 12h16"/><path d="M4 17h16"/>
          </svg>
        </button>
      </div>
    </div>
    <div class="mobile-menu" id="mobileMenu" aria-label="Mobile navigation">
      <a class="nav-link" href="#product">Product</a>
      <a class="nav-link" href="#workflow">Workflow</a>
      <a class="nav-link" href="#safety">Safety</a>
      <button type="button" class="btn btn-primary" data-open-console="true" style="margin-top:0.35rem;width:100%;">
        Open Investigation Console {arrow_svg}
      </button>
    </div>
  </header>

  <main id="top">
    <!-- Hero Section -->
    <section class="hero">
      <div class="hero-grid-bg" aria-hidden="true"></div>
      <div class="container hero-inner">
        <div class="hero-rail" aria-hidden="true">
          <div class="hero-rail-line">
            <span class="hero-rail-node"></span>
          </div>
          <a class="hero-rail-explore mono" href="#product" tabindex="-1">EXPLORE</a>
        </div>
        <div>
          <span class="eyebrow hero-eyebrow" aria-label="EVIDENCE-GROUNDED INCIDENT INVESTIGATION">
            {hero_eyebrow_html}
          </span>
          <h1 class="hero-title">
            <span class="hero-word" style="--w:0;">Investigate</span>
            <span class="hero-word" style="--w:1;">incidents.</span><br />
            <span class="hero-word hero-title-accent" style="--w:2;">Keep</span>
            <span class="hero-word hero-title-accent" style="--w:3;">humans</span>
            <span class="hero-word hero-title-accent" style="--w:4;">in</span>
            <span class="hero-word hero-title-accent" style="--w:5;">control.</span>
          </h1>
          <p class="hero-copy">
            TraceGate connects signals across logs, metrics, runs, changes, configuration, dependencies, and code.
            It separates observed facts from working hypotheses and prepares safe, non-executing proposals for human review.
          </p>
          <div class="hero-ctas">
            <button type="button" class="btn btn-primary" data-open-console="true">
              Open Investigation Console {arrow_svg}
            </button>
            <a class="btn btn-secondary" href="#workflow">
              Explore the Workflow
            </a>
          </div>
        </div>
        <div class="hero-visual" id="heroVisual">
          {hero_cube_html}
        </div>
      </div>
    </section>

    <!-- Verified Metrics Section -->
    <section class="metrics-section" aria-label="Verified TraceGate capabilities">
      <div class="container metrics-grid">
        <div class="metric-card" style="--i:0;" data-count="{scenario_count}">
          <div class="metric-head">
            <div class="metric-icon" aria-hidden="true">
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>
            </div>
            <span class="metric-index mono">01.</span>
          </div>
          <div class="metric-stat-row">
            <div class="metric-val" data-count-target="{scenario_count}">{scenario_count}</div>
            <div class="metric-label">Bundled Scenarios</div>
          </div>
          <div class="metric-note">Synthetic practice incidents ready offline</div>
        </div>
        <div class="metric-card" style="--i:1;" data-count="{adapter_count}">
          <div class="metric-head">
            <div class="metric-icon" aria-hidden="true">
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="7" rx="2"/><rect x="2" y="14" width="20" height="7" rx="2"/><path d="M7 6.5h2"/><path d="M7 17.5h2"/></svg>
            </div>
            <span class="metric-index mono">02.</span>
          </div>
          <div class="metric-stat-row">
            <div class="metric-val" data-count-target="{adapter_count}">{adapter_count}</div>
            <div class="metric-label">Read-Only Tools</div>
          </div>
          <div class="metric-note">1 bundle loader + 8 telemetry readers</div>
        </div>
        <div class="metric-card" style="--i:2;" data-count="{playbook_count}">
          <div class="metric-head">
            <div class="metric-icon" aria-hidden="true">
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>
            </div>
            <span class="metric-index mono">03.</span>
          </div>
          <div class="metric-stat-row">
            <div class="metric-val" data-count-target="{playbook_count}">{playbook_count}</div>
            <div class="metric-label">Failure Playbooks</div>
          </div>
          <div class="metric-note">9 failure classes + generic fallback</div>
        </div>
        <div class="metric-card" style="--i:3;" data-count="{mutations_count}">
          <div class="metric-head">
            <div class="metric-icon" aria-hidden="true" style="color:var(--success);background:var(--success-soft);">
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
            </div>
            <span class="metric-index mono">04.</span>
          </div>
          <div class="metric-stat-row">
            <div class="metric-val" data-count-target="{mutations_count}">{mutations_count}</div>
            <div class="metric-label">Automated Mutations</div>
          </div>
          <div class="metric-note">Policy-blocked; human review required</div>
        </div>
      </div>
    </section>

    <!-- Compact Deterministic Signal Classification Funnel -->
    <section class="funnel-section" id="classification" aria-label="Deterministic signal classification funnel">
      <div class="container">
        <div class="funnel-card">
          <header class="funnel-head">
            <span class="eyebrow cta-eyebrow">Deterministic Triage</span>
            <h2 class="funnel-title">Every signal sorted before investigation.</h2>
            <p class="funnel-sub">
              Validated incident bundles pass through rule-based classification before any root-cause analysis or playbook lookup runs.
            </p>
          </header>
          <div class="funnel-grid">
            <div>
              <h3 class="funnel-copy-title">Three post-classification routing outcomes</h3>
              <p class="funnel-copy-desc">
                After schema validation filters out <code>invalid_input</code> payloads,
                <code>classify_incident_signal()</code> assigns one of three deterministic labels so noisy alerts never trigger unnecessary diagnostic loops.
              </p>
              <ul class="funnel-outcomes">
                <li class="funnel-outcome">
                  <span class="funnel-swatch funnel-swatch-confirmed" aria-hidden="true"></span>
                  <div>
                    <span class="funnel-outcome-code">confirmed_incident</span>
                    <span class="funnel-outcome-desc">Proceeds to timeline reconstruction, playbook investigation, and evidence-cited diagnosis.</span>
                  </div>
                </li>
                <li class="funnel-outcome">
                  <span class="funnel-swatch funnel-swatch-false" aria-hidden="true"></span>
                  <div>
                    <span class="funnel-outcome-code">likely_false_alarm</span>
                    <span class="funnel-outcome-desc">Closes safely with recorded rationale and zero remediation proposals.</span>
                  </div>
                </li>
                <li class="funnel-outcome">
                  <span class="funnel-swatch funnel-swatch-review" aria-hidden="true"></span>
                  <div>
                    <span class="funnel-outcome-code">needs_human_review</span>
                    <span class="funnel-outcome-desc">Escalates ambiguous bundles for operator judgment with evidence gaps disclosed.</span>
                  </div>
                </li>
              </ul>
              <p class="funnel-disclaimer">
                Illustrative representation of deterministic bundle classification &mdash; not live monitoring.
              </p>
            </div>
            <div class="funnel-stage">
              <canvas class="funnel-canvas" id="signalFunnelCanvas" width="460" height="310" aria-hidden="true"></canvas>
              <div class="funnel-bins" aria-label="Classification outcome buckets">
                <span class="funnel-bin-label funnel-bin-confirmed">confirmed_incident</span>
                <span class="funnel-bin-label funnel-bin-false">likely_false_alarm</span>
                <span class="funnel-bin-label funnel-bin-review">needs_human_review</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Scroll-Driven Feature Presentation ("Why TraceGate") -->
    <section class="story-section" id="product">
      <div class="story-sticky-viewport" id="storyViewport">
        <div class="story-bg" aria-hidden="true"></div>
        <div class="container story-shell">
          <header class="story-head">
            <span class="eyebrow">Why TraceGate</span>
            <h2 class="section-title">Built for on-call rigor, not black-box guesswork.</h2>
            <p class="section-sub">Three foundational guarantees turn noisy alerts into traceable, auditable engineering decisions.</p>
          </header>

          <div class="story-stage" id="storyStage">
            <!-- Section 1: Subheading enters LEFT -> 1 CW orbit -> glides RIGHT; Image expands LEFT -->
            <article class="feat-slide is-active" data-side="left" data-orbit-dir="cw" data-index="0">
              <div class="feat-media-layer">
                <svg class="feat-orbit-guide" aria-hidden="true">
                  <circle class="feat-orbit-halo" cx="0" cy="0" r="0" />
                  <circle class="feat-orbit-circle" cx="0" cy="0" r="0" />
                  <circle class="feat-orbit-progress" cx="0" cy="0" r="0" />
                </svg>
                <div class="feat-img-box">
                  {img_tag(corr_img, "Interconnected optical cables in deep aubergine and marigold representing multi-source correlation", cls="feat-img")}
                </div>
              </div>
              <div class="feat-text-col">
                <div class="feat-kicker">01 &middot; Multi-Source Correlation</div>
                <div class="feat-body">
                  <h3 class="story-h3">Root cause beyond surface symptoms</h3>
                  <p class="story-desc">
                    Correlates execution failures against preceding deployments, configuration drift, dependency health,
                    and historical incidents with cycle-safe blast-radius tracing.
                  </p>
                  <div class="story-meta">
                    <span class="meta-item">Logs &amp; Metrics</span>
                    <span class="meta-item">Change History</span>
                    <span class="meta-item">Blast-Radius BFS</span>
                  </div>
                </div>
              </div>
            </article>

            <!-- Section 2: Subheading enters RIGHT -> 1 CCW orbit -> glides LEFT; Image expands RIGHT -->
            <article class="feat-slide" data-side="right" data-orbit-dir="ccw" data-index="1">
              <div class="feat-media-layer">
                <svg class="feat-orbit-guide" aria-hidden="true">
                  <circle class="feat-orbit-halo" cx="0" cy="0" r="0" />
                  <circle class="feat-orbit-circle" cx="0" cy="0" r="0" />
                  <circle class="feat-orbit-progress" cx="0" cy="0" r="0" />
                </svg>
                <div class="feat-img-box">
                  {img_tag(ev_img, "Translucent frosted glass prisms linked by aubergine and marigold optical threads representing verified evidence citations", cls="feat-img")}
                </div>
              </div>
              <div class="feat-text-col">
                <div class="feat-kicker">02 &middot; Evidence Citations</div>
                <div class="feat-body">
                  <h3 class="story-h3">Facts separated from hypotheses</h3>
                  <p class="story-desc">
                    Every claim cites verified evidence records, strips ungrounded IDs, scores confidence transparently,
                    and admits uncertainty when gaps exist.
                  </p>
                  <div class="story-meta">
                    <span class="meta-item mono">EV-xxxx Citations</span>
                    <span class="meta-item">Transparent Rubric</span>
                    <span class="meta-item">Gap Disclosure</span>
                  </div>
                </div>
              </div>
            </article>

            <!-- Section 3: Subheading enters LEFT -> 1 CW orbit -> glides RIGHT; Image expands LEFT -->
            <article class="feat-slide" data-side="left" data-orbit-dir="cw" data-index="2">
              <div class="feat-media-layer">
                <svg class="feat-orbit-guide" aria-hidden="true">
                  <circle class="feat-orbit-halo" cx="0" cy="0" r="0" />
                  <circle class="feat-orbit-circle" cx="0" cy="0" r="0" />
                  <circle class="feat-orbit-progress" cx="0" cy="0" r="0" />
                </svg>
                <div class="feat-img-box">
                  {img_tag(det_img, "Precision geometric glass light rails in deep aubergine and marigold representing deterministic offline analysis and guarded Gemini fallback", cls="feat-img")}
                </div>
              </div>
              <div class="feat-text-col">
                <div class="feat-kicker">03 &middot; Deterministic + Gemini</div>
                <div class="feat-body">
                  <h3 class="story-h3">Offline-first with safe LLM fallback</h3>
                  <p class="story-desc">
                    Runs deterministically offline by default. Optional Gemini synthesis receives redacted data only
                    and never overrides deterministic evidence validation.
                  </p>
                  <div class="story-meta">
                    <span class="meta-item">Offline Default</span>
                    <span class="meta-item">Redacted Only</span>
                    <span class="meta-item">Schema Validated</span>
                  </div>
                </div>
              </div>
            </article>
          </div>
        </div>
      </div>
    </section>

    <!-- 12-Stage Sequential Zigzag Hand-Drawn Workflow Section -->
    <section class="workflow-section" id="workflow">
      <div class="container">
        <div class="section-head-center">
          <span class="eyebrow">Workflow</span>
          <h2 class="section-title">12-stage LangGraph investigation pipeline</h2>
          <p class="section-sub">From intake to safe proposal &mdash; every step is read-only and auditable.</p>
        </div>
        <div class="wf-zigzag-wrap" id="workflowZigzag">
          <svg class="wf-drawing-overlay" id="wfDrawingOverlay" aria-hidden="true"></svg>
          <div class="wf-zigzag">
            {workflow_nodes_html}
          </div>
        </div>
      </div>
    </section>

    <!-- Safety Guarantees Section -->
    <section class="safety-section" id="safety">
      <div class="container">
        <div class="section-head-center">
          <span class="eyebrow">Safety Guarantees</span>
          <h2 class="section-title">Read-only by construction, never by prompt wishfulness.</h2>
          <p class="section-sub">Security boundaries are enforced in Python policy guards, Pydantic literals, and bundle adapters.</p>
        </div>
        <div class="safety-stack" id="safetyStack">
          <div class="safety-row" data-box-index="0">
            <div class="safety-media">
              <div class="artwork-frame tilt-left">
                {img_tag(allow_img, "Minimalist network gateway with aubergine and marigold indicator lines representing an immutable read-only tool allowlist", cls="artwork-img")}
              </div>
            </div>
            <div class="safety-copy">
              <div class="safety-head-meta">
                <span class="safety-label">mode=read_only &middot; exec=false</span>
                <span class="safety-index mono">01.</span>
              </div>
              <h3 class="story-h3" style="margin-top:0.85rem;">Immutable Tool Allowlist</h3>
              <p class="story-desc">
                Only explicitly allowlisted read-only adapters can be registered or invoked via <code>ToolPolicy</code>.
                Write, delete, shell, deploy, and mutation verbs are blocked at runtime.
              </p>
              <div class="safety-tools">{tool_items}</div>
            </div>
          </div>

          <div class="safety-row flip" data-box-index="1">
            <div class="safety-media">
              <div class="artwork-frame tilt-right">
                {img_tag(redact_img, "Steel and frosted-glass padlock on an aluminum keyboard representing secret redaction and prompt-injection isolation", cls="artwork-img")}
              </div>
            </div>
            <div class="safety-copy">
              <div class="safety-head-meta">
                <span class="safety-label">Pre-storage masking</span>
                <span class="safety-index mono">02.</span>
              </div>
              <h3 class="story-h3" style="margin-top:0.85rem;">Secret Redaction &amp; Injection Isolation</h3>
              <p class="story-desc">
                Masks PEM private keys, DB DSN credentials, Bearer tokens, JWTs, API key prefixes, credential assignments,
                emails, and formatted phones before storage or LLM calls. Escapes and isolates evidence inside
                <code>&lt;untrusted_evidence&gt;</code> blocks.
              </p>
            </div>
          </div>

          <div class="safety-row" data-box-index="2">
            <div class="safety-media">
              <div class="artwork-frame tilt-left">
                {img_tag(human_img, "Two software engineers reviewing system diagrams together representing mandatory human approval before changes", cls="artwork-img")}
              </div>
            </div>
            <div class="safety-copy">
              <div class="safety-head-meta">
                <span class="safety-label">NOT EXECUTED</span>
                <span class="safety-index mono">03.</span>
              </div>
              <h3 class="story-h3" style="margin-top:0.85rem;">Hard Human Approval Gate</h3>
              <p class="story-desc">
                Pydantic schemas enforce <code>human_approval_required=True</code>,
                <code>execution_status="not_executed"</code>, <code>applied=False</code>, and
                <code>actions_executed=[]</code>. Recording a review decision updates the audit trail only.
              </p>
            </div>
          </div>

          <div class="safety-row flip" data-box-index="3">
            <div class="safety-media">
              <div class="artwork-frame tilt-right">
                {img_tag(upload_img, "Modern enterprise server room cabinets with aubergine and ice-silver lighting representing hardened upload isolation", cls="artwork-img")}
              </div>
            </div>
            <div class="safety-copy">
              <div class="safety-head-meta">
                <span class="safety-label">Traversal-safe</span>
                <span class="safety-index mono">04.</span>
              </div>
              <h3 class="story-h3" style="margin-top:0.85rem;">Path &amp; Upload Hardening</h3>
              <p class="story-desc">
                Custom <code>.zip</code> and <code>incident.json</code> uploads are extracted into isolated temporary
                directories with zip-slip traversal checks, extension allowlisting (<code>.json</code>, <code>.jsonl</code>,
                <code>.txt</code>), and a 10 MB safety cap.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Final Call to Action -->
    <section class="cta-section">
      <div class="container">
        <div class="cta-box">
          <svg class="cta-perspective-grid" viewBox="0 0 1200 420" preserveAspectRatio="none" aria-hidden="true">
            <defs>
              <linearGradient id="ctaGridFadeTop" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="132">
                <stop offset="0%" stop-color="#E9EEF2" stop-opacity="0.24"/>
                <stop offset="100%" stop-color="#E9EEF2" stop-opacity="0.03"/>
              </linearGradient>
              <linearGradient id="ctaGridFadeBot" gradientUnits="userSpaceOnUse" x1="0" y1="420" x2="0" y2="288">
                <stop offset="0%" stop-color="#F2B544" stop-opacity="0.34"/>
                <stop offset="55%" stop-color="#E9EEF2" stop-opacity="0.16"/>
                <stop offset="100%" stop-color="#E9EEF2" stop-opacity="0.03"/>
              </linearGradient>
            </defs>
            <!-- Top receding ceiling perspective grid -->
            <g fill="none" stroke="url(#ctaGridFadeTop)" stroke-width="1">
              <line x1="210" y1="0" x2="360" y2="132"/>
              <line x1="366" y1="0" x2="456" y2="132"/>
              <line x1="522" y1="0" x2="552" y2="132"/>
              <line x1="678" y1="0" x2="648" y2="132"/>
              <line x1="834" y1="0" x2="744" y2="132"/>
              <line x1="990" y1="0" x2="840" y2="132"/>
              <line x1="238" y1="26" x2="962" y2="26"/>
              <line x1="278" y1="60" x2="922" y2="60"/>
              <line x1="320" y1="96" x2="880" y2="96"/>
              <line x1="360" y1="132" x2="840" y2="132"/>
            </g>
            <!-- Bottom receding floor perspective grid -->
            <g fill="none" stroke="url(#ctaGridFadeBot)" stroke-width="1">
              <line x1="190" y1="420" x2="360" y2="288"/>
              <line x1="354" y1="420" x2="456" y2="288"/>
              <line x1="518" y1="420" x2="552" y2="288"/>
              <line x1="682" y1="420" x2="648" y2="288"/>
              <line x1="846" y1="420" x2="744" y2="288"/>
              <line x1="1010" y1="420" x2="840" y2="288"/>
              <line x1="360" y1="288" x2="840" y2="288"/>
              <line x1="316" y1="324" x2="884" y2="324"/>
              <line x1="270" y1="360" x2="930" y2="360"/>
              <line x1="226" y1="394" x2="974" y2="394"/>
            </g>
          </svg>
          <div class="cta-cyber-layer" aria-hidden="true">
            <svg class="cta-cyber-side cta-cyber-left" viewBox="0 0 320 360" preserveAspectRatio="xMinYMid meet">
              <!-- Top-left shield + checkmark -->
              <g transform="translate(46,38)">
                <g class="cta-doodle cta-doodle-glow cta-float-a">
                  <path d="M22 4l18 7v13c0 12-7.5 21.5-18 25-10.5-3.5-18-13-18-25V11L22 4z" />
                  <path d="M14 26l5.5 5.5L31 20" />
                </g>
              </g>
              <text x="150" y="72" class="cta-binary">0101 1001</text>
              <!-- Left network-node cluster + signal -->
              <g class="cta-doodle cta-doodle-cyan" transform="translate(92,130)">
                <path d="M8 22L58 6L110 38L72 82L22 64Z" stroke-dasharray="3 5" />
                <path class="cta-signal" d="M8 22L58 6L110 38L72 82L22 64Z" />
                <circle cx="8" cy="22" r="3.5" class="cta-node-pulse" />
                <circle cx="58" cy="6" r="3" class="cta-node-pulse" style="animation-delay:1.1s;" />
                <circle cx="110" cy="38" r="3.5" class="cta-node-pulse" style="animation-delay:2.2s;" />
                <circle cx="72" cy="82" r="2.8" class="cta-node-pulse" style="animation-delay:0.6s;" />
                <circle cx="22" cy="64" r="3" class="cta-node-pulse" style="animation-delay:1.8s;" />
              </g>
              <!-- Bottom-left padlock + scan arc -->
              <g transform="translate(42,248)">
                <g class="cta-doodle cta-float-b">
                  <rect x="10" y="22" width="32" height="24" rx="4" />
                  <path d="M16 22v-7a10 10 0 0 1 20 0v7" />
                  <circle cx="26" cy="33" r="2.5" />
                  <path d="M26 35.5v4.5" />
                  <path d="M0 34a26 26 0 0 1 6-17" stroke-dasharray="2 4" opacity="0.7" />
                </g>
              </g>
              <!-- Left terminal prompt + subtle binary -->
              <g class="cta-doodle" transform="translate(216,268)">
                <rect x="0" y="0" width="42" height="28" rx="4" />
                <path d="M9 10l6 4-6 4M19 18h10" />
              </g>
              <text x="112" y="308" class="cta-binary">1010 0110</text>
            </svg>
            <svg class="cta-cyber-side cta-cyber-right" viewBox="0 0 320 360" preserveAspectRatio="xMaxYMid meet">
              <!-- Top-right circuit traces + signal -->
              <g class="cta-doodle cta-doodle-cyan" transform="translate(36,36)">
                <path d="M0 24h58l18 18h84l16-16h62" />
                <path d="M40 52h46l18-18h56" stroke-dasharray="4 5" />
                <path class="cta-signal" d="M0 24h58l18 18h84l16-16h62" style="animation-delay:-3s;" />
                <circle cx="0" cy="24" r="3" />
                <circle cx="176" cy="26" r="3.5" class="cta-node-pulse" style="animation-delay:0.8s;" />
                <circle cx="238" cy="26" r="3" />
                <circle cx="40" cy="52" r="2.8" />
                <circle cx="160" cy="34" r="3" class="cta-node-pulse" style="animation-delay:2.4s;" />
              </g>
              <text x="58" y="118" class="cta-binary">1100 0101</text>
              <!-- Right telemetry pulse -->
              <g class="cta-doodle" transform="translate(76,168)">
                <path d="M0 16h18l6-12 9 24 7-16 6 4h24" />
              </g>
              <!-- Right database/server stack -->
              <g transform="translate(216,128)">
                <g class="cta-doodle cta-doodle-glow cta-float-b">
                  <ellipse cx="26" cy="10" rx="22" ry="7" />
                  <path d="M4 10v16c0 3.9 9.8 7 22 7s22-3.1 22-7V10" />
                  <path d="M4 26v16c0 3.9 9.8 7 22 7s22-3.1 22-7V26" />
                  <circle cx="14" cy="21" r="1.4" fill="rgba(244,182,61,0.75)" stroke="none" />
                  <circle cx="14" cy="37" r="1.4" fill="rgba(244,182,61,0.75)" stroke="none" />
                </g>
              </g>
              <text x="108" y="232" class="cta-binary">0011 1010</text>
              <!-- Bottom-right node cluster -->
              <g class="cta-doodle" transform="translate(86,272)">
                <path d="M0 24L32 8L62 28" stroke-dasharray="2 4" />
                <circle cx="0" cy="24" r="3" class="cta-node-pulse" style="animation-delay:1.6s;" />
                <circle cx="32" cy="8" r="3" class="cta-node-pulse" style="animation-delay:0.4s;" />
                <circle cx="62" cy="28" r="2.8" />
              </g>
              <!-- Bottom-right fingerprint / security scan arcs -->
              <g transform="translate(218,252)">
                <g class="cta-doodle cta-doodle-cyan cta-float-a">
                  <path d="M12 36a20 20 0 0 1 36-12" />
                  <path d="M18 40a14 14 0 0 1 25-9" />
                  <path d="M24 42a8 8 0 0 1 13-6" />
                  <path d="M30 22c6 0 10 5 10 12 0 6-2 11-5 15" stroke-dasharray="3 4" />
                </g>
              </g>
            </svg>
          </div>
          <span class="eyebrow cta-eyebrow">
            Read-Only Investigation Platform
          </span>
          <h2 class="cta-title">Investigate with evidence.<br />Decide with confidence.</h2>
          <p class="cta-sub">
            Trace the signals. Understand the evidence. Keep every decision human-approved.
          </p>
          <button type="button" class="btn btn-primary" data-open-console="true" style="padding:0.88rem 1.6rem;font-size:0.98rem;">
            Open Investigation Console {arrow_svg}
          </button>
        </div>
      </div>
    </section>
  </main>

  <!-- Bordered Architectural Footer -->
  <footer class="footer">
    <div class="container">
      <div class="footer-frame footer-inner">
        <a href="#top" class="brand" aria-label="TraceGate home">
          {brand_mark}
          <span>TraceGate</span>
        </a>
        <div class="footer-links">
          <a class="nav-link" href="#product">Product</a>
          <a class="nav-link" href="#workflow">Workflow</a>
          <a class="nav-link" href="#safety">Safety</a>
        </div>
        <div class="footer-note">Read-only incident investigation &middot; Zero automated mutations</div>
      </div>
    </div>
  </footer>

<script>
(() => {{
  const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isMobile = () => window.matchMedia && window.matchMedia('(max-width: 820px)').matches;

  // --- Connect every CTA button directly to the real Streamlit button handler ---
  function triggerOpenConsole() {{
    try {{
      const pDoc = window.parent && window.parent.document;
      if (pDoc) {{
        const buttons = pDoc.querySelectorAll('button');
        for (const btn of buttons) {{
          const txt = (btn.innerText || btn.textContent || '').trim();
          if (txt === 'Open Investigation Console') {{
            btn.click();
            return;
          }}
        }}
      }}
    }} catch (_err) {{}}
    try {{
      const targetUrl = new URL(window.parent.location.href);
      targetUrl.searchParams.set('view', 'console');
      window.parent.location.href = targetUrl.toString();
    }} catch (_err2) {{
      window.location.search = '?view=console';
    }}
  }}

  document.querySelectorAll('[data-open-console="true"]').forEach((el) => {{
    el.addEventListener('click', (e) => {{
      e.preventDefault();
      triggerOpenConsole();
    }});
  }});

  // --- Mobile Navigation Toggle ---
  const navbar = document.getElementById('navbar');
  const mobileBtn = document.getElementById('mobileMenuBtn');
  const mobileMenu = document.getElementById('mobileMenu');
  if (mobileBtn && mobileMenu) {{
    mobileBtn.addEventListener('click', () => {{
      const open = mobileMenu.classList.toggle('open');
      mobileBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }});
  }}

  // --- Reliable Smooth Anchor Navigation (accounts for sticky header on desktop & mobile) ---
  document.querySelectorAll('a[href^="#"]').forEach((link) => {{
    link.addEventListener('click', (e) => {{
      const href = link.getAttribute('href');
      if (!href || href === '#') return;
      const target = document.querySelector(href);
      if (!target) return;
      e.preventDefault();

      if (mobileMenu && mobileMenu.classList.contains('open')) {{
        mobileMenu.classList.remove('open');
        if (mobileBtn) mobileBtn.setAttribute('aria-expanded', 'false');
      }}

      const navH = navbar ? navbar.getBoundingClientRect().height : 70;
      const currentY = window.scrollY || window.pageYOffset || 0;
      const targetY = target.getBoundingClientRect().top + currentY - navH - 8;
      window.scrollTo({{
        top: Math.max(0, targetY),
        behavior: prefersReduced ? 'auto' : 'smooth',
      }});
    }});
  }});

  // --- Math Helpers ---
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const smoothstep = (e0, e1, x) => {{
    const t = clamp((x - e0) / (e1 - e0), 0, 1);
    return t * t * (3 - 2 * t);
  }};

  // --- Scroll-Driven Orbital Feature Stage ("Why TraceGate") + Hero Parallax ---
  const heroFrame = document.getElementById('heroFrame');
  const storySection = document.getElementById('product');
  const storyViewport = document.getElementById('storyViewport');
  const storyStage = document.getElementById('storyStage');
  const slides = Array.from(document.querySelectorAll('.feat-slide')).map((el) => ({{
    el,
    side: el.getAttribute('data-side') || 'left',
    orbitDir: el.getAttribute('data-orbit-dir') === 'ccw' ? -1 : 1,
    mediaEl: el.querySelector('.feat-media-layer'),
    kickerEl: el.querySelector('.feat-kicker'),
    bodyEl: el.querySelector('.feat-body'),
    orbitSvg: el.querySelector('.feat-orbit-guide'),
    orbitHalo: el.querySelector('.feat-orbit-halo'),
    orbitCircle: el.querySelector('.feat-orbit-circle'),
    orbitProg: el.querySelector('.feat-orbit-progress'),
    boxEl: el.querySelector('.feat-img-box'),
    kickerW: 265,
    kickerH: 20,
    bodyW: 480,
    bodyH: 210,
  }}));

  // Three strictly sequential non-overlapping bands across overall scroll progress p in [0, 1].
  // Inside each band, local progress u in [0, 1] runs:
  //   enter:      [0.00, 0.16]  ONLY the numbered subheading enters from off-screen edge onto the outer circular guide
  //   orbit:      [0.16, 0.56]  ONLY the numbered subheading performs EXACTLY ONE 360° revolution (2π) back to entry side
  //   settle:     [0.56, 0.70]  subheading settles horizontally into its entry-side column; image expands opposite
  //   imgExpand:  [0.58, 0.76]  same circular image continuously expands into a 4:3 rectangle on the opposite side
  //   bodyReveal: [0.70, 0.82]  heading + paragraph + metadata appear straight beneath settled subheading (zero rotation)
  //   hold:       [0.82, 0.91]  calm readable two-column layout (S3 holds cleanly through 1.00)
  //   exit:       [0.91, 1.00]  S1 & S2 exit smoothly before next section starts
  const STORY_PHASES = {{
    enterEnd: 0.16,
    orbitStart: 0.16,
    orbitEnd: 0.56,
    settleEnd: 0.70,
    imgExpandStart: 0.58,
    imgExpandEnd: 0.76,
    bodyRevealStart: 0.70,
    bodyRevealEnd: 0.82,
    exitStart: 0.91,
  }};

  const WINDOWS = [
    {{ start: 0.00, end: 0.33, enterDir: -1, startAngle: Math.PI, orbitDir:  1, exitTo: -1   }},
    {{ start: 0.33, end: 0.66, enterDir:  1, startAngle: 0,       orbitDir: -1, exitTo:  1   }},
    {{ start: 0.66, end: 1.00, enterDir: -1, startAngle: Math.PI, orbitDir:  1, exitTo: null }},
  ];

  const safetyRows = Array.from(document.querySelectorAll('.safety-row'));

  let stageMetrics = {{ w: 1220, h: 640, left: 110, right: 1330, vw: 1440 }};

  function measureStage() {{
    if (!storyStage) return;
    const rect = storyStage.getBoundingClientRect();
    stageMetrics.w = storyStage.clientWidth || rect.width || 1220;
    stageMetrics.h = storyStage.clientHeight || rect.height || 640;
    stageMetrics.left = rect.left;
    stageMetrics.right = rect.right;
    stageMetrics.vw = window.innerWidth || 1440;
    slides.forEach((s) => {{
      if (s.kickerEl) {{
        s.kickerW = s.kickerEl.offsetWidth || 265;
        s.kickerH = s.kickerEl.offsetHeight || 20;
      }}
      if (s.bodyEl) {{
        s.bodyW = s.bodyEl.offsetWidth || 480;
        s.bodyH = s.bodyEl.offsetHeight || 210;
      }}
    }});
  }}

  measureStage();

  function kickerOrbitPos(centerX, centerY, orbR, theta, kw, kh) {{
    // Keeps the label upright and outside the Marigold orbital guide with clean breathing space
    const c = Math.cos(theta);
    const s = Math.sin(theta);
    const trackR = orbR + 14;
    const ax = centerX + c * trackR;
    const ay = centerY + s * trackR;
    const ux = clamp(c * 2.2, -1, 1);
    const uy = clamp(s * 2.2, -1, 1);
    return {{
      x: ax + (ux - 1) * 0.5 * kw,
      y: ay + (uy - 1) * 0.5 * kh,
    }};
  }}

  function renderStoryAtProgress(p) {{
    const W = stageMetrics.w;
    const H = stageMetrics.h;
    const centerX = W * 0.5;
    const centerY = H * 0.5;
    const D = clamp(Math.min(240, H * 0.40, W * 0.24), 140, 240);
    const orbR = D * 0.5 + 32;
    const rectW = Math.min(520, Math.round(W * 0.45));
    const rectH = Math.min(H - 36, Math.round(rectW * 0.72));

    slides.forEach((s, idx) => {{
      const win = WINDOWS[idx];
      const isLast = idx === slides.length - 1;
      const inRange = (p >= win.start && p < win.end) || (isLast && p >= win.end);
      s.el.classList.toggle('is-active', inRange);

      if (!inRange) {{
        s.el.style.opacity = '0';
        s.el.style.transform = '';
        if (s.orbitSvg) s.orbitSvg.style.opacity = '0';
        if (s.bodyEl) {{
          s.bodyEl.style.visibility = 'hidden';
          s.bodyEl.style.opacity = '0';
        }}
        return;
      }}

      const u = clamp((p - win.start) / Math.max(0.001, win.end - win.start), 0, 1);

      // Gentle fade-in of centered circular image for S2/S3; S1 starts visible
      const imgFadeIn = idx === 0 ? 1 : smoothstep(0.0, 0.08, u);
      const slideExitT = win.exitTo !== null ? smoothstep(STORY_PHASES.exitStart, 1.0, u) : 0;
      const slideTxPx = win.exitTo !== null ? win.exitTo * slideExitT * (W * 0.45 + 120) : 0;
      const slideOpacity = imgFadeIn * (1 - slideExitT);

      s.el.style.opacity = slideOpacity.toFixed(3);
      s.el.style.transform = slideTxPx === 0 ? '' : `translate3d(${{slideTxPx.toFixed(1)}}px, 0, 0)`;

      // Continuous morph of the single image element: circle (0) -> 4:3 rectangle (1), never rotated
      const morph = smoothstep(STORY_PHASES.imgExpandStart, STORY_PHASES.imgExpandEnd, u);
      const targetImgCX = s.side === 'left' ? rectW * 0.5 : W - rectW * 0.5;
      const curW = lerp(D, rectW, morph);
      const curH = lerp(D, rectH, morph);
      const curImgCX = lerp(centerX, targetImgCX, morph);
      const curImgCY = centerY;
      const curR = lerp(curW * 0.5, 14, morph);

      if (s.boxEl) {{
        s.boxEl.style.width = `${{curW.toFixed(1)}}px`;
        s.boxEl.style.height = `${{curH.toFixed(1)}}px`;
        s.boxEl.style.borderRadius = `${{curR.toFixed(1)}}px`;
        s.boxEl.style.transform = `translate3d(${{(curImgCX - curW * 0.5).toFixed(1)}}px, ${{(curImgCY - curH * 0.5).toFixed(1)}}px, 0)`;
      }}

      // Subtle outer circular guide + synchronized Marigold orbit progress arc
      const orbT = clamp((u - STORY_PHASES.orbitStart) / Math.max(0.001, STORY_PHASES.orbitEnd - STORY_PHASES.orbitStart), 0, 1);
      if (s.orbitSvg && s.orbitCircle) {{
        if (s.orbitHalo) {{
          s.orbitHalo.setAttribute('cx', centerX.toFixed(1));
          s.orbitHalo.setAttribute('cy', centerY.toFixed(1));
          s.orbitHalo.setAttribute('r', (orbR + 26).toFixed(1));
        }}
        s.orbitCircle.setAttribute('cx', centerX.toFixed(1));
        s.orbitCircle.setAttribute('cy', centerY.toFixed(1));
        s.orbitCircle.setAttribute('r', orbR.toFixed(1));
        if (s.orbitProg) {{
          const circ = 2 * Math.PI * orbR;
          const startDeg = win.startAngle === Math.PI ? 180 : 0;
          const scaleY = win.orbitDir < 0 ? -1 : 1;
          s.orbitProg.setAttribute('cx', centerX.toFixed(1));
          s.orbitProg.setAttribute('cy', centerY.toFixed(1));
          s.orbitProg.setAttribute('r', orbR.toFixed(1));
          s.orbitProg.setAttribute('transform', `translate(${{centerX.toFixed(1)}},${{centerY.toFixed(1)}}) scale(1,${{scaleY}}) rotate(${{startDeg}}) translate(${{(-centerX).toFixed(1)}},${{(-centerY).toFixed(1)}})`);
          s.orbitProg.style.strokeDasharray = circ.toFixed(1);
          s.orbitProg.style.strokeDashoffset = (circ * (1 - orbT)).toFixed(1);
        }}
        const guideIn = idx === 0 ? 0.92 : smoothstep(0.02, 0.14, u);
        const guideOut = 1 - smoothstep(STORY_PHASES.orbitEnd, STORY_PHASES.imgExpandStart + 0.05, u);
        s.orbitSvg.style.opacity = (guideIn * guideOut).toFixed(3);
      }}

      const kw = s.kickerW || 265;
      const kh = s.kickerH || 20;
      const bw = s.bodyW || 480;
      const bh = s.bodyH || 210;
      const kickerGap = 12;
      const totalTextH = kh + kickerGap + bh;

      // Final column sits opposite the expanded image (S1/S3: Image LEFT / Content RIGHT; S2: Content LEFT / Image RIGHT)
      const colLeftX = s.side === 'left' ? W - bw : 0;
      const kickerFinalX = colLeftX;
      const kickerFinalY = Math.max(8, centerY - totalTextH * 0.5);
      const bodyFinalX = colLeftX;
      const bodyFinalY = kickerFinalY + kh + kickerGap;

      // Only the numbered subheading travels along the orbital path (always upright, zero spinning)
      const entryPt = kickerOrbitPos(centerX, centerY, orbR, win.startAngle, kw, kh);
      let kx = entryPt.x;
      let ky = entryPt.y;

      if (u <= STORY_PHASES.enterEnd) {{
        // Stage 1: Curved entrance from off-screen entry edge onto the outer circular guide
        const t = smoothstep(0.0, STORY_PHASES.enterEnd, u);
        const offEdgeX = win.enterDir < 0
          ? -stageMetrics.left - kw - 48
          : W + (stageMetrics.vw - stageMetrics.right) + 48;
        const p0x = offEdgeX;
        const p0y = centerY + 34;
        const p1x = lerp(offEdgeX, entryPt.x, 0.65);
        const p1y = centerY + 46;
        const omt = 1 - t;
        kx = omt * omt * p0x + 2 * omt * t * p1x + t * t * entryPt.x;
        ky = omt * omt * p0y + 2 * omt * t * p1y + t * t * entryPt.y;
      }} else if (u <= STORY_PHASES.orbitEnd) {{
        // Stage 2: EXACTLY ONE full revolution (2π) around the outer circular guide
        const theta = win.startAngle + win.orbitDir * orbT * Math.PI * 2;
        const pt = kickerOrbitPos(centerX, centerY, orbR, theta, kw, kh);
        kx = pt.x;
        ky = pt.y;
      }} else if (u <= STORY_PHASES.settleEnd) {{
        // Stage 3: Smoothly glide over the outer top arc to the opposite-side final subheading position
        const t = smoothstep(STORY_PHASES.orbitEnd, STORY_PHASES.settleEnd, u);
        const midX = centerX - kw * 0.5;
        const midY = Math.max(8, centerY - orbR - kh - 12);
        const omt = 1 - t;
        kx = omt * omt * entryPt.x + 2 * omt * t * midX + t * t * kickerFinalX;
        ky = omt * omt * entryPt.y + 2 * omt * t * midY + t * t * kickerFinalY;
      }} else {{
        kx = kickerFinalX;
        ky = kickerFinalY;
      }}

      if (s.kickerEl) {{
        s.kickerEl.style.opacity = '1';
        s.kickerEl.style.transform = `translate3d(${{kx.toFixed(1)}}px, ${{ky.toFixed(1)}}px, 0)`;
      }}

      // Stage 4: Paragraph card never orbits or rotates; reveals cleanly underneath after subheading settles
      if (s.bodyEl) {{
        if (u < STORY_PHASES.bodyRevealStart) {{
          s.bodyEl.style.visibility = 'hidden';
          s.bodyEl.style.opacity = '0';
          s.bodyEl.style.transform = `translate3d(${{bodyFinalX.toFixed(1)}}px, ${{(bodyFinalY + 14).toFixed(1)}}px, 0)`;
        }} else {{
          const bt = smoothstep(STORY_PHASES.bodyRevealStart, STORY_PHASES.bodyRevealEnd, u);
          const ty = lerp(14, 0, bt);
          s.bodyEl.style.visibility = 'visible';
          s.bodyEl.style.opacity = bt.toFixed(3);
          s.bodyEl.style.transform = `translate3d(${{bodyFinalX.toFixed(1)}}px, ${{(bodyFinalY + ty).toFixed(1)}}px, 0)`;
        }}
      }}
    }});
  }}

  function renderStoryMobile() {{
    const vh = window.innerHeight || 844;
    slides.forEach((s, idx) => {{
      const win = WINDOWS[idx];
      const targetEl = s.mediaEl || s.el;
      const rect = targetEl.getBoundingClientRect();
      const mp = clamp((vh * 0.90 - rect.top) / (vh * 0.55), 0, 1);
      const e = smoothstep(0.0, 1.0, mp);
      if (s.boxEl) {{
        const maxW = s.mediaEl ? (s.mediaEl.clientWidth || 340) : 340;
        const maxH = s.mediaEl ? (s.mediaEl.clientHeight || Math.round(maxW * 0.75)) : Math.round(maxW * 0.75);
        const circleD = Math.min(210, maxH);
        const curW = lerp(circleD, maxW, e);
        const curH = lerp(circleD, maxH, e);
        const curR = lerp(circleD * 0.5, 14, e);
        s.boxEl.style.width = `${{curW.toFixed(1)}}px`;
        s.boxEl.style.height = `${{curH.toFixed(1)}}px`;
        s.boxEl.style.borderRadius = `${{curR.toFixed(1)}}px`;
        s.boxEl.style.transform = `scale(${{lerp(0.92, 1.0, e).toFixed(3)}})`;
      }}
      if (s.kickerEl) {{
        const kx = win.enterDir * (1 - e) * 24;
        s.kickerEl.style.opacity = lerp(0.35, 1, e).toFixed(3);
        s.kickerEl.style.transform = `translate3d(${{kx.toFixed(1)}}px, 0, 0)`;
      }}
      if (s.bodyEl) {{
        const be = smoothstep(0.35, 1.0, mp);
        const ty = lerp(12, 0, be);
        s.bodyEl.style.visibility = 'visible';
        s.bodyEl.style.opacity = lerp(0.15, 1, be).toFixed(3);
        s.bodyEl.style.transform = `translate3d(0, ${{ty.toFixed(1)}}px, 0)`;
      }}
    }});
  }}

  function updateSafetyScroll() {{
    if (!safetyRows.length) return;
    const vh = window.innerHeight || 900;
    if (prefersReduced) {{
      safetyRows.forEach((row) => row.classList.add('in-view'));
      return;
    }}

    // Sequential box reveal: alternates left/right entry and stays readable while scrolling
    safetyRows.forEach((row) => {{
      const r = row.getBoundingClientRect();
      if (r.top <= vh * 0.82) {{
        row.classList.add('in-view');
      }} else if (r.top > vh * 0.94) {{
        row.classList.remove('in-view');
      }}
    }});
  }}

  // --- 12-Stage Sequential Zigzag Hand-Drawn Black-Pen Workflow Diagram ---
  // Strict chronological sequence across normalized scroll progress w in [0, 1]:
  //   Stage 1 (idx=0): outline-0 -> content-0
  //   Stages 2..12 (idx=1..11): conn-(i-1) -> node-i -> num-i -> outline-i -> content-i
  // Initial state (w = 0): ZERO boxes, ZERO nodes, ZERO numbers, ZERO connectors visible.
  const wfSection = document.getElementById('workflow');
  const wfWrap = document.getElementById('workflowZigzag');
  const wfOverlay = document.getElementById('wfDrawingOverlay');
  const wfRows = Array.from(document.querySelectorAll('.wf-zz-row'));
  let wfSteps = [];

  function buildNodeScribblePath(cx, cy, radius, endX, endY, seed) {{
    // Organic 2.45-loop irregular circular scribble with short pen tail joining Box i's border
    const pts = [];
    const totalTurns = 2.45;
    const count = 28;
    const entryAngle = Math.atan2(endY - cy, endX - cx) + Math.PI;
    for (let k = 0; k <= count; k++) {{
      const u = k / count;
      const theta = entryAngle + u * totalTurns * Math.PI * 2;
      const rMod = radius * (1.0 - u * 0.08) + Math.sin(theta * 2.5 + seed * 1.7) * 1.85;
      const rx = rMod + Math.cos(theta * 3.1 + seed) * 1.1;
      const ry = rMod * 0.94 + Math.sin(theta * 2.9 + seed * 1.9) * 1.2;
      pts.push({{
        x: cx + Math.cos(theta) * rx,
        y: cy + Math.sin(theta) * ry,
      }});
    }}
    let d = `M ${{pts[0].x.toFixed(1)}},${{pts[0].y.toFixed(1)}}`;
    for (let k = 0; k < pts.length - 1; k++) {{
      const p0 = pts[k];
      const p1 = pts[k + 1];
      const mx = (p0.x + p1.x) * 0.5;
      const my = (p0.y + p1.y) * 0.5;
      d += ` Q ${{p0.x.toFixed(1)}},${{p0.y.toFixed(1)}} ${{mx.toFixed(1)}},${{my.toFixed(1)}}`;
    }}
    const last = pts[pts.length - 1];
    const ctrlX = (last.x + endX) * 0.5 + Math.sin(seed * 2.3) * 3.5;
    const ctrlY = (last.y + endY) * 0.5 - 3.5;
    d += ` Q ${{ctrlX.toFixed(1)}},${{ctrlY.toFixed(1)}} ${{endX.toFixed(1)}},${{endY.toFixed(1)}}`;
    return d;
  }}

  function buildIrregularCardPath(box, seed) {{
    // Hand-drawn irregular rectangle starting cleanly at (joinX, joinY)
    const j = (k) => Math.sin(seed * 3.7 + k * 2.3) * 1.45;
    const L = box.L;
    const T = box.T;
    const R = box.R;
    const B = box.B;
    const r = 12;
    const midX = (L + R) * 0.5;
    const midY = (T + B) * 0.5;

    if (box.side === 'right') {{
      // Starts on left border (where Node scribble tail arrives), traces up -> top -> right -> bottom -> back to joinY
      const jy = clamp(box.joinY, T + r + 8, B - r - 8);
      return [
        `M ${{(L + j(0) * 0.4).toFixed(1)}},${{jy.toFixed(1)}}`,
        `Q ${{(L + j(1)).toFixed(1)}},${{(T + (jy - T) * 0.5).toFixed(1)}} ${{(L + j(2) * 0.5).toFixed(1)}},${{(T + r).toFixed(1)}}`,
        `Q ${{(L - 0.9).toFixed(1)}},${{(T - 0.8).toFixed(1)}} ${{(L + r).toFixed(1)}},${{(T + j(3) * 0.5).toFixed(1)}}`,
        `Q ${{(midX - 14).toFixed(1)}},${{(T + j(4)).toFixed(1)}} ${{(R - r).toFixed(1)}},${{(T + j(5) * 0.5).toFixed(1)}}`,
        `Q ${{(R + 1.1).toFixed(1)}},${{(T - 0.7).toFixed(1)}} ${{(R + j(6) * 0.5).toFixed(1)}},${{(T + r).toFixed(1)}}`,
        `Q ${{(R + j(7)).toFixed(1)}},${{midY.toFixed(1)}} ${{(R + j(8) * 0.5).toFixed(1)}},${{(B - r).toFixed(1)}}`,
        `Q ${{(R + 0.9).toFixed(1)}},${{(B + 0.9).toFixed(1)}} ${{(R - r).toFixed(1)}},${{(B + j(9) * 0.5).toFixed(1)}}`,
        `Q ${{(midX + 16).toFixed(1)}},${{(B + j(10)).toFixed(1)}} ${{(L + r).toFixed(1)}},${{(B + j(11) * 0.5).toFixed(1)}}`,
        `Q ${{(L - 0.9).toFixed(1)}},${{(B + 0.9).toFixed(1)}} ${{(L + j(12) * 0.5).toFixed(1)}},${{(B - r).toFixed(1)}}`,
        `Q ${{(L + j(13)).toFixed(1)}},${{(B - (B - jy) * 0.45).toFixed(1)}} ${{(L + 0.4).toFixed(1)}},${{(jy + 1.5).toFixed(1)}}`,
      ].join(' ');
    }}

    if (box.idx > 0 && box.side === 'left') {{
      // Starts on right border (where Node scribble tail arrives), traces down -> bottom -> left -> top -> back to joinY
      const jy = clamp(box.joinY, T + r + 8, B - r - 8);
      return [
        `M ${{(R + j(0) * 0.4).toFixed(1)}},${{jy.toFixed(1)}}`,
        `Q ${{(R + j(1)).toFixed(1)}},${{(B - (B - jy) * 0.45).toFixed(1)}} ${{(R + j(2) * 0.5).toFixed(1)}},${{(B - r).toFixed(1)}}`,
        `Q ${{(R + 0.9).toFixed(1)}},${{(B + 0.9).toFixed(1)}} ${{(R - r).toFixed(1)}},${{(B + j(3) * 0.5).toFixed(1)}}`,
        `Q ${{(midX + 16).toFixed(1)}},${{(B + j(4)).toFixed(1)}} ${{(L + r).toFixed(1)}},${{(B + j(5) * 0.5).toFixed(1)}}`,
        `Q ${{(L - 0.9).toFixed(1)}},${{(B + 0.8).toFixed(1)}} ${{(L + j(6) * 0.5).toFixed(1)}},${{(B - r).toFixed(1)}}`,
        `Q ${{(L + j(7)).toFixed(1)}},${{midY.toFixed(1)}} ${{(L + j(8) * 0.5).toFixed(1)}},${{(T + r).toFixed(1)}}`,
        `Q ${{(L - 0.8).toFixed(1)}},${{(T - 0.8).toFixed(1)}} ${{(L + r).toFixed(1)}},${{(T + j(9) * 0.5).toFixed(1)}}`,
        `Q ${{(midX - 16).toFixed(1)}},${{(T + j(10)).toFixed(1)}} ${{(R - r).toFixed(1)}},${{(T + j(11) * 0.5).toFixed(1)}}`,
        `Q ${{(R + 1.1).toFixed(1)}},${{(T - 0.7).toFixed(1)}} ${{(R + j(12) * 0.5).toFixed(1)}},${{(T + r).toFixed(1)}}`,
        `Q ${{(R + j(13)).toFixed(1)}},${{(T + (jy - T) * 0.5).toFixed(1)}} ${{(R - 0.4).toFixed(1)}},${{(jy - 1.5).toFixed(1)}}`,
      ].join(' ');
    }}

    // Box 1 (idx=0): starts near top-left and traces clockwise around the full rectangle
    return [
      `M ${{(L + r).toFixed(1)}},${{(T + j(1) * 0.4).toFixed(1)}}`,
      `Q ${{(midX - 14).toFixed(1)}},${{(T + j(2)).toFixed(1)}} ${{(R - r).toFixed(1)}},${{(T + j(3) * 0.5).toFixed(1)}}`,
      `Q ${{(R + 1.1).toFixed(1)}},${{(T - 0.7).toFixed(1)}} ${{(R + j(4) * 0.5).toFixed(1)}},${{(T + r).toFixed(1)}}`,
      `Q ${{(R + j(5)).toFixed(1)}},${{midY.toFixed(1)}} ${{(R + j(6) * 0.5).toFixed(1)}},${{(B - r).toFixed(1)}}`,
      `Q ${{(R + 0.9).toFixed(1)}},${{(B + 0.9).toFixed(1)}} ${{(R - r).toFixed(1)}},${{(B + j(7) * 0.5).toFixed(1)}}`,
      `Q ${{(midX + 16).toFixed(1)}},${{(B + j(8)).toFixed(1)}} ${{(L + r).toFixed(1)}},${{(B + j(9) * 0.5).toFixed(1)}}`,
      `Q ${{(L - 0.9).toFixed(1)}},${{(B + 0.8).toFixed(1)}} ${{(L + j(10) * 0.5).toFixed(1)}},${{(B - r).toFixed(1)}}`,
      `Q ${{(L + j(11)).toFixed(1)}},${{midY.toFixed(1)}} ${{(L + j(12) * 0.5).toFixed(1)}},${{(T + r).toFixed(1)}}`,
      `Q ${{(L - 0.7).toFixed(1)}},${{(T - 0.8).toFixed(1)}} ${{(L + r + 1.5).toFixed(1)}},${{(T + 0.5).toFixed(1)}}`,
    ].join(' ');
  }}

  function buildWfConnectorPath(curr, next, idx, narrow) {{
    const wob = (idx % 2 === 0 ? 1 : -1) * 14;
    if (narrow) {{
      // Mobile: organic S-curve dropping cleanly through vertical gap into the upper-side junction node
      const sx = curr.side === 'left' ? curr.R - 36 : curr.L + 36;
      const sy = curr.B;
      const tx = next.nodeX;
      const ty = next.nodeY - next.nodeR;
      const midY = (sy + ty) * 0.5;
      const ctrl1X = sx + (curr.side === 'left' ? 18 : -18);
      const ctrl2X = tx + (next.side === 'right' ? -18 : 18);
      return [
        `M ${{sx.toFixed(1)}},${{sy.toFixed(1)}}`,
        `C ${{ctrl1X.toFixed(1)}},${{(sy + 14).toFixed(1)}} ${{((sx + tx) * 0.5 + wob * 0.6).toFixed(1)}},${{(midY - 6).toFixed(1)}} ${{((sx + tx) * 0.5).toFixed(1)}},${{midY.toFixed(1)}}`,
        `C ${{((sx + tx) * 0.5 - wob * 0.6).toFixed(1)}},${{(midY + 6).toFixed(1)}} ${{ctrl2X.toFixed(1)}},${{(ty - 10).toFixed(1)}} ${{tx.toFixed(1)}},${{ty.toFixed(1)}}`,
      ].join(' ');
    }}

    if (curr.side === 'left' && next.side === 'right') {{
      // Left Box -> sweeps right & down organically through central corridor -> Right Node left edge
      const sx = curr.R;
      const sy = curr.T + Math.min(curr.H - 22, curr.H * 0.66);
      const tx = next.nodeX - next.nodeR;
      const ty = next.nodeY;
      const midX = (sx + tx) * 0.5;
      const midY = (sy + ty) * 0.5;
      return [
        `M ${{sx.toFixed(1)}},${{sy.toFixed(1)}}`,
        `C ${{(sx + (tx - sx) * 0.42).toFixed(1)}},${{(sy - 14 + wob * 0.5).toFixed(1)}} ${{(midX + 6).toFixed(1)}},${{(midY - 12).toFixed(1)}} ${{midX.toFixed(1)}},${{(midY + 4).toFixed(1)}}`,
        `C ${{(midX - 8).toFixed(1)}},${{(midY + 22).toFixed(1)}} ${{(tx - (tx - sx) * 0.34).toFixed(1)}},${{(ty + 18).toFixed(1)}} ${{tx.toFixed(1)}},${{ty.toFixed(1)}}`,
      ].join(' ');
    }}

    // Right Box -> sweeps left & down organically through central corridor -> Left Node right edge
    const sx = curr.L;
    const sy = curr.T + Math.min(curr.H - 22, curr.H * 0.66);
    const tx = next.nodeX + next.nodeR;
    const ty = next.nodeY;
    const midX = (sx + tx) * 0.5;
    const midY = (sy + ty) * 0.5;
    return [
      `M ${{sx.toFixed(1)}},${{sy.toFixed(1)}}`,
      `C ${{(sx - (sx - tx) * 0.42).toFixed(1)}},${{(sy - 14 - wob * 0.5).toFixed(1)}} ${{(midX - 6).toFixed(1)}},${{(midY - 12).toFixed(1)}} ${{midX.toFixed(1)}},${{(midY + 4).toFixed(1)}}`,
      `C ${{(midX + 8).toFixed(1)}},${{(midY + 22).toFixed(1)}} ${{(tx + (sx - tx) * 0.34).toFixed(1)}},${{(ty + 18).toFixed(1)}} ${{tx.toFixed(1)}},${{ty.toFixed(1)}}`,
    ].join(' ');
  }}

  function measureWorkflowDiagram() {{
    if (!wfSection || !wfWrap || !wfOverlay || wfRows.length !== 12) return;
    const svgNS = 'http://www.w3.org/2000/svg';
    const narrow = (window.innerWidth || 1440) <= 820;

    // Build exact 57-step sequence once:
    //   Stage 0: outline-0 -> content-0
    //   Stages 1..11: conn-(i-1) -> node-i -> num-i -> outline-i -> content-i
    if (!wfSteps.length) {{
      wfOverlay.textContent = '';
      const rawSteps = [];
      const pushPath = (type, idx, cls, weight) => {{
        const el = document.createElementNS(svgNS, 'path');
        el.setAttribute('class', `wf-pen-path ${{cls}}`);
        el.setAttribute('data-wf-step', `${{type}}-${{idx}}`);
        wfOverlay.appendChild(el);
        rawSteps.push({{ kind: 'path', type, idx, weight, el, len: 0, startW: 0, endW: 1 }});
      }};
      const pushReveal = (type, idx, el, side, weight) => {{
        rawSteps.push({{ kind: type, type, idx, side, weight, el, startW: 0, endW: 1 }});
      }};

      const card0 = wfRows[0].querySelector('.wf-card');
      pushPath('outline', 0, 'wf-pen-outline', 1.35);
      pushReveal('content', 0, card0, 'left', 0.65);

      for (let i = 1; i < wfRows.length; i++) {{
        const side = i % 2 === 0 ? 'left' : 'right';
        const card = wfRows[i].querySelector('.wf-card');
        const numEl = wfRows[i].querySelector('.wf-node-num');
        pushPath('conn', i - 1, 'wf-pen-conn', 1.15);
        pushPath('node', i, 'wf-pen-node', 0.85);
        pushReveal('num', i, numEl, side, 0.25);
        pushPath('outline', i, 'wf-pen-outline', 1.35);
        pushReveal('content', i, card, side, 0.65);
      }}

      const totalWeight = rawSteps.reduce((acc, s) => acc + s.weight, 0);
      let cursor = 0;
      rawSteps.forEach((s) => {{
        s.startW = cursor / totalWeight;
        cursor += s.weight;
        s.endW = cursor / totalWeight;
      }});
      wfSteps = rawSteps;
    }}

    const wrapRect = wfWrap.getBoundingClientRect();
    const boxes = wfRows.map((row, idx) => {{
      const card = row.querySelector('.wf-card');
      const nodeEl = row.querySelector('.wf-zz-node');
      const cr = card.getBoundingClientRect();
      const side = idx % 2 === 0 ? 'left' : 'right';
      const L = cr.left - wrapRect.left;
      const T = cr.top - wrapRect.top;
      const R = cr.right - wrapRect.left;
      const B = cr.bottom - wrapRect.top;
      let nodeX = side === 'right' ? L - 42 : R + 42;
      let nodeY = T + 44;
      let nodeR = 19;
      if (nodeEl) {{
        const nr = nodeEl.getBoundingClientRect();
        nodeX = (nr.left - wrapRect.left) + nr.width * 0.5;
        nodeY = (nr.top - wrapRect.top) + nr.height * 0.5;
        nodeR = Math.min(nr.width, nr.height) * 0.42;
      }}
      let joinX = side === 'right' ? L : R;
      let joinY = clamp(nodeY, T + 20, B - 20);
      if (narrow && idx > 0) {{
        joinX = clamp(nodeX, L + 22, R - 22);
        joinY = T;
      }}
      return {{ idx, side, L, T, R, B, W: cr.width, H: cr.height, nodeX, nodeY, nodeR, joinX, joinY }};
    }});

    wfSteps.forEach((step) => {{
      if (step.kind === 'path') {{
        let d = '';
        if (step.type === 'outline') {{
          d = buildIrregularCardPath(boxes[step.idx], step.idx + 1);
        }} else if (step.type === 'node') {{
          const b = boxes[step.idx];
          d = buildNodeScribblePath(b.nodeX, b.nodeY, b.nodeR, b.joinX, b.joinY, step.idx + 1);
        }} else if (step.type === 'conn') {{
          d = buildWfConnectorPath(boxes[step.idx], boxes[step.idx + 1], step.idx, narrow);
        }}
        step.el.setAttribute('d', d);
        const len = step.el.getTotalLength ? step.el.getTotalLength() : 0;
        step.len = len;
        step.el.style.strokeDasharray = len ? `${{len.toFixed(1)}}` : '';
        if (prefersReduced) {{
          step.el.style.strokeDashoffset = '0';
          step.el.style.visibility = 'visible';
        }} else {{
          step.el.style.strokeDashoffset = len.toFixed(1);
          step.el.style.visibility = 'hidden';
        }}
      }} else if (step.kind === 'content' && step.el) {{
        if (prefersReduced) {{
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
          step.el.style.clipPath = 'none';
          step.el.classList.add('is-revealed');
        }} else {{
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
          step.el.style.clipPath = step.side === 'right' ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)';
          step.el.classList.remove('is-revealed');
        }}
      }} else if (step.kind === 'num' && step.el) {{
        if (prefersReduced) {{
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
        }} else {{
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
        }}
      }}
    }});
  }}

  function updateWorkflowDrawing() {{
    if (!wfSection || !wfWrap || !wfSteps.length) return;
    if (prefersReduced) {{
      wfSteps.forEach((s) => {{
        if (s.kind === 'path') {{
          s.el.style.strokeDashoffset = '0';
          s.el.style.visibility = 'visible';
        }} else if (s.kind === 'content' && s.el) {{
          s.el.style.visibility = 'visible';
          s.el.style.opacity = '1';
          s.el.style.clipPath = 'none';
          s.el.classList.add('is-revealed');
        }} else if (s.kind === 'num' && s.el) {{
          s.el.style.visibility = 'visible';
          s.el.style.opacity = '1';
        }}
      }});
      return;
    }}

    const rect = wfWrap.getBoundingClientRect();
    const vh = window.innerHeight || 900;
    // Anchor landing keeps wfWrap.top ~285-350px (> startTrigger), so initial Workflow view is completely blank.
    // As the user scrolls down, the drawing tracks the middle of the viewport all the way through Box 12.
    const startTrigger = Math.min(265, vh * 0.30);
    const endTrigger = vh * 0.68;
    const totalSpan = Math.max(1, (rect.height + startTrigger) - endTrigger);
    const traveled = Math.max(0, (startTrigger - rect.top) - 2);
    const w = clamp(traveled / Math.max(1, totalSpan - 2), 0, 1);

    wfSteps.forEach((step) => {{
      const local = clamp((w - step.startW) / Math.max(0.0001, step.endW - step.startW), 0, 1);
      if (step.kind === 'path') {{
        if (local <= 0.001) {{
          step.el.style.strokeDashoffset = step.len.toFixed(1);
          step.el.style.visibility = 'hidden';
        }} else {{
          const off = local >= 0.999 ? 0 : step.len * (1 - local);
          step.el.style.strokeDashoffset = off.toFixed(1);
          step.el.style.visibility = 'visible';
        }}
      }} else if (step.kind === 'content' && step.el) {{
        if (local <= 0.001) {{
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
          step.el.style.clipPath = step.side === 'right' ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)';
          step.el.classList.remove('is-revealed');
        }} else {{
          const pct = (1 - local) * 100;
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
          step.el.style.clipPath = step.side === 'right'
            ? `inset(0 0 0 ${{pct.toFixed(1)}}%)`
            : `inset(0 ${{pct.toFixed(1)}}% 0 0)`;
          step.el.classList.toggle('is-revealed', local > 0.05);
        }}
      }} else if (step.kind === 'num' && step.el) {{
        if (local <= 0.05) {{
          step.el.style.visibility = 'hidden';
          step.el.style.opacity = '0';
        }} else {{
          step.el.style.visibility = 'visible';
          step.el.style.opacity = '1';
        }}
      }}
    }});
  }}

  measureWorkflowDiagram();

  let ticking = false;
  function updateScrollEffects() {{
    ticking = false;
    const y = window.scrollY || window.pageYOffset || 0;
    if (navbar) {{
      navbar.classList.toggle('scrolled', y > 18);
    }}
    updateSafetyScroll();
    updateWorkflowDrawing();
    if (prefersReduced) {{
      slides.forEach((s) => {{
        s.el.style.opacity = '';
        s.el.style.transform = '';
        if (s.boxEl) {{ s.boxEl.style.cssText = ''; }}
        if (s.orbitSvg) {{ s.orbitSvg.style.opacity = ''; }}
        if (s.kickerEl) {{ s.kickerEl.style.cssText = ''; }}
        if (s.bodyEl) {{ s.bodyEl.style.cssText = ''; }}
      }});
      return;
    }}
    if (isMobile()) {{
      slides.forEach((s) => {{
        s.el.style.opacity = '';
        s.el.style.transform = '';
        if (s.orbitSvg) {{ s.orbitSvg.style.opacity = '0'; }}
      }});
      renderStoryMobile();
      return;
    }}
    if (heroFrame && y < 900) {{
      const px = Math.min(26, y * 0.042);
      heroFrame.style.setProperty('--hero-parallax', `${{px.toFixed(1)}}px`);
    }}
    if (storySection && storyViewport) {{
      const rect = storySection.getBoundingClientRect();
      const navH = navbar ? navbar.getBoundingClientRect().height : 70;
      const totalTravel = Math.max(1, storySection.offsetHeight - storyViewport.offsetHeight);
      const traveled = navH - rect.top;
      const p = clamp(traveled / totalTravel, 0, 1);
      renderStoryAtProgress(p);
    }}
  }}

  function onScroll() {{
    if (!ticking) {{
      ticking = true;
      window.requestAnimationFrame(updateScrollEffects);
    }}
  }}
  function onResize() {{
    measureStage();
    measureWorkflowDiagram();
    updateScrollEffects();
  }}
  window.addEventListener('scroll', onScroll, {{ passive: true }});
  window.addEventListener('resize', onResize, {{ passive: true }});
  window.addEventListener('load', () => {{ measureStage(); measureWorkflowDiagram(); updateScrollEffects(); }}, {{ once: true }});
  updateScrollEffects();

  // --- IntersectionObserver Reveals & Metric Count-Up ---
  const observers = [];

  const metricCards = document.querySelectorAll('.metric-card');
  const metricObserver = new IntersectionObserver((entries, obs) => {{
    entries.forEach((entry) => {{
      if (!entry.isIntersecting) return;
      const card = entry.target;
      card.classList.add('visible');
      const valEl = card.querySelector('[data-count-target]');
      if (valEl && !valEl.dataset.counted) {{
        valEl.dataset.counted = '1';
        const target = parseInt(valEl.getAttribute('data-count-target') || '0', 10);
        if (prefersReduced || target === 0) {{
          valEl.textContent = String(target);
        }} else {{
          const start = performance.now();
          const dur = 820;
          const step = (now) => {{
            const t = Math.min(1, (now - start) / dur);
            const eased = 1 - Math.pow(1 - t, 3);
            valEl.textContent = String(Math.round(target * eased));
            if (t < 1) requestAnimationFrame(step);
            else valEl.textContent = String(target);
          }};
          requestAnimationFrame(step);
        }}
      }}
      obs.unobserve(card);
    }});
  }}, {{ threshold: 0.25 }});
  metricCards.forEach((c) => metricObserver.observe(c));
  observers.push(metricObserver);

  window.addEventListener('pagehide', () => {{
    window.removeEventListener('scroll', onScroll);
    window.removeEventListener('resize', onResize);
    if (onFunnelResize) window.removeEventListener('resize', onFunnelResize);
    if (funnelRaf) cancelAnimationFrame(funnelRaf);
    if (safetyStack && onSafetyPointerMove) {{
      safetyStack.removeEventListener('pointermove', onSafetyPointerMove);
      safetyStack.removeEventListener('pointerleave', onSafetyPointerLeave);
    }}
    observers.forEach((o) => o.disconnect());
  }}, {{ once: true }});

  // --- Safety Rows Cursor-Reactive Spotlight (hover desktop only, respects reduced motion) ---
  const safetyStack = document.getElementById('safetyStack');
  let onSafetyPointerMove = null;
  let onSafetyPointerLeave = null;
  if (safetyStack && !prefersReduced && window.matchMedia && window.matchMedia('(hover: hover)').matches) {{
    let spotRaf = 0;
    let lastEvent = null;
    let activeCard = null;
    const clearLit = () => {{
      if (activeCard) {{
        activeCard.classList.remove('is-lit');
        activeCard = null;
      }}
    }};
    onSafetyPointerMove = (e) => {{
      lastEvent = e;
      if (spotRaf) return;
      spotRaf = requestAnimationFrame(() => {{
        spotRaf = 0;
        const ev = lastEvent;
        if (!ev) return;
        const card = ev.target && ev.target.closest ? ev.target.closest('.safety-copy') : null;
        if (!card) {{
          clearLit();
          return;
        }}
        if (activeCard && activeCard !== card) activeCard.classList.remove('is-lit');
        activeCard = card;
        const rect = card.getBoundingClientRect();
        card.style.setProperty('--mx', `${{(ev.clientX - rect.left).toFixed(1)}}px`);
        card.style.setProperty('--my', `${{(ev.clientY - rect.top).toFixed(1)}}px`);
        card.classList.add('is-lit');
      }});
    }};
    onSafetyPointerLeave = () => clearLit();
    safetyStack.addEventListener('pointermove', onSafetyPointerMove, {{ passive: true }});
    safetyStack.addEventListener('pointerleave', onSafetyPointerLeave, {{ passive: true }});
  }}

  // --- Deterministic Signal-Sorting Galton Funnel (contained spline-physics, gate color transition, stacked piles) ---
  const funnelCanvas = document.getElementById('signalFunnelCanvas');
  let funnelRaf = 0;
  let onFunnelResize = null;
  if (funnelCanvas && funnelCanvas.getContext) {{
    const ctx = funnelCanvas.getContext('2d');
    const RAW_RGB = [233, 238, 242]; // Ice Silver raw incoming bundle (#E9EEF2)
    const OUTCOMES = [
      {{ hex: '#F2B544', rgb: [242, 181, 68],  weight: 0.42 }}, // confirmed_incident
      {{ hex: '#E9EEF2', rgb: [233, 238, 242], weight: 0.70 }}, // likely_false_alarm
      {{ hex: '#B9A3C4', rgb: [185, 163, 196], weight: 1.00 }}, // needs_human_review
    ];

    let cw = 460;
    let ch = 310;
    let geom = {{}};
    let pegRows = [];
    let allPegs = [];
    let binSlots = [[], [], []];
    let binStacks = [0, 0, 0];
    let binFlash = [0, 0, 0];
    let binFade = [1, 1, 1];
    let binResetting = [false, false, false];
    let gatePulse = 0;
    let gatePulseRgb = RAW_RGB;
    let particles = [];
    let ripples = [];
    let spawnTimer = 0;
    let lastTs = 0;
    let seed = 1337;

    const rand = () => {{
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    }};

    const mixRgb = (a, b, t) => {{
      const k = clamp(t, 0, 1);
      const r = Math.round(a[0] + (b[0] - a[0]) * k);
      const g = Math.round(a[1] + (b[1] - a[1]) * k);
      const bl = Math.round(a[2] + (b[2] - a[2]) * k);
      return [r, g, bl];
    }};
    const rgbaStr = (rgb, a) => `rgba(${{rgb[0]}},${{rgb[1]}},${{rgb[2]}},${{a.toFixed(3)}})`;

    function buildFunnelLayout() {{
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = funnelCanvas.getBoundingClientRect();
      cw = Math.max(250, Math.round(rect.width || 460));
      ch = Math.max(230, Math.round(rect.height || 310));
      funnelCanvas.width = Math.round(cw * dpr);
      funnelCanvas.height = Math.round(ch * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const padX = Math.max(14, Math.round(cw * 0.045));
      const left = padX;
      const right = cw - padX;
      const innerW = right - left;
      const midX = cw * 0.5;
      const binW = innerW / 3;
      const binTop = ch - 52;
      const binBot = ch - 9;

      const rowCounts = [3, 4, 5, 6, 7, 8];
      const maxCols = rowCounts[rowCounts.length - 1];
      const colStep = Math.min(50, (innerW - 32) / (maxCols - 1));
      const pegTopY = ch * 0.295;
      const pegBotY = ch * 0.70;
      const rowStep = (pegBotY - pegTopY) / (rowCounts.length - 1);
      const throatHalf = Math.max(15, Math.min(26, colStep * 0.54));
      const topHalf = Math.min(92, innerW * 0.23);
      const gateY = ch * 0.232;

      geom = {{ left, right, innerW, midX, binW, binTop, binBot, colStep, pegTopY, pegBotY, rowStep, throatHalf, topHalf, gateY }};

      pegRows = [];
      allPegs = [];
      for (let r = 0; r < rowCounts.length; r++) {{
        const cols = rowCounts[r];
        const rowW = (cols - 1) * colStep;
        const startX = midX - rowW * 0.5;
        const row = [];
        for (let c = 0; c < cols; c++) {{
          const pg = {{ x: startX + c * colStep, y: pegTopY + r * rowStep, r, c, glow: 0, rgb: RAW_RGB }};
          row.push(pg);
          allPegs.push(pg);
        }}
        pegRows.push(row);
      }}

      // Precompute clean staggered hex-packed landing slots inside each of the 3 trays
      binSlots = [[], [], []];
      const dotSpacing = cw < 320 ? 9.5 : 11;
      const rowH = cw < 320 ? 8.2 : 9.2;
      for (let bi = 0; bi < 3; bi++) {{
        const bLeft = left + bi * binW + 10;
        const bRight = left + (bi + 1) * binW - 10;
        const availW = Math.max(36, bRight - bLeft);
        const perRow = Math.max(3, Math.floor(availW / dotSpacing) + 1);
        const slots = [];
        for (let row = 0; row < 3; row++) {{
          const count = row % 2 === 1 ? Math.max(2, perRow - 1) : perRow;
          const span = (count - 1) * dotSpacing;
          const sx = (bLeft + bRight - span) * 0.5;
          const sy = binBot - 7 - row * rowH;
          for (let col = 0; col < count; col++) {{
            slots.push({{ x: sx + col * dotSpacing, y: sy }});
          }}
        }}
        binSlots[bi] = slots;
      }}
    }}

    function buildSignalPath(bucket, slotIdx) {{
      const {{ midX, left, binW, throatHalf, gateY }} = geom;
      const binCX = left + (bucket + 0.5) * binW;
      const slots = binSlots[bucket];
      const target = slots[slotIdx % Math.max(1, slots.length)] || {{ x: binCX, y: geom.binBot - 8 }};

      // Choose entry peg aligned smoothly beneath the hopper throat
      const startOffset = (rand() - 0.5) * (throatHalf * 1.15);
      const startX = midX + startOffset;
      const startY = 8;

      const throatX = clamp(midX + startOffset * 0.42, midX - throatHalf + 5, midX + throatHalf - 5);
      let pegIdx = throatX < midX - 6 ? 0 : (throatX > midX + 6 ? 2 : 1);

      const segs = [
        // 1. Hopper funnel slide into narrow neck
        {{ x0: startX, y0: startY, x1: throatX, y1: gateY - 6, dur: 0.40, arc: 0, kind: 'drop', peg: null }},
        // 2. Pass through deterministic classification gate onto Row 0 peg crown
        {{ x0: throatX, y0: gateY - 6, x1: pegRows[0][pegIdx].x, y1: pegRows[0][pegIdx].y - 5.2, dur: 0.25, arc: 0, kind: 'gate', peg: pegRows[0][pegIdx] }},
      ];

      // 3. Constrained Galton peg-to-peg parabolic hops strictly inside the lattice
      for (let r = 0; r < pegRows.length - 1; r++) {{
        const curPeg = pegRows[r][pegIdx];
        const leftChild = pegRows[r + 1][pegIdx];
        const rightChild = pegRows[r + 1][pegIdx + 1];
        const dLeft = Math.abs(leftChild.x - target.x);
        const dRight = Math.abs(rightChild.x - target.x);
        // Strongly guide toward target bin while permitting natural alternating bounces when close
        let nextIdx;
        if (Math.abs(dLeft - dRight) < geom.colStep * 0.35) {{
          nextIdx = rand() < 0.5 ? pegIdx : pegIdx + 1;
        }} else {{
          nextIdx = dLeft < dRight ? pegIdx : pegIdx + 1;
        }}
        const nextPeg = pegRows[r + 1][nextIdx];
        segs.push({{
          x0: curPeg.x,
          y0: curPeg.y - 5.2,
          x1: nextPeg.x,
          y1: nextPeg.y - 5.2,
          dur: 0.24 + rand() * 0.04,
          arc: 9.5 + rand() * 3.5,
          kind: 'hop',
          peg: nextPeg,
        }});
        pegIdx = nextIdx;
      }}

      // 4. Clean gravity curve from bottom peg into exact stacked tray slot
      const lastPeg = pegRows[pegRows.length - 1][pegIdx];
      segs.push({{
        x0: lastPeg.x,
        y0: lastPeg.y - 5.2,
        x1: target.x,
        y1: target.y,
        dur: 0.38,
        arc: 6.5,
        kind: 'land',
        peg: null,
      }});

      return {{ segs, target }};
    }}

    function spawnSignal() {{
      const rv = rand();
      const bucket = rv < OUTCOMES[0].weight ? 0 : (rv < OUTCOMES[1].weight ? 1 : 2);
      const maxSlots = Math.max(6, binSlots[bucket].length);
      if (binResetting[bucket]) {{
        // Pick an alternate non-resetting bucket so intake keeps flowing smoothly
        const alt = [0, 1, 2].find((b) => !binResetting[b]);
        if (alt === undefined) return;
        const path = buildSignalPath(alt, binStacks[alt] % maxSlots);
        particles.push({{
          bucket: alt,
          rgb: OUTCOMES[alt].rgb,
          segs: path.segs,
          segIdx: 0,
          t: 0,
          colorMix: 0,
          x: path.segs[0].x0,
          y: path.segs[0].y0,
          trail: [],
        }});
        return;
      }}
      const slotIdx = Math.min(binStacks[bucket], maxSlots - 1);
      const path = buildSignalPath(bucket, slotIdx);
      particles.push({{
        bucket,
        rgb: OUTCOMES[bucket].rgb,
        segs: path.segs,
        segIdx: 0,
        t: 0,
        colorMix: 0,
        x: path.segs[0].x0,
        y: path.segs[0].y0,
        trail: [],
      }});
    }}

    function seedInitialStacks() {{
      const initCounts = [9, 6, 7];
      for (let bi = 0; bi < 3; bi++) {{
        const maxSlots = Math.max(6, binSlots[bi].length);
        binStacks[bi] = Math.min(initCounts[bi], maxSlots - 3);
        binFade[bi] = 1;
        binResetting[bi] = false;
        binFlash[bi] = 0;
      }}
    }}

    function drawBackgroundChassis() {{
      const {{ left, right, midX, binW, binTop, binBot, throatHalf, topHalf, gateY }} = geom;
      ctx.save();

      // Subtle glass-hopper fill silhouette
      ctx.beginPath();
      ctx.moveTo(midX - topHalf, 8);
      ctx.quadraticCurveTo(midX - topHalf * 0.78, ch * 0.145, midX - throatHalf, ch * 0.175);
      ctx.lineTo(midX - throatHalf, ch * 0.22);
      ctx.lineTo(midX + throatHalf, ch * 0.22);
      ctx.lineTo(midX + throatHalf, ch * 0.175);
      ctx.quadraticCurveTo(midX + topHalf * 0.78, ch * 0.145, midX + topHalf, 8);
      const hopperFill = ctx.createLinearGradient(0, 8, 0, gateY);
      hopperFill.addColorStop(0, 'rgba(233, 238, 242, 0.015)');
      hopperFill.addColorStop(1, 'rgba(242, 181, 68, 0.055)');
      ctx.fillStyle = hopperFill;
      ctx.fill();

      // Crisp hopper walls
      ctx.strokeStyle = 'rgba(233, 238, 242, 0.28)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.moveTo(midX - topHalf, 8);
      ctx.quadraticCurveTo(midX - topHalf * 0.78, ch * 0.145, midX - throatHalf, ch * 0.175);
      ctx.lineTo(midX - throatHalf, ch * 0.22);
      ctx.moveTo(midX + topHalf, 8);
      ctx.quadraticCurveTo(midX + topHalf * 0.78, ch * 0.145, midX + throatHalf, ch * 0.175);
      ctx.lineTo(midX + throatHalf, ch * 0.22);
      ctx.stroke();

      // Outer vertical containment guides connecting pegboard span to the 3 collection trays
      ctx.strokeStyle = 'rgba(233, 238, 242, 0.075)';
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 6]);
      for (let i = 0; i <= 3; i++) {{
        const lx = left + i * binW;
        ctx.beginPath();
        ctx.moveTo(lx, gateY + 6);
        ctx.lineTo(lx, binTop);
        ctx.stroke();
      }}
      ctx.setLineDash([]);

      // Deterministic Classification Gate hairline beneath hopper throat
      ctx.save();
      ctx.strokeStyle = gatePulse > 0.04
        ? rgbaStr(gatePulseRgb, 0.28 + gatePulse * 0.58)
        : 'rgba(242, 181, 68, 0.26)';
      ctx.lineWidth = gatePulse > 0.04 ? 1.5 : 1;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(midX - throatHalf - 16, gateY);
      ctx.lineTo(midX + throatHalf + 16, gateY);
      ctx.stroke();
      ctx.setLineDash([]);
      // Terminal gate beacons
      [midX - throatHalf - 16, midX + throatHalf + 16].forEach((gx) => {{
        ctx.beginPath();
        ctx.arc(gx, gateY, 2.2, 0, Math.PI * 2);
        ctx.fillStyle = gatePulse > 0.04
          ? rgbaStr(gatePulseRgb, 0.45 + gatePulse * 0.55)
          : 'rgba(242, 181, 68, 0.45)';
        ctx.fill();
      }});
      ctx.restore();

      // Ambient bottom glow pools inside each outcome tray
      for (let bi = 0; bi < 3; bi++) {{
        const bx = left + bi * binW;
        const glowAmt = 0.07 + binFlash[bi] * 0.16;
        const grad = ctx.createLinearGradient(0, binBot, 0, binTop - 10);
        grad.addColorStop(0, rgbaStr(OUTCOMES[bi].rgb, glowAmt));
        grad.addColorStop(1, rgbaStr(OUTCOMES[bi].rgb, 0));
        ctx.fillStyle = grad;
        ctx.fillRect(bx + 1, binTop - 10, binW - 2, binBot - binTop + 10);
      }}

      // Crisp 3-bucket collection trays
      ctx.strokeStyle = 'rgba(233, 238, 242, 0.24)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.moveTo(left, binTop);
      ctx.lineTo(left, binBot);
      ctx.lineTo(right, binBot);
      ctx.lineTo(right, binTop);
      for (let i = 1; i < 3; i++) {{
        const dx = left + i * binW;
        ctx.moveTo(dx, binTop);
        ctx.lineTo(dx, binBot);
      }}
      ctx.stroke();

      // Accent top lips at the floor of each tray
      for (let bi = 0; bi < 3; bi++) {{
        const bx = left + bi * binW + 10;
        const bw = binW - 20;
        ctx.strokeStyle = rgbaStr(OUTCOMES[bi].rgb, 0.35 + binFlash[bi] * 0.5);
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(bx, binBot);
        ctx.lineTo(bx + bw, binBot);
        ctx.stroke();
      }}

      // Stacked hex-packed dots in each tray
      const dotR = cw < 320 ? 2.75 : 3.2;
      for (let bi = 0; bi < 3; bi++) {{
        const slots = binSlots[bi];
        const count = Math.min(binStacks[bi], slots.length);
        const alpha = 0.9 * binFade[bi];
        if (alpha <= 0.01) continue;
        ctx.fillStyle = rgbaStr(OUTCOMES[bi].rgb, alpha);
        for (let i = 0; i < count; i++) {{
          const s = slots[i];
          ctx.beginPath();
          ctx.arc(s.x, s.y, dotR, 0, Math.PI * 2);
          ctx.fill();
        }}
      }}

      // Pegboard nodes with soft impact halo
      allPegs.forEach((pg) => {{
        if (pg.glow > 0.03) {{
          const halo = ctx.createRadialGradient(pg.x, pg.y, 1, pg.x, pg.y, 10 + pg.glow * 6);
          halo.addColorStop(0, rgbaStr(pg.rgb, pg.glow * 0.55));
          halo.addColorStop(1, rgbaStr(pg.rgb, 0));
          ctx.fillStyle = halo;
          ctx.beginPath();
          ctx.arc(pg.x, pg.y, 10 + pg.glow * 6, 0, Math.PI * 2);
          ctx.fill();
        }}
        ctx.beginPath();
        ctx.arc(pg.x, pg.y, 2.35, 0, Math.PI * 2);
        ctx.fillStyle = pg.glow > 0.03
          ? rgbaStr(mixRgb([180, 174, 190], pg.rgb, pg.glow), 0.45 + pg.glow * 0.55)
          : 'rgba(233, 238, 242, 0.28)';
        ctx.fill();
      }});

      ctx.restore();
    }}

    function drawRipplesAndParticles() {{
      // Impact ripples at pegs & gate
      ripples.forEach((rp) => {{
        ctx.beginPath();
        ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
        ctx.strokeStyle = rgbaStr(rp.rgb, rp.life * 0.65);
        ctx.lineWidth = 1.1;
        ctx.stroke();
      }});

      // Smooth velocity trails + luminous dot cores
      const dotR = cw < 320 ? 2.9 : 3.35;
      particles.forEach((pt) => {{
        const col = mixRgb(RAW_RGB, pt.rgb, pt.colorMix);
        if (pt.trail.length > 1) {{
          for (let i = 1; i < pt.trail.length; i++) {{
            const frac = i / pt.trail.length;
            ctx.beginPath();
            ctx.moveTo(pt.trail[i - 1].x, pt.trail[i - 1].y);
            ctx.lineTo(pt.trail[i].x, pt.trail[i].y);
            ctx.strokeStyle = rgbaStr(col, frac * 0.34);
            ctx.lineWidth = dotR * frac * 1.15;
            ctx.lineCap = 'round';
            ctx.stroke();
          }}
        }}
        // Soft outer bloom around traveling signal
        const bloom = ctx.createRadialGradient(pt.x, pt.y, 0.5, pt.x, pt.y, dotR * 2.5);
        bloom.addColorStop(0, rgbaStr(col, 0.38));
        bloom.addColorStop(1, rgbaStr(col, 0));
        ctx.fillStyle = bloom;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, dotR * 2.5, 0, Math.PI * 2);
        ctx.fill();

        // Crisp core sphere
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, dotR, 0, Math.PI * 2);
        ctx.fillStyle = rgbaStr(col, 0.96);
        ctx.fill();
      }});
    }}

    function drawStaticReducedScene() {{
      ctx.clearRect(0, 0, cw, ch);
      drawBackgroundChassis();
      const {{ midX, left, binW, pegTopY }} = geom;
      const samples = [
        {{ x: midX - 5, y: 24, col: RAW_RGB }},
        {{ x: midX + 6, y: 46, col: RAW_RGB }},
        {{ x: pegRows[1][1].x, y: pegRows[1][1].y - 6, col: OUTCOMES[0].rgb }},
        {{ x: pegRows[2][3].x, y: pegRows[2][3].y - 6, col: OUTCOMES[1].rgb }},
        {{ x: pegRows[4][1].x, y: pegRows[4][1].y - 6, col: OUTCOMES[0].rgb }},
        {{ x: left + 1.5 * binW, y: pegTopY + geom.rowStep * 4.7, col: OUTCOMES[1].rgb }},
        {{ x: pegRows[4][5].x, y: pegRows[4][5].y - 6, col: OUTCOMES[2].rgb }},
      ];
      samples.forEach((d) => {{
        ctx.beginPath();
        ctx.arc(d.x, d.y, 3.2, 0, Math.PI * 2);
        ctx.fillStyle = rgbaStr(d.col, 0.92);
        ctx.fill();
      }});
    }}

    function stepAndRender(ts) {{
      if (!lastTs) lastTs = ts;
      const dt = Math.min(0.05, Math.max(0.004, (ts - lastTs) / 1000));
      lastTs = ts;

      // Decay ambient glows
      gatePulse = Math.max(0, gatePulse - dt * 2.2);
      allPegs.forEach((pg) => {{
        if (pg.glow > 0) pg.glow = Math.max(0, pg.glow - dt * 2.6);
      }});
      for (let bi = 0; bi < 3; bi++) {{
        if (binFlash[bi] > 0) binFlash[bi] = Math.max(0, binFlash[bi] - dt * 2.4);
        if (binResetting[bi]) {{
          binFade[bi] = Math.max(0, binFade[bi] - dt * 1.9);
          if (binFade[bi] <= 0) {{
            binStacks[bi] = Math.min(4, Math.max(3, Math.floor(binSlots[bi].length * 0.25)));
            binResetting[bi] = false;
            binFade[bi] = 1;
          }}
        }}
      }}

      // Steady calm intake cadence (no chaotic bursts)
      spawnTimer += dt;
      if (spawnTimer >= 0.42 && particles.length < 9) {{
        spawnTimer = 0;
        spawnSignal();
      }}

      // Advance impact ripples
      for (let i = ripples.length - 1; i >= 0; i--) {{
        const rp = ripples[i];
        rp.life -= dt * 2.4;
        rp.r += dt * 28;
        if (rp.life <= 0) ripples.splice(i, 1);
      }}

      // Advance each signal along its exact peg-constrained parabolic hops
      for (let i = particles.length - 1; i >= 0; i--) {{
        const pt = particles[i];
        const seg = pt.segs[pt.segIdx];
        pt.t += dt / seg.dur;

        const u = clamp(pt.t, 0, 1);
        let easeU = u;
        if (seg.kind === 'drop') easeU = u * u * (2 - u);
        else if (seg.kind === 'land') easeU = u * u;

        const nx = lerp(seg.x0, seg.x1, easeU);
        const ny = lerp(seg.y0, seg.y1, easeU) - 4 * seg.arc * u * (1 - u);
        pt.x = nx;
        pt.y = ny;

        if (seg.kind === 'gate') {{
          pt.colorMix = Math.max(pt.colorMix, smoothstep(0.05, 0.72, u));
        }} else if (pt.segIdx >= 2) {{
          pt.colorMix = 1;
        }}

        pt.trail.push({{ x: nx, y: ny }});
        if (pt.trail.length > 6) pt.trail.shift();

        if (pt.t >= 1) {{
          if (seg.kind === 'drop') {{
            gatePulse = 1;
            gatePulseRgb = pt.rgb;
            ripples.push({{ x: seg.x1, y: geom.gateY, r: 3, life: 0.9, rgb: pt.rgb }});
          }}
          if (seg.peg) {{
            seg.peg.glow = 1;
            seg.peg.rgb = pt.rgb;
            if (seg.kind === 'hop') {{
              ripples.push({{ x: seg.peg.x, y: seg.peg.y, r: 3, life: 0.75, rgb: pt.rgb }});
            }}
          }}
          pt.segIdx += 1;
          pt.t = 0;
          if (pt.segIdx >= pt.segs.length) {{
            // Land neatly in its assigned bin stack
            const bi = pt.bucket;
            const maxSlots = binSlots[bi].length;
            binFlash[bi] = 1;
            if (!binResetting[bi]) {{
              binStacks[bi] = Math.min(maxSlots, binStacks[bi] + 1);
              if (binStacks[bi] >= maxSlots) binResetting[bi] = true;
            }}
            particles.splice(i, 1);
          }}
        }}
      }}

      ctx.clearRect(0, 0, cw, ch);
      drawBackgroundChassis();
      drawRipplesAndParticles();
    }}

    buildFunnelLayout();
    seedInitialStacks();

    if (!prefersReduced) {{
      // Pre-warm ~2.6s of simulated frames so the very first visible paint is richly mid-flight
      for (let w = 1; w <= 56; w++) {{
        stepAndRender(w * 48);
      }}
      lastTs = 0;

      let funnelVisible = false;
      const tickFunnel = (ts) => {{
        if (!funnelVisible) {{
          funnelRaf = 0;
          lastTs = 0;
          return;
        }}
        stepAndRender(ts);
        funnelRaf = requestAnimationFrame(tickFunnel);
      }};
      const funnelObs = new IntersectionObserver((entries) => {{
        funnelVisible = entries.some((e) => e.isIntersecting);
        if (funnelVisible && !funnelRaf) {{
          lastTs = 0;
          funnelRaf = requestAnimationFrame(tickFunnel);
        }} else if (!funnelVisible && funnelRaf) {{
          cancelAnimationFrame(funnelRaf);
          funnelRaf = 0;
        }}
      }}, {{ threshold: 0.05 }});
      funnelObs.observe(funnelCanvas);
      observers.push(funnelObs);
      onFunnelResize = () => {{
        buildFunnelLayout();
        seedInitialStacks();
        particles = [];
        ripples = [];
        for (let w = 1; w <= 42; w++) stepAndRender(w * 48);
        lastTs = 0;
      }};
      window.addEventListener('resize', onFunnelResize, {{ passive: true }});
    }} else {{
      drawStaticReducedScene();
    }}
  }}
}})();
</script>
</body>
</html>
"""
