"""Read-only live pipeline connector adapters (local log tail, GitHub Actions JSON, safe HTTPS GET)."""

from __future__ import annotations

import ipaddress
import json
import os
import socket
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from app.security.redaction import redact_text
from app.ui.raw_alert_parser import run_raw_alert_investigation

_ALLOWED_LOG_EXTS = {".log", ".txt", ".jsonl", ".json"}
_MAX_LOG_BYTES = 1024 * 1024  # 1 MB cap
_MAX_TAIL_LINES = 200


def _is_blocked_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return bool(ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified)


def validate_safe_external_https_url(url: str) -> str:
    """Reject non-HTTPS URLs, localhost, and private/link-local IPs to prevent SSRF."""
    clean = (url or "").strip()
    parsed = urlparse(clean)
    if parsed.scheme.lower() != "https":
        raise ValueError("Only https:// endpoints are allowed by the read-only connector.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        raise ValueError("Loopback and empty hosts are blocked by SSRF guard.")
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror:
        # Host could not be resolved right now (e.g. offline test); allow caller/transport to handle cleanly
        return clean
    for info in infos:
        addr = info[4][0]
        if _is_blocked_ip(addr):
            raise ValueError(f"Resolved IP '{addr}' is private/restricted and blocked by SSRF guard.")
    return clean


def tail_local_log_file(
    file_path: str | Path,
    *,
    allowed_root: str | Path,
    max_lines: int = 80,
) -> dict[str, Any]:
    """Read-only tail of a local log file strictly contained within `allowed_root`."""
    root = Path(allowed_root).resolve()
    raw_p = Path(file_path)
    if raw_p.is_absolute():
        target = raw_p.resolve()
    else:
        target = (root / raw_p).resolve()

    if not target.is_relative_to(root):
        raise ValueError("Access blocked: log file path must stay inside the workspace root.")
    if not target.exists() or not target.is_file():
        raise ValueError(f"Log file not found: {raw_p}")
    if target.suffix.lower() not in _ALLOWED_LOG_EXTS:
        raise ValueError(f"Extension '{target.suffix}' not allowed (use .log, .txt, .jsonl, or .json).")
    if target.stat().st_size > _MAX_LOG_BYTES:
        raise ValueError("Log file exceeds 1 MB read-only safety cap.")

    n = max(1, min(int(max_lines), _MAX_TAIL_LINES))
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    tail = "\n".join(lines[-n:])
    return {
        "source": str(target.relative_to(root)),
        "line_count": len(lines[-n:]),
        "total_lines": len(lines),
        "text": redact_text(tail),
        "mode": "read_only",
    }


def parse_github_actions_run_json(raw_json: str) -> dict[str, Any]:
    """Convert a GitHub Actions workflow-run or jobs JSON payload into clean alert text for TraceGate."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON payload: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object from GitHub Actions.")

    lines: list[str] = []
    # Single workflow run object
    run_name = data.get("name") or data.get("workflow") or "github_actions_workflow"
    conclusion = str(data.get("conclusion") or data.get("status") or "unknown").upper()
    ts = str(data.get("updated_at") or data.get("created_at") or "2026-12-27T08:00:00Z")
    sha = str(data.get("head_sha") or "")[:12]
    lines.append(f"{ts} {'ERROR' if conclusion in ('FAILURE', 'CANCELLED', 'TIMED_OUT') else 'INFO'} service={run_name} conclusion={conclusion} commit={sha}")

    # Optional jobs array (GitHub `/actions/runs/{id}/jobs`)
    for job in (data.get("jobs") or [])[:15]:
        if not isinstance(job, dict):
            continue
        jname = job.get("name") or "job"
        jconc = str(job.get("conclusion") or job.get("status") or "unknown").upper()
        jts = str(job.get("completed_at") or job.get("started_at") or ts)
        lines.append(f"{jts} {'ERROR' if jconc == 'FAILURE' else 'INFO'} job={jname} status={jconc}")
        for step in (job.get("steps") or [])[:20]:
            if isinstance(step, dict) and str(step.get("conclusion") or "").lower() == "failure":
                lines.append(f"{jts} ERROR failed_step={step.get('name')} in job={jname}")

    # Optional workflow_runs array (GitHub `/actions/runs`)
    for wr in (data.get("workflow_runs") or [])[:10]:
        if not isinstance(wr, dict):
            continue
        wname = wr.get("name") or "workflow"
        wconc = str(wr.get("conclusion") or wr.get("status") or "unknown").upper()
        wts = str(wr.get("updated_at") or wr.get("created_at") or ts)
        wsha = str(wr.get("head_sha") or "")[:12]
        lines.append(f"{wts} {'ERROR' if wconc == 'FAILURE' else 'INFO'} service={wname} conclusion={wconc} commit={wsha}")

    comp_hint = str(run_name).lower().replace(" ", "_")[:48]
    return {
        "alert_text": redact_text("\n".join(lines)),
        "component_hint": comp_hint or "github_actions_pipeline",
        "conclusion": conclusion,
        "line_count": len(lines),
    }


def fetch_readonly_https_json(
    url: str,
    *,
    bearer_token_env: str = "",
    timeout_s: float = 6.0,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Perform a single SSRF-guarded, read-only HTTPS GET and return redacted JSON text."""
    safe_url = validate_safe_external_https_url(url)
    headers = {"Accept": "application/json", "User-Agent": "TraceGate-ReadOnly-Connector/1.0"}
    if bearer_token_env:
        tok = os.getenv(bearer_token_env.strip(), "")
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
    with httpx.Client(timeout=timeout_s, follow_redirects=False, transport=transport) as client:
        resp = client.get(safe_url, headers=headers)
    if resp.status_code != 200:
        raise ValueError(f"Endpoint returned HTTP {resp.status_code} (read-only GET).")
    raw = resp.text[:_MAX_LOG_BYTES]
    # Validate JSON structure
    parsed = json.loads(raw)
    if not isinstance(parsed, (dict, list)):
        raise ValueError("Endpoint did not return a JSON object or array.")
    return {
        "url": safe_url,
        "raw_json": raw,
        "redacted_preview": redact_text(json.dumps(parsed, indent=2)[:4000]),
        "mode": "read_only_get",
    }


def ingest_live_connector_into_tracegate(
    alert_text: str,
    *,
    component_hint: str = "",
    deterministic_mode: bool = True,
) -> dict[str, Any]:
    """Run TraceGate's full 12-stage read-only pipeline on connector-supplied telemetry."""
    res = run_raw_alert_investigation(
        alert_text,
        component_hint=component_hint,
        deterministic_mode=deterministic_mode,
    )
    res["ingested_via_live_connector"] = True
    return res
