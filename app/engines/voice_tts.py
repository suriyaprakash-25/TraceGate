"""Text-to-speech synthesis helpers (local offline Kokoro `af_heart` + optional Gemini REST TTS)."""

from __future__ import annotations

import base64
import io
import os
import re
import wave
from pathlib import Path
from typing import Any

import httpx

from app.llm.schemas import LLMConfig
from app.security.redaction import redact_text

_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_DEFAULT_TTS_MODEL = "gemini-2.5-flash-preview-tts"
_DEFAULT_KOKORO_VOICE = "af_heart"
_MAX_SPOKEN_CHARS = 550
_MAX_LIVE_TTS_CHARS = 320
_MAX_OFFLINE_TTS_CHARS = 340
_KOKORO_INSTANCE: Any = None
_KOKORO_LOAD_ERROR: str | None = None


def build_spoken_summary(answer_markdown: str, *, max_chars: int = _MAX_SPOKEN_CHARS) -> str:
    """
    Convert a markdown chat answer into clean, natural, secret-free spoken prose.

    Strips fenced code/diffs, inline backticks, markdown symbols, and URLs so TTS
    never reads syntax tokens aloud.
    """
    safe = redact_text(str(answer_markdown or ""))
    safe = re.sub(r"```[\s\S]*?```", " A detailed code block or prompt is shown on screen. ", safe)
    safe = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", safe)
    safe = re.sub(r"https?://\S+", "", safe)
    safe = re.sub(r"[`*_>#~]+", " ", safe)
    safe = re.sub(r"^\s*[-•]\s+", "", safe, flags=re.MULTILINE)
    safe = re.sub(r"\s+", " ", safe).strip()
    safe = safe.replace("SHA-256", "S H A 256").replace("EV-", "evidence ")
    if len(safe) > max_chars:
        cut = safe[:max_chars].rsplit(" ", 1)[0].rstrip(",;:")
        safe = f"{cut}. Full details are shown on screen."
    return safe


def _pcm16_to_wav(pcm_bytes: bytes, *, sample_rate: int = 24000, channels: int = 1) -> bytes:
    """Wrap raw 16-bit little-endian PCM bytes in a standard RIFF WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _float_pcm_to_wav(samples: Any, *, sample_rate: int = 24000) -> bytes:
    """Convert float32 [-1, 1] mono audio array into a standard 16-bit RIFF WAV."""
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32)
    arr = np.clip(arr, -1.0, 1.0)
    pcm16 = (arr * 32767.0).astype("<i2").tobytes()
    return _pcm16_to_wav(pcm16, sample_rate=sample_rate, channels=1)


def load_kokoro_instance() -> tuple[Any, str | None]:
    """Lazily load and cache local Kokoro ONNX model (optional offline dependency)."""
    global _KOKORO_INSTANCE, _KOKORO_LOAD_ERROR
    if _KOKORO_INSTANCE is not None:
        return _KOKORO_INSTANCE, None
    try:
        from kokoro_onnx import Kokoro
    except ImportError:
        return None, "Offline neural TTS (`kokoro-onnx`) is not installed in this environment."

    base = Path(os.getenv("TRACEGATE_KOKORO_DIR") or (Path.home() / ".cache" / "tracegate" / "kokoro"))
    model_path = next(
        (base / name for name in ("kokoro-v1.0.fp16.onnx", "kokoro-v1.0.onnx", "kokoro-v1.0.int8.onnx") if (base / name).is_file()),
        None,
    )
    voices_path = base / "voices-v1.0.bin"
    if model_path is None or not voices_path.is_file():
        return None, f"Kokoro model files not found in `{base}`."

    try:
        import onnxruntime as ort

        ort.set_default_logger_severity(3)
        _KOKORO_INSTANCE = Kokoro(str(model_path), str(voices_path))
        _KOKORO_LOAD_ERROR = None
        return _KOKORO_INSTANCE, None
    except Exception as exc:  # noqa: BLE001 - safe fallback boundary
        _KOKORO_LOAD_ERROR = f"Failed to load Kokoro offline model ({type(exc).__name__})."
        return None, _KOKORO_LOAD_ERROR


def synthesize_offline_kokoro_wav(
    text: str,
    *,
    voice_name: str = _DEFAULT_KOKORO_VOICE,
    speed: float = 1.0,
    lang: str = "en-us",
    max_chars: int = _MAX_OFFLINE_TTS_CHARS,
) -> dict[str, Any]:
    """
    Synthesize natural, human-sounding offline WAV audio using Kokoro-82M ONNX (`af_heart`).

    Defaults to a concise 3–4 sentence summary (`max_chars=340`) for fuller spoken
    explanations while the full detailed answer stays visible on screen. Always sanitizes
    text via `build_spoken_summary()` before synthesis.
    """
    spoken = build_spoken_summary(text, max_chars=max_chars)
    if not spoken:
        return {"ok": False, "wav_bytes": b"", "spoken_text": "", "error": "Nothing to speak.", "model": "kokoro-onnx", "voice_name": voice_name}

    kokoro, err = load_kokoro_instance()
    if kokoro is None:
        return {"ok": False, "wav_bytes": b"", "spoken_text": spoken, "error": err, "model": "kokoro-onnx", "voice_name": voice_name}

    try:
        samples, sample_rate = kokoro.create(spoken, voice=voice_name, speed=speed, lang=lang)
        wav_bytes = _float_pcm_to_wav(samples, sample_rate=int(sample_rate))
        return {"ok": True, "wav_bytes": wav_bytes, "spoken_text": spoken, "error": None, "model": "kokoro-onnx", "voice_name": voice_name}
    except Exception as exc:  # noqa: BLE001 - safe fallback boundary
        return {
            "ok": False,
            "wav_bytes": b"",
            "spoken_text": spoken,
            "error": f"Kokoro TTS ({voice_name}) error ({type(exc).__name__}).",
            "model": "kokoro-onnx",
            "voice_name": voice_name,
        }


def synthesize_speech_wav(
    text: str,
    *,
    llm_config: LLMConfig | None = None,
    tts_model: str | None = None,
    voice_name: str = "Leda",
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """
    Synthesize natural spoken WAV audio via Gemini TTS REST API (no extra deps).

    Always converts input through `build_spoken_summary()` so secrets and raw code
    blocks are never sent to TTS. Returns `ok=False` honestly when offline or unkeyed.
    """
    spoken = build_spoken_summary(text, max_chars=_MAX_LIVE_TTS_CHARS)
    if not spoken:
        return {"ok": False, "wav_bytes": b"", "spoken_text": "", "error": "Nothing to speak.", "model": None}

    cfg = llm_config or LLMConfig.from_env()
    if not cfg.api_key:
        return {
            "ok": False,
            "wav_bytes": b"",
            "spoken_text": spoken,
            "error": "No LLM_API_KEY configured — using offline neural TTS instead.",
            "model": None,
        }

    model = (tts_model or os.getenv("LLM_TTS_MODEL") or _DEFAULT_TTS_MODEL).strip()
    url = _GEMINI_URL.format(model=model)
    gen_cfg: dict[str, Any] = {"responseModalities": ["AUDIO"]}
    if voice_name:
        gen_cfg["speechConfig"] = {
            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}},
        }
    payload = {
        "contents": [{"parts": [{"text": spoken}]}],
        "generationConfig": gen_cfg,
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": cfg.api_key}

    try:
        with httpx.Client(timeout=min(45.0, max(30.0, cfg.timeout_seconds)), transport=transport) as client:
            resp = client.post(url, json=payload, headers=headers)
        if resp.status_code != 200:
            return {
                "ok": False,
                "wav_bytes": b"",
                "spoken_text": spoken,
                "error": f"Gemini TTS ({voice_name}) unavailable (HTTP {resp.status_code}).",
                "model": model,
                "voice_name": voice_name,
            }
        data = resp.json()
        parts = data["candidates"][0]["content"]["parts"]
        inline = next(
            (p.get("inlineData") or p.get("inline_data") for p in parts if isinstance(p, dict) and (p.get("inlineData") or p.get("inline_data"))),
            None,
        )
        if not inline or not inline.get("data"):
            return {"ok": False, "wav_bytes": b"", "spoken_text": spoken, "error": "No audio returned by TTS.", "model": model, "voice_name": voice_name}
        raw_audio = base64.b64decode(inline["data"])
        mime = str(inline.get("mimeType") or inline.get("mime_type") or "audio/pcm").lower()
        wav_bytes = raw_audio if mime.startswith("audio/wav") or raw_audio[:4] == b"RIFF" else _pcm16_to_wav(raw_audio)
        return {"ok": True, "wav_bytes": wav_bytes, "spoken_text": spoken, "error": None, "model": model, "voice_name": voice_name}
    except Exception as exc:  # noqa: BLE001 - safe fallback boundary
        return {
            "ok": False,
            "wav_bytes": b"",
            "spoken_text": spoken,
            "error": f"Gemini TTS ({voice_name}) error ({type(exc).__name__}).",
            "model": model,
            "voice_name": voice_name,
        }
