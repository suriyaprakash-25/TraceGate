import json
from pathlib import Path
from typing import Any

from app.utils.cache import BoundedTTLCache
from app.utils.constants import (
    ALLOWED_BUNDLE_EXTENSIONS,
    ALLOWED_SOURCE_TYPES,
    MAX_MANIFEST_BYTES,
    MAX_SOURCE_BYTES,
)


class BundleAdapter:
    """
    Secure, read-only loader for incident bundles.

    Supported source formats:
    - JSON
    - JSONL
    - TXT

    All source files must remain inside the incident bundle directory.
    Supports optional `BoundedTTLCache` keyed on manifest + source file metadata.
    """

    MAX_MANIFEST_SIZE = MAX_MANIFEST_BYTES
    MAX_SOURCE_SIZE = MAX_SOURCE_BYTES

    ALLOWED_SOURCES = set(ALLOWED_SOURCE_TYPES)
    ALLOWED_EXTENSIONS = set(ALLOWED_BUNDLE_EXTENSIONS)

    MANIFEST_FILENAME = "incident.json"

    def __init__(
        self,
        bundle_path: str | Path,
        *,
        cache: BoundedTTLCache[dict[str, Any]] | None = None,
    ) -> None:
        self.bundle_path = Path(bundle_path)
        self.bundle_root = self.bundle_path.resolve()
        self._cache = cache

    def _compute_cache_key(self) -> str | None:
        try:
            entries = sorted(
                (p.name, p.stat().st_mtime_ns, p.stat().st_size)
                for p in self.bundle_root.iterdir()
                if p.is_file()
            )
            return f"{self.bundle_root}:{hash(tuple(entries))}"
        except OSError:
            return None

    def load_bundle(self) -> dict[str, Any]:
        """Validate and load an incident bundle without modifying any files."""
        if not self.bundle_root.exists() or not self.bundle_root.is_dir():
            raise ValueError(f"Incident bundle directory not found: {self.bundle_path}")

        cache_key = self._compute_cache_key() if self._cache is not None else None
        if self._cache is not None and cache_key is not None:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached

        manifest = self._load_manifest()
        raw_sources = manifest.get("sources", {})
        if not isinstance(raw_sources, dict):
            raise ValueError("Manifest field 'sources' must be an object")

        loaded_sources: dict[str, dict[str, Any]] = {}
        source_errors: dict[str, Any] = {}

        for source_type, relative_path in raw_sources.items():
            if source_type not in self.ALLOWED_SOURCES:
                source_errors[source_type] = f"Unsupported source type: {source_type}"
                continue

            try:
                file_path = self._resolve_safe_path(relative_path)
                loaded = self._load_source_file(file_path, str(relative_path))
                loaded_sources[source_type] = loaded

                if loaded.get("errors"):
                    source_errors[source_type] = {
                        "message": f"Malformed records detected in {relative_path}",
                        "errors": loaded["errors"],
                    }
            except (ValueError, OSError, UnicodeDecodeError) as exc:
                source_errors[source_type] = str(exc)

        result = {
            "bundle_path": str(self.bundle_root),
            "incident": manifest,
            "sources": loaded_sources,
            "source_errors": source_errors,
        }
        if self._cache is not None and cache_key is not None:
            self._cache.set(cache_key, result)
        return result

    def _load_manifest(self) -> dict[str, Any]:
        manifest_path = self._resolve_safe_path(self.MANIFEST_FILENAME)

        if manifest_path.stat().st_size > self.MAX_MANIFEST_SIZE:
            raise ValueError("Manifest file exceeds maximum allowed size (1 MB)")

        try:
            with manifest_path.open("r", encoding="utf-8") as handle:
                manifest = json.load(handle)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid manifest JSON: {exc}") from exc
        except UnicodeDecodeError as exc:
            raise ValueError(f"Manifest is not valid UTF-8: {exc}") from exc

        if not isinstance(manifest, dict):
            raise ValueError("Manifest must be a JSON object")

        if not manifest.get("incident_id") or not isinstance(manifest.get("incident_id"), str):
            raise ValueError("Manifest missing valid 'incident_id'")

        signal = manifest.get("signal")
        if not isinstance(signal, dict):
            raise ValueError("Manifest missing valid 'signal' object")

        return manifest

    def _resolve_safe_path(self, relative_path: Any) -> Path:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValueError("Source path must be a non-empty string")

        rel = Path(relative_path)
        if rel.is_absolute():
            raise ValueError(f"Absolute paths are not allowed: {relative_path}")

        if ".." in rel.parts:
            raise ValueError(f"Path traversal is not allowed: {relative_path}")

        candidate = self.bundle_root / rel
        resolved = candidate.resolve()

        if not resolved.is_relative_to(self.bundle_root):
            raise ValueError(f"Path escapes bundle directory: {relative_path}")

        if not resolved.exists():
            raise ValueError(f"Source file not found: {relative_path}")

        if not resolved.is_file():
            raise ValueError(f"Source path is not a regular file: {relative_path}")

        if resolved.suffix.lower() not in self.ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported file extension: {resolved.suffix}")

        if resolved.stat().st_size > self.MAX_SOURCE_SIZE:
            raise ValueError(f"Source file exceeds maximum allowed size (5 MB): {relative_path}")

        return resolved

    def _load_source_file(self, file_path: Path, source_name: str) -> dict[str, Any]:
        ext = file_path.suffix.lower()

        if ext == ".json":
            return self._load_json(file_path, source_name)

        if ext == ".jsonl":
            return self._load_jsonl(file_path, source_name)

        if ext == ".txt":
            return self._load_text(file_path, source_name)

        raise ValueError(f"Unsupported file extension: {ext}")

    def _load_json(self, file_path: Path, source_name: str) -> dict[str, Any]:
        try:
            with file_path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {source_name}: {exc}") from exc

        return {
            "status": "success",
            "source_name": source_name,
            "format": "json",
            "data": data,
        }

    def _load_jsonl(self, file_path: Path, source_name: str) -> dict[str, Any]:
        records: list[Any] = []
        record_errors: list[dict[str, Any]] = []

        with file_path.open("r", encoding="utf-8") as handle:
            for line_number, raw_line in enumerate(handle, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    record_errors.append(
                        {
                            "line": line_number,
                            "error": str(exc),
                        }
                    )

        if record_errors and records:
            status = "partial"
        elif record_errors and not records:
            status = "failed"
        else:
            status = "success"

        result: dict[str, Any] = {
            "status": status,
            "source_name": source_name,
            "format": "jsonl",
            "data": records,
        }
        if record_errors:
            result["errors"] = record_errors

        return result

    def _load_text(self, file_path: Path, source_name: str) -> dict[str, Any]:
        with file_path.open("r", encoding="utf-8") as handle:
            content = handle.read()

        return {
            "status": "success",
            "source_name": source_name,
            "format": "txt",
            "data": content,
        }
