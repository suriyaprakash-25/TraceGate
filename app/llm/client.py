import json
from time import perf_counter
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

from app.llm.factory import LLMClientFactory
from app.llm.prompts import DIAGNOSIS_PROMPT_VERSION, build_diagnosis_prompt
from app.llm.schemas import (
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OPENAI_BASE_URL,
    DEFAULT_OPENAI_MODEL,
    LLMConfig,
    LLMDiagnosisSynthesis,
    LLMUsage,
)
from app.security.policy import PolicyViolationError, ToolPolicy
from app.security.redaction import redact_text
from app.utils.resilience import CircuitBreaker

_TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}
_KEYLESS_PROVIDERS = {"ollama"}
_GEMINI_ENDPOINT_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)


def _strip_code_fences(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


def _validate_http_base_url(raw_url: str, *, label: str) -> str:
    base = raw_url.strip().rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise RuntimeError(f"Invalid {label} '{redact_text(base)}': must use http:// or https://.")
    return base


def _post_json_with_retries(
    *,
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None,
    config: LLMConfig,
    provider_label: str,
    auth_hint: str | None = None,
    network_hint: str = "",
    transport: httpx.BaseTransport | None = None,
) -> tuple[dict[str, Any], float, int]:
    """
    Shared bounded HTTP POST helper with explicit timeout, transient retries, and JSON validation.

    Returns `(body, latency_ms, attempts)`. Never logs API keys or raw payloads.
    """
    max_attempts = 1 + config.max_retries
    start = perf_counter()
    last_error = f"Unknown {provider_label} error"

    with httpx.Client(timeout=config.timeout_seconds, transport=transport) as client:
        for attempt in range(1, max_attempts + 1):
            try:
                response = client.post(url, headers=headers, json=payload)
            except httpx.TimeoutException:
                last_error = f"{provider_label} request timed out after {config.timeout_seconds}s"
                if attempt < max_attempts:
                    continue
                break
            except httpx.HTTPError as exc:
                suffix = f" {network_hint}" if network_hint else ""
                last_error = f"{provider_label} network error: {type(exc).__name__}.{suffix}".strip()
                if attempt < max_attempts:
                    continue
                break

            if response.status_code in _TRANSIENT_STATUS_CODES:
                last_error = f"{provider_label} returned transient HTTP {response.status_code}"
                if attempt < max_attempts:
                    continue
                break

            if auth_hint and response.status_code in {401, 403}:
                raise RuntimeError(
                    f"{provider_label} authentication failed (HTTP {response.status_code}). {auth_hint}"
                )

            if response.status_code >= 400:
                raise RuntimeError(f"{provider_label} rejected request (HTTP {response.status_code}).")

            try:
                body = response.json()
            except ValueError as exc:
                raise RuntimeError(f"{provider_label} returned invalid JSON envelope.") from exc

            return body, round((perf_counter() - start) * 1000.0, 2), attempt

    raise RuntimeError(last_error)


def _parse_synthesis(raw_text: str, *, provider_label: str) -> LLMDiagnosisSynthesis:
    if not raw_text:
        raise RuntimeError(f"{provider_label} returned empty content.")
    try:
        parsed_json = json.loads(_strip_code_fences(raw_text))
        return LLMDiagnosisSynthesis.model_validate(parsed_json)
    except (ValueError, ValidationError) as exc:
        raise RuntimeError(f"{provider_label} output failed schema validation: {type(exc).__name__}") from exc


def _validate_synthesis(
    synthesis: LLMDiagnosisSynthesis,
    valid_evidence_ids: set[str],
    tool_policy: ToolPolicy,
) -> tuple[LLMDiagnosisSynthesis, list[str]]:
    """Strip fabricated evidence IDs and block any disallowed tool requests."""
    warnings: list[str] = []

    kept_supporting: list[str] = []
    for eid in synthesis.supporting_evidence_ids:
        if eid in valid_evidence_ids:
            kept_supporting.append(eid)
        else:
            warnings.append(f"LLM cited unverified supporting evidence ID '{eid}' (removed).")

    kept_contradicting: list[str] = []
    for eid in synthesis.contradicting_evidence_ids:
        if eid in valid_evidence_ids:
            kept_contradicting.append(eid)
        else:
            warnings.append(f"LLM cited unverified contradicting evidence ID '{eid}' (removed).")

    allowed_requested: list[str] = []
    for tool_name in synthesis.requested_tools:
        try:
            tool_policy.authorize_tool(tool_name, source="llm_requested_tools")
            allowed_requested.append(tool_name)
        except PolicyViolationError:
            warnings.append(f"Blocked disallowed tool name '{redact_text(tool_name)}' from LLM output.")

    root_cause = synthesis.root_cause_hypothesis
    if root_cause is not None and not kept_supporting:
        warnings.append(
            "Dropped LLM root_cause_hypothesis because no valid supporting evidence IDs remained."
        )
        root_cause = None

    validated = synthesis.model_copy(
        update={
            "root_cause_hypothesis": root_cause,
            "supporting_evidence_ids": kept_supporting,
            "contradicting_evidence_ids": kept_contradicting,
            "requested_tools": allowed_requested,
        }
    )
    return validated, warnings


class GeminiClient:
    """Bounded REST client for Google Gemini (`generateContent`)."""

    def __init__(self, config: LLMConfig, *, transport: httpx.BaseTransport | None = None) -> None:
        self.config = config
        self._transport = transport

    def generate_diagnosis_synthesis(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[LLMDiagnosisSynthesis, LLMUsage]:
        body, latency_ms, attempt = _post_json_with_retries(
            url=_GEMINI_ENDPOINT_TEMPLATE.format(model=self.config.model),
            headers={"Content-Type": "application/json", "x-goog-api-key": self.config.api_key},
            payload={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": self.config.temperature,
                    "responseMimeType": "application/json",
                },
            },
            config=self.config,
            provider_label="LLM provider",
            auth_hint="Check LLM_API_KEY.",
            transport=self._transport,
        )
        candidates = body.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise RuntimeError("LLM provider returned no candidates.")
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        raw_text = "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict)).strip()
        synthesis = _parse_synthesis(raw_text, provider_label="LLM output")
        usage_meta = body.get("usageMetadata") or {}
        usage = LLMUsage(
            provider="gemini",
            model=self.config.model,
            prompt_version=DIAGNOSIS_PROMPT_VERSION,
            deterministic_mode=False,
            fallback_used=False,
            fallback_reason=None,
            input_tokens=usage_meta.get("promptTokenCount"),
            output_tokens=usage_meta.get("candidatesTokenCount"),
            total_tokens=usage_meta.get("totalTokenCount"),
            latency_ms=latency_ms,
            attempts=attempt,
            live_platform_accessed=False,
        )
        return synthesis, usage


class OllamaClient:
    """Bounded keyless REST client for local Ollama (`/api/chat`)."""

    def __init__(self, config: LLMConfig, *, transport: httpx.BaseTransport | None = None) -> None:
        self.config = config
        self._transport = transport

    def generate_diagnosis_synthesis(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[LLMDiagnosisSynthesis, LLMUsage]:
        base = _validate_http_base_url(
            self.config.base_url or DEFAULT_OLLAMA_BASE_URL,
            label="OLLAMA_BASE_URL",
        )
        model = self.config.model or DEFAULT_OLLAMA_MODEL
        body, latency_ms, attempt = _post_json_with_retries(
            url=f"{base}/api/chat",
            headers={"Content-Type": "application/json"},
            payload={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "format": "json",
                "stream": False,
                "options": {"temperature": self.config.temperature, "seed": self.config.seed},
            },
            config=self.config,
            provider_label="Ollama",
            network_hint="Is Ollama running?",
            transport=self._transport,
        )
        message = body.get("message") if isinstance(body, dict) else None
        raw_text = str((message or {}).get("content") or "").strip()
        synthesis = _parse_synthesis(raw_text, provider_label="Ollama")
        in_tok = body.get("prompt_eval_count")
        out_tok = body.get("eval_count")
        total_tok = (
            int(in_tok) + int(out_tok)
            if isinstance(in_tok, int) and isinstance(out_tok, int)
            else None
        )
        usage = LLMUsage(
            provider="ollama",
            model=model,
            prompt_version=DIAGNOSIS_PROMPT_VERSION,
            deterministic_mode=False,
            fallback_used=False,
            fallback_reason=None,
            input_tokens=in_tok if isinstance(in_tok, int) else None,
            output_tokens=out_tok if isinstance(out_tok, int) else None,
            total_tokens=total_tok,
            latency_ms=latency_ms,
            attempts=attempt,
            seed=self.config.seed,
            live_platform_accessed=False,
        )
        return synthesis, usage


class OpenAIClient:
    """Bounded REST client for OpenAI-compatible `/chat/completions` APIs."""

    def __init__(self, config: LLMConfig, *, transport: httpx.BaseTransport | None = None) -> None:
        self.config = config
        self._transport = transport

    def generate_diagnosis_synthesis(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[LLMDiagnosisSynthesis, LLMUsage]:
        base = _validate_http_base_url(
            self.config.base_url or DEFAULT_OPENAI_BASE_URL,
            label="OpenAI base URL",
        )
        model = self.config.model or DEFAULT_OPENAI_MODEL
        body, latency_ms, attempt = _post_json_with_retries(
            url=f"{base}/chat/completions",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.config.api_key}",
            },
            payload={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": self.config.temperature,
                "seed": self.config.seed,
                "response_format": {"type": "json_object"},
            },
            config=self.config,
            provider_label="OpenAI",
            auth_hint="Check OPENAI_API_KEY / LLM_API_KEY.",
            transport=self._transport,
        )
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise RuntimeError("OpenAI returned no choices.")
        raw_text = str(((choices[0].get("message") or {}).get("content")) or "").strip()
        synthesis = _parse_synthesis(raw_text, provider_label="OpenAI")
        usage_meta = body.get("usage") or {}
        usage = LLMUsage(
            provider="openai",
            model=model,
            prompt_version=DIAGNOSIS_PROMPT_VERSION,
            deterministic_mode=False,
            fallback_used=False,
            fallback_reason=None,
            input_tokens=usage_meta.get("prompt_tokens"),
            output_tokens=usage_meta.get("completion_tokens"),
            total_tokens=usage_meta.get("total_tokens"),
            latency_ms=latency_ms,
            attempts=attempt,
            seed=self.config.seed,
            live_platform_accessed=False,
        )
        return synthesis, usage


def build_default_llm_factory() -> LLMClientFactory:
    """Create an `LLMClientFactory` pre-registered with Gemini, local Ollama, and OpenAI adapters."""
    factory = LLMClientFactory()
    factory.register("gemini", lambda cfg, transport: GeminiClient(cfg, transport=transport))
    factory.register("ollama", lambda cfg, transport: OllamaClient(cfg, transport=transport))
    factory.register("openai", lambda cfg, transport: OpenAIClient(cfg, transport=transport))
    return factory


_DEFAULT_LLM_FACTORY = build_default_llm_factory()


def synthesize_diagnosis_safely(
    *,
    incident: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    timeline: dict[str, Any] | None = None,
    deterministic_diagnosis: dict[str, Any] | None = None,
    config: LLMConfig | None = None,
    tool_policy: ToolPolicy | None = None,
    transport: httpx.BaseTransport | None = None,
    factory: LLMClientFactory | None = None,
    circuit_breaker: CircuitBreaker | None = None,
) -> tuple[LLMDiagnosisSynthesis | None, LLMUsage, list[str]]:
    """
    Run bounded LLM synthesis when enabled, falling back safely on any error.

    Supports injectable `LLMClientFactory` (OCP/DIP) and `CircuitBreaker`
    to prevent cascading timeouts against a degraded external provider.
    """
    cfg = config if config is not None else LLMConfig.from_env()
    policy = tool_policy if tool_policy is not None else ToolPolicy()
    llm_factory = factory if factory is not None else _DEFAULT_LLM_FACTORY

    if cfg.deterministic_mode:
        return (
            None,
            LLMUsage(
                provider="none",
                model="none (deterministic rules)",
                prompt_version="none",
                deterministic_mode=True,
                fallback_used=False,
                fallback_reason=None,
                attempts=0,
                live_platform_accessed=False,
            ),
            [],
        )

    if circuit_breaker is not None and not circuit_breaker.allow_request():
        reason = (
            "LLM circuit breaker is open due to recent provider failures; "
            "fell back immediately to deterministic diagnosis."
        )
        return (
            None,
            LLMUsage(
                provider=cfg.provider or "unset",
                model=cfg.model or "none",
                prompt_version=DIAGNOSIS_PROMPT_VERSION,
                deterministic_mode=False,
                fallback_used=True,
                fallback_reason=reason,
                attempts=0,
                live_platform_accessed=False,
            ),
            [reason],
        )

    if (
        not cfg.api_key
        and cfg.provider in llm_factory.supported_providers()
        and cfg.provider not in _KEYLESS_PROVIDERS
    ):
        reason = "LLM_API_KEY is not configured; fell back safely to deterministic diagnosis."
        return (
            None,
            LLMUsage(
                provider=cfg.provider,
                model=cfg.model or "unset",
                prompt_version=DIAGNOSIS_PROMPT_VERSION,
                deterministic_mode=False,
                fallback_used=True,
                fallback_reason=reason,
                attempts=0,
                live_platform_accessed=False,
            ),
            [reason],
        )

    try:
        client = llm_factory.create(cfg, transport=transport)
    except ValueError as exc:
        reason = f"{exc}; fell back to deterministic mode."
        return (
            None,
            LLMUsage(
                provider=cfg.provider or "unset",
                model=cfg.model or "none",
                prompt_version=DIAGNOSIS_PROMPT_VERSION,
                deterministic_mode=False,
                fallback_used=True,
                fallback_reason=reason,
                attempts=0,
                live_platform_accessed=False,
            ),
            [reason],
        )

    system_prompt, user_prompt = build_diagnosis_prompt(
        incident=incident,
        evidence_records=evidence_records,
        timeline=timeline,
        deterministic_diagnosis=deterministic_diagnosis,
    )

    start = perf_counter()
    try:
        raw_synthesis, usage = client.generate_diagnosis_synthesis(system_prompt, user_prompt)
    except RuntimeError as exc:
        if circuit_breaker is not None:
            circuit_breaker.record_failure()
        reason = f"{exc} Fell back safely to deterministic diagnosis."
        return (
            None,
            LLMUsage(
                provider=cfg.provider,
                model=cfg.model,
                prompt_version=DIAGNOSIS_PROMPT_VERSION,
                deterministic_mode=False,
                fallback_used=True,
                fallback_reason=reason,
                latency_ms=round((perf_counter() - start) * 1000.0, 2),
                attempts=1 + cfg.max_retries,
                live_platform_accessed=False,
            ),
            [reason],
        )

    if circuit_breaker is not None:
        circuit_breaker.record_success()

    valid_ids = {
        rec["evidence_id"]
        for rec in evidence_records
        if isinstance(rec, dict) and isinstance(rec.get("evidence_id"), str)
    }
    validated, warnings = _validate_synthesis(raw_synthesis, valid_ids, policy)
    return validated, usage, warnings
