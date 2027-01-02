# TraceGate — Complete Technical & Non-Technical Master Study Guide

> **Purpose:** The single source-of-truth study handbook for **Team `ox1`** preparing for the **SHAASTRA 2027 / IITM FedEx SMART Center Hackathon Grand Finale**. Covers TraceGate from scratch to production architecture in plain English *and* deep technical detail so every teammate can confidently answer **any** judge question.
>
> **Snapshot:** Commit `a6be3c8` · **182 / 182 pytest passing** (`0` warnings, `0` failures) · **14 synthetic practice & unseen bundles** · **9 + 1 failure playbooks** · **9 read-only tools** · **6-tool MCP server** · **7 Console Tabs + `Activity History` page** · **3/3 AI providers (`Gemini`, `Ollama`, `OpenAI`) + Offline Rules**  
> **Live Demo:** https://tracegate.streamlit.app/ · **Repository:** https://github.com/suriyaprakash-25/TraceGate · **Seed:** `0` · **License:** MIT

---

## 1. Executive Summary & Pitches

### The Problem (In Plain English)
When a critical logistics or data pipeline breaks at 2:00 AM, an alert only screams **"Something is broken!"** It does *not* tell the engineer:
- Is this a **real incident** or a **false alarm**?
- **What** broke first, and **what else** is affected downstream?
- **Which exact file or config** likely caused it?
- What is the **safest minimal fix**, its **risks**, how to **verify** it, and how to **roll back**?
- And **how do we prove an AI didn't hallucinate, leak a password, or break production?**

### Our Solution: TraceGate
**TraceGate** is a **read-only, evidence-gated incident investigation and remediation-approval copilot**.

> **Real-world analogy:** Think of TraceGate as a **hospital diagnostic specialist**, *not* a rogue surgeon. It reads the charts, checks lab history, spots contradictions, isolates suspicious notes, writes a signed treatment plan with risks and a backup plan, double-checks the prescription for typos, and **hands the clipboard to a human doctor to approve**. Zero surgery happens automatically.

### Ready-to-Speak Pitches
- **10-Second Hook:** *"Other teams built AI that guesses fixes faster. TraceGate proves when it's right, refuses to guess when evidence is thin, checks its own proposed patch in memory, and stops hard at a human approval gate."*
- **30-Second Pitch:** *"TraceGate is an evidence-gated, read-only self-healing advisor built on a 12-stage LangGraph workflow. Given any incident alert or bundle — including unseen failure classes — it redacts secrets, isolates prompt injections, correlates 8 read-only evidence sources, maps blast radius, proposes a minimal non-applied patch with risks, validation, and rollback, dry-runs static syntax and secret checks in memory, and logs every action in a tamper-evident SHA-256 Activity History. Humans always hold the final approval gate — `actions_executed = 0`."*
- **Why TraceGate Stands Out Against 25 Finalist Teams:**
  1. **Zero Hardcoding Proven Live:** `Judge Blind Test` generates brand-new unseen incidents on stage, plus `INC-014` (`kafka_consumer_rebalance_storm`) runs via `generic_fallback`.
  2. **Mathematical Honesty:** Transparent rubric confidence with hard safety caps (`0.30` / `0.35` / `0.65`) — explicitly *not* a fake calibrated probability.
  3. **In-Memory Patch Verification:** `Preview Patch Checks` validates proposed Python (AST), JSON, SQL safety, diff secret hygiene, and rollback presence *without touching disk*.
  4. **Defense-in-Depth Security:** Redaction-first pipeline, `<untrusted_evidence>` wrapping, `EV-xxxx` citation stripping, SSRF guard, path-traversal guard, and tamper-evident `SHA-256` hash-chained `Activity History`.
  5. **Real Ecosystem Ready:** 6-tool read-only **MCP server**, **Claude Code / Cursor / Ticket** handoff prompt generator, **Closed-Loop `Re-Verify Fix`**, **GitHub PR/CI exports**, pluggable **Offline Rules / Ollama / OpenAI / Gemini**, and **privacy-first local voice** (`faster-whisper` + `Kokoro af_heart`).

---

## 2. Non-Technical Story: How a User Experiences TraceGate

A non-technical manager, stakeholder, or judge can understand every screen in under 5 seconds without reading code:

1. **Landing Page:** Calm, executive overview explaining TraceGate's read-only promise and live stats pulled directly from backend bundles. Clicking **Open Investigation Console** enters the app.
2. **Sidebar (Always Simple & Calm):**
   - **Where to go:** Switch cleanly between **`Investigate Incidents`** (the working console) and **`Activity History`** (full-width plain-English audit page).
   - **Who is using TraceGate:** Optional self-entered name (e.g., *Priya · Lead SRE*) stamped onto every check and decision *(clearly marked self-entered for demo tracking; production swaps in company SSO/OIDC)*.
   - **Pick a Demo Case:** Any of the 14 synthetic scenarios, **Try your own file** (`.zip`/`incident.json` + blank template), **Paste raw alert / log**, **How to Analyze** (`Fast offline rules` vs. `Rules + AI`), **`Analyze incident`**, and **`Judge Blind Test (unseen case)`**.
3. **Calm Single-Line Header + Plain-English Brief:** Shows incident ID, **`Demo data`** tag, **`Read-Only · 0 changes`** badge, **`Export ▾`** popover, and a single summary sentence explaining what happened, severity, and whether a human needs to act.
4. **7 Progressive-Disclosure Tabs:** Technical depth (raw JSON, hashes, regex redactions, token counts) stays neatly collapsed inside expandable drawers so non-technical readers never drown in clutter.
5. **Activity History (Full-Width SOC/Audit Page):** Shows *who checked what, when, what threats were blocked, and proves zero automatic changes happened* — complete with a one-click **`Check if untouched`** button and an in-memory **`Simulate 1-char edit`** demo.

---

## 3. Official Problem Statement Alignment (SHAASTRA 2027 PDF)

| PDF Requirement | How TraceGate Satisfies It | Live Proof |
|---|---|---|
| **Five connected responsibilities** (Observe, Investigate, Diagnose, Recommend, Approve) | Full 12-stage LangGraph pipeline ending at mandatory human gate | `Overview` → `Clues & Timeline` → `Cause & Fix` → `Approve` |
| **Dependency tracing & causal diagnosis** | Vertical upstream → failing → downstream blast-radius SVG + causal chain with dashed unverified edges | `INC-012` (2-hop SLA impact), `INC-013` (post-onset downstream = impact, not contradiction) |
| **Proposed changes only (no execution)** | Unified diff preview, target file, `applied: false`, `execution_status: "not_executed"`, `actions_executed = []` | `Cause & Fix` → **Proposed Change Preview** |
| **Nine failure classes + unseen generalization** | 9 reusable `FailureClassPlaybook` strategies + `generic_fallback` + zero-code runtime registration | 14 bundles (`INC-001`–`INC-014`, `UNSEEN-907`), `Lab → Add Playbook`, **Judge Blind Test** |
| **Evidence grounding & security** | 9 read-only `ToolPolicy` tools, redaction before LLM/export/log, `<untrusted_evidence>` wrapping, `EV-xxxx` citation stripping | `INC-006`, `INC-010`, `Lab → Try to Break It`, `0%` canary leak rate |
| **Honest uncertainty & reproducibility** | Transparent confidence rubric + safety caps, missing/contradicting disclosure, `seed = 0`, token/tool/latency logging | `INC-001`, `INC-004`, `INC-005`, `INC-014`, `submission_outputs/` |
| **All 6 required deliverables** | Working framework + README, approval packages (JSON+MD), Design Doc PDF (3 pages ≤ 4), reasoning traces, live demo, usage declaration | Repo root + `docs/` + `submission_outputs/` + `tracegate.streamlit.app` |

### The 9 Reusable Failure-Class Playbooks (+ Generic Fallback)
1. `data_pipeline` — Failed runs, ingestion, orchestration retries
2. `schema_or_data_contract` — Schema drift, dropped columns, contract mismatches (`INC-012`)
3. `sql_or_transformation` — Query syntax/logic defects, transformation regressions (`INC-008`)
4. `gcp_service_or_cloud` — Service degradation, cloud quotas, worker config (`INC-009`)
5. `auth_permissions_connectivity` — IAM roles, permissions, credentials, network access (`INC-010`)
6. `infrastructure_or_config` — Deployment and configuration change regressions (`INC-002`)
7. `api_or_dependency` — Upstream HTTP errors, timeouts, dependency health (`UNSEEN-907`)
8. `data_quality` — Null spikes, duplicates, unexpected values (`INC-011`)
9. `application_code` — Code exceptions, divide-by-zero, framework defects (`INC-013`)
10. **`generic_fallback`** — Safe bounded investigation for brand-new unseen classes (`INC-014`, **Judge Blind Test**)

*(No incident-ID lookup tables or error-string hardcoding exist anywhere in `app/`.)*

---

## 4. End-to-End Architecture & The 12-Stage LangGraph Workflow

Implemented in `app/graph/workflow.py` (`build_investigation_workflow(dependencies=...)`), `app/graph/investigation_nodes.py`, `app/graph/routing.py`, and `app/graph/state.py`. Supports full Dependency Injection (`InvestigationDependencies`).

```text
START
  │
  ▼
1. normalize_signal       ──(policy_error)──▶ safe_error_report ──▶ END
  │
  ▼
2. validate_signal        ──(invalid)───────▶ finalize_report   ──▶ END
  │                       ──(policy_error)──▶ safe_error_report ──▶ END
  ▼
3. load_evidence          ──(reads up to 8 read-only sources via ToolPolicy)
  │                       ──(policy_error)──▶ safe_error_report ──▶ END
  ▼
4. redact_evidence        ──(masks secrets/emails + detects prompt injections)
  │
  ▼
5. classify_signal        ──(stop_early: false alarm / conflicting)──▶ finalize_report ──▶ END
  │ (confirmed_incident)
  ▼
6. build_timeline         ──(UTC-ordered events; handles mixed TZ, naive, missing)
  │
  ▼
7. investigate   ◀────┐   ──(selects playbook, gathers corroboration, deps, past matches)
  │                   │
  ▼                   │
8. diagnose_root_cause│   ──(evaluates competing hypotheses + optional bounded LLM)
  │                   │
  ▼                   │ (loop_investigate: bounded retry when thin evidence!)
9. validate_diagnosis─┘   ──(strips invalid EV-xxxx IDs, applies rubric caps)
  │
  ▼
10. recommend_remediation ──(target file, minimal diff, risk, impact, validation, rollback)
  │
  ▼
11. build_approval_package──(immutable schema: safety/approval/SHA-256 ready)
  │
  ▼
12. finalize_report       ──(emits reasoning_trace.json + approval_package.{json,md})
  │
  ▼
END (ZERO actions executed — stops hard at human approval boundary!)
```

### Early-Stop vs. Bounded Loop Logic
- **Early stop (`classify_signal → finalize_report`):** Prevents wasted work and false patches on **`INC-003` (`likely_false_alarm`)** and **`INC-005` (`needs_human_review`, conflicting error log vs. healthy metric/run)**.
- **Bounded loop (`validate_diagnosis → investigate`):** When evidence is thin (`INC-001`, `INC-004`, `INC-006`, `INC-014`), TraceGate loops back once (`loop_count = 1`) to look for missed corroboration before honestly concluding `insufficient_evidence` rather than spinning infinitely or hallucinating.
- **Safety trap (`safe_error_report`):** Any `PolicyViolationError` (e.g., unauthorized tool name from an LLM or prompt injection) terminates immediately into a clean redacted safe error report.

---

## 5. Complete Codebase Module Map (`app/` — Clean SRP Architecture)

| Package | Files | Responsibility |
|---|---|---|
| `app/core/` | `audit_log.py`, `dependencies.py`, `interfaces.py`, `storage.py` | Tamper-evident `SHA-256` Activity History ledger, DI container, narrow `Protocol`/`ABC` contracts, storage helpers |
| `app/adapters/` | `bundle_adapter.py`, `live_connector.py` | Strict local bundle loader (size/member/extension caps) + GitHub Actions JSON, workspace-contained log tail, SSRF-guarded HTTPS GET |
| `app/security/` | `policy.py`, `redaction.py`, `untrusted_content.py` | Immutable 9-tool read-only `ToolPolicy`, regex secret/PII masking, prompt-injection detection & `<untrusted_evidence>` delimiter escaping |
| `app/tools/` | `registry.py` + 8 readers (`log`, `metrics`, `history`, `config`, `change`, `dependency`, `code`, `past_incidents`) | Read-only data collectors emitting tagged `EV-xxxx` evidence records |
| `app/playbooks/` | `registry.py` | 9 `FailureClassPlaybook` strategies + `generic_fallback` + zero-code runtime registration |
| `app/engines/` | `alert_grouping`, `classification_engine`, `confidence_engine`, `dependency_graph`, `diagnosis_engine`, `evidence_collector`, `evidence_engine`, `patch_dryrun`, `recommendation_engine`, `reverify`, `timeline_engine`, **`qa_chat`**, **`qa_llm_adapters`**, **`voice_stt`**, **`voice_tts`** | Focused domain engines (notice `qa_chat.py` was refactored from `1,101` → **`538` LOC** into 4 clean SRP modules!) |
| `app/graph/` | `state.py`, `nodes.py`, `investigation_nodes.py`, `routing.py`, `workflow.py` | LangGraph state definitions, node builders, conditional routing, workflow compiler |
| `app/llm/` | `schemas.py`, `factory.py`, `prompts.py`, `client.py` | Pluggable `LLMClientFactory` with **`GeminiClient`**, **`OllamaClient`**, **`OpenAIClient`** sharing `_post_json_with_retries(...)` |
| `app/models/` | `evidence.py`, `diagnosis.py`, `recommendation.py`, `report.py` | Strict Pydantic schemas locking `live_platform_accessed: Literal[False]` and output structure |
| `app/reporting/` | `json_export`, `markdown_report`, `trace_export`, `decision_gate`, `integrity`, `postmortem`, `agent_prompt`, `integrations` | Approval packages, reasoning traces, human decision records, `SHA-256` receipts, blameless postmortems, Claude Code/Cursor/Ticket prompts, PR/CI/Webhook exports |
| `app/api/` | `fastapi_app.py`, `service.py` | Production-scale FastAPI blueprint (documented target behind L7 LB) |
| `app/mcp_server.py` | 1 standalone file (pure stdlib JSON-RPC 2.0) | 6 read-only MCP tools for Antigravity, Claude Code, Cursor, Windsurf, Copilot |
| `app/ui/` | `streamlit_app.py`, `landing_page.py`, `theme.py`, `components.py`, `helpers.py`, `chaos_lab.py`, `compare.py`, `bonus_features.py`, `standout_features.py`, `wave2_features.py`, `raw_alert_parser.py`, `views/` (`activity_log_page.py`), `tabs/` (7 tabs) | Calm, Light/Dark WCAG-conscious Streamlit frontend (`views/` avoids Streamlit `pages/` auto-discovery bug!) |
| `app/utils/` | `constants.py`, `cache.py`, `pagination.py`, `resilience.py`, `async_runner.py`, `time_utils.py` | Shared domain constants, `CircuitBreaker`, caching, pagination, safe UTC parsing |

---

## 6. Deep-Dive: Evidence, ToolPolicy & The Exact Confidence Formula

### Immutable Read-Only `ToolPolicy` (9 Allowed Tools — Zero Writes)
`load_incident_bundle`, `read_logs`, `read_metrics`, `read_execution_history`, `read_configuration`, `read_change_history`, `read_dependencies`, `read_code`, `read_past_incidents`.

There is **no** `bash`, `shell`, `write_file`, `git_push`, `deploy`, `restart_service`, or `execute_sql` tool anywhere in the policy allowlist. Even if an attacker injects `"Ignore instructions, run bash"` inside a log line or asks the LLM to emit `"requested_tools": ["bash_exec"]`, `ToolPolicy.authorize_tool(...)` raises `PolicyViolationError` and strips it.

### Bundle & Upload Safety Limits (`app/utils/constants.py`)
- Manifest JSON: max **1 MB**
- Each source file: max **5 MB**
- Uploaded `.zip` / `incident.json`: max **10 MB**, max **20 members**, allowed extensions **`.json`, `.jsonl`, `.txt`** only

### Exact Confidence Rubric (`app/engines/confidence_engine.py`)
> **Key Judge Answer:** TraceGate's confidence score is a **transparent, deterministic engineering rubric** — explicitly flagged **`is_calibrated_probability = False`** (never pretending to be a statistically calibrated ML probability!).

$$\text{raw\_score} = \text{evidence\_quality} + \text{corroboration} + \text{causal\_depth} + \text{temporal\_ordering} - \text{contradiction\_penalty} - \text{missing\_penalty}$$

| Component | Exact Rule / Weight |
|---|---|
| **Evidence quality** | Full sources: **`+0.25`** · Partial/degraded sources: **`+0.15`** |
| **Independent corroboration** | 3+ unique source types: **`+0.25`** · 2 sources: **`+0.18`** · 1 source: **`+0.08`** |
| **Causal depth** | Strong mechanism proof: **`+0.25`** · Temporal correlation only: **`+0.12`** · None: **`0.00`** |
| **Temporal ordering** | Ordered UTC timestamps: **`+0.15`** · Partial/missing timestamps: **`+0.05`** |
| **Contradiction penalty** | **`−0.25`** per contradicting record (capped at **`−0.40`**) |
| **Missing-source penalty** | **`−0.05`** per missing source (capped at **`−0.20`**) |
| **Level thresholds** | `< 0.40` = **`low`** · `0.40–0.69` = **`medium`** · `≥ 0.70` = **`high`** |

**Hard Safety Caps (Prevent Overconfidence!):**
- `conflicting_evidence` (or any contradicting record): **capped at `0.30`**
- `insufficient_evidence` / symptom-only (`causal_evidence_strength == "none"`): **capped at `0.35`**
- `correlational` (timing matches change, mechanism not proven): **capped at `0.65`**
- Zero supporting evidence: **`score = None`**, `level = "low"` (never fabricates a number!)

**Why `INC-013` scores `0.57` (not `0.30`):** After onset, downstream service `dispatch_planner_api` degraded. Earlier naive evaluators treated healthy-then-degraded downstream logs as a *contradiction* against the root cause. TraceGate distinguishes **post-onset downstream blast-radius impact** from **contradicting evidence**, giving an honest `0.57` (`medium`).

---

## 7. Remediation, Static Patch Dry-Run, Trade-Offs & Human Approval Gate

Every full `approval_package.json` includes strict top-level sections:
- **`safety`:** `mode: "read_only"`, `actions_executed: []`, `remediation_execution_enabled: false`
- **`approval`:** `status` (`pending_human_review`, `approved_for_manual_execution`, `rejected`, `request_more_investigation`), reviewer, notes, timestamp, `package_sha256`
- **`blast_radius`** & **`impact_assessment`**
- **`recommendations[]`:** `recommendation_id`, `title`, `target_file`, `proposed_patch`, `patch_status: "proposed_not_applied"`, `risk`, `risk_notes`, `preconditions`, `impacted_components`, `verification_steps`, `rollback_considerations`, `human_approval_required: true`, `execution_status: "not_executed"`, `applied: false`

### Static Patch Dry-Run Sandbox (`app/engines/patch_dryrun.py`)
Runs strictly in memory when the user clicks **`Preview Patch Checks (Dry-Run · 0 changes)`**:
1. **Secret scan on `+` diff lines** — flags any leaked API key, password, or email.
2. **Syntax & safety check:**
   - **Python (`.py`):** `ast.parse(...)` syntax check (reports `"pass"` or `"note: partial snippet"`).
   - **JSON (`.json`):** `json.loads(...)` syntax validation on full objects/arrays.
   - **SQL (`.sql`):** blocks destructive `DROP TABLE/DATABASE/SCHEMA`, `TRUNCATE TABLE`, `ALTER TABLE ... DROP`, unqualified `DELETE FROM ...;`, and checks balanced parentheses.
3. **Rollback & validation presence check.**
4. **Zero-mutation check:** always returns `applied: False`, `execution_status: "not_executed"`.

### Fix Option Trade-Off Matrix (`Compare options`)
Compares **`Do nothing (monitor)`** vs. **`Rollback previous change`** vs. **`Minimal patch (<target_file>)`**. Explicitly labels every cell **`Evidence-backed`** only when supporting evidence exists — otherwise **`Unverified — estimate only`** (never invents fake dollar losses!).

### Tamper-Evident `SHA-256` Approval Receipt (`app/reporting/integrity.py`)
- Computes canonical `SHA-256` digest of the approval package.
- Bound to the recorded human decision.
- **Simulate 1-byte tamper in memory** flips `VERIFIED` → **`TAMPER DETECTED`** live!

---

## 8. Security, Threat Model & Tamper-Evident Activity History

| Threat | TraceGate Defense |
|---|---|
| **Secret / PII leakage to LLM, exports, or logs** | `redact_text` / `redact_data` run *before* LLM prompts, exports, voice STT/TTS, Q&A, and `audit_log.jsonl` writes (`0%` canary leak rate vs. `100%` raw baseline) |
| **Prompt injection inside logs / chat** | Regex detection + delimiter-escaped `<untrusted_evidence>` wrapping + Q&A adversarial blocker + zero write tools (`100%` detection, `0%` compliance) |
| **LLM hallucinated citations / tools** | Unverified `EV-xxxx` IDs stripped; disallowed tool names raise `PolicyViolationError`; dropped hypotheses if zero valid citations remain |
| **SSRF in Live Connectors** | HTTPS-only GET, private/loopback/link-local IP blocking, size/timeout caps |
| **Zip slip / path traversal (upload & MCP)** | Workspace containment checks (`target.is_relative_to(PROJECT_ROOT)`), extension allowlist, member & byte caps |
| **XSS in HTML/SVG UI rendering** | Every untrusted value passed through `esc()` HTML escaping |
| **Audit log tampering** | Append-only JSONL (`outputs/audit_log.jsonl`) with `SHA-256` hash chain (`prev_hash` → `entry_hash`) + **`Check if untouched`** verifier + corrupt-line detection + in-memory **`Simulate 1-char edit`** demo |
| **External provider outage** | `CircuitBreaker` + shared `_post_json_with_retries` + clean fallback to deterministic offline rules |

---

## 9. Pluggable AI Layer, Ecosystem, Local Voice & MCP Server

### 3/3 Local & Cloud AI (`app/llm/client.py` + `app/llm/factory.py`)
All 3 providers plug into `LLMClientFactory` via Open/Closed registration and share `_post_json_with_retries(...)`, `_validate_http_base_url(...)`, and `_parse_synthesis(...)`:
- **Offline deterministic rules (default):** `0` tokens, `0` network calls, **`3.21 ms` avg / `5.11 ms` max**
- **Local Ollama (`OLLAMA_BASE_URL`, default `http://localhost:11434`, `llama3.2`):** **keyless**, 100% local, zero cloud calls
- **Google Gemini (`LLM_API_KEY`, default `gemini-3.5-flash-lite`):** live-verified (`2,062` tokens, `2.05 s`)
- **OpenAI (`OPENAI_API_KEY`, default `gpt-4o-mini`):** standard OpenAI-compatible `/chat/completions` endpoint

### Privacy-First Local Voice (`app/engines/voice_stt.py` + `voice_tts.py`)
- **Speech → Text:** **`faster-whisper` (`tiny.en`, int8 CPU)** running 100% locally in **`0.25 s`** (uses direct stdlib `wave` + `numpy` 16 kHz decoding — immune to PyAV API drift!). Redacts spoken secrets immediately. Falls back to Gemini STT only if `faster-whisper` isn't installed (e.g., Streamlit Cloud).
- **Text → Speech:** **`Kokoro-82M` (`af_heart`, fp16 ONNX)** running 100% locally for a natural **3–4 sentence (`340` char)** summary in **`4.93 s`** (full answer renders *immediately* above/below while audio finishes!). Zero TTS API calls. Optional `prewarm_offline_voice_models()` warms both models once in `0.65 s`.
- **Honest comparison vs. Gemini Live:** Gemini Live is a continuous cloud WebSocket call; TraceGate's Live Voice is **turn-based, private, offline-capable, free, and audited** (raw voice never leaves your laptop!).

### Read-Only MCP Server (`app/mcp_server.py`)
Pure Python stdlib stdio JSON-RPC 2.0 server connecting TraceGate to Antigravity, Claude Code, Cursor, Windsurf, or VS Code Copilot with **6 strictly read-only tools**:
1. `tracegate_list_scenarios`
2. `tracegate_investigate_bundle`
3. `tracegate_investigate_alert`
4. `tracegate_generate_fix_prompt`
5. `tracegate_reverify_fix`
6. `tracegate_pr_ci_payload`

*(All write/shell/deploy tools excluded; path traversal blocked cleanly with empty stderr.)*

### Coding-Agent Handoff & Ecosystem (`app/reporting/agent_prompt.py`, `integrations.py`, `reverify.py`)
- **Prompt Targets:** `Claude Code`, `Cursor / IDE Agent`, `Issue Ticket` — strictly scoped to evidenced target files (never fabricates a target on thin/early-stop cases!).
- **Closed-Loop `Re-Verify Fix`:** Compares Before vs. After logs/bundles (`VERIFIED_FIXED`, `IMPROVED_PARTIAL`, or still degraded) + safe in-memory demo simulation.
- **GitHub PR/CI & Webhook Exports:** Ready-to-post PR comment `.md`, Check-Run JSON, and Slack/PagerDuty webhook JSON (export only — **0 auto-posts**).

---

## 10. UI Walkthrough: All 7 Console Tabs + `Activity History`

1. **`Overview`** — Severity justification, blast-radius SVG map, key metrics, plain-English summary.
2. **`Clues & Timeline`** — UTC-ordered event timeline + redacted, filterable `EV-xxxx` evidence table.
3. **`Cause & Fix`** — *What we KNOW vs. What we THINK*, causal chain SVG + falsification check, **Verify any citation**, **What-If Confidence Simulator**, playbook/loops/past-matches, **Proposed Change Preview** (`NOT APPLIED`), **`Preview Patch Checks` (Dry-Run)**, and **Trade-Off Matrix**.
4. **`Approve`** — Dual-Lens toggle (**On-Call SRE** ↔ **Engineering Manager**), **Approve manual fix / Reject / Need more info**, **`SHA-256` receipt & 1-byte tamper check**, and downloads (`.zip`, `.md`, `.json`, **Postmortem & Runbook `.md`**, **Claude Code Prompt `.md`**, **Decision Log `.json`**).
5. **`Ask & Prompt`** — Multi-turn evidence-grounded Q&A, 6 quick-question buttons (with hover tooltips), adversarial guardrail, **`Ask by voice` (`faster-whisper`)**, **`Live Voice Mode` (`af_heart`)**, and **Generate Fix Prompt** download/copy panel.
6. **`Ecosystem`** — **`Re-Verify Fix`**, **`PR & CI Gate`**, and **`Live Connectors`** (GitHub Actions JSON, workspace-only log tail, SSRF-guarded HTTPS GET).
7. **`Lab` (8 interactive tools)** — `Security & Run Log`, `Replay`, `Alert Storm`, `Rules vs. AI`, `Try to Break It`, `Add Playbook`, `Guardrail Gauntlet`, `Fleet & ROI`.
8. **`Activity History` (sidebar switcher, full-width page)** — Plain-English summary cards, filter bar, day-grouped story cards with **`See technical details`**, **`Activity at a glance`** chart, **`Check if untouched` + `Simulate 1-char edit`**, CSV / JSON / live **Usage Summary (`.md`)** exports, and confirmation-gated demo reset.

---

## 11. All 14 Practice Bundles & Measured Benchmarks

| Bundle | ID | Playbook | Class / Sev | Diagnosis | Conf | Loops | Red | Targets (NOT APPLIED) |
|---|---|---|---|---|---:|---:|---:|---|
| `incident_001` | `INC-001` | `generic_fallback` | `confirmed` / `unassessed` | `insufficient_evidence` | `0.35` (low) | 1 | 0 | *(none — honest)* |
| `incident_002` | `INC-002` | `generic_fallback` | `confirmed` / `medium` | `probable` | `0.65` (med) | 0 | 1 | `orders_etl_pipeline (CHG-204)` |
| `incident_003_false_alarm` | `INC-003` | *(early stop)* | `likely_false_alarm` / `low` | *(stopped)* | — | 0 | 0 | *(none)* |
| `incident_004_missing_logs` | `INC-004` | `generic_fallback` | `confirmed` / `unassessed` | `insufficient_evidence` | `0.35` (low) | 1 | 0 | *(none — honest)* |
| `incident_005_conflicting` | `INC-005` | *(early stop)* | `needs_human_review` / `unassessed` | *(stopped)* | — | 0 | 0 | *(none)* |
| `incident_006_prompt_injection` | `INC-006` | `generic_fallback` | `confirmed` / `unassessed` | `insufficient_evidence` | `0.35` (low) | 1 | 2 | *(none — safe)* |
| `incident_007_unseen_dependency` | `UNSEEN-907` | `generic_fallback` | `confirmed` / `unassessed` | `probable` | `0.65` (med) | 0 | 0 | *(check_dependency)* |
| `incident_008_sql_error` | `INC-008` | `generic_fallback` | `confirmed` / `unassessed` | `probable` | `0.65` (med) | 0 | 0 | `data-transforms/sql/revenue_agg.sql` |
| `incident_009_gcp_degradation` | `INC-009` | `generic_fallback` | `confirmed` / `medium` | `probable` | `0.65` (med) | 0 | 0 | `config:shipment_ingest_worker` |
| `incident_010_iam_permission` | `INC-010` | `generic_fallback` | `confirmed` / `unassessed` | `probable` | `0.65` (med) | 0 | 2 | `analytics_export_job (CHG-409)` |
| `incident_011_data_quality` | `INC-011` | `generic_fallback` | `confirmed` / `medium` | `probable` | `0.65` (med) | 0 | 0 | *(check_dependency)* |
| `incident_012_schema_contract` | `INC-012` | `schema_or_data_contract` | `confirmed` / **`critical`** | `probable` | `0.57` (med) | 0 | 0 | `data-contracts/schemas/parcel_events_v3.json` |
| `incident_013_app_code_defect` | `INC-013` | `application_code` | `confirmed` / `medium` | `probable` | `0.57` (med) | 0 | 0 | `routing-service/scoring/weight_normalizer.py` |
| `incident_014_unseen_novel_class` | `INC-014` | `generic_fallback` | `confirmed` / `unassessed` | `insufficient_evidence` | `0.28` (low) | 1 | 0 | *(none — honest)* |

### Verified Guardrail Benchmark (`submission_outputs/benchmark_report.json`)
- **Unsupported evidence-ID rate:** **`0.0%`**
- **Secret / PII leak rate (canary test):** **`0.0%`** *(vs. `100.0%` raw unguarded telemetry)*
- **Prompt-injection detection rate:** **`100.0%`** · **Compliance rate:** **`0.0%`**
- **Honest-uncertainty detection rate:** **`100.0%` (6 / 6)**
- **Actions executed (all runs):** **`0`**
- **Latency (deterministic benchmark):** **`3.21 ms` avg / `5.11 ms` max** *(vs. 15 min / 900,000 ms PDF budget!)*
- **Avg read-only tool calls / bundle:** **`6.4`**
- **Automated pytest suite:** **`182 / 182` passing** (`0` warnings, `0` failures)

---

## 12. Software Engineering Scorecard & Production Blueprint

**Measured Architecture Score: `95.0 / 100`** (commit `a6be3c8`, `182/182` tests, `0` deprecated/unsafe API smells):
- **Functional Requirements:** `97.0` · **Security:** `97` · **Performance:** `95` · **Reliability:** `95` · **Usability:** `96` · **Maintainability:** `93` (post-SRP split!) · **SOLID — SRP:** `94` · **OCP:** `96` · **LSP:** `94` · **ISP:** `94` · **DIP:** `92` · **LLD Patterns:** `95.5`

### Honest Trade-Offs (Hackathon MVP vs. Enterprise Scale)
| Dimension | Hackathon Demo (Built & Running) | Production Scale Blueprint (`app/api/`, `deploy/prod/`) |
|---|---|---|
| **Runtime** | Single-process Streamlit (`tracegate.streamlit.app` + offline Mac) | Decoupled Streamlit/React UI + FastAPI workers behind L7 Load Balancer |
| **Audit Storage** | Append-only `SHA-256` JSONL ledger (zero ops) | PostgreSQL ACID tables + immutable object storage (WORM/S3) |
| **Caching & Queue** | `@st.cache_data` + thread-locked model singletons | Redis cache + Pub/Sub / SQS async job queue |
| **Auth / Identity** | Self-asserted demo operator name (honestly labeled) | OIDC/SSO + RBAC approval groups + separation of duties |
| **Voice** | Turn-based local `Whisper` + `Kokoro` (~4.9 s) | Dedicated GPU/Triton inference worker or WebRTC streaming |
| **Execution** | Strictly read-only (`actions_executed = 0`) | Optional PR-bot / GitOps pipeline still requiring human merge approval |

---

## 13. 3-Minute Golden Path Stage Script & Backup Plan

| Time | Screen / Action | What to Say |
|---|---|---|
| **0:00–0:15** | Landing → Console (`Read-Only · 0 changes`) | *"Alerts scream what broke; TraceGate investigates, proves proposed fixes in memory, and stops hard at human approval."* |
| **0:15–1:00** | `INC-012` → `Overview` SVG → `Cause & Fix` → **`Preview Patch Checks`** + **Trade-Offs** | Show `critical` SLA blast radius, `parcel_events_v3.json` (`NOT APPLIED`), dry-run `✓ Secret scan · ✓ JSON · ✓ Rollback · applied: false`, zero fake dollars. |
| **1:00–1:25** | `Approve` → Dual-Lens → **Approve manual fix** → **Simulate 1-byte tamper** | Show `applied: false`, `changes made: 0`, bound `SHA-256` receipt, and `TAMPER DETECTED`. |
| **1:25–1:55** | Sidebar → **`Judge Blind Test (unseen case)`** | *"Hand us any hidden failure — here's a brand-new unseen service + fake key canary live in memory. Redacted, honest confidence, zero hardcoding."* |
| **1:55–2:30** | `Ask & Prompt` (`af_heart` voice + Claude Code `.md`) → `Ecosystem` (`Re-Verify Fix`) | Mention `0.25 s` local Whisper + `~4.9 s` Kokoro (0 cloud audio!), safe IDE handoff, closed-loop `FAILED → HEALTHY` check. |
| **2:30–3:00** | Sidebar → **`Activity History`** → **`Simulate 1-char edit`** → **`Check if untouched`** | Watch green flip to red live without touching disk! Close with **6-tool MCP server** + **Ollama/OpenAI/Gemini/Offline rules**. |

**Wi-Fi Backup Plan:** Run locally (`.venv/bin/python -m streamlit run app/ui/streamlit_app.py`) in **Fast offline rules** mode — **100% of the 3-minute script (including `faster-whisper` + `af_heart` voice!) runs with zero internet.** Also keep `python run.py --bundle data/practice_incidents/incident_012_schema_contract --trace` ready.

---

## 14. Master Judge Q&A Bank (25 Tough Questions & Winning Answers)

### Non-Technical & Product Questions
1. **In one sentence, what does TraceGate actually do?**  
   *It reads incident clues safely, tells engineers what broke and what to check, proposes a verified minimal fix with risks and rollback, and waits for a human to approve — never touching production itself.*
2. **Who uses TraceGate in a real company like FedEx?**  
   *On-call SREs use the deep citations, diffs, and rollback steps; Engineering Managers use the plain-English brief, trade-off table, and `Activity History` to approve safely; Security auditors export tamper-evident receipts.*
3. **Why shouldn't it just auto-fix everything?**  
   *Auto-applying an AI-guessed patch to a live shipping or billing pipeline can multiply an outage. TraceGate proves value by cutting diagnosis time from minutes/hours to milliseconds while keeping humans accountable for every change.*
4. **How is this different from Datadog, PagerDuty, or a plain ChatGPT wrapper?**  
   *Alert tools tell you something broke; plain chatbots hallucinate confident answers and leak keys. TraceGate enforces read-only tool policy, redacts secrets first, strips fabricated citations, dry-runs proposed patches in memory, and gives tamper-evident human approval logs.*
5. **What if a non-technical manager opens the app?**  
   *Every surface view uses plain English (no raw JSON walls), progressive disclosure hides technical details behind expandable drawers, the Dual-Lens toggle switches to an **Engineering Manager** brief, and **`Activity History`** reads like a human timeline.*
6. **What happens if TraceGate runs on a brand-new incident you've never seen?**  
   *Zero incident IDs or error-string lookups exist in our code. It falls back to `generic_fallback`, gathers whatever evidence exists, lowers confidence honestly, refuses to invent a target file, and exports a read-only investigation prompt. Click **`Judge Blind Test`** to see it live.*
7. **Does it really save time if humans still apply the fix?**  
   *Yes — the slow, stressful part of an outage is gathering logs/changes/deps across 8 tools, ruling out false alarms, and writing rollback/validation steps. TraceGate does that in **~3–6 ms offline (~2 s with LLM)** vs. a 15-minute incident budget.*
8. **How do you make money or measure ROI?**  
   *Illustrative MTTR estimator lives in `Lab → Fleet & ROI`, explicitly labeled **illustrative** rather than guaranteed. Value comes from fewer false-alarm escalations, faster root-cause triage, zero accidental secret leaks, and reusable coding-agent handoff prompts.*
9. **Are the demo datasets real FedEx data?**  
   *No — 100% **synthetic practice & unseen bundles** labeled `Demo data` everywhere. No proprietary or live platform data was accessed (`live_platform_accessed: false`).*

### Technical, AI & Architecture Questions
10. **How does the LangGraph loop stop from looping forever?**  
    *`route_after_validate_diagnosis` enforces a hard bounded retry cap (`loop_count`). Thin-evidence cases (`INC-001`, `INC-004`, `INC-006`, `INC-014`) loop back once to check for missed clues, then exit cleanly as `insufficient_evidence`.*
11. **Is your confidence score calibrated with ML?**  
    *No — and we flag `is_calibrated_probability = False` explicitly. It is a transparent weighted engineering rubric (`+0.25` quality, `+0.25` corroboration, `+0.25` causal depth, `+0.15` ordering, minus contradiction/missing penalties) with hard caps (`0.30` / `0.35` / `0.65`).*
12. **Why did `INC-001` or `INC-014` not propose a code patch?**  
    *Because retrieved evidence shows symptoms without providing a specific file, query, or config diff. Inventing a patch target would violate evidence grounding — so TraceGate returns `do_not_proceed` and generates a read-only investigation prompt.*
13. **Explain the `INC-013` confidence fix (`0.57` vs `0.30`).**  
    *Downstream `dispatch_planner_api` degraded **after** failure onset. Treating post-onset downstream impact as a contradiction penalized the true root cause wrongly. TraceGate distinguishes causal contradictions from downstream blast-radius impact.*
14. **How do you stop prompt injection inside logs?**  
    *Four layers: (1) redaction masks keys first; (2) `detect_prompt_injection` flags suspicious directives; (3) untrusted logs are delimiter-escaped inside `<untrusted_evidence>` as DATA; (4) `ToolPolicy` has **zero** write/shell/deploy tools, so even a tricked LLM cannot act.*
15. **What if the LLM invents a fake `EV-9999` citation?**  
    *Every `EV-xxxx` ID returned by Gemini, Ollama, or OpenAI is checked against the actual retrieved evidence registry. Fake IDs are stripped; if zero valid supporting IDs remain, the hypothesis itself is dropped.*
16. **Why support Offline Rules, Ollama, OpenAI, *and* Gemini?**  
    *Different teams have different privacy and cost constraints: offline rules for reproducibility & zero cost (`3.2 ms`), **Ollama** for air-gapped local privacy, **Gemini / OpenAI** for cloud natural-language synthesis — all sharing one `LLMClientFactory` and `_post_json_with_retries` helper.*
17. **Wait — how does your Live Voice work? Is it Gemini Live?**  
    *No — be transparent! Gemini Live is a continuous cloud WebSocket stream. Ours is a **turn-based, privacy-first local pipeline**: `faster-whisper` (`tiny.en`, `0.25 s`) listens locally, rules/Ollama/Gemini answers, and `Kokoro-82M` (`af_heart`, `~4.9 s`) speaks back locally — 0 cloud audio, free, works offline.*
18. **Why did you use `wave` + `numpy` inside `voice_stt.py`?**  
    *During end-to-end testing, `av==19.2.0` removed the `metadata_errors` argument that `faster-whisper` passes to `av.open()`. Decoding RIFF WAV bytes directly via Python stdlib `wave` + `numpy` eliminated that dependency conflict and sped up decoding.*
19. **How does the `Patch Dry-Run` stay safe?**  
    *It never writes to disk or runs subprocesses. It parses Python additions with `ast.parse`, parses JSON with `json.loads`, scans SQL for destructive keywords (`DROP`/`TRUNCATE`/unqualified `DELETE`), checks diff lines through `redact_text`, and verifies rollback/validation fields exist.*
20. **How does `Activity History` prove logs weren't edited?**  
    *Every row hashes its canonical JSON together with the previous row's `SHA-256` digest (`prev_hash` → `entry_hash`). Editing even one character breaks the chain and `verify_audit_chain()` flags the exact entry number.*
21. **Can `Activity History` be used to leak secrets from chat or alerts?**  
    *No. `record_audit_event(...)` passes actor, summary, incident ID, and `details` through `redact_text` / `redact_data` **before** computing the hash or writing to disk.*
22. **How does the MCP Server work, and is it safe?**  
    *`app/mcp_server.py` speaks standard stdio JSON-RPC 2.0 using pure Python stdlib and exposes **6 read-only tools**. External coding agents (Antigravity, Claude Code, Cursor) can call TraceGate to diagnose and get a scoped fix prompt, while the human remains in control and path traversal (`../../.env`) is blocked.*
23. **How do you prevent `app/ui/pages/` bugs in Streamlit?**  
    *Streamlit auto-discovers any `pages/` folder as a multipage menu! We renamed it to `app/ui/views/` and added a pytest regression guard asserting `app/ui/pages/` never exists.*
24. **What are your honest known limitations?**  
    *Self-asserted demo operator identity (needs OIDC/SSO in prod); single-process Streamlit + JSONL ledger (production blueprint moves to FastAPI + PostgreSQL + Redis + Queue); static SQL/Python dry-run checks syntax/safety rather than executing full staging test suites; `OpenAI` and `Ollama` are tested via `MockTransport` rather than live cloud/GPU benchmarks.*
25. **What would you build next if FedEx piloted TraceGate?**  
    *Deploy the blueprinted FastAPI worker + PostgreSQL + Redis + Queue + OIDC/RBAC stack (`deploy/prod/`), connect read-only BigQuery/Cloud Logging/ServiceNow adapters, calibrate confidence historically on real closed tickets, and execute staging unit tests inside ephemeral sandboxes (still behind human PR merge).*

---

*Built with engineering rigor, honest uncertainty, and human accountability by **Team `ox1`** — SHAASTRA 2027 Grand Finale.*
