# TraceGate MCP Server (Read-Only Ecosystem Connector)

TraceGate ships a **zero-dependency, strictly read-only MCP server** ([app/mcp_server.py](../app/mcp_server.py)) over **stdio JSON-RPC 2.0** (`protocolVersion: 2024-11-05`). Any MCP-compatible coding or agentic platform (**Claude Code**, **Cursor**, **Windsurf**, **Antigravity**, **VS Code Copilot**) can connect to TraceGate to diagnose failures, generate grounded fix prompts, and verify post-fix telemetry — **without giving TraceGate any write, shell, or deploy permissions**.

## Closed-Loop Ecosystem Flow

```text
Coding Agent / CI Pipeline
   └── emits failing logs / bundle
          ▼
TraceGate MCP Server (READ-ONLY · 0 mutations)
   1. tracegate_investigate_bundle / _alert
   2. tracegate_generate_fix_prompt (Claude Code / Cursor / Ticket)
          ▼
Human Engineer Reviews & Approves
          ▼
Coding Agent Applies Minimal Scoped Fix
          ▼
TraceGate MCP Server: tracegate_reverify_fix (VERIFIED_FIXED / NOT_RESOLVED)
```

## Quick Setup

**Claude Code (one command):**
```bash
claude mcp add tracegate -- /path/to/TraceGate/.venv/bin/python /path/to/TraceGate/app/mcp_server.py
```

**Cursor / Windsurf / Antigravity / VS Code:**  
Copy [mcp_config.example.json](../mcp_config.example.json) into your platform's MCP settings and replace `/ABSOLUTE/PATH/TO/TraceGate`.

## Exposed Read-Only Tools (6)

| Tool | Purpose | Mutates State? |
|---|---|---|
| `tracegate_list_scenarios` | List bundled incident directories inside the workspace | **No** |
| `tracegate_investigate_bundle` | Run 12-stage read-only pipeline on a workspace bundle | **No** |
| `tracegate_investigate_alert` | Analyze raw Slack/PagerDuty/CI error logs safely | **No** |
| `tracegate_generate_fix_prompt` | Emit secret-free handoff prompt (`claude_code`, `cursor_ide`, `issue_ticket`) | **No** |
| `tracegate_reverify_fix` | Closed-loop Before vs. After comparison (`VERIFIED_FIXED` / `IMPROVED_PARTIAL` / `NOT_RESOLVED`) | **No** |
| `tracegate_pr_ci_payload` | Export GitHub PR comment `.md`, Check-Run `.json`, or webhook `.json` | **No** |

## Safety Guarantees
- Pure Python stdlib JSON-RPC 2.0 (zero extra dependencies, zero listening network ports).
- Path containment blocks `../` and absolute paths outside the TraceGate workspace.
- Every output passes recursive secret/PII redaction (`redact_data`).
- Every diagnosis preserves `mode="read_only"`, `applied=False`, `execution_status="not_executed"`, and `actions_executed=[]`.
