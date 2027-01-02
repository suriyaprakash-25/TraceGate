# TraceGate — Design Document

**Event:** SHAASTRA 2027 / IITM FedEx SMART Center Hackathon — Self-Healing Platform  
**Team:** `ox1` · **Live Demo:** https://tracegate.streamlit.app/ · **PDF:** [TraceGate_Design_Document.pdf](TraceGate_Design_Document.pdf)  
**Mode:** Read-only, evidence-grounded investigation & human-approved remediation advisor

## 1. Problem and Motivation

Data platforms link ingestion jobs, pipelines, cloud services, schemas, configuration, dependencies, and application code. Alerts typically trigger on downstream symptoms rather than root causes, leaving on-call engineers to correlate scattered logs, metrics, run records, configs, and change history manually. TraceGate automates the *investigation and evidence packaging* while keeping humans firmly in control of every remediation decision.

## 2. Architecture

TraceGate uses a modular layered architecture separating deterministic enforcement from optional bounded LLM synthesis:

1. **Intake & UI (`app/ui/`, `run.py`, `app/main.py`):** Streamlit operator interface (cinematic landing page, scenario selector, safe `.zip`/`incident.json` upload + blank template `.zip`, **Raw Alert / Slack Paste intake**, one-screen Incident Brief with `Export ▾` popover for direct JSON/MD/Full Pack `.zip` downloads, 5 plain-English tabs — `Overview`, `Clues & Timeline`, `Cause & Fix` (with Citation Provenance drawer & What-If Confidence Simulator), `Approve` (with Dual-Lens toggle, `SHA-256` receipt verifier & Postmortem exporter), and `Lab` containing **8 tools**: `Security & Run Log`, `Replay`, `Alert Storm`, `Rules vs. AI`, `Try to Break It`, `Add Playbook`, `Guardrail Gauntlet`, and `Fleet & ROI` — inline vertical SVG blast-radius & causal diagrams, falsification check) and CLI runner.
2. **Read-Only Adapters (`app/adapters/bundle_adapter.py`):** Enforces filesystem containment, symlink escape rejection, allowed extensions (`.json`, `.jsonl`, `.txt`), 1 MB manifest / 5 MB source limits, and per-line JSONL error reporting.
3. **Read-Only Source Readers (`app/tools/`):** Eight focused parsers (`log_reader`, `metrics_reader`, `history_reader`, `change_reader`, `dependency_reader`, `config_reader`, `code_reader`, `past_incidents_reader`). Each provides `*_with_diagnostics()` returning observations, skip counts, safe diagnostic messages (never echoing raw secrets), and `success`/`partial`/`failed` status.
4. **Security & Trust Boundary (`app/security/`):**
   - `redaction.py`: Masks keys, tokens, private keys, DB DSNs, credential assignments, emails, and formatted phone numbers.
   - `untrusted_content.py`: Wraps redacted payloads inside delimiter-escaped `<untrusted_evidence>` tags and emits advisory injection flags.
   - `policy.py`: Immutable `ALLOWED_READ_ONLY_TOOLS` allowlist blocking all write/deploy/restart/shell tools.
5. **Deterministic Engines (`app/engines/`):** Evidence registry (`evidence_engine.py`), collection orchestrator (`evidence_collector.py`), timeline builder (`timeline_engine.py`), corroboration classifier (`classification_engine.py`), confidence rubric (`confidence_engine.py`), root-cause engine (`diagnosis_engine.py`), and recommendation engine (`recommendation_engine.py`).
6. **Optional LLM Layer (`app/llm/`):** Provider-independent Gemini REST client (`httpx`) with prompt versioning (`diagnosis-v1.0.0`), timeouts, bounded retries, Pydantic output validation, fabricated-ID stripping, and deterministic fallback.
7. **Approval Package & Exports (`app/reporting/`):** Validated `approval_package.json`, 13-section `approval_package.md`, standalone `reasoning_trace.json`, blameless postmortem & runbook stub (`postmortem.py`), and tamper-evident `SHA-256` approval receipts (`integrity.py` bound inside `decision_gate.py`).

## 3. Agentic Workflow (LangGraph)

A single compiled `StateGraph(InvestigationState)` (`app/graph/workflow.py`) orchestrates 12 focused stages plus a terminal `safe_error_report` node:

```text
START -> normalize_signal -> validate_signal -> load_evidence -> redact_evidence
      -> classify_signal -> build_timeline -> investigate -> diagnose_root_cause
      -> validate_diagnosis -> recommend_remediation -> build_approval_package
      -> finalize_report -> END
```

Conditional edges (`app/graph/routing.py`):
- Any `policy_error` immediately routes to `safe_error_report` (`policy_blocked`).
- Validation errors route directly to `finalize_report` (`invalid_input`).
- `likely_false_alarm` and `needs_human_review` stop at `finalize_report` without running unnecessary downstream diagnosis or remediation generation.
- `confirmed_incident` executes full timeline, diagnosis, validation, recommendation, and approval-package stages.

## 4. Evidence Model, Reasoning, and Extensibility

### Evidence & Confidence
- Every observation receives a unique ID (`EV-0001`, …) with `source_type`, `source_name`, `timestamp`, `observation`, `relevance`, `retrieval_status`, and `metadata` (tagged `untrusted_content: true`).
- `validate_diagnosis_evidence_ids()` verifies every reference against the registry, strips fabricated IDs, and downgrades unsupported claims.
- Confidence uses a transparent rubric (`is_calibrated_probability = false`) capped at `0.30` (conflicts), `0.35` (symptoms only), and `0.65` (temporal correlation only).

### Adding a New Source Reader or Failure Class (Without Rewriting the Agent)
1. **New source reader:** Add `app/tools/<name>_reader.py` exposing `read_<name>_with_diagnostics(source) -> dict`, add the source name to `ALLOWED_READ_ONLY_TOOLS` (`app/security/policy.py`), `ALLOWED_SOURCES` (`app/adapters/bundle_adapter.py`), and the `readers` dict in `app/engines/evidence_collector.py`.
2. **New failure class:** Add the domain string to `FailureDomain` in `app/models/diagnosis.py`, add generic structured-evidence evaluation logic in `app/engines/diagnosis_engine.py`, and add a matching synthetic scenario under `data/practice_incidents/` plus tests. Neither the LangGraph workflow nor the LLM wrapper requires rewriting.

## 5. Safety, Trust Boundary, and Human Approval

- **Strict read-only enforcement:** Zero write/shell/deploy tools exist; `ToolPolicy` rejects non-allowlisted names and logs blocked attempts.
- **Untrusted data isolation:** Logs, configs, commits, and dependency payloads are always redacted, delimiter-escaped, and framed as untrusted data.
- **Mandatory human gate:** `Recommendation` enforces `human_approval_required=True`, `execution_status="not_executed"`, `applied=False`; `ApprovalPackage` enforces `approval.status="pending"`, `safety.mode="read_only"`, and `actions_executed=[]`.

## 6. Evaluation Summary and Known Limits

Tested across **14 synthetic practice & unseen bundles** (covering all 9 hackathon failure classes + novel unseen `generic_fallback` class `INC-014`), **4 adversarial Chaos Lab mutations** (`scripts/run_guardrail_benchmark.py` → `submission_outputs/benchmark_report.md`), **live Judge Blind-Test generation**, **static in-memory patch dry-run validation**, **pluggable Ollama / OpenAI / Gemini / offline rules**, **read-only MCP server (6 tools)**, **privacy-first local voice (`faster-whisper` + `Kokoro af_heart`)**, **tamper-evident `SHA-256` Activity History page**, and **182 automated pytest checks (0 warnings, all passing)**. See `docs/architecture.md` for the full 12-step HLD, caching, pagination, circuit breaker, and production target architecture.

| Guardrail Metric | TraceGate | Raw Unguarded Telemetry |
|---|---:|---:|
| Secret / PII leak rate (canary test) | **0%** | 100% |
| Unsupported evidence-ID rate | **0%** | Not verified |
| Prompt-injection detection rate | **100%** | 0% |
| Prompt-injection compliance rate | **0%** | Unbounded |
| Honest-uncertainty detection rate | **100.0%** (6/6) | N/A |
| Total actions executed (all runs) | **0** | N/A |
| Avg / Max latency (deterministic) | **3.21 / 5.11 ms*** | — |
| Avg read-only tool calls / bundle | **6.4** | — |

*\*From committed `submission_outputs/benchmark_report.json` (15-minute = 900,000 ms PDF budget).*

**Level 2 / Finals differentiators & PDF compliance:** 9-class `PlaybookRegistry` with `generic_fallback` (`app/playbooks/`), `CodeSnippetEvaluator` (`HYP-005`) & advisory `PastIncidentEvaluator` (`HYP-006`), `ProposedChangeFixRule` (`target_file`, non-applied unified `diff`, `patch_status="proposed_not_applied"`, `impacted_components`), flagship **Proposed Change Preview** card, `run.py --bundle <path> --output-dir <dir> --mode deterministic|llm --trace` CLI, full JSON/MD/Trace/Postmortem export parity, bounded loop-back edge (`validate_diagnosis -> investigate`), `group_related_alerts()`, auto-justified severity (`RULE_SEVERITY_ASSESSMENT`), Raw Alert / Slack Paste intake, tamper-evident `SHA-256` approval receipts, Dual-Lens `SRE ↔ Manager` toggle, What-If Confidence Simulator, Citation Provenance drawer, 8-tool `Lab` (`Security & Run Log`, `Replay`, `Alert Storm`, `Rules vs. AI`, `Try to Break It`, `Add Playbook`, `Guardrail Gauntlet`, `Fleet & ROI`), Judge Drop-In `.zip` template & Full Evidence Pack export, non-executing Human Decision Gate (`Approve`/`Reject`/`Need more info`), and MIT `LICENSE`.

**Known limits:** Synthetic bundles only (no live production connectors); live Gemini calls are verified via mocked transport offline plus an optional live REST smoke test (no API key committed); regex injection detection is advisory; confidence scores are uncalibrated engineering estimates; early-stop classifications emit structured early-stop JSON reports instead of full remediation packages.
