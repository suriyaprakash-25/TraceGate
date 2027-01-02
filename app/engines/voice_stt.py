"""Speech-to-text transcription helpers (local offline `faster-whisper` + optional Gemini REST)."""

from __future__ import annotations

import base64
import io
import os
import tempfile
import wave
from pathlib import Path
from typing import Any

import httpx

from app.engines.voice_tts import load_kokoro_instance
from app.llm.schemas import LLMConfig
from app.security.redaction import redact_text

_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_DEFAULT_WHISPER_MODEL = "tiny.en"
_MAX_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MB safety cap
_WHISPER_INSTANCE: Any = None
_WHISPER_LOAD_ERROR: str | None = None


def _load_whisper_instance(model_size: str = _DEFAULT_WHISPER_MODEL) -> tuple[Any, str | None]:
    """Lazily load and cache local faster-whisper model (optional offline dependency)."""
    global _WHISPER_INSTANCE, _WHISPER_LOAD_ERROR
    if _WHISPER_INSTANCE is not None:
        return _WHISPER_INSTANCE, None
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None, "Offline transcription (`faster-whisper`) is not installed in this environment."

    cache_dir = Path(os.getenv("TRACEGATE_WHISPER_DIR") or (Path.home() / ".cache" / "tracegate" / "whisper"))
    has_local = cache_dir.is_dir() and any(cache_dir.rglob("model.bin"))
    if not has_local:
        return None, f"Offline Whisper `{model_size}` weights not found in `{cache_dir}`."
    try:
        _WHISPER_INSTANCE = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",
            download_root=str(cache_dir),
            local_files_only=True,
        )
        _WHISPER_LOAD_ERROR = None
        return _WHISPER_INSTANCE, None
    except Exception as exc:  # noqa: BLE001 - safe fallback boundary
        _WHISPER_LOAD_ERROR = f"Offline Whisper load failed ({type(exc).__name__})."
        return None, _WHISPER_LOAD_ERROR


def prewarm_offline_voice_models() -> dict[str, bool]:
    """Pre-load cached Kokoro TTS and faster-whisper STT models once so turns stay fast."""
    k_inst, _ = load_kokoro_instance()
    w_inst, _ = _load_whisper_instance()
    return {"kokoro_ready": k_inst is not None, "whisper_ready": w_inst is not None}


def _decode_wav_16k_mono(audio_bytes: bytes) -> Any:
    """Decode RIFF WAV bytes to 16 kHz mono float32 numpy array (bypasses PyAV version quirks)."""
    import numpy as np

    with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        src_rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sampwidth == 2:
        arr = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif sampwidth == 4:
        arr = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    elif sampwidth == 1:
        arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth}")
    if channels > 1:
        arr = arr.reshape(-1, channels).mean(axis=1)
    if src_rate != 16000 and arr.size > 0:
        dst_len = max(1, int(round(arr.size * 16000.0 / float(src_rate))))
        arr = np.interp(np.linspace(0.0, arr.size - 1, dst_len), np.arange(arr.size), arr).astype(np.float32)
    return arr


def transcribe_offline_whisper(
    audio_bytes: bytes,
    *,
    model_size: str = _DEFAULT_WHISPER_MODEL,
) -> dict[str, Any]:
    """
    Transcribe spoken audio 100% locally via `faster-whisper` (`tiny.en`, int8 CPU).

    Decodes WAV bytes directly via stdlib `wave` + `numpy` (immune to PyAV API drift),
    enforces the 5 MB cap, and redacts any spoken secrets before returning.
    """
    if not audio_bytes:
        return {"ok": False, "transcript": "", "error": "Empty audio recording.", "model": None}
    if len(audio_bytes) > _MAX_AUDIO_BYTES:
        return {"ok": False, "transcript": "", "error": "Audio exceeds 5 MB safety limit.", "model": None}

    model, err = _load_whisper_instance(model_size)
    if model is None:
        return {"ok": False, "transcript": "", "error": err, "model": None}

    tmp_path = ""
    try:
        if audio_bytes[:4] == b"RIFF":
            audio_input: Any = _decode_wav_16k_mono(audio_bytes)
        else:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                tf.write(audio_bytes)
                tmp_path = tf.name
            audio_input = tmp_path
        segments, _info = model.transcribe(audio_input, language="en", beam_size=1, vad_filter=True)
        raw_text = " ".join(seg.text.strip() for seg in segments if seg.text and seg.text.strip()).strip()
        clean_text = redact_text(raw_text)
        if not clean_text:
            return {"ok": False, "transcript": "", "error": "No speech detected in recording.", "model": f"faster-whisper:{model_size}"}
        return {"ok": True, "transcript": clean_text, "error": None, "model": f"faster-whisper:{model_size}"}
    except Exception as exc:  # noqa: BLE001 - safe fallback boundary
        return {
            "ok": False,
            "transcript": "",
            "error": f"Offline transcription error ({type(exc).__name__}).",
            "model": f"faster-whisper:{model_size}",
        }
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def transcribe_voice_question(
    audio_bytes: bytes,
    *,
    mime_type: str = "audio/wav",
    llm_config: LLMConfig | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """
    Transcribe a spoken engineer question via Gemini multimodal REST API (no extra deps).

    Enforces a 5 MB cap, redacts the transcript, and returns an honest error if offline
    or if no `LLM_API_KEY` is configured.
    """
    if not audio_bytes:
        return {"ok": False, "transcript": "", "error": "Empty audio recording.", "model": None}
    if len(audio_bytes) > _MAX_AUDIO_BYTES:
        return {"ok": False, "transcript": "", "error": "Audio exceeds 5 MB safety limit.", "model": None}

    cfg = llm_config or LLMConfig.from_env()
    if not cfg.api_key:
        return {
            "ok": False,
            "transcript": "",
            "error": "Voice transcription requires LLM_API_KEY (Gemini). Type your question or use a quick button.",
            "model": None,
        }

    safe_mime = mime_type if mime_type in ("audio/wav", "audio/mpeg", "audio/mp3", "audio/webm", "audio/ogg", "audio/mp4") else "audio/wav"
    b64 = base64.b64encode(audio_bytes).decode("ascii")
    payload = {
        "system_instruction": {
            "parts": [
                {
                    "text": (
                        "Transcribe the engineer's spoken question about an IT incident accurately in plain text. "
                        "Return ONLY the transcribed question — no preamble, no quotes, no commentary."
                    )
                }
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": "Transcribe this spoken question."},
                    {"inline_data": {"mime_type": safe_mime, "data": b64}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.0},
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": cfg.api_key}
    url = _GEMINI_URL.format(model=cfg.model)
    try:
        with httpx.Client(timeout=cfg.timeout_seconds, transport=transport) as client:
            resp = client.post(url, json=payload, headers=headers)
        if resp.status_code != 200:
            return {"ok": False, "transcript": "", "error": f"Transcription failed (HTTP {resp.status_code}).", "model": cfg.model}
        data = resp.json()
        raw_text = str(data["candidates"][0]["content"]["parts"][0]["text"] or "").strip()
        clean_text = redact_text(raw_text)
        if not clean_text:
            return {"ok": False, "transcript": "", "error": "No speech detected in recording.", "model": cfg.model}
        return {"ok": True, "transcript": clean_text, "error": None, "model": cfg.model}
    except Exception as exc:  # noqa: BLE001 - safe fallback boundary
        return {"ok": False, "transcript": "", "error": f"Transcription error ({type(exc).__name__}).", "model": cfg.model}
