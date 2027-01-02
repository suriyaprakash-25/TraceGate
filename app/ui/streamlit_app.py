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

from app.core.audit_log import DEFAULT_OPERATOR, record_audit_event
from app.engines.patch_dryrun import generate_unseen_blind_incident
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
from app.ui.views import render_activity_log_page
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
    qp_view = st.query_params.get("view")
    st.session_state["active_view"] = qp_view if qp_view in ("console", "activity_log") else "landing"
elif st.query_params.get("view") in ("console", "activity_log") and st.session_state["active_view"] == "landing":
    st.session_state["active_view"] = st.query_params.get("view")
if "tg_operator_name" not in st.session_state:
    st.session_state["tg_operator_name"] = ""


@st.cache_data(show_spinner=False)
def _load_landing_context(scenarios_dir: str) -> dict:
    return build_landing_context(scenarios_dir=scenarios_dir)


def _open_investigation_console() -> None:
    st.session_state["active_view"] = "console"
    st.session_state["tg_sidebar_nav"] = "Investigate Incidents"
    st.query_params["view"] = "console"


def _log_safe(**kwargs: object) -> None:
    try:
        record_audit_event(**kwargs)  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001 - logging must never block UI actions
        pass


# ---------------------------------------------------------------------------
# Sidebar — Calm, Task-First Controls
# ---------------------------------------------------------------------------
run_clicked = False
paste_run_clicked = False
blind_test_clicked = False
selected_label = None
uploaded_file = None
pasted_alert_text = ""
pasted_comp_hint = ""
deterministic_mode = True
scenarios = discover_scenarios(PROJECT_ROOT / "data" / "practice_incidents")

with st.sidebar:
    st.markdown(render_sidebar_brand(), unsafe_allow_html=True)

    st.markdown('<div class="tg-sb-section">Where to go</div>', unsafe_allow_html=True)
    nav_options = ["Investigate Incidents", "Activity History"]
    nav_default_idx = 1 if st.session_state["active_view"] == "activity_log" else 0
    nav_choice = st.radio(
        "Where to go",
        options=nav_options,
        index=nav_default_idx,
        label_visibility="collapsed",
        key="tg_sidebar_nav",
    )
    if st.session_state["active_view"] != "landing":
        target_view = "activity_log" if nav_choice == "Activity History" else "console"
        if target_view != st.session_state["active_view"]:
            st.session_state["active_view"] = target_view
            st.query_params["view"] = target_view

    st.markdown('<div class="tg-sb-section" style="margin-top:0.8rem;">Who is using TraceGate</div>', unsafe_allow_html=True)
    operator_name = st.text_input(
        "Your name (optional)",
        value=st.session_state["tg_operator_name"],
        placeholder="e.g. Priya · Lead SRE",
        label_visibility="collapsed",
        key="tg_operator_input",
    )
    st.session_state["tg_operator_name"] = operator_name
    st.caption("Self-entered for demo tracking.")

    if st.session_state["active_view"] != "activity_log":
        st.markdown('<div class="tg-sb-section" style="margin-top:0.8rem;">Pick a Demo Case</div>', unsafe_allow_html=True)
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
        blind_test_clicked = st.button(
            "Judge Blind Test (unseen case)",
            width="stretch",
            key="tg_blind_test_btn",
            help="Generates a brand-new unseen incident live in memory (with a fake key canary) to prove zero hardcoding.",
        )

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

    if st.session_state["active_view"] in ("console", "activity_log"):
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
if run_clicked or paste_run_clicked or blind_test_clicked:
    st.session_state["active_view"] = "console"
    try:
        with st.spinner("Reading clues and preparing your report…"):
            if blind_test_clicked:
                blind = generate_unseen_blind_incident()
                result = run_raw_alert_investigation(
                    blind["alert_text"],
                    component_hint=blind["component"],
                    deterministic_mode=deterministic_mode,
                )
                source_label = f"Blind test · {blind['failure_domain'].replace('_', ' ')}"
            elif paste_run_clicked:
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
            _sig = result.get("normalized_signal") or {}
            _cls = result.get("classification") or {}
            _meta = result.get("run_metadata") or {}
            _diag = (result.get("diagnosis") if isinstance(result.get("diagnosis"), dict) else {}) or {}
            _conf = (_diag.get("confidence") if isinstance(_diag, dict) else {}) or {}
            _sec = result.get("security_summary") or {}
            _red = _sec.get("total_redactions") or 0
            _red_n = sum(int(v) for v in _red.values() if isinstance(v, (int, float))) if isinstance(_red, dict) else int(_red or 0)
            _inj_n = int(_sec.get("prompt_injection_signals") or 0)
            _trace = result.get("trace") or []
            _ms = round(sum(float(t.get("duration_ms", 0.0)) for t in _trace), 1)
            _inc = str(_sig.get("incident_id") or source_label or "incident")
            _actor = (st.session_state.get("tg_operator_name") or "").strip() or DEFAULT_OPERATOR
            _engine_lbl = "Offline rules" if deterministic_mode else "Rules + Gemini AI"
            _conf_txt = f" Confidence: {round(float(_conf['score']) * 100)}%." if isinstance(_conf.get("score"), (int, float)) else ""
            _log_safe(
                event_type="investigation_run",
                actor=_actor,
                incident_id=_inc,
                status_tone="warn" if _cls.get("label") in ("likely_false_alarm", "needs_human_review") else "accent",
                summary=f"{_actor} checked {_inc} using {_engine_lbl} ({_ms} ms) — {_cls.get('label', 'checked').replace('_', ' ')}.{_conf_txt}",
                details={
                    "source": source_label,
                    "engine_mode": str(_meta.get("execution_mode") or ("deterministic" if deterministic_mode else "llm")),
                    "model": _meta.get("model") or ("offline-rules" if deterministic_mode else None),
                    "tokens_used": int(_meta.get("tokens_used", 0) or 0),
                    "tool_calls": int((result.get("reasoning_trace") or {}).get("tools_called_count", _meta.get("tool_calls", 0)) or 0),
                    "duration_ms": _ms,
                    "redactions": _red_n,
                    "injections_flagged": _inj_n,
                    "playbook": result.get("playbook_used"),
                },
            )
            if _inj_n > 0:
                _log_safe(
                    event_type="security_event",
                    actor="TraceGate Guardrail",
                    incident_id=_inc,
                    status_tone="danger",
                    summary=f"Isolated {_inj_n} suspicious instruction(s) and hid {_red_n} secret(s) while reading {_inc}. Nothing was executed.",
                    details={"injections_flagged": _inj_n, "redactions": _red_n},
                )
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

if st.session_state["active_view"] == "activity_log":
    render_activity_log_page(on_go_investigate=_open_investigation_console)
    st.stop()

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
