from typing import Any

from app.engines.evidence_engine import EvidenceRegistry
from app.tools.registry import ReaderRegistry, build_default_reader_registry
from app.utils.constants import ALLOWED_SOURCE_TYPES

KNOWN_SOURCES = ALLOWED_SOURCE_TYPES
_DEFAULT_READER_REGISTRY = build_default_reader_registry()

_STATUS_RANK = {
    "success": 0,
    "partial": 1,
    "failed": 2,
}


def _combine_status(adapter_status: str, reader_status: str) -> str:
    """Return the most conservative status between bundle loading and parsing."""
    a_rank = _STATUS_RANK.get(adapter_status, 1)
    r_rank = _STATUS_RANK.get(reader_status, 1)
    combined = max(a_rank, r_rank)
    for label, rank in _STATUS_RANK.items():
        if rank == combined:
            return label
    return "partial"


def _format_adapter_error(error: Any) -> tuple[int, list[str]]:
    """Convert BundleAdapter error entries into a safe count and message list."""
    if isinstance(error, dict):
        nested_errors = error.get("errors")
        if isinstance(nested_errors, list):
            count = len(nested_errors)
            lines = [
                str(item.get("line"))
                for item in nested_errors
                if isinstance(item, dict) and item.get("line") is not None
            ]
            if lines:
                return count, [
                    f"Malformed records detected at line(s): {', '.join(lines)}"
                ]
            return count, [f"{count} malformed record(s) reported by loader"]
        return 1, [str(error.get("message", "Source loading error"))]

    if isinstance(error, str) and error.strip():
        return 1, [error]

    return 1, ["Source loading failed"]


def collect_evidence(
    bundle: dict[str, Any],
    *,
    registry: ReaderRegistry | None = None,
) -> dict[str, Any]:
    """
    Run all supported read-only readers over a loaded incident bundle.

    Preserves source-level retrieval statuses (`success`, `partial`, `failed`,
    `not_configured`) and safe diagnostic counts/messages without silently
    discarding parse errors. Accepts an injectable `ReaderRegistry` (DIP/OCP).
    """
    ev_registry = EvidenceRegistry()
    reader_registry = registry if registry is not None else _DEFAULT_READER_REGISTRY
    sources = bundle.get("sources", {})
    if not isinstance(sources, dict):
        sources = {}

    raw_source_errors = bundle.get("source_errors", {})
    source_errors: dict[str, Any] = (
        dict(raw_source_errors) if isinstance(raw_source_errors, dict) else {}
    )
    sources_processed: list[str] = []
    source_summary: dict[str, dict[str, Any]] = {}

    readers = reader_registry.as_dict()

    all_source_names = list(KNOWN_SOURCES)
    for extra_name in list(sources.keys()) + list(source_errors.keys()):
        if extra_name not in all_source_names:
            all_source_names.append(extra_name)

    for source_name in all_source_names:
        source = sources.get(source_name)
        adapter_error = source_errors.get(source_name)

        if source is None and adapter_error is None:
            source_summary[source_name] = {
                "status": "not_configured",
                "records_collected": 0,
                "skipped_records": 0,
                "error_count": 0,
                "diagnostics": [],
            }
            continue

        if source is None and adapter_error is not None:
            err_count, err_messages = _format_adapter_error(adapter_error)
            source_summary[source_name] = {
                "status": "failed",
                "records_collected": 0,
                "skipped_records": 0,
                "error_count": err_count,
                "diagnostics": err_messages,
            }
            continue

        reader = readers.get(source_name)
        if reader is None:
            err_count, err_messages = (
                _format_adapter_error(adapter_error)
                if adapter_error is not None
                else (0, [])
            )
            source_summary[source_name] = {
                "status": "partial",
                "records_collected": 0,
                "skipped_records": 0,
                "error_count": err_count,
                "diagnostics": err_messages
                + [f"Source '{source_name}' loaded but no reader is configured yet"],
            }
            continue

        adapter_status = (
            str(source.get("status", "success"))
            if isinstance(source, dict)
            else "failed"
        )
        adapter_err_count, adapter_diagnostics = (
            _format_adapter_error(adapter_error)
            if adapter_error is not None
            else (0, [])
        )

        try:
            parsed = reader(source)
            observations = parsed["observations"]
            reader_status = parsed["status"]
            combined_status = _combine_status(adapter_status, reader_status)
            item_retrieval_status = (
                "partial" if combined_status == "partial" else "success"
            )

            enriched_observations: list[dict[str, Any]] = []
            for obs in observations:
                metadata = dict(obs.get("metadata", {}))
                metadata.setdefault("untrusted_content", True)
                enriched = dict(obs)
                enriched["metadata"] = metadata
                enriched["retrieval_status"] = item_retrieval_status
                enriched_observations.append(enriched)

            ev_registry.register_many(source_name, enriched_observations)
            sources_processed.append(source_name)

            diagnostics = adapter_diagnostics + parsed["diagnostics"]
            error_count = adapter_err_count + len(parsed["diagnostics"])

            if error_count > 0 and source_name not in source_errors:
                source_errors[source_name] = {
                    "error_count": error_count,
                    "diagnostics": diagnostics,
                }

            source_summary[source_name] = {
                "status": combined_status,
                "records_collected": len(enriched_observations),
                "skipped_records": parsed["skipped_count"],
                "error_count": error_count,
                "diagnostics": diagnostics,
            }
        except Exception as exc:  # noqa: BLE001 - isolate reader failures per source
            message = f"Reader error for '{source_name}': {type(exc).__name__}"
            source_errors[source_name] = message
            source_summary[source_name] = {
                "status": "failed",
                "records_collected": 0,
                "skipped_records": 0,
                "error_count": adapter_err_count + 1,
                "diagnostics": adapter_diagnostics + [message],
            }

    return {
        "evidence": ev_registry.export(),
        "evidence_count": ev_registry.count(),
        "sources_processed": sources_processed,
        "source_summary": source_summary,
        "source_errors": source_errors,
    }
