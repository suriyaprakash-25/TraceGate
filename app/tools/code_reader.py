from typing import Any

from app.security.redaction import redact_text
from app.utils.time_utils import parse_optional_timestamp


def read_code_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Read-only analyzer for repository/source-code metadata and file snippets.

    Accepts `{"files": [{"path": ..., "repository": ..., "component": ..., "commit": ..., "timestamp": ..., "snippet": ...}]}`
    or a plain list of file entries. Never modifies repositories or executes code.
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Code source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data", {})
    if isinstance(data, list):
        files = data
    elif isinstance(data, dict):
        files = data.get("files")
        if not isinstance(files, list):
            return {
                "observations": [],
                "skipped_count": 0,
                "diagnostics": ["Code source 'data.files' must be a list"],
                "status": "failed",
            }
    else:
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Code source 'data' must be a list or object with 'files'"],
            "status": "failed",
        }

    observations: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    skipped_count = 0

    for index, entry in enumerate(files, start=1):
        if not isinstance(entry, dict):
            skipped_count += 1
            diagnostics.append(f"Code entry #{index} skipped: expected object")
            continue

        file_path = entry.get("path")
        if not isinstance(file_path, str) or not file_path.strip():
            skipped_count += 1
            diagnostics.append(f"Code entry #{index} skipped: missing or invalid 'path'")
            continue

        repo = entry.get("repository") if isinstance(entry.get("repository"), str) else None
        commit = entry.get("commit") if isinstance(entry.get("commit"), str) else None
        component = entry.get("component") if isinstance(entry.get("component"), str) else None
        raw_ts = entry.get("timestamp")
        parsed_ts = parse_optional_timestamp(raw_ts)
        if raw_ts is not None and parsed_ts is None:
            diagnostics.append(f"Code entry #{index}: invalid 'timestamp' ignored")

        raw_snippet = entry.get("snippet") if isinstance(entry.get("snippet"), str) else ""
        safe_snippet = redact_text(raw_snippet.strip())[:500] if raw_snippet.strip() else ""
        raw_note = entry.get("note") if isinstance(entry.get("note"), str) else ""
        safe_note = redact_text(raw_note.strip()) if raw_note.strip() else ""

        header = f"Source file '{file_path}'"
        if repo:
            header = f"{header} in repository '{repo}'"
        if commit:
            header = f"{header} (commit {commit[:12]})"
        observation = f"{header}: {safe_note}" if safe_note else f"{header} retrieved (read-only)"

        observations.append(
            {
                "source_type": "source_code",
                "timestamp": parsed_ts,
                "observation": observation,
                "relevance": "high",
                "metadata": {
                    "repository": repo,
                    "file_path": file_path,
                    "commit": commit,
                    "component": component,
                    "snippet": safe_snippet,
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
    }


def read_code(source: dict[str, Any]) -> list[dict[str, Any]]:
    return read_code_with_diagnostics(source)["observations"]
