import json
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from app.adapters.bundle_adapter import BundleAdapter
from app.main import run_investigation
from app.models.report import ApprovalPackage
from app.reporting.markdown_report import render_approval_package_markdown

_MAX_ZIP_MEMBERS = 20
_MAX_TOTAL_UNCOMPRESSED_BYTES = 10 * 1024 * 1024  # 10 MB
_ALLOWED_UPLOAD_EXTENSIONS = {".json", ".jsonl", ".txt"}


def discover_scenarios(base_dir: str | Path = "data/practice_incidents") -> dict[str, Path]:
    """Return sorted `{label: bundle_dir}` for valid practice incident bundles."""
    root = Path(base_dir)
    if not root.exists() or not root.is_dir():
        return {}

    scenarios: dict[str, Path] = {}
    for entry in sorted(root.iterdir()):
        if entry.is_dir() and (entry / "incident.json").is_file():
            try:
                manifest = json.loads((entry / "incident.json").read_text(encoding="utf-8"))
                inc_id = manifest.get("incident_id", entry.name)
                tag = " [Synthetic]" if manifest.get("synthetic_data", True) else ""
                label = f"{inc_id} — {entry.name}{tag}"
            except (ValueError, OSError):
                label = entry.name
            scenarios[label] = entry
    return scenarios


def build_download_payloads(result: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return `(json_text, markdown_text)` for Streamlit download buttons."""
    pkg_dict = result.get("approval_package")
    if not isinstance(pkg_dict, dict):
        return None, None
    package = ApprovalPackage.model_validate(pkg_dict)
    json_text = json.dumps(package.model_dump(mode="json"), indent=2) + "\n"
    md_text = render_approval_package_markdown(package)
    return json_text, md_text


def run_uploaded_bundle_investigation(
    *,
    filename: str,
    file_bytes: bytes,
    deterministic_mode: bool = True,
) -> dict[str, Any]:
    """
    Safely validate an uploaded `.zip` bundle or single `incident.json` and run
    the read-only LangGraph investigation workflow.

    Prevents zip-slip path traversal, zip bombs, oversized files, and disallowed extensions.
    """
    lower_name = (filename or "").lower()
    if len(file_bytes) > _MAX_TOTAL_UNCOMPRESSED_BYTES:
        raise ValueError("Uploaded file exceeds the 10 MB safety limit.")

    with TemporaryDirectory(prefix="selfheal_upload_") as tmp_dir:
        tmp_path = Path(tmp_dir).resolve()

        if lower_name.endswith(".json"):
            try:
                manifest = json.loads(file_bytes.decode("utf-8"))
            except (UnicodeDecodeError, ValueError) as exc:
                raise ValueError(f"Uploaded JSON could not be parsed: {exc}") from exc
            if not isinstance(manifest, dict):
                raise ValueError("Uploaded JSON manifest must be an object.")
            (tmp_path / "incident.json").write_text(json.dumps(manifest), encoding="utf-8")
            return run_investigation(
                bundle_path=tmp_path,
                raw_incident=manifest,
                deterministic_mode=deterministic_mode,
            )

        if lower_name.endswith(".zip"):
            try:
                zf = zipfile.ZipFile(BytesIO(file_bytes))
            except zipfile.BadZipFile as exc:
                raise ValueError("Uploaded file is not a valid ZIP archive.") from exc

            with zf:
                members = [m for m in zf.infolist() if not m.is_dir()]
                if len(members) > _MAX_ZIP_MEMBERS:
                    raise ValueError(f"ZIP archive contains too many files (max {_MAX_ZIP_MEMBERS}).")

                total_size = 0
                for member in members:
                    total_size += member.file_size
                    if total_size > _MAX_TOTAL_UNCOMPRESSED_BYTES:
                        raise ValueError("Uncompressed ZIP contents exceed the 10 MB safety limit.")

                    member_path = Path(member.filename)
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise ValueError(f"Unsafe path detected inside ZIP: {member.filename}")
                    if member_path.suffix.lower() not in _ALLOWED_UPLOAD_EXTENSIONS:
                        raise ValueError(f"Disallowed file type inside ZIP: {member.filename}")

                    # Support archives with either top-level incident.json or one wrapper folder.
                    parts = member_path.parts
                    rel_parts = parts[1:] if len(parts) == 2 and parts[1] in member.filename else parts
                    target = (tmp_path / Path(*rel_parts)).resolve()
                    if not target.is_relative_to(tmp_path):
                        raise ValueError(f"ZIP member escapes temporary directory: {member.filename}")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member, "r") as src:
                        target.write_bytes(src.read())

            bundle_root = tmp_path
            if not (bundle_root / "incident.json").is_file():
                candidates = [p.parent for p in bundle_root.rglob("incident.json")]
                if len(candidates) != 1:
                    raise ValueError("ZIP archive must contain exactly one 'incident.json' manifest.")
                bundle_root = candidates[0]

            # Validate manifest early with BundleAdapter before executing workflow.
            BundleAdapter(bundle_root).load_bundle()
            return run_investigation(
                bundle_path=bundle_root,
                deterministic_mode=deterministic_mode,
            )

        raise ValueError("Unsupported upload format. Please upload a .zip bundle or incident.json file.")
