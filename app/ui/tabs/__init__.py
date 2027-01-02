"""Modular single-responsibility tab renderers for the TraceGate Streamlit Console."""

from app.ui.tabs.approve_tab import render_approve_tab
from app.ui.tabs.ask_tab import render_ask_tab
from app.ui.tabs.cause_tab import render_cause_tab
from app.ui.tabs.clues_tab import render_clues_tab
from app.ui.tabs.ecosystem_tab import render_ecosystem_tab
from app.ui.tabs.lab_tab import render_lab_tab
from app.ui.tabs.overview_tab import render_overview_tab

__all__ = [
    "render_approve_tab",
    "render_ask_tab",
    "render_cause_tab",
    "render_clues_tab",
    "render_ecosystem_tab",
    "render_lab_tab",
    "render_overview_tab",
]
