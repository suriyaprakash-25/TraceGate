"""Semantic Light & Dark mode design tokens and CSS for TraceGate."""

_LIGHT_TOKENS = """
--tg-bg: #e9eef2;
--tg-surface: #f8f9fb;
--tg-surface-subtle: #dfe6ec;
--tg-surface-hover: #efeaf2;
--tg-border: #c9d2dc;
--tg-border-strong: #aebac7;
--tg-text: #35213f;
--tg-text-secondary: #584462;
--tg-text-muted: #6c5d74;
--tg-aubergine: #35213f;
--tg-aubergine-deep: #25172d;
--tg-aubergine-mid: #493055;
--tg-accent: #f2b544;
--tg-accent-hover: #e0a332;
--tg-accent-bright: #f2b544;
--tg-accent-soft: #fdf3df;
--tg-accent-text: #855006;
--tg-accent-ink: #25172d;
--tg-sidebar-bg: #35213f;
--tg-sidebar-surface: #25172d;
--tg-sidebar-border: #493055;
--tg-sidebar-text: #e9eef2;
--tg-sidebar-muted: #c8bccf;
--tg-danger: #b42318;
--tg-danger-soft: #fdecec;
--tg-danger-border: #f8c4c0;
--tg-warn: #9a4306;
--tg-warn-soft: #fff4e5;
--tg-warn-border: #f5cd92;
--tg-ok: #0f7a5a;
--tg-ok-soft: #e6f5f0;
--tg-ok-border: #a7dfd0;
--tg-neutral-soft: #dfe6ec;
--tg-neutral-border: #c9d2dc;
--tg-shadow: 0 1px 2px rgba(37, 23, 45, 0.05);
--tg-shadow-md: 0 6px 18px rgba(37, 23, 45, 0.09);
--tg-code-bg: #dfe6ec;
"""

_DARK_TOKENS = """
--tg-bg: #180f1d;
--tg-surface: #24172b;
--tg-surface-subtle: #35213f;
--tg-surface-hover: #493055;
--tg-border: #422a4e;
--tg-border-strong: #583b66;
--tg-text: #e9eef2;
--tg-text-secondary: #cbc3d1;
--tg-text-muted: #9f92a9;
--tg-aubergine: #35213f;
--tg-aubergine-deep: #180f1d;
--tg-aubergine-mid: #493055;
--tg-accent: #f2b544;
--tg-accent-hover: #e0a332;
--tg-accent-bright: #f2b544;
--tg-accent-soft: rgba(242, 181, 68, 0.14);
--tg-accent-text: #f2b544;
--tg-accent-ink: #25172d;
--tg-sidebar-bg: #25172d;
--tg-sidebar-surface: #35213f;
--tg-sidebar-border: #493055;
--tg-sidebar-text: #e9eef2;
--tg-sidebar-muted: #bfb1c9;
--tg-danger: #fca5a5;
--tg-danger-soft: rgba(220, 38, 38, 0.16);
--tg-danger-border: rgba(248, 113, 113, 0.36);
--tg-warn: #fdba74;
--tg-warn-soft: rgba(234, 88, 12, 0.16);
--tg-warn-border: rgba(251, 146, 60, 0.36);
--tg-ok: #6ee7b7;
--tg-ok-soft: rgba(16, 185, 129, 0.16);
--tg-ok-border: rgba(52, 211, 153, 0.36);
--tg-neutral-soft: #2e1d36;
--tg-neutral-border: #493055;
--tg-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
--tg-shadow-md: 0 10px 26px rgba(0, 0, 0, 0.45);
--tg-code-bg: #1c1122;
"""


def build_theme_css(dark_mode: bool, animate_theme_switch: bool = False) -> str:
    """Return scoped, cohesive CSS for the selected light or dark palette."""
    tokens = _DARK_TOKENS if dark_mode else _LIGHT_TOKENS
    color_scheme = "dark" if dark_mode else "light"
    theme_switch_css = ""
    if animate_theme_switch:
        if dark_mode:
            reveal_name = "tgRevealToDark"
            logo_flip_name = "tgLogoFlipDark"
            reveal_bg = (
                "radial-gradient(circle at 120px 155px, "
                "rgba(24, 15, 29, 0.62) 0%, "
                "rgba(242, 181, 68, 0.18) 38%, "
                "rgba(24, 15, 29, 0.0) 76%)"
            )
        else:
            reveal_name = "tgRevealToLight"
            logo_flip_name = "tgLogoFlipLight"
            reveal_bg = (
                "radial-gradient(circle at 120px 155px, "
                "rgba(233, 238, 242, 0.82) 0%, "
                "rgba(242, 181, 68, 0.20) 38%, "
                "rgba(233, 238, 242, 0.0) 76%)"
            )
        theme_switch_css = f"""
/* One-shot directional theme transition wave from sidebar toggle */
@keyframes {reveal_name} {{
  0% {{
    opacity: 0.95;
    clip-path: circle(0% at 120px 155px);
  }}
  55% {{
    opacity: 0.58;
    clip-path: circle(110% at 120px 155px);
  }}
  100% {{
    opacity: 0;
    clip-path: circle(155% at 120px 155px);
  }}
}}

@keyframes {logo_flip_name} {{
  0% {{
    transform: rotate(-18deg) scale(0.9);
  }}
  55% {{
    transform: rotate(6deg) scale(1.08);
  }}
  100% {{
    transform: rotate(0deg) scale(1);
  }}
}}

.stApp::before {{
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 999998;
  background: {reveal_bg};
  animation: {reveal_name} 640ms var(--tg-ease) both;
}}

.tg-logo {{
  animation: {logo_flip_name} 520ms var(--tg-ease) both;
}}
"""

    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

/* Motion tokens & keyframes (GPU-composited, subtle Linear-style easing) */
@keyframes tgFadeUp {{
  from {{
    opacity: 0;
    transform: translateY(10px);
  }}
  to {{
    opacity: 1;
    transform: translateY(0);
  }}
}}

@keyframes tgFadeIn {{
  from {{ opacity: 0; }}
  to {{ opacity: 1; }}
}}

@keyframes tgScaleIn {{
  from {{
    opacity: 0;
    transform: translateY(6px) scale(0.988);
  }}
  to {{
    opacity: 1;
    transform: translateY(0) scale(1);
  }}
}}

@keyframes tgGrowX {{
  from {{ transform: scaleX(0); }}
  to {{ transform: scaleX(1); }}
}}

@keyframes tgShimmer {{
  0% {{ transform: translateX(-120%) skewX(-18deg); }}
  100% {{ transform: translateX(260%) skewX(-18deg); }}
}}

:root {{
  color-scheme: {color_scheme};
  {tokens}
  --tg-font: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  --tg-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
  --tg-radius: 10px;
  --tg-radius-sm: 6px;
  --tg-ease: cubic-bezier(0.22, 1, 0.36, 1);
}}

/* App canvas & typography */
html, body, .stApp {{
  font-family: var(--tg-font) !important;
  background-color: var(--tg-bg) !important;
  color: var(--tg-text) !important;
  transition: background-color 380ms var(--tg-ease), color 320ms var(--tg-ease) !important;
}}

/* Theme-switch cross-fade across surfaces, borders, text, and icons */
section[data-testid="stSidebar"],
[data-testid="stExpander"],
[data-testid="stExpander"] details,
[data-testid="stExpander"] summary,
[data-testid="stExpanderDetails"],
[data-baseweb="select"] > div,
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stNumberInput"] > div,
[data-testid="stFileUploaderDropzone"],
[data-testid="stDataFrame"],
.tg-masthead,
.tg-timeline,
.tg-sb-brand,
.tg-action-grid,
.tg-hero,
code, pre, [data-testid="stCode"] pre {{
  transition: background-color 360ms var(--tg-ease), color 300ms var(--tg-ease), border-color 340ms var(--tg-ease), box-shadow 340ms var(--tg-ease);
}}

h1, h2, h3, h4, p, li, label, .stMarkdown,
.tg-wordmark, .tg-tagline, .tg-card-title, .tg-card-muted,
.tg-verdict-headline, .tg-verdict-sub, .tg-tl-time, .tg-tl-desc,
.tg-kv-label, .tg-kv-val, .tg-sb-section, .tg-action-title, .tg-muted-note,
[data-testid="stMetricLabel"], [data-testid="stMetricValue"] {{
  transition: color 300ms var(--tg-ease);
}}

/* Springy light/dark toggle knob & track transition */
[data-testid="stToggle"] [data-baseweb="checkbox"] > div,
[data-testid="stToggle"] label div {{
  transition: background-color 260ms var(--tg-ease), border-color 260ms var(--tg-ease), transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 260ms ease !important;
}}

{theme_switch_css}

.block-container {{
  padding-top: 2.0rem !important;
  padding-bottom: 4.5rem !important;
  max-width: 1180px !important;
}}

/* Calm vertical rhythm across Streamlit blocks in the console */
[data-testid="stVerticalBlock"] {{
  gap: 0.9rem !important;
}}

/* Collapse zero-content placeholders (e.g. cleared landing_slot) cleanly */
[data-testid="stEmpty"]:empty,
[data-testid="stElementContainer"]:has(> [data-testid="stEmpty"]:empty) {{
  display: none !important;
  margin: 0 !important;
  padding: 0 !important;
  height: 0 !important;
}}

#MainMenu, footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{
  background: transparent !important;
  pointer-events: none !important;
  z-index: 999990 !important;
}}

header[data-testid="stHeader"] button,
header[data-testid="stHeader"] [data-testid="stToolbar"],
[data-testid="stExpandSidebarButton"] {{
  pointer-events: auto !important;
  visibility: visible !important;
  opacity: 1 !important;
}}

/* Sidebar surface — Deep Aubergine architectural anchor with Ice Silver text & Marigold accents */
section[data-testid="stSidebar"] {{
  background-color: var(--tg-sidebar-bg) !important;
  border-right: 1px solid var(--tg-sidebar-border) !important;
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] > div {{
  padding-top: 1.25rem !important;
}}

section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] li,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
section[data-testid="stSidebar"] [data-testid="stRadio"] label p,
section[data-testid="stSidebar"] [data-testid="stToggle"] label p,
section[data-testid="stSidebar"] .tg-sb-brand {{
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] .tg-sb-brand {{
  border-bottom-color: var(--tg-sidebar-border) !important;
}}

section[data-testid="stSidebar"] .tg-sb-section {{
  color: var(--tg-accent-bright) !important;
}}

section[data-testid="stSidebar"] .stCaption,
section[data-testid="stSidebar"] small,
section[data-testid="stSidebar"] [style*="var(--tg-text-muted)"] {{
  color: var(--tg-sidebar-muted) !important;
}}

section[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
section[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] > div > div,
section[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"],
section[data-testid="stSidebar"] [data-baseweb="select"] > div,
section[data-testid="stSidebar"] [data-baseweb="select"] > div > div,
section[data-testid="stSidebar"] [data-baseweb="select"] div,
section[data-testid="stSidebar"] [data-testid="stExpander"],
section[data-testid="stSidebar"] [data-testid="stExpander"] details,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
section[data-testid="stSidebar"] [data-testid="stExpanderDetails"],
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"],
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] > div {{
  background-color: var(--tg-sidebar-surface) !important;
  border-color: var(--tg-sidebar-border) !important;
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] [data-testid="stSelectbox"] div[data-baseweb="select"] > div > div {{
  border-color: transparent !important;
}}

section[data-testid="stSidebar"] [data-testid="stRadio"] input:checked + div,
section[data-testid="stSidebar"] [data-testid="stRadio"] [data-checked="true"] > div:first-child,
section[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {{
  border-color: var(--tg-accent-bright) !important;
}}

section[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child > div {{
  background-color: var(--tg-accent-bright) !important;
}}

section[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] input:not(:checked) + div > div {{
  background-color: transparent !important;
}}

section[data-testid="stSidebar"] [data-baseweb="select"] span,
section[data-testid="stSidebar"] [data-baseweb="select"] div,
section[data-testid="stSidebar"] [data-baseweb="select"] input,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary *,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] *,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small {{
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] [data-baseweb="select"] svg,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary svg {{
  color: var(--tg-sidebar-muted) !important;
  fill: var(--tg-sidebar-muted) !important;
}}

section[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary:focus,
section[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary,
section[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary:hover {{
  background-color: var(--tg-aubergine-mid) !important;
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] .stButton > button:not([kind="primary"]),
section[data-testid="stSidebar"] .stDownloadButton > button,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {{
  background-color: var(--tg-sidebar-surface) !important;
  border-color: var(--tg-sidebar-border) !important;
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] .stButton > button:not([kind="primary"]) *,
section[data-testid="stSidebar"] .stDownloadButton > button *,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button *,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button * {{
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] .stButton > button:not([kind="primary"]):hover,
section[data-testid="stSidebar"] .stDownloadButton > button:hover,
section[data-testid="stSidebar"] [data-testid="stDownloadButton"] button:hover,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button:hover {{
  background-color: var(--tg-aubergine-mid) !important;
  border-color: var(--tg-accent-bright) !important;
  color: var(--tg-sidebar-text) !important;
}}

section[data-testid="stSidebar"] [data-testid="stToggle"] [data-baseweb="checkbox"] input:checked + div,
section[data-testid="stSidebar"] [data-testid="stRadio"] [aria-checked="true"] > div:first-child {{
  background-color: var(--tg-accent-bright) !important;
  border-color: var(--tg-accent-bright) !important;
}}

/* Headings & body copy */
h1, h2, h3, h4, p, li, label, .stMarkdown {{
  font-family: var(--tg-font) !important;
  color: var(--tg-text);
}}

[data-testid="stCaptionContainer"], .stCaption {{
  color: var(--tg-text-muted) !important;
}}

code {{
  font-family: var(--tg-mono) !important;
  font-size: 0.84em !important;
  background: var(--tg-code-bg) !important;
  color: var(--tg-text) !important;
  border: 1px solid var(--tg-border) !important;
  border-radius: 5px !important;
  padding: 0.08rem 0.34rem !important;
}}

pre, [data-testid="stCode"] pre {{
  font-family: var(--tg-mono) !important;
  background: var(--tg-code-bg) !important;
  border: 1px solid var(--tg-border) !important;
  border-radius: var(--tg-radius-sm) !important;
  color: var(--tg-text) !important;
}}

/* Hide Streamlit default title anchor icon noise */
h1 a, h2 a, h3 a {{ display: none !important; }}

/* Brand masthead */
.tg-masthead {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
  padding: 0.1rem 0 0.7rem 0;
  border-bottom: 1px solid var(--tg-border);
  margin-bottom: 0.75rem;
  animation: tgFadeIn 320ms var(--tg-ease) both;
}}

.tg-brand {{
  display: flex;
  align-items: center;
  gap: 0.7rem;
}}

.tg-logo {{
  width: 38px;
  height: 38px;
  border-radius: 9px;
  background: var(--tg-aubergine);
  color: var(--tg-sidebar-text);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: hidden;
  box-shadow: var(--tg-shadow);
  transition: transform 200ms var(--tg-ease), box-shadow 200ms var(--tg-ease);
}}

.tg-logo-img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}}

.tg-brand:hover .tg-logo,
.tg-sb-brand:hover .tg-logo {{
  transform: scale(1.06) translateY(-1px);
  box-shadow: var(--tg-shadow-md);
}}

.tg-wordmark {{
  font-size: 1.32rem;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--tg-text);
  line-height: 1.1;
}}

.tg-tagline {{
  font-size: 0.84rem;
  color: var(--tg-text-muted);
  margin-top: 0.15rem;
}}

.tg-badge-row {{
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}}

/* Pills */
.tg-pill {{
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  padding: 0.24rem 0.62rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  border: 1px solid var(--tg-neutral-border);
  background: var(--tg-neutral-soft);
  color: var(--tg-text-secondary);
  white-space: nowrap;
  transition: transform 150ms var(--tg-ease), border-color 150ms ease, filter 150ms ease;
}}

.tg-pill:hover {{
  transform: translateY(-1px);
  filter: brightness(0.98);
}}

.tg-pill-ok {{
  background: var(--tg-ok-soft);
  border-color: var(--tg-ok-border);
  color: var(--tg-ok);
}}

.tg-pill-warn {{
  background: var(--tg-warn-soft);
  border-color: var(--tg-warn-border);
  color: var(--tg-warn);
}}

.tg-pill-danger {{
  background: var(--tg-danger-soft);
  border-color: var(--tg-danger-border);
  color: var(--tg-danger);
}}

.tg-pill-info {{
  background: color-mix(in srgb, var(--tg-aubergine) 10%, var(--tg-surface));
  border-color: color-mix(in srgb, var(--tg-aubergine) 24%, transparent);
  color: var(--tg-text);
}}

.tg-mono-id {{
  font-family: var(--tg-mono);
  font-size: 0.76rem;
  font-weight: 500;
  color: var(--tg-text);
  background: var(--tg-surface-subtle);
  border: 1px solid var(--tg-border);
  border-radius: 5px;
  padding: 0.12rem 0.42rem;
  transition: border-color 150ms ease, background-color 150ms ease, transform 150ms var(--tg-ease);
}}

.tg-mono-id:hover {{
  border-color: var(--tg-accent);
  background: var(--tg-accent-soft);
  transform: translateY(-1px);
}}

/* Cards & surfaces */
.tg-card {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: var(--tg-radius);
  padding: 0.9rem 1.05rem;
  box-shadow: var(--tg-shadow);
  margin-bottom: 0.6rem;
  animation: tgFadeUp 340ms var(--tg-ease) both;
  transition: transform 180ms var(--tg-ease), border-color 340ms var(--tg-ease), background-color 360ms var(--tg-ease), box-shadow 340ms var(--tg-ease);
}}

.tg-card:hover {{
  border-color: var(--tg-border-strong);
  box-shadow: var(--tg-shadow-md);
  transform: translateY(-1px);
}}

.tg-card-title {{
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--tg-text);
  letter-spacing: -0.01em;
  margin-bottom: 0.45rem;
}}

.tg-card-muted {{
  font-size: 0.84rem;
  color: var(--tg-text-secondary);
  line-height: 1.5;
}}

.tg-verdict {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-left: 3.5px solid var(--tg-accent);
  border-radius: var(--tg-radius);
  padding: 0.8rem 1.05rem;
  margin-bottom: 0.55rem;
  box-shadow: var(--tg-shadow);
  animation: tgScaleIn 380ms var(--tg-ease) both;
  transition: box-shadow 200ms ease, transform 200ms var(--tg-ease);
}}

.tg-verdict:hover {{
  box-shadow: var(--tg-shadow-md);
  transform: translateY(-1px);
}}

.tg-verdict-danger {{ border-left-color: var(--tg-danger); }}
.tg-verdict-warn {{ border-left-color: var(--tg-warn); }}
.tg-verdict-ok {{ border-left-color: var(--tg-ok); }}

.tg-verdict-eyebrow {{
  font-size: 0.72rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--tg-text-muted);
  margin-bottom: 0.25rem;
}}

.tg-verdict-headline {{
  font-size: 1.06rem;
  font-weight: 600;
  color: var(--tg-text);
  letter-spacing: -0.015em;
  line-height: 1.35;
}}

.tg-verdict-sub {{
  font-size: 0.84rem;
  color: var(--tg-text-secondary);
  margin-top: 0.3rem;
}}

/* Streamlit metric tiles */
[data-testid="stMetric"] {{
  background: var(--tg-surface) !important;
  border: 1px solid var(--tg-border) !important;
  border-radius: var(--tg-radius) !important;
  padding: 0.62rem 0.85rem !important;
  box-shadow: var(--tg-shadow) !important;
  animation: tgFadeUp 380ms var(--tg-ease) both;
  transition: transform 180ms var(--tg-ease), border-color 180ms ease, box-shadow 180ms ease !important;
}}

[data-testid="stMetric"]:hover {{
  transform: translateY(-2px);
  border-color: var(--tg-border-strong) !important;
  box-shadow: var(--tg-shadow-md) !important;
}}

[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(2) [data-testid="stMetric"] {{ animation-delay: 50ms; }}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(3) [data-testid="stMetric"] {{ animation-delay: 100ms; }}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"] {{ animation-delay: 150ms; }}

[data-testid="stMetricLabel"] {{
  font-size: 0.74rem !important;
  font-weight: 500 !important;
  text-transform: uppercase !important;
  letter-spacing: 0.045em !important;
  color: var(--tg-text-muted) !important;
}}

[data-testid="stMetricValue"] {{
  font-size: 1.2rem !important;
  font-weight: 600 !important;
  color: var(--tg-text) !important;
  letter-spacing: -0.02em !important;
  font-variant-numeric: tabular-nums !important;
}}

/* Empty-state hero */
.tg-hero {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: 12px;
  padding: 2.4rem 2.2rem;
  margin-top: 0.75rem;
  box-shadow: var(--tg-shadow-md);
  animation: tgScaleIn 400ms var(--tg-ease) both;
}}

.tg-hero h2 {{
  font-size: 1.55rem;
  font-weight: 700;
  letter-spacing: -0.03em;
  margin: 0 0 0.5rem 0;
  color: var(--tg-text);
}}

.tg-hero p {{
  font-size: 0.96rem;
  color: var(--tg-text-secondary);
  max-width: 64ch;
  line-height: 1.55;
  margin: 0 0 1.6rem 0;
}}

.tg-steps {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.9rem;
}}

@media (max-width: 820px) {{
  .tg-steps {{ grid-template-columns: 1fr; }}
}}

.tg-step {{
  background: var(--tg-surface-subtle);
  border: 1px solid var(--tg-border);
  border-radius: var(--tg-radius-sm);
  padding: 0.9rem 1rem;
  animation: tgFadeUp 420ms var(--tg-ease) both;
  transition: transform 200ms var(--tg-ease), border-color 180ms ease, box-shadow 180ms ease, background-color 180ms ease;
}}

.tg-step:nth-child(1) {{ animation-delay: 60ms; }}
.tg-step:nth-child(2) {{ animation-delay: 140ms; }}
.tg-step:nth-child(3) {{ animation-delay: 220ms; }}

.tg-step:hover {{
  transform: translateY(-3px);
  border-color: var(--tg-accent);
  background: var(--tg-surface);
  box-shadow: var(--tg-shadow-md);
}}

.tg-step-num {{
  font-family: var(--tg-mono);
  font-size: 0.72rem;
  font-weight: 500;
  color: var(--tg-accent-text);
  margin-bottom: 0.3rem;
}}

.tg-step-title {{
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--tg-text);
  margin-bottom: 0.25rem;
}}

.tg-step-desc {{
  font-size: 0.81rem;
  color: var(--tg-text-secondary);
  line-height: 1.45;
}}

/* Tabs — clean hairline + Marigold active underline */
div[data-testid="stTabs"] [role="tablist"] {{
  gap: 0.35rem !important;
  border-bottom: 1px solid var(--tg-border) !important;
  margin-bottom: 0.65rem !important;
  padding-bottom: 0 !important;
}}

div[data-testid="stTabs"] button[role="tab"] {{
  background: transparent !important;
  border: none !important;
  border-bottom: 2px solid transparent !important;
  border-radius: 0 !important;
  padding: 0.55rem 0.8rem !important;
  color: var(--tg-text-muted) !important;
  font-size: 0.87rem !important;
  font-weight: 500 !important;
}}

div[data-testid="stTabs"] button[role="tab"]:hover {{
  color: var(--tg-text) !important;
}}

div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
  color: var(--tg-text) !important;
  font-weight: 600 !important;
  border-bottom-color: var(--tg-accent) !important;
}}

/* Remove default Streamlit red tab highlight bar & enforce Marigold active indicator */
div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{
  background-color: var(--tg-accent) !important;
  height: 2px !important;
}}

div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
  color: var(--tg-text) !important;
  font-weight: 600 !important;
  border-bottom: 2px solid var(--tg-accent) !important;
}}

/* Buttons (main canvas + sidebar + secondary + primary + upload) */
.stButton > button,
.stDownloadButton > button,
button[data-testid="stBaseButton-secondary"],
button[data-testid="stBaseButton-secondaryFormSubmit"],
button[data-testid="baseButton-secondary"],
[data-testid="stFileUploaderDropzone"] button,
[data-testid="stNumberInput"] button {{
  border-radius: var(--tg-radius-sm) !important;
  font-family: var(--tg-font) !important;
  font-weight: 500 !important;
  font-size: 0.87rem !important;
  border: 1px solid var(--tg-border-strong) !important;
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  box-shadow: var(--tg-shadow) !important;
  position: relative !important;
  overflow: hidden !important;
  transition: transform 120ms var(--tg-ease), background-color 340ms var(--tg-ease), border-color 320ms var(--tg-ease), color 280ms var(--tg-ease), box-shadow 320ms var(--tg-ease) !important;
}}

.stButton > button:hover,
.stDownloadButton > button:hover,
button[data-testid="stBaseButton-secondary"]:hover,
button[data-testid="baseButton-secondary"]:hover,
[data-testid="stFileUploaderDropzone"] button:hover,
[data-testid="stNumberInput"] button:hover {{
  background-color: var(--tg-surface-hover) !important;
  border-color: var(--tg-text-muted) !important;
  color: var(--tg-text) !important;
  transform: translateY(-1px) !important;
  box-shadow: var(--tg-shadow-md) !important;
}}

.stButton > button:active,
.stDownloadButton > button:active,
button[data-testid="stBaseButton-secondary"]:active,
button[data-testid="baseButton-secondary"]:active,
[data-testid="stFileUploaderDropzone"] button:active,
[data-testid="stNumberInput"] button:active {{
  transform: scale(0.972) translateY(0.5px) !important;
  box-shadow: var(--tg-shadow) !important;
}}

.stButton > button[kind="primary"]::after,
button[data-testid="stBaseButton-primary"]::after,
button[data-testid="baseButton-primary"]::after {{
  content: "";
  position: absolute;
  inset: 0;
  width: 45%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.22), transparent);
  transform: translateX(-140%) skewX(-18deg);
  pointer-events: none;
}}

.stButton > button[kind="primary"]:hover::after,
button[data-testid="stBaseButton-primary"]:hover::after,
button[data-testid="baseButton-primary"]:hover::after {{
  animation: tgShimmer 620ms var(--tg-ease);
}}

.stButton > button span,
.stButton > button p,
.stDownloadButton > button span,
.stDownloadButton > button p,
[data-testid="stFileUploaderDropzone"] button span,
[data-testid="stFileUploaderDropzone"] button p {{
  color: var(--tg-text) !important;
}}

.stButton > button svg,
.stDownloadButton > button svg,
[data-testid="stFileUploaderDropzone"] button svg,
[data-testid="stNumberInput"] button svg {{
  color: var(--tg-text) !important;
  fill: currentColor !important;
}}

.stButton > button[kind="primary"],
button[data-testid="stBaseButton-primary"],
button[data-testid="baseButton-primary"] {{
  background-color: var(--tg-accent-bright) !important;
  border-color: var(--tg-accent) !important;
  color: var(--tg-accent-ink) !important;
  font-weight: 600 !important;
}}

.stButton > button[kind="primary"] *,
button[data-testid="stBaseButton-primary"] *,
button[data-testid="baseButton-primary"] *,
section[data-testid="stSidebar"] .stButton > button[kind="primary"] *,
section[data-testid="stSidebar"] .stButton > button[kind="primary"] [data-testid="stMarkdownContainer"] p,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] *,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] [data-testid="stMarkdownContainer"] p {{
  color: var(--tg-accent-ink) !important;
}}

.stButton > button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover,
button[data-testid="baseButton-primary"]:hover {{
  background-color: var(--tg-accent-hover) !important;
  border-color: var(--tg-accent-hover) !important;
  color: var(--tg-accent-ink) !important;
}}

/* Selectbox, Multiselect, Popover menu & options (override dark OS theme defaults!) */
[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
[data-baseweb="select"] > div,
[data-baseweb="select"] > div > div,
[data-baseweb="select"] [role="combobox"],
[data-baseweb="select"] [data-baseweb="input"],
[data-baseweb="select"] [data-baseweb="tag"] {{
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  border-color: var(--tg-border-strong) !important;
  border-radius: var(--tg-radius-sm) !important;
}}

[data-baseweb="select"] > div > div {{
  border-color: transparent !important;
}}

/* Streamlit 1.68 header / expand & collapse sidebar buttons (Material icon + SVG) */
button[data-testid="stExpandSidebarButton"],
[data-testid="stExpandSidebarButton"] {{
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  visibility: visible !important;
  opacity: 1 !important;
  pointer-events: auto !important;
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  border: 1px solid var(--tg-border-strong) !important;
  border-radius: 7px !important;
  box-shadow: var(--tg-shadow) !important;
  min-width: 2.15rem !important;
  min-height: 2.15rem !important;
  z-index: 999999 !important;
}}

button[data-testid="stExpandSidebarButton"]:hover {{
  background-color: var(--tg-surface-hover) !important;
  border-color: var(--tg-text-muted) !important;
}}

button[data-testid="stExpandSidebarButton"] span,
button[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"],
[data-testid="stSidebarCollapseButton"] button span,
[data-testid="stSidebarCollapseButton"] button [data-testid="stIconMaterial"] {{
  color: var(--tg-text) !important;
  opacity: 1 !important;
  visibility: visible !important;
}}

header[data-testid="stHeader"] button,
[data-testid="collapsedControl"] button,
[data-testid="stSidebarCollapseButton"] button {{
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  border: 1px solid var(--tg-border) !important;
  border-radius: 7px !important;
  box-shadow: none !important;
}}

header[data-testid="stHeader"] button svg,
button[data-testid="stExpandSidebarButton"] svg,
[data-testid="collapsedControl"] button svg,
[data-testid="stSidebarCollapseButton"] button svg {{
  color: var(--tg-text) !important;
  fill: var(--tg-text) !important;
}}

/* Native Streamlit DataFrame outer border & subtle surface matching */
[data-testid="stDataFrame"] {{
  border: 1px solid var(--tg-border) !important;
  border-radius: var(--tg-radius-sm) !important;
  overflow: hidden !important;
}}

[data-baseweb="select"] > div:hover {{
  border-color: var(--tg-text-muted) !important;
}}

[data-baseweb="select"] span,
[data-baseweb="select"] div,
[data-baseweb="select"] input {{
  color: var(--tg-text) !important;
}}

[data-baseweb="select"] svg {{
  color: var(--tg-text-secondary) !important;
  fill: var(--tg-text-secondary) !important;
}}

/* Dropdown menu popover */
[data-baseweb="popover"],
[data-baseweb="popover"] > div,
[data-baseweb="menu"],
ul[role="listbox"] {{
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  border: 1px solid var(--tg-border-strong) !important;
  border-radius: var(--tg-radius-sm) !important;
  box-shadow: var(--tg-shadow-md) !important;
}}

ul[role="listbox"] li,
[role="option"] {{
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
}}

ul[role="listbox"] li:hover,
[role="option"]:hover,
[role="option"][aria-selected="true"] {{
  background-color: var(--tg-accent-soft) !important;
  color: var(--tg-accent-text) !important;
}}

/* Multiselect pill tags */
[data-baseweb="tag"] {{
  background-color: var(--tg-surface-subtle) !important;
  border: 1px solid var(--tg-border-strong) !important;
  color: var(--tg-text) !important;
}}

[data-baseweb="tag"] span,
[data-baseweb="tag"] svg {{
  color: var(--tg-text) !important;
  fill: var(--tg-text-secondary) !important;
}}

/* Text inputs, textareas, number inputs */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stNumberInput"] > div {{
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  border-color: var(--tg-border-strong) !important;
  border-radius: var(--tg-radius-sm) !important;
}}

[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder {{
  color: var(--tg-text-muted) !important;
  opacity: 1 !important;
}}

/* Expanders (both closed header & open body, overriding dark OS theme defaults!) */
[data-testid="stExpander"],
[data-testid="stExpander"] details {{
  background-color: var(--tg-surface) !important;
  border: 1px solid var(--tg-border) !important;
  border-radius: var(--tg-radius-sm) !important;
  overflow: hidden !important;
}}

[data-testid="stExpander"] summary,
[data-testid="stExpander"] details > summary {{
  background-color: var(--tg-surface-subtle) !important;
  color: var(--tg-text) !important;
  padding: 0.6rem 0.85rem !important;
}}

[data-testid="stExpander"] summary:hover,
[data-testid="stExpander"] details > summary:hover {{
  background-color: var(--tg-surface-hover) !important;
  color: var(--tg-text) !important;
}}

[data-testid="stExpander"] summary *,
[data-testid="stExpander"] details > summary * {{
  color: var(--tg-text) !important;
}}

[data-testid="stExpander"] summary svg,
[data-testid="stExpander"] details > summary svg {{
  color: var(--tg-text-secondary) !important;
  fill: var(--tg-text-secondary) !important;
}}

[data-testid="stExpanderDetails"] {{
  background-color: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  border-top: 1px solid var(--tg-border) !important;
}}

/* File uploader */
[data-testid="stFileUploaderDropzone"],
[data-testid="stFileUploaderDropzone"] > div {{
  background-color: var(--tg-surface-subtle) !important;
  border: 1px dashed var(--tg-border-strong) !important;
  border-radius: var(--tg-radius-sm) !important;
  color: var(--tg-text) !important;
}}

[data-testid="stFileUploaderDropzoneInstructions"],
[data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stFileUploaderDropzoneInstructions"] small,
[data-testid="stFileUploaderDropzone"] small {{
  color: var(--tg-text-secondary) !important;
}}

[data-testid="stFileUploaderDropzone"] > div {{
  border: none !important;
}}

/* Uploaded file chip */
[data-testid="stFileUploaderFile"],
[data-testid="stFileUploaderFileName"] {{
  color: var(--tg-text) !important;
  background-color: var(--tg-surface-subtle) !important;
}}

/* Key-value compact grid */
.tg-kv-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem 1rem;
}}

/* Compact 2-column grid for source coverage bars so Summary columns stay balanced */
.tg-bar-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.35rem 1.1rem;
}}

@media (max-width: 760px) {{
  .tg-bar-grid {{ grid-template-columns: 1fr; }}
}}

.tg-kv-label {{
  font-size: 0.72rem;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--tg-text-muted);
}}

.tg-kv-val {{
  font-size: 0.88rem;
  font-weight: 500;
  color: var(--tg-text);
  margin-top: 0.1rem;
  word-break: break-word;
}}

/* Vertical timeline rail */
.tg-timeline {{
  position: relative;
  margin-left: 0.4rem;
  padding-left: 1.5rem;
  border-left: 1.5px solid var(--tg-border-strong);
}}

.tg-tl-item {{
  position: relative;
  padding-bottom: 1rem;
  animation: tgFadeUp 340ms var(--tg-ease) both;
}}

.tg-tl-dot {{
  position: absolute;
  left: -1.87rem;
  top: 0.35rem;
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: var(--tg-accent);
  border: 2px solid var(--tg-surface);
  box-shadow: 0 0 0 1px var(--tg-border-strong);
  transition: transform 180ms var(--tg-ease), box-shadow 180ms ease;
}}

.tg-tl-item:hover .tg-tl-dot {{
  transform: scale(1.25);
  box-shadow: 0 0 0 4px var(--tg-accent-soft);
}}

.tg-tl-dot-failure {{ background: var(--tg-danger); }}
.tg-tl-dot-warning {{ background: var(--tg-warn); }}
.tg-tl-dot-ok {{ background: var(--tg-ok); }}
.tg-tl-dot-neutral {{ background: var(--tg-text-muted); }}

.tg-tl-card {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: var(--tg-radius-sm);
  padding: 0.68rem 0.9rem;
  transition: transform 180ms var(--tg-ease), border-color 180ms ease, box-shadow 180ms ease;
}}

.tg-tl-item:hover .tg-tl-card {{
  transform: translateX(3px);
  border-color: var(--tg-border-strong);
  box-shadow: var(--tg-shadow-md);
}}

.tg-tl-meta {{
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
  margin-bottom: 0.25rem;
}}

.tg-tl-time {{
  font-family: var(--tg-mono);
  font-size: 0.75rem;
  color: var(--tg-text-muted);
  font-variant-numeric: tabular-nums;
}}

.tg-tl-desc {{
  font-size: 0.87rem;
  color: var(--tg-text);
  line-height: 1.45;
}}

/* Progress bars (source coverage & confidence rubric) */
.tg-bar-row {{
  margin-bottom: 0.35rem;
}}

.tg-bar-head {{
  display: flex;
  justify-content: space-between;
  font-size: 0.8rem;
  margin-bottom: 0.2rem;
}}

.tg-bar-track {{
  height: 6px;
  border-radius: 999px;
  background: var(--tg-surface-subtle);
  overflow: hidden;
  border: 1px solid var(--tg-border);
}}

.tg-bar-fill {{
  height: 100%;
  border-radius: 999px;
  background: var(--tg-accent);
  transform-origin: left center;
  animation: tgGrowX 640ms var(--tg-ease) both;
}}

.tg-bar-fill-danger {{ background: var(--tg-danger); }}
.tg-bar-fill-warn {{ background: var(--tg-warn); }}
.tg-bar-fill-ok {{ background: var(--tg-ok); }}

/* Fact vs Hypothesis split cards */
.tg-fact-card {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-left: 3px solid var(--tg-ok);
  border-radius: var(--tg-radius-sm);
  padding: 0.95rem 1.1rem;
  height: 100%;
  animation: tgFadeUp 340ms var(--tg-ease) both;
  transition: transform 180ms var(--tg-ease), box-shadow 180ms ease;
}}

.tg-hyp-card {{
  background: var(--tg-surface);
  border: 1px dashed var(--tg-border-strong);
  border-left: 3px solid var(--tg-warn);
  border-radius: var(--tg-radius-sm);
  padding: 0.95rem 1.1rem;
  height: 100%;
  animation: tgFadeUp 380ms var(--tg-ease) 60ms both;
  transition: transform 180ms var(--tg-ease), box-shadow 180ms ease;
}}

.tg-fact-card:hover, .tg-hyp-card:hover {{
  transform: translateY(-2px);
  box-shadow: var(--tg-shadow-md);
}}

/* Action cards */
.tg-action-card {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: var(--tg-radius);
  padding: 1rem 1.15rem;
  margin-bottom: 0.85rem;
  box-shadow: var(--tg-shadow);
  animation: tgFadeUp 360ms var(--tg-ease) both;
  transition: transform 180ms var(--tg-ease), border-color 340ms var(--tg-ease), background-color 360ms var(--tg-ease), box-shadow 340ms var(--tg-ease);
}}

/* Compact evidence & confidence summary strip */
.tg-conf-strip {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem 1rem;
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: var(--tg-radius-sm);
  padding: 0.48rem 0.85rem;
  margin: 0.05rem 0 0.5rem 0;
  font-size: 0.78rem;
  color: var(--tg-text-secondary);
  box-shadow: var(--tg-shadow);
  animation: tgFadeIn 340ms var(--tg-ease) both;
  transition: background-color 360ms var(--tg-ease), border-color 340ms var(--tg-ease), color 300ms var(--tg-ease);
}}

.tg-conf-strip strong {{
  color: var(--tg-text);
  font-weight: 600;
}}

.tg-kpi-caption {{
  font-size: 0.7rem;
  color: var(--tg-text-muted);
  margin: -0.45rem 0 0.1rem 0.08rem;
  line-height: 1.25;
  transition: color 300ms var(--tg-ease);
}}

.tg-verdict-action {{
  margin-top: 0.45rem;
  padding-top: 0.42rem;
  border-top: 1px solid var(--tg-border);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem 0.55rem;
  font-size: 0.8rem;
  color: var(--tg-text);
}}

.tg-verdict-ev {{
  margin-top: 0.4rem;
  padding-top: 0.4rem;
  border-top: 1px dashed var(--tg-border-strong);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem 0.5rem;
  font-size: 0.77rem;
  color: var(--tg-text-secondary);
}}

/* Unmistakable human approval / execution boundary bar */
.tg-boundary-bar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.65rem 1rem;
  background: var(--tg-surface);
  border: 1px solid var(--tg-border-strong);
  border-left: 4px solid var(--tg-accent);
  border-radius: var(--tg-radius-sm);
  padding: 0.75rem 1rem;
  margin-bottom: 0.9rem;
  box-shadow: var(--tg-shadow);
  animation: tgFadeUp 320ms var(--tg-ease) both;
  transition: background-color 360ms var(--tg-ease), border-color 340ms var(--tg-ease);
}}

.tg-boundary-title {{
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--tg-text);
}}

.tg-boundary-sub {{
  font-size: 0.78rem;
  color: var(--tg-text-secondary);
  margin-top: 0.12rem;
}}

.tg-action-list {{
  margin: 0.18rem 0 0 1.05rem;
  padding: 0;
  font-size: 0.82rem;
  color: var(--tg-text-secondary);
  line-height: 1.48;
}}

.tg-action-list li {{
  margin-bottom: 0.18rem;
}}

.tg-pill-not-exec {{
  background: var(--tg-neutral-soft);
  border-color: var(--tg-border-strong);
  color: var(--tg-text);
  font-family: var(--tg-mono);
  font-size: 0.7rem;
  letter-spacing: 0.03em;
}}

.tg-action-card:hover {{
  transform: translateY(-2px);
  border-color: var(--tg-border-strong);
  box-shadow: var(--tg-shadow-md);
}}

.tg-action-head {{
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.75rem;
  flex-wrap: wrap;
  margin-bottom: 0.45rem;
}}

.tg-action-title {{
  font-size: 0.96rem;
  font-weight: 600;
  color: var(--tg-text);
  letter-spacing: -0.01em;
}}

.tg-action-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.65rem 1.2rem;
  margin-top: 0.75rem;
  padding-top: 0.75rem;
  border-top: 1px solid var(--tg-border);
}}

@media (max-width: 760px) {{
  .tg-action-grid, .tg-kv-grid {{ grid-template-columns: 1fr; }}
}}

.tg-muted-note {{
  font-size: 0.78rem;
  color: var(--tg-text-muted);
  margin-top: 0.25rem;
}}

/* Inline SVG Blast-Radius & Causal Chain diagrams */
.tg-svg-wrap {{
  width: 100%;
  overflow-x: auto;
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: var(--tg-radius-sm);
  padding: 0.55rem 0.6rem;
}}

.tg-svg-col-lbl {{
  font-family: var(--tg-mono);
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  fill: var(--tg-text-muted);
}}

.tg-svg-sub-lbl {{
  font-family: var(--tg-mono);
  font-size: 7.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
}}

.tg-svg-node-txt {{
  font-family: var(--tg-font);
  font-size: 10.5px;
  font-weight: 600;
  fill: var(--tg-text);
}}

.tg-svg-muted-txt {{
  font-family: var(--tg-font);
  font-size: 9.5px;
  fill: var(--tg-text-muted);
}}

.tg-svg-mono-lbl {{
  font-family: var(--tg-mono);
  font-size: 8.5px;
  fill: var(--tg-text-secondary);
}}

/* Falsification / disproof check box */
.tg-falsify-box {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border-strong);
  border-left: 3.5px solid var(--tg-accent);
  border-radius: var(--tg-radius-sm);
  padding: 0.75rem 0.95rem;
  margin-top: 0.65rem;
  box-shadow: var(--tg-shadow);
}}

/* Compare / Chaos delta strip */
.tg-delta-card {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: var(--tg-radius-sm);
  padding: 0.8rem 0.95rem;
  box-shadow: var(--tg-shadow);
}}

/* Calm Single-Card Incident Brief (replaces stacked verdict + KPIs + strip) */
.tg-brief {{
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-top: 4px solid var(--tg-accent);
  border-radius: 14px;
  padding: 1.45rem 1.65rem;
  box-shadow: var(--tg-shadow-md);
  margin-bottom: 0.35rem;
  animation: tgScaleIn 340ms var(--tg-ease) both;
}}

.tg-brief-ok {{ border-top-color: var(--tg-ok); }}
.tg-brief-warn {{ border-top-color: var(--tg-warn); }}
.tg-brief-danger {{ border-top-color: var(--tg-danger); }}

.tg-brief-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem 1rem;
  margin-bottom: 0.65rem;
}}

.tg-brief-badge {{
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  padding: 0.24rem 0.68rem;
  border-radius: 999px;
  background: var(--tg-surface-subtle);
  color: var(--tg-text);
  border: 1px solid var(--tg-border-strong);
}}

.tg-brief-ok .tg-brief-badge {{
  background: var(--tg-ok-soft);
  border-color: var(--tg-ok-border);
  color: var(--tg-ok);
}}

.tg-brief-warn .tg-brief-badge {{
  background: var(--tg-warn-soft);
  border-color: var(--tg-warn-border);
  color: var(--tg-warn);
}}

.tg-brief-danger .tg-brief-badge {{
  background: var(--tg-danger-soft);
  border-color: var(--tg-danger-border);
  color: var(--tg-danger);
}}

.tg-brief-meta {{
  font-size: 0.8rem;
  color: var(--tg-text-secondary);
}}

.tg-brief-title {{
  font-size: 1.48rem !important;
  font-weight: 700 !important;
  letter-spacing: -0.025em !important;
  line-height: 1.25 !important;
  color: var(--tg-text) !important;
  margin: 0.1rem 0 0.35rem 0 !important;
}}

.tg-brief-sub {{
  font-size: 0.96rem !important;
  line-height: 1.5 !important;
  color: var(--tg-text-secondary) !important;
  max-width: 68ch;
  margin: 0 0 1.2rem 0 !important;
}}

.tg-brief-grid {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.85rem;
}}

@media (max-width: 900px) {{
  .tg-brief-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

@media (max-width: 560px) {{
  .tg-brief-grid {{ grid-template-columns: 1fr; }}
}}

.tg-brief-cell {{
  background: var(--tg-bg);
  border: 1px solid var(--tg-border);
  border-radius: 10px;
  padding: 0.85rem 0.95rem;
}}

.tg-brief-k {{
  font-size: 0.7rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.055em;
  color: var(--tg-text-muted);
  margin-bottom: 0.25rem;
}}

.tg-brief-v {{
  font-size: 0.96rem;
  font-weight: 600;
  color: var(--tg-text);
  line-height: 1.3;
  word-break: break-word;
}}

.tg-brief-hint {{
  font-size: 0.76rem;
  color: var(--tg-text-muted);
  margin-top: 0.22rem;
  line-height: 1.3;
}}

/* Plain-English 3-step story strip */
.tg-story-strip {{
  display: flex;
  align-items: stretch;
  gap: 0.6rem;
  flex-wrap: nowrap;
  margin-bottom: 0.85rem;
}}

.tg-story-item {{
  flex: 1 1 0;
  background: var(--tg-surface);
  border: 1px solid var(--tg-border);
  border-radius: 10px;
  padding: 0.85rem 1rem;
  box-shadow: var(--tg-shadow);
}}

.tg-story-title {{
  font-size: 0.94rem;
  font-weight: 600;
  color: var(--tg-text);
  line-height: 1.3;
}}

.tg-story-arrow {{
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--tg-accent-text);
  font-size: 1.15rem;
  font-weight: 700;
  flex: 0 0 auto;
}}

@media (max-width: 760px) {{
  .tg-story-strip {{ flex-direction: column; }}
  .tg-story-arrow {{ transform: rotate(90deg); }}
}}

/* Quiet compact top-right export popover button */
[data-testid="stPopover"] > button {{
  border-radius: 8px !important;
  font-size: 0.85rem !important;
  font-weight: 600 !important;
  padding: 0.35rem 0.85rem !important;
  border: 1px solid var(--tg-border-strong) !important;
  background: var(--tg-surface) !important;
  color: var(--tg-text) !important;
  box-shadow: var(--tg-shadow) !important;
}}

[data-testid="stPopover"] > button:hover {{
  border-color: var(--tg-accent) !important;
  background: var(--tg-accent-soft) !important;
}}

/* Clean segmented control / radio pills in Lab tab */
[data-testid="stRadio"] > div[role="radiogroup"] {{
  gap: 0.5rem !important;
}}

/* Sidebar brand */
.tg-sb-brand {{
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding-bottom: 0.8rem;
  margin-bottom: 0.8rem;
  border-bottom: 1px solid var(--tg-border);
}}

.tg-sb-section {{
  font-size: 0.7rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--tg-text-muted);
  margin: 1rem 0 0.35rem 0;
}}

/* Horizontal rule */
hr {{
  border-color: var(--tg-border) !important;
  margin: 1.1rem 0 !important;
}}

/* Respect user reduced-motion accessibility preference */
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    transform: none !important;
  }}
  .stApp::before {{
    content: none !important;
  }}
}}
</style>
"""
