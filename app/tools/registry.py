from collections.abc import Callable
from typing import Any

from app.tools.change_reader import read_changes_with_diagnostics
from app.tools.code_reader import read_code_with_diagnostics
from app.tools.config_reader import read_configuration_with_diagnostics
from app.tools.dependency_reader import read_dependencies_with_diagnostics
from app.tools.history_reader import read_execution_history_with_diagnostics
from app.tools.log_reader import read_logs_with_diagnostics
from app.tools.metrics_reader import read_metrics_with_diagnostics
from app.tools.past_incidents_reader import read_past_incidents_with_diagnostics

ReaderFn = Callable[[dict[str, Any]], dict[str, Any]]


class ReaderRegistry:
    """
    Open/Closed Strategy registry for pluggable read-only source readers.

    New diagnostic source types can be registered via `register()` without
    modifying `evidence_collector.py` or the LangGraph workflow.
    """

    def __init__(self) -> None:
        self._readers: dict[str, ReaderFn] = {}

    def register(self, source_name: str, reader: ReaderFn) -> None:
        if not isinstance(source_name, str) or not source_name.strip():
            raise ValueError("source_name must be a non-empty string")
        if not callable(reader):
            raise TypeError("reader must be callable")
        self._readers[source_name.strip()] = reader

    def get(self, source_name: str) -> ReaderFn | None:
        return self._readers.get(source_name)

    def supported_sources(self) -> tuple[str, ...]:
        return tuple(self._readers.keys())

    def as_dict(self) -> dict[str, ReaderFn]:
        return dict(self._readers)


def build_default_reader_registry() -> ReaderRegistry:
    """Create a registry pre-populated with all 8 built-in read-only readers."""
    registry = ReaderRegistry()
    registry.register("logs", read_logs_with_diagnostics)
    registry.register("metrics", read_metrics_with_diagnostics)
    registry.register("execution_history", read_execution_history_with_diagnostics)
    registry.register("configuration", read_configuration_with_diagnostics)
    registry.register("changes", read_changes_with_diagnostics)
    registry.register("dependencies", read_dependencies_with_diagnostics)
    registry.register("code", read_code_with_diagnostics)
    registry.register("past_incidents", read_past_incidents_with_diagnostics)
    return registry
