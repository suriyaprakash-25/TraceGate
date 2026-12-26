"""Tab 2: Clues & Timeline — safety banners, chronological UTC timeline, paginated clues."""

from typing import Any

import streamlit as st

from app.ui.components import render_timeline_html
from app.utils.pagination import paginate


def render_clues_tab(
    *,
    result: dict[str, Any],
    evidence_records: list[dict[str, Any]],
) -> None:
    sec_summary = result.get("security_summary") or {}
    redaction_total = sum(int(v) for v in (sec_summary.get("total_redactions") or {}).values())
    inj_count = int(sec_summary.get("flagged_item_count", 0))

    if inj_count > 0:
        st.warning(f"Safety check: {inj_count} suspicious log line(s) looked like instructions to the AI. TraceGate safely ignored them as plain data.")
    elif redaction_total > 0:
        st.info(f"Privacy check: {redaction_total} secret(s) or personal detail(s) were automatically hidden before analysis.")

    timeline = result.get("timeline") or {}
    events = timeline.get("events") or []
    if events:
        st.markdown("**Timeline of events (in order)**")
        st.markdown(render_timeline_html(events), unsafe_allow_html=True)
    else:
        st.info("No timeline was built because this case stopped early.")

    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    st.markdown("**All clues we read**")
    if not evidence_records:
        st.info("No clues were collected for this case.")
    else:
        available_sources = sorted({str(r.get("source_name", "unknown")) for r in evidence_records})
        f1, f2 = st.columns([2.5, 1])
        chosen_sources = f1.multiselect(
            "Filter by clue type",
            options=available_sources,
            default=available_sources,
            key="clues_src_filter",
        )
        page_size = f2.selectbox("Rows per page", options=[20, 50, 100], index=0, key="clues_page_size")
        filtered = [r for r in evidence_records if str(r.get("source_name", "unknown")) in chosen_sources]
        page_result = paginate(filtered, page=1, page_size=int(page_size))
        st.dataframe(
            [
                {
                    "ID": r.get("evidence_id"),
                    "Type": str(r.get("source_name", "unknown")).replace("_", " ").title(),
                    "Time": r.get("timestamp") or "Unknown time",
                    "What was observed (secrets hidden)": r.get("observation"),
                }
                for r in page_result["items"]
            ],
            width="stretch",
            hide_index=True,
        )
        with st.expander("View raw clue data (JSON)"):
            st.json(page_result["items"])
