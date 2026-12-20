from collections.abc import Callable
from typing import Any

import httpx

from app.core.interfaces import LLMProvider
from app.llm.schemas import LLMConfig

ProviderBuilder = Callable[[LLMConfig, httpx.BaseTransport | None], LLMProvider]


class LLMClientFactory:
    """
    Open/Closed Factory mapping provider names to bounded `LLMProvider` builders.

    Allows plugging in additional providers without rewriting `client.py`.
    """

    def __init__(self) -> None:
        self._builders: dict[str, ProviderBuilder] = {}

    def register(self, provider_name: str, builder: ProviderBuilder) -> None:
        normalized = provider_name.strip().lower()
        if not normalized:
            raise ValueError("provider_name must be a non-empty string")
        self._builders[normalized] = builder

    def supported_providers(self) -> tuple[str, ...]:
        return tuple(sorted(self._builders.keys()))

    def create(
        self,
        config: LLMConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> LLMProvider:
        key = (config.provider or "").strip().lower()
        builder = self._builders.get(key)
        if builder is None:
            supported = ", ".join(self.supported_providers()) or "none"
            raise ValueError(
                f"Unsupported or unset LLM_PROVIDER '{config.provider or 'empty'}' "
                f"(currently supported: {supported})"
            )
        return builder(config, transport)
