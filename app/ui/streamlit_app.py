import importlib
import json
import sys
from pathlib import Path

# Ensure project root is importable when launched via `streamlit run app/ui/streamlit_app.py`.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
from dotenv import load_dotenv

load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)

from app.main import run_investigation
from app.ui import components as _tg_components

# Guard against stale `sys.modules["app.ui.components"]` during Streamlit Cloud hot-reloads.
if not (
    hasattr(_tg_components, "render_proposed_change_preview")
    and hasattr(_tg_components, "render_manager_brief_card")
    and hasattr(_tg_components, "render_alert_storm_svg")
):
    _tg_components = importlib.reload(_tg_components)

from app.ui.components import (
    LOGO_ICON_PATH,
    build_plain_brief_copy,
    esc,
    humanize_scenario_label,
    render_empty_state,
    render_incident_brief,
    render_masthead,
    render_sidebar_brand,
)
from app.ui.helpers import (
    build_blank_bundle_template_zip,
    build_download_payloads,
    build_full_evidence_pack_zip,
    build_landing_context,
    discover_scenarios,
    run_uploaded_bundle_investigation,
)
from app.ui.landing_page import build_landing_page_html
from app.ui.raw_alert_parser import run_raw_alert_investigation
from app.ui.tabs import (
    render_approve_tab,
    render_ask_tab,
    render_cause_tab,
    render_clues_tab,
    render_ecosystem_tab,
    render_lab_tab,
    render_overview_tab,
)
from app.ui.theme import build_theme_css

st.set_page_config(
    page_title="TraceGate — Incident Investigation Console",
    page_icon=str(LOGO_ICON_PATH) if LOGO_ICON_PATH.is_file() else None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# Theme & view state (defaults to crisp Light mode and connected Landing Page).
if "dark_mode" not in st.session_state:
    st.session_state["dark_mode"] = False
if "active_view" not in st.session_state:
    st.session_state["active_view"] = "console" if st.query_params.get("view") == "console" else "landing"
elif st.query_params.get("view") == "console" and st.session_state["active_view"] != "console":
    st.session_state["active_view"] = "console"


@st.cache_data(show_spinner=False)
def _load_landing_context(scenarios_dir: str) -> dict:
    return build_landing_context(scenarios_dir=scenarios_dir)


def _open_investigation_console() -> None:
    st.session_state["active_view"] = "console"
    st.query_params["view"] = "console"


# ---------------------------------------------------------------------------
# Sidebar — Calm, Task-First Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(render_sidebar_brand(), unsafe_allow_html=True)

    st.markdown('<div class="tg-sb-section">Pick a Demo Case</div>', unsafe_allow_html=True)
    scenarios = discover_scenarios(PROJECT_ROOT / "data" / "practice_incidents")
    scenario_labels = list(scenarios.keys())
    friendly_by_raw = {raw: humanize_scenario_label(raw) for raw in scenario_labels}

    if scenario_labels:
        selected_label = st.selectbox(
            "Demo case",
            options=scenario_labels,
            index=0,
            format_func=lambda raw: friendly_by_raw.get(raw, raw),
            label_visibility="collapsed",
        )
    else:
        selected_label = None
        st.caption("No practice bundles found under `data/practice_incidents/`.")

    with st.expander("Try your own file"):
        uploaded_file = st.file_uploader(
            "Incident bundle (.zip or incident.json)",
            type=["zip", "json"],
            help="Checked safely inside a temporary folder (max 10 MB).",
            label_visibility="collapsed",
        )
        st.download_button(
            "Get blank template (.zip)",
            data=build_blank_bundle_template_zip(),
            file_name="tracegate_bundle_template.zip",
            mime="application/zip",
            width="stretch",
            key="tg_dl_template_zip",
        )

    st.markdown('<div class="tg-sb-section">How to Analyze</div>', unsafe_allow_html=True)
    model_mode = st.radio(
        "How to analyze",
        options=["Fast offline rules (Recommended)", "Rules + Gemini AI (safe fallback)"],
        index=0,
        label_visibility="collapsed",
        help="Offline rules are instant and reproducible. Gemini adds a plain-language summary when configured.",
    )
    deterministic_mode = model_mode.startswith("Fast offline")

    st.markdown("<div style='height:0.45rem'></div>", unsafe_allow_html=True)
    run_clicked = st.button("Analyze incident", type="primary", width="stretch")

    with st.expander("Paste raw alert / log"):
        pasted_alert_text = st.text_area(
            "Paste Slack alert, PagerDuty text, or error log",
            value="",
            placeholder="2026-12-27T08:15:00Z ERROR service=billing_worker Timeout calling upstream API",
            height=96,
            key="tg_raw_alert_input",
            label_visibility="collapsed",
        )
        pasted_comp_hint = st.text_input(
            "Component (optional)",
            value="",
            placeholder="e.g. billing_worker",
            key="tg_raw_alert_comp",
        )
        paste_run_clicked = st.button("Analyze pasted alert", width="stretch", key="tg_raw_alert_btn")

    st.markdown(
        '<div style="font-size:0.78rem;color:var(--tg-sidebar-muted);line-height:1.55;margin-top:0.65rem;">'
        'Read-only &middot; Secrets hidden<br>'
        'Demo cases use synthetic data.<br>'
        'Zero automatic changes.'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="tg-sb-section" style="margin-top:1.4rem;">Preferences</div>', unsafe_allow_html=True)
    dark_mode = st.toggle(
        "Dark mode",
        value=st.session_state["dark_mode"],
        key="tg_dark_mode_toggle",
    )
    st.session_state["dark_mode"] = dark_mode

    if st.session_state["active_view"] == "console":
        st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
        if st.button("← Back to Overview", width="stretch", key="tg_nav_landing"):
            st.session_state["active_view"] = "landing"
            st.query_params.pop("view", None)
            st.rerun()

# Inject selected Light/Dark theme CSS right after reading toggle state.
if "prev_dark_mode" not in st.session_state:
    st.session_state["prev_dark_mode"] = dark_mode
animate_theme_switch = st.session_state["prev_dark_mode"] != dark_mode
st.session_state["prev_dark_mode"] = dark_mode
st.markdown(
    build_theme_css(dark_mode, animate_theme_switch=animate_theme_switch),
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Run Investigation Handler
# ---------------------------------------------------------------------------
if run_clicked or paste_run_clicked:
    st.session_state["active_view"] = "console"
    try:
        with st.spinner("Reading clues and preparing your report…"):
            if paste_run_clicked:
                result = run_raw_alert_investigation(
                    pasted_alert_text,
                    component_hint=pasted_comp_hint,
                    deterministic_mode=deterministic_mode,
                )
                source_label = "Pasted raw alert"
            elif uploaded_file is not None:
                result = run_uploaded_bundle_investigation(
                    filename=uploaded_file.name,
                    file_bytes=uploaded_file.getvalue(),
                    deterministic_mode=deterministic_mode,
                )
                source_label = uploaded_file.name
            elif selected_label is not None:
                result = run_investigation(
                    bundle_path=scenarios[selected_label],
                    deterministic_mode=deterministic_mode,
                )
                source_label = selected_label
            else:
                st.session_state["last_error"] = "Choose a demo case or upload a valid file first."
                result = None
                source_label = None

        if result is not None:
            st.session_state["last_result"] = result
            st.session_state["last_source_label"] = source_label
            st.session_state["last_error"] = None
            st.session_state["last_human_decision"] = None
            st.session_state["last_compare"] = None
            st.session_state["last_chaos"] = None
            st.session_state["tg_chat_history"] = []
            st.session_state["tg_chat_inc_id"] = None
            st.session_state["tg_last_voice_hash"] = None
            st.session_state["tg_last_reverify"] = None
    except ValueError as exc:
        st.session_state["last_error"] = str(exc)
    except Exception as exc:  # noqa: BLE001 - safe UI error boundary
        st.session_state["last_error"] = f"Analysis stopped safely: {type(exc).__name__}: {exc}"

result = st.session_state.get("last_result")

if st.session_state.get("last_error"):
    st.error(st.session_state["last_error"])

# Dedicated slot so transitioning landing -> console explicitly unmounts the landing iframe.
landing_slot = st.empty()

if st.session_state["active_view"] == "landing" and not st.session_state.get("last_error"):
    landing_ctx = _load_landing_context(str(PROJECT_ROOT / "data" / "practice_incidents"))

    with landing_slot.container():
        st.markdown(
            """
            <style>
            section[data-testid="stSidebar"],
            header[data-testid="stHeader"],
            #MainMenu,
            footer { display: none !important; }
            .block-container {
              padding: 0 !important;
              margin: 0 !important;
              max-width: 100% !important;
            }
            iframe[title="st.iframe"] {
              position: fixed !important;
              inset: 0 !important;
              width: 100vw !important;
              height: 100vh !important;
              border: 0 !important;
              z-index: 999999 !important;
              background: #E9EEF2 !important;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )

        st.button(
            "Open Investigation Console",
            key="tg_open_console_real",
            on_click=_open_investigation_console,
        )

        st.iframe(
            build_landing_page_html(landing_ctx),
            height=900,
            width="stretch",
        )
    st.stop()

landing_slot.empty()

# ---------------------------------------------------------------------------
# Layer 1 — Quiet Single-Line Header + Compact Export Menu
# ---------------------------------------------------------------------------
if result is None:
    st.markdown(render_masthead(synthetic=False), unsafe_allow_html=True)
    st.markdown(render_empty_state(), unsafe_allow_html=True)
    st.stop()

cls = result.get("classification") or {}
diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
signal_meta = result.get("normalized_signal") or {}
context_meta = signal_meta.get("context") or {}
sig_meta = signal_meta.get("signal") or {}
inc_id = str(signal_meta.get("incident_id") or "incident")
is_synthetic = bool(signal_meta.get("synthetic_data", False))
evidence_records = result.get("evidence_records") or []
ev_by_id = {str(r.get("evidence_id")): r for r in evidence_records if r.get("evidence_id")}
recorded_dec = st.session_state.get("last_human_decision")
current_approval_status = str(
    (recorded_dec or {}).get("status")
    or ((result.get("approval_package") or {}).get("approval") or {}).get("status")
    or "pending_human_review"
)

json_text, md_text = build_download_payloads(result)
full_zip_bytes = build_full_evidence_pack_zip(result, decision_record=recorded_dec)

h_left, h_right = st.columns([4.2, 1.0])
with h_left:
    synth_tag = '<span class="tg-pill">Demo data</span>' if is_synthetic else ""
    st.markdown(
        '<div style="display:flex;align-items:center;gap:0.65rem;flex-wrap:wrap;padding:0.15rem 0;">'
        '  <span style="font-size:1.35rem;font-weight:700;letter-spacing:-0.025em;color:var(--tg-text);">TraceGate</span>'
        f'  <span class="tg-mono-id">{esc(inc_id)}</span>'
        f'  {synth_tag}'
        '  <span class="tg-pill tg-pill-ok">Read-Only &middot; 0 changes</span>'
        '</div>',
        unsafe_allow_html=True,
    )
with h_right:
    with st.popover("Export ▾", width="stretch"):
        st.caption("Save a copy of this report:")
        if json_text is not None and md_text is not None:
            st.download_button(
                "Readable report (.md)",
                data=md_text,
                file_name=f"{inc_id}_approval_package.md",
                mime="text/markdown",
                width="stretch",
                key="tg_pop_dl_md",
            )
            st.download_button(
                "Structured data (.json)",
                data=json_text,
                file_name=f"{inc_id}_approval_package.json",
                mime="application/json",
                width="stretch",
                key="tg_pop_dl_json",
            )
        else:
            st.download_button(
                "Early-stop report (.json)",
                data=json.dumps(result.get("final_report", {}), indent=2) + "\n",
                file_name=f"{inc_id}_early_stop_report.json",
                mime="application/json",
                width="stretch",
                key="tg_pop_dl_early",
            )
        st.download_button(
            "Full evidence pack (.zip)",
            data=full_zip_bytes,
            file_name=f"{inc_id}_evidence_pack.zip",
            mime="application/zip",
            width="stretch",
            key="tg_pop_dl_zip",
        )

# ---------------------------------------------------------------------------
# Layer 2 — ONE Calm, Plain-English Incident Brief
# ---------------------------------------------------------------------------
brief = build_plain_brief_copy(result)
st.markdown(
    render_incident_brief(brief, approval_status=current_approval_status),
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Layer 3 — 7 Human-Friendly Tabs (delegated to modular app/ui/tabs/)
# ---------------------------------------------------------------------------
t_overview, t_clues, t_cause, t_approve, t_ask, t_eco, t_lab = st.tabs(
    ["Overview", "Clues & Timeline", "Cause & Fix", "Approve", "Ask & Prompt", "Ecosystem", "Lab"]
)

with t_overview:
    render_overview_tab(
        result=result,
        brief=brief,
        cls=cls,
        diag=diag,
        sig_meta=sig_meta,
        context_meta=context_meta,
        inc_id=inc_id,
        evidence_records=evidence_records,
        ev_by_id=ev_by_id,
    )

with t_clues:
    render_clues_tab(result=result, evidence_records=evidence_records)

with t_cause:
    render_cause_tab(
        result=result,
        diag=diag,
        conf=conf,
        current_approval_status=current_approval_status,
    )

with t_approve:
    render_approve_tab(
        result=result,
        inc_id=inc_id,
        current_approval_status=current_approval_status,
        recorded_dec=recorded_dec,
        json_text=json_text,
        md_text=md_text,
        full_zip_bytes=full_zip_bytes,
    )

with t_ask:
    render_ask_tab(
        result=result,
        inc_id=inc_id,
        deterministic_mode=deterministic_mode,
        current_approval_status=current_approval_status,
        recorded_dec=recorded_dec,
    )

with t_eco:
    render_ecosystem_tab(
        result=result,
        inc_id=inc_id,
        deterministic_mode=deterministic_mode,
        current_approval_status=current_approval_status,
        recorded_dec=recorded_dec,
    )

with t_lab:
    render_lab_tab(
        result=result,
        inc_id=inc_id,
        deterministic_mode=deterministic_mode,
    )
