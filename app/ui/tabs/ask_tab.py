"""Tab 6: Ask & Prompt — evidence-grounded chatbot + Claude Code / IDE remediation prompt handoff."""

import hashlib
import json
from typing import Any

import streamlit as st

from app.core.audit_log import DEFAULT_OPERATOR, record_audit_event
from app.engines.qa_chat import (
    QUICK_QUESTIONS,
    answer_incident_question,
    build_spoken_summary,
    prewarm_offline_voice_models,
    synthesize_offline_kokoro_wav,
    transcribe_offline_whisper,
    transcribe_voice_question,
)
from app.reporting.agent_prompt import PROMPT_TARGETS, build_remediation_prompt
from app.ui.components import render_boundary_bar


def render_ask_tab(
    *,
    result: dict[str, Any],
    inc_id: str,
    deterministic_mode: bool,
    current_approval_status: str,
    recorded_dec: dict[str, Any] | None,
) -> None:
    st.markdown(
        render_boundary_bar(
            title="Ask TraceGate & Export Coding-Agent Fix Prompt",
            subtitle=(
                "Ecosystem loop: Pipeline Telemetry → TraceGate (Read-Only) → Grounded Fix Prompt → "
                "Human Review → Claude Code Fix → Re-Verify."
            ),
            badges=[("GROUNDED Q&A", "tg-pill-info"), ("0 ACTIONS", "tg-pill-ok"), ("SECRET-FREE", "tg-pill-ok")],
        ),
        unsafe_allow_html=True,
    )

    sha = (recorded_dec or {}).get("package_sha256")
    chat_col, prompt_col = st.columns([1.15, 1.0])

    # ------------------------------------------------------------------
    # Left Column: Evidence-Grounded Chatbot ("Ask TraceGate")
    # ------------------------------------------------------------------
    with chat_col:
        h1, h2 = st.columns([3.2, 1.0])
        h1.markdown(f"**Ask TraceGate about `{inc_id}`**")
        if h2.button("Clear chat", key="tg_chat_clear_btn", width="stretch"):
            st.session_state["tg_chat_history"] = []
            st.session_state["tg_last_voice_hash"] = None
            st.session_state["tg_last_transcript"] = None
            st.session_state["tg_last_tts_bytes"] = None
            st.session_state["tg_last_spoken_text"] = None
            st.session_state["tg_last_tts_note"] = None
            st.rerun()

        live_voice_out = st.toggle(
            "Live Voice Mode — speak replies aloud (af_heart)",
            value=False,
            key="tg_live_voice_out",
            help="Speaks a concise takeaway in both Offline and Gemini modes using local Kokoro 'af_heart' (~1.5–2s, 0 TTS API calls).",
        )
        if live_voice_out and not st.session_state.get("tg_voice_prewarmed"):
            with st.spinner("Warming up offline voice models once…"):
                prewarm_offline_voice_models()
            st.session_state["tg_voice_prewarmed"] = True

        # Scoped multi-turn chat history per incident ID
        if st.session_state.get("tg_chat_inc_id") != inc_id:
            st.session_state["tg_chat_inc_id"] = inc_id
            st.session_state["tg_chat_history"] = []
            st.session_state["tg_last_voice_hash"] = None
            st.session_state["tg_last_transcript"] = None
            st.session_state["tg_last_tts_bytes"] = None
            st.session_state["tg_last_spoken_text"] = None
            st.session_state["tg_last_tts_note"] = None
        history: list[dict[str, Any]] = st.session_state.setdefault("tg_chat_history", [])
        if history:
            st.caption(f"Multi-turn memory active: `{len([m for m in history if m.get('role') == 'user'])}` turn(s) in `{inc_id}`.")

        # Quick one-click question buttons (2 rows of 3)
        queued_q: str | None = None
        for row_idx in range(0, len(QUICK_QUESTIONS), 3):
            q_cols = st.columns(3)
            for col_idx, q_text in enumerate(QUICK_QUESTIONS[row_idx : row_idx + 3]):
                if q_cols[col_idx].button(
                    q_text,
                    key=f"tg_qq_{row_idx + col_idx}",
                    help=q_text,
                    width="stretch",
                ):
                    queued_q = q_text

        # Rotating widget key resets st.audio_input cleanly after transcription (no broken playback notice).
        voice_nonce = int(st.session_state.get("tg_voice_widget_nonce", 0))
        voice_q: str | None = st.session_state.pop("tg_pending_voice_q", None)
        pending_audio: tuple[bytes, str] | None = None
        with st.expander("Ask by voice (offline Whisper — instant, 0 API calls)"):
            audio_clip = st.audio_input(
                "Record a question about this incident",
                key=f"tg_voice_input_{voice_nonce}",
                label_visibility="collapsed",
            )
            if audio_clip is not None:
                audio_bytes = audio_clip.getvalue()
                clip_hash = hashlib.sha256(audio_bytes).hexdigest()
                if st.session_state.get("tg_last_voice_hash") != clip_hash:
                    st.session_state["tg_last_voice_hash"] = clip_hash
                    pending_audio = (
                        audio_bytes,
                        getattr(audio_clip, "type", None) or "audio/wav",
                    )
            if st.session_state.get("tg_last_transcript"):
                st.caption(f"Last heard: *{st.session_state['tg_last_transcript']}*")

        if pending_audio is not None:
            a_bytes, a_mime = pending_audio
            with st.spinner("Transcribing offline (faster-whisper)…"):
                tx = transcribe_offline_whisper(a_bytes)
                if not tx["ok"] and ("not installed" in str(tx["error"]) or "not found" in str(tx["error"])):
                    tx = transcribe_voice_question(a_bytes, mime_type=a_mime)
            if tx["ok"]:
                st.session_state["tg_last_transcript"] = tx["transcript"]
                st.session_state["tg_pending_voice_q"] = tx["transcript"]
                st.session_state["tg_voice_widget_nonce"] = voice_nonce + 1
                st.rerun()
            else:
                st.session_state["tg_voice_widget_nonce"] = voice_nonce + 1
                st.warning(str(tx["error"]))

        typed_q = st.chat_input(
            f"Ask about {inc_id} (multi-turn — try 'What broke?' then 'Why?' or 'EV-0005')",
            key="tg_chat_input",
        )
        active_q = typed_q or queued_q or voice_q
        pending_tts_answer: str | None = None
        if active_q:
            prior_history = list(history)
            history.append({"role": "user", "content": active_q, "via": "voice" if active_q == voice_q else "text"})
            reply = answer_incident_question(
                result,
                active_q,
                deterministic_mode=deterministic_mode,
                approval_status=current_approval_status,
                package_sha256=sha,
                chat_history=prior_history,
            )
            history.append({"role": "assistant", **reply})
            _op = (st.session_state.get("tg_operator_name") or "").strip() or DEFAULT_OPERATOR
            try:
                if reply.get("guardrail_blocked"):
                    record_audit_event(
                        event_type="security_event",
                        actor="TraceGate Guardrail",
                        incident_id=inc_id,
                        status_tone="danger",
                        summary=f"Stopped an unsafe request in chat on {inc_id} — nothing was run or changed.",
                        details={"intent": reply.get("intent"), "question": active_q[:160]},
                    )
                else:
                    record_audit_event(
                        event_type="chat_and_voice",
                        actor=_op,
                        incident_id=inc_id,
                        status_tone="accent",
                        summary=f"{_op} asked {'by voice' if active_q == voice_q else 'a question'} on {inc_id}: \"{active_q[:100]}\"",
                        details={
                            "engine_mode": reply.get("engine_mode"),
                            "model": reply.get("model"),
                            "via": "voice" if active_q == voice_q else "text",
                            "cited_ids": reply.get("cited_evidence_ids") or [],
                            "stripped_ids": reply.get("stripped_evidence_ids") or [],
                        },
                    )
            except Exception:  # noqa: BLE001
                pass
            if live_voice_out:
                st.session_state["tg_last_spoken_text"] = build_spoken_summary(reply["answer"], max_chars=340)
                pending_tts_answer = reply["answer"]

        # Slot above chat rendered after text so users read the answer immediately while audio finishes.
        audio_slot = st.empty()

        chat_box = st.container(height=420, border=True)
        with chat_box:
            if not history:
                st.caption(
                    f"Click any quick question above or type below to interrogate TraceGate's findings for **`{inc_id}`**. "
                    "Every reply verifies citation IDs against the evidence registry and blocks unsafe/mutation requests."
                )
            for msg in history:
                with st.chat_message(msg["role"]):
                    if msg["role"] == "user":
                        prefix = "🎤 " if msg.get("via") == "voice" else ""
                        st.markdown(f"{prefix}{msg['content']}")
                    else:
                        st.markdown(msg["answer"])
                        cites = msg.get("cited_evidence_ids") or []
                        stripped = msg.get("stripped_evidence_ids") or []
                        cite_txt = ", ".join(cites) if cites else "none"
                        fb_note = f" · fallback ({msg['fallback_reason']})" if msg.get("fallback_used") else ""
                        st.caption(
                            f"Engine: `{msg.get('engine_mode', 'deterministic')}`{fb_note} · "
                            f"Verified IDs: `{cite_txt}` · Fabricated stripped: `{len(stripped)}` · "
                            f"Actions: `{msg.get('actions_executed', 0)}`"
                        )

        if pending_tts_answer is not None:
            with audio_slot.container():
                with st.spinner("Speaking takeaway (af_heart)…"):
                    k_tts = synthesize_offline_kokoro_wav(pending_tts_answer, voice_name="af_heart")
                if k_tts["ok"]:
                    st.session_state["tg_last_tts_bytes"] = k_tts["wav_bytes"]
                    st.session_state["tg_last_tts_note"] = "Spoken via Kokoro TTS — **af_heart** (`kokoro-onnx`, 0 API calls)"
                else:
                    st.session_state["tg_last_tts_bytes"] = None
                    st.session_state["tg_last_tts_note"] = str(k_tts["error"])

        if live_voice_out and st.session_state.get("tg_last_spoken_text"):
            tts_bytes = st.session_state.get("tg_last_tts_bytes")
            tts_note = st.session_state.get("tg_last_tts_note") or ""
            with audio_slot.container():
                if tts_bytes:
                    st.audio(tts_bytes, format="audio/wav", autoplay=True)
                    st.caption(tts_note)
                else:
                    if tts_note:
                        st.caption(tts_note)
                    safe_js_text = json.dumps(str(st.session_state["tg_last_spoken_text"]))
                    st.iframe(
                        f"""
                        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-family:system-ui,sans-serif;font-size:12px;">
                          <button onclick="tgSpeak()" style="background:#35213F;color:#fff;border:none;border-radius:8px;padding:6px 12px;cursor:pointer;font-weight:600;">🔊 Play Reply (browser fallback)</button>
                          <button onclick="window.speechSynthesis && window.speechSynthesis.cancel()" style="background:#E9EEF2;color:#25172D;border:1px solid #C9D2DC;border-radius:8px;padding:6px 10px;cursor:pointer;">Stop</button>
                        </div>
                        <script>
                          const tgMsg = {safe_js_text};
                          function tgSpeak() {{
                            if (!('speechSynthesis' in window)) return;
                            window.speechSynthesis.cancel();
                            const u = new SpeechSynthesisUtterance(tgMsg);
                            u.lang = 'en-US';
                            window.speechSynthesis.speak(u);
                          }}
                        </script>
                        """,
                        height=44,
                    )

    # ------------------------------------------------------------------
    # Right Column: Remediation Prompt Generator (Claude Code Handoff)
    # ------------------------------------------------------------------
    with prompt_col:
        st.markdown("**Generate Fix Prompt (Coding-Agent Handoff)**")
        target_keys = list(PROMPT_TARGETS.keys())
        chosen_target = st.selectbox(
            "Target coding agent / destination",
            options=target_keys,
            format_func=lambda k: PROMPT_TARGETS[k],
            key="tg_prompt_target",
        )
        prompt_bundle = build_remediation_prompt(
            result,
            target=chosen_target,
            approval_status=current_approval_status,
            package_sha256=sha,
        )
        if prompt_bundle["has_evidenced_patch"]:
            st.success("Grounded fix proposal ready — scoped strictly to evidenced target (NOT applied).")
        else:
            st.info("No target file evidenced — generated a safe **read-only investigation prompt** (zero guessed fixes).")

        st.download_button(
            f"Download {PROMPT_TARGETS[chosen_target]} Prompt (.md)",
            data=prompt_bundle["prompt_text"],
            file_name=prompt_bundle["filename"],
            mime="text/markdown",
            type="primary",
            width="stretch",
            key="tg_dl_agent_prompt",
            on_click=lambda _t=PROMPT_TARGETS[chosen_target], _i=inc_id, _r=int(prompt_bundle.get("redaction_count") or 0): record_audit_event(
                event_type="prompt_export",
                actor=(st.session_state.get("tg_operator_name") or "").strip() or DEFAULT_OPERATOR,
                incident_id=_i,
                status_tone="accent",
                summary=f"Exported a safe fix prompt for {_t} on {_i} ({_r} key(s) hidden).",
                details={"target": _t, "redactions": _r, "has_evidenced_patch": bool(prompt_bundle.get("has_evidenced_patch"))},
            ),
        )
        st.caption(
            f"Redactions applied: `{prompt_bundle['redaction_count']}` · "
            f"Actions executed: `{prompt_bundle['actions_executed']}` · "
            "Use the copy icon in the top-right corner of the box below to paste straight into Claude Code."
        )
        with st.container(height=360, border=True):
            st.code(prompt_bundle["prompt_text"], language="markdown")
