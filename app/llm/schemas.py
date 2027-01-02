import os
from typing import Literal

from pydantic import BaseModel, Field

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_OLLAMA_MODEL = "llama3.2"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"


class LLMConfig(BaseModel):
    provider: str = ""
    model: str = ""
    api_key: str = Field(default="", repr=False)
    base_url: str = ""
    deterministic_mode: bool = True
    log_level: str = "INFO"
    timeout_seconds: float = Field(default=20.0, gt=0.0, le=120.0)
    max_retries: int = Field(default=2, ge=0, le=5)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    seed: int = 0

    @classmethod
    def from_env(cls, *, deterministic_mode_override: bool | None = None) -> "LLMConfig":
        """Load provider settings from environment variables without exposing secrets."""
        raw_det = os.getenv("SELFHEAL_DETERMINISTIC_MODE", "true").strip().lower()
        det_mode = raw_det not in {"0", "false", "no", "off"}
        if deterministic_mode_override is not None:
            det_mode = deterministic_mode_override

        provider = (os.getenv("LLM_PROVIDER") or os.getenv("MODEL_PROVIDER") or "").strip().lower()
        model = (os.getenv("LLM_MODEL") or os.getenv("MODEL_NAME") or "").strip()
        base_url = (os.getenv("OLLAMA_BASE_URL") or os.getenv("LLM_BASE_URL") or "").strip()
        if provider == "gemini" and not model:
            model = DEFAULT_GEMINI_MODEL
        elif provider == "ollama":
            if not model:
                model = DEFAULT_OLLAMA_MODEL
            if not base_url:
                base_url = DEFAULT_OLLAMA_BASE_URL
        elif provider == "openai":
            if not model:
                model = DEFAULT_OPENAI_MODEL
            if not base_url:
                base_url = DEFAULT_OPENAI_BASE_URL

        api_key = (
            os.getenv("LLM_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or os.getenv("GEMINI_API_KEY")
            or ""
        ).strip()
        log_level = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()

        return cls(
            provider=provider,
            model=model,
            api_key=api_key,
            base_url=base_url,
            deterministic_mode=det_mode,
            log_level=log_level,
        )


class LLMUsage(BaseModel):
    provider: str = "none"
    model: str = "none (deterministic rules)"
    prompt_version: str = "none"
    deterministic_mode: bool = True
    fallback_used: bool = False
    fallback_reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    latency_ms: float = 0.0
    attempts: int = 0
    seed: int = 0
    live_platform_accessed: Literal[False] = False


class LLMDiagnosisSynthesis(BaseModel):
    """Strict schema enforced on any bounded LLM diagnosis interpretation."""

    observed_summary: str
    root_cause_hypothesis: str | None = None
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    rationale: str
    # Always filtered through ToolPolicy and never executed automatically.
    requested_tools: list[str] = Field(default_factory=list)
