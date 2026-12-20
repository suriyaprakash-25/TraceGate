from typing import Any

from app.security.redaction import redact_data, redact_text
from app.utils.time_utils import parse_optional_timestamp

parse_config_timestamp = parse_optional_timestamp


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(
        tok in lowered
        for tok in ("password", "passwd", "pwd", "secret", "api_key", "apikey", "token", "private_key", "credential")
    )


def read_configuration_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Convert configuration snapshots into evidence observations with secrets redacted.

    Supports either:
    - `{"component": ..., "version": ..., "timestamp": ..., "settings": {...}}`
    - `{"entries": [{"key": ..., "value": ..., ...}]}`
    - flat key/value object `{...}`
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Configuration source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data")
    if not isinstance(data, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Configuration source 'data' must be an object"],
            "status": "failed",
        }

    component = data.get("component") if isinstance(data.get("component"), str) else None
    version = data.get("version") if isinstance(data.get("version"), str) else None
    environment = data.get("environment") if isinstance(data.get("environment"), str) else None
    raw_ts = data.get("timestamp")
    parsed_ts = parse_config_timestamp(raw_ts)

    diagnostics: list[str] = []
    skipped_count = 0
    if raw_ts is not None and parsed_ts is None:
        diagnostics.append("Configuration: invalid 'timestamp' ignored")

    observations: list[dict[str, Any]] = []
    redacted_keys_count = 0

    def _safe_entry_value(key: str, raw_value: Any) -> tuple[Any, bool]:
        if _is_sensitive_key(key) and raw_value not in (None, "", False, True):
            return "[REDACTED_SECRET]", True
        redacted_val, counts = redact_data(raw_value)
        return redacted_val, bool(counts)

    entries = data.get("entries")
    if isinstance(entries, list):
        for index, entry in enumerate(entries, start=1):
            if not isinstance(entry, dict) or not isinstance(entry.get("key"), str) or not entry["key"].strip():
                skipped_count += 1
                diagnostics.append(f"Configuration entry #{index} skipped: missing or invalid 'key'")
                continue
            key = entry["key"].strip()
            safe_val, was_redacted = _safe_entry_value(key, entry.get("value"))
            if was_redacted:
                redacted_keys_count += 1
            entry_component = entry.get("component") if isinstance(entry.get("component"), str) else component
            entry_version = entry.get("version") if isinstance(entry.get("version"), str) else version
            entry_raw_ts = entry.get("timestamp")
            entry_ts = parse_config_timestamp(entry_raw_ts) if entry_raw_ts is not None else parsed_ts
            if entry_raw_ts is not None and entry_ts is None:
                diagnostics.append(f"Configuration entry #{index}: invalid 'timestamp' ignored")
            observations.append(
                {
                    "source_type": "configuration",
                    "timestamp": entry_ts,
                    "observation": redact_text(f"Configuration '{key}' = {safe_val}"),
                    "relevance": "medium",
                    "metadata": {
                        "config_key": key,
                        "config_value": safe_val,
                        "component": entry_component,
                        "version": entry_version,
                        "environment": environment,
                        "redacted_secret": was_redacted,
                        "source_provenance": source.get("source_name"),
                        "record_number": index,
                        "untrusted_content": True,
                    },
                }
            )
    else:
        settings = data.get("settings") if isinstance(data.get("settings"), dict) else {
            k: v
            for k, v in data.items()
            if k not in {"component", "version", "environment", "timestamp"}
        }
        for index, (key, raw_val) in enumerate(settings.items(), start=1):
            safe_val, was_redacted = _safe_entry_value(str(key), raw_val)
            if was_redacted:
                redacted_keys_count += 1
            observations.append(
                {
                    "source_type": "configuration",
                    "timestamp": parsed_ts,
                    "observation": redact_text(f"Configuration '{key}' = {safe_val}"),
                    "relevance": "medium",
                    "metadata": {
                        "config_key": str(key),
                        "config_value": safe_val,
                        "component": component,
                        "version": version,
                        "environment": environment,
                        "redacted_secret": was_redacted,
                        "source_provenance": source.get("source_name"),
                        "record_number": index,
                        "untrusted_content": True,
                    },
                }
            )

    if not observations and (skipped_count > 0 or diagnostics):
        status = "failed"
    elif skipped_count > 0 or diagnostics:
        status = "partial"
    else:
        status = "success"

    return {
        "observations": observations,
        "skipped_count": skipped_count,
        "diagnostics": diagnostics,
        "status": status,
        "redacted_keys_count": redacted_keys_count,
    }


def read_configuration(source: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert validated configuration records into redacted evidence observations."""
    return read_configuration_with_diagnostics(source)["observations"]
