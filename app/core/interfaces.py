from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class IncidentAdapter(Protocol):
    """Contract for read-only incident bundle/platform adapters (DIP/LSP)."""

    def load_bundle(self) -> dict[str, Any]:
        ...


@runtime_checkable
class SourceReader(Protocol):
    """Contract for pluggable read-only diagnostic source readers (OCP/LSP)."""

    def __call__(self, source: dict[str, Any]) -> dict[str, Any]:
        ...


@runtime_checkable
class LLMProvider(Protocol):
    """Contract for bounded, provider-independent LLM clients (OCP/DIP/LSP)."""

    def generate_diagnosis_synthesis(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[Any, Any]:
        ...


@runtime_checkable
class HypothesisEvaluator(Protocol):
    """Strategy interface for modular diagnosis hypothesis evaluation (SRP/OCP)."""

    def evaluate(self, ctx: Any) -> tuple[list[Any], list[str], list[str]]:
        ...


@runtime_checkable
class RecommendationRule(Protocol):
    """Strategy interface for modular, read-only recommendation rules (SRP/OCP)."""

    def applies(self, diagnosis_status: str, ctx: Any) -> bool:
        ...

    def build(self, ctx: Any, next_id: Any) -> list[Any]:
        ...


@runtime_checkable
class InvestigationObserver(Protocol):
    """Observer interface for stage-lifecycle telemetry and audit sinks."""

    def __call__(self, event: dict[str, Any]) -> None:
        ...
