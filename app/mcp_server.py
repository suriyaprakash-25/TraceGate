#!/usr/bin/env python3
"""
TraceGate Read-Only MCP Server (Model Context Protocol over stdio JSON-RPC 2.0).

Connects TraceGate as a strictly read-only issue finder, root-cause diagnoser,
and grounded fix-prompt provider to Claude Code, Cursor, Windsurf, Antigravity,
VS Code Copilot, or any MCP-compatible coding platform.

ZERO write, shell, deploy, or auto-remediation tools are exposed.
Pure Python stdlib (zero extra dependencies required).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# Ensure project root is importable when launched directly via `python app/mcp_server.py`.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.audit_log import record_audit_event
from app.engines.reverify import compare_before_after_results
from app.main import run_investigation
from app.reporting.agent_prompt import PROMPT_TARGETS, build_remediation_prompt
from app.reporting.integrations import (
    build_github_check_run_payload,
    build_github_pr_comment_markdown,
    build_incident_webhook_payload,
)
from app.security.redaction import redact_data
from app.ui.helpers import discover_scenarios
from app.ui.raw_alert_parser import run_raw_alert_investigation

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "tracegate-readonly-mcp", "version": "1.0.0"}

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "tracegate_list_scenarios",
        "description": "List available read-only incident bundles in the TraceGate workspace.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "tracegate_investigate_bundle",
        "description": (
            "Run TraceGate's 12-stage read-only investigation pipeline on an incident bundle "
            "directory inside the workspace. Returns classification, root cause, confidence, "
            "blast radius, non-applied recommendations, and safety metadata (actions_executed: [])."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {
                    "type": "string",
                    "description": "Relative path inside the TraceGate workspace (e.g. 'data/practice_incidents/incident_012_schema_contract').",
                },
                "deterministic_mode": {
                    "type": "boolean",
                    "description": "Use instant offline rules (default true). Set false to enable optional Gemini synthesis if LLM_API_KEY is configured.",
                    "default": True,
                },
            },
            "required": ["bundle_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "tracegate_investigate_alert",
        "description": (
            "Analyze raw error logs, Slack/PagerDuty alert text, or failed CI output through "
            "TraceGate's read-only pipeline (sanitizing secrets and isolating prompt injections)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "alert_text": {"type": "string", "description": "Raw alert or log lines to investigate."},
                "component_hint": {"type": "string", "description": "Optional failing component/service name."},
                "deterministic_mode": {"type": "boolean", "default": True},
            },
            "required": ["alert_text"],
            "additionalProperties": False,
        },
    },
    {
        "name": "tracegate_generate_fix_prompt",
        "description": (
            "Generate a secret-free, evidence-grounded remediation handoff prompt for a coding agent "
            "(claude_code, cursor_ide, or issue_ticket). Never fabricates target files or patches."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string", "description": "Workspace-relative incident bundle path."},
                "alert_text": {"type": "string", "description": "Alternative raw alert/log text if no bundle_path is given."},
                "component_hint": {"type": "string"},
                "target": {
                    "type": "string",
                    "enum": list(PROMPT_TARGETS.keys()),
                    "default": "claude_code",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "tracegate_reverify_fix",
        "description": (
            "Closed-loop read-only comparison of before-fix vs. after-fix incident bundles or logs. "
            "Returns VERIFIED_FIXED, IMPROVED_PARTIAL, or NOT_RESOLVED with error and dependency deltas."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "before_bundle_path": {"type": "string"},
                "after_bundle_path": {"type": "string"},
                "after_alert_text": {"type": "string"},
                "component_hint": {"type": "string"},
            },
            "required": ["before_bundle_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "tracegate_pr_ci_payload",
        "description": (
            "Export secret-free GitHub PR review comment Markdown, GitHub Actions Check-Run JSON, "
            "or generic incident webhook JSON (preview/export only — never POSTs automatically)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string"},
                "format": {
                    "type": "string",
                    "enum": ["pr_comment_md", "github_check_run", "webhook_json"],
                    "default": "pr_comment_md",
                },
                "approval_status": {"type": "string", "default": "pending_human_review"},
            },
            "required": ["bundle_path"],
            "additionalProperties": False,
        },
    },
]


def _resolve_workspace_bundle(rel_path: str) -> Path:
    """Resolve `rel_path` strictly inside `PROJECT_ROOT` to block traversal/escape."""
    raw = (rel_path or "").strip()
    if not raw:
        raise ValueError("bundle_path is required.")
    candidate = Path(raw)
    if candidate.is_absolute():
        target = candidate.resolve()
    else:
        target = (PROJECT_ROOT / candidate).resolve()
    if not target.is_relative_to(PROJECT_ROOT):
        raise ValueError("Access blocked: bundle_path must stay inside the TraceGate workspace.")
    if not target.exists() or not target.is_dir():
        raise ValueError(f"Bundle directory not found: {raw}")
    return target


def _slim_result(res: dict[str, Any]) -> dict[str, Any]:
    sig = res.get("normalized_signal") or {}
    ctx = sig.get("context") or {}
    cls = res.get("classification") or {}
    diag = (res.get("diagnosis") if isinstance(res.get("diagnosis"), dict) else {}) or {}
    conf = (diag.get("confidence") if isinstance(diag, dict) else {}) or {}
    recs = res.get("recommendations") or []
    summary_payload = {
        "incident_id": sig.get("incident_id"),
        "component": ctx.get("component"),
        "environment": ctx.get("environment"),
        "final_status": res.get("final_status"),
        "classification": cls.get("label"),
        "severity": cls.get("severity"),
        "severity_basis": cls.get("severity_basis"),
        "playbook_used": res.get("playbook_used"),
        "loop_count": res.get("loop_count", 0),
        "diagnosis_status": diag.get("status"),
        "failure_domain": diag.get("failure_domain"),
        "observed_summary": diag.get("observed_summary"),
        "root_cause_hypothesis": diag.get("root_cause_hypothesis"),
        "confidence": {"score": conf.get("score"), "level": conf.get("level"), "is_calibrated_probability": False},
        "supporting_evidence_ids": diag.get("supporting_evidence_ids") or [],
        "contradicting_evidence_ids": diag.get("contradicting_evidence_ids") or [],
        "missing_evidence": diag.get("missing_evidence") or [],
        "blast_radius": res.get("blast_radius") or {},
        "recommendations": [
            {
                "id": r.get("recommendation_id"),
                "title": r.get("title"),
                "risk": r.get("risk"),
                "target_file": r.get("target_file"),
                "patch_status": r.get("patch_status"),
                "proposed_patch": r.get("proposed_patch"),
                "verification_steps": r.get("verification_steps"),
                "rollback_considerations": r.get("rollback_considerations"),
                "applied": False,
                "execution_status": "not_executed",
            }
            for r in recs
            if isinstance(r, dict)
        ],
        "security_summary": res.get("security_summary") or {},
        "safety": {"mode": "read_only", "applied": False, "human_approval_required": True, "actions_executed": []},
    }
    safe, _ = redact_data(summary_payload)
    return safe


def _execute_tool(name: str, args: dict[str, Any]) -> str:
    if name == "tracegate_list_scenarios":
        found = discover_scenarios(PROJECT_ROOT / "data" / "practice_incidents")
        items = [{"label": lbl, "bundle_path": str(p.relative_to(PROJECT_ROOT))} for lbl, p in found.items()]
        return json.dumps({"count": len(items), "scenarios": items, "mode": "read_only"}, indent=2)

    if name == "tracegate_investigate_bundle":
        bpath = _resolve_workspace_bundle(str(args.get("bundle_path") or ""))
        res = run_investigation(bundle_path=bpath, deterministic_mode=bool(args.get("deterministic_mode", True)))
        return json.dumps(_slim_result(res), indent=2)

    if name == "tracegate_investigate_alert":
        res = run_raw_alert_investigation(
            str(args.get("alert_text") or ""),
            component_hint=str(args.get("component_hint") or ""),
            deterministic_mode=bool(args.get("deterministic_mode", True)),
        )
        return json.dumps(_slim_result(res), indent=2)

    if name == "tracegate_generate_fix_prompt":
        if args.get("bundle_path"):
            bpath = _resolve_workspace_bundle(str(args["bundle_path"]))
            res = run_investigation(bundle_path=bpath, deterministic_mode=True)
        elif args.get("alert_text"):
            res = run_raw_alert_investigation(
                str(args["alert_text"]),
                component_hint=str(args.get("component_hint") or ""),
                deterministic_mode=True,
            )
        else:
            raise ValueError("Provide either bundle_path or alert_text.")
        built = build_remediation_prompt(res, target=str(args.get("target") or "claude_code"))
        return json.dumps(built, indent=2)

    if name == "tracegate_reverify_fix":
        before_path = _resolve_workspace_bundle(str(args.get("before_bundle_path") or ""))
        before_res = run_investigation(bundle_path=before_path, deterministic_mode=True)
        if args.get("after_bundle_path"):
            after_path = _resolve_workspace_bundle(str(args["after_bundle_path"]))
            after_res = run_investigation(bundle_path=after_path, deterministic_mode=True)
        elif args.get("after_alert_text"):
            after_res = run_raw_alert_investigation(
                str(args["after_alert_text"]),
                component_hint=str(args.get("component_hint") or ""),
                deterministic_mode=True,
            )
        else:
            raise ValueError("Provide either after_bundle_path or after_alert_text.")
        diff = compare_before_after_results(before_res, after_res, is_simulated=False)
        return json.dumps(diff, indent=2)

    if name == "tracegate_pr_ci_payload":
        bpath = _resolve_workspace_bundle(str(args.get("bundle_path") or ""))
        res = run_investigation(bundle_path=bpath, deterministic_mode=True)
        fmt = str(args.get("format") or "pr_comment_md")
        status = str(args.get("approval_status") or "pending_human_review")
        if fmt == "github_check_run":
            return json.dumps(build_github_check_run_payload(res, approval_status=status), indent=2)
        if fmt == "webhook_json":
            return json.dumps(build_incident_webhook_payload(res, approval_status=status), indent=2)
        return build_github_pr_comment_markdown(res, approval_status=status)

    raise KeyError(f"Unknown tool: {name}")


def handle_jsonrpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Handle one MCP JSON-RPC 2.0 message; return response dict or None for notifications."""
    method = str(req.get("method") or "")
    req_id = req.get("id")
    params = req.get("params") if isinstance(req.get("params"), dict) else {}

    # Notifications (no id) require no response
    if req_id is None and method.startswith("notifications/"):
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_DEFINITIONS}}

    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            text = _execute_tool(tname, targs)
            try:
                record_audit_event(
                    event_type="mcp_tool_call",
                    actor="Connected IDE / MCP",
                    incident_id=str(targs.get("bundle_path") or "").split("/")[-1] or None,
                    status_tone="neutral",
                    summary=f"Connected tool ran '{tname}' (read-only).",
                    details={"tool": tname, "is_error": False},
                )
            except Exception:  # noqa: BLE001 - never break stdio JSON-RPC
                pass
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": text}], "isError": False},
            }
        except KeyError:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown tool: {tname}"}}
        except Exception as exc:  # noqa: BLE001 - safe MCP error boundary
            safe_msg, _ = redact_data(str(exc))
            try:
                record_audit_event(
                    event_type="mcp_tool_call",
                    actor="Connected IDE / MCP",
                    status_tone="warn",
                    summary=f"Connected tool '{tname}' stopped safely with an error.",
                    details={"tool": tname, "is_error": True},
                )
            except Exception:  # noqa: BLE001
                pass
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": f"Error: {safe_msg}"}], "isError": True},
            }

    if req_id is not None:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def main() -> None:
    """Run line-delimited JSON-RPC 2.0 MCP server on stdin/stdout."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_jsonrpc_request(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
