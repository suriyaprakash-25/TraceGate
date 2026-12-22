# TraceGate — Design Document

**Event:** SHAASTRA 2027 / IITM FedEx SMART Center Hackathon — Self-Healing Platform  
**Mode:** Read-only, evidence-grounded investigation & human-approved remediation advisor

## 1. Problem and Motivation

Data platforms link ingestion jobs, pipelines, cloud services, schemas, configuration, dependencies, and application code. Alerts typically trigger on downstream symptoms rather than root causes, leaving on-call engineers to correlate scattered logs, metrics, run records, configs, and change history manually. TraceGate automates the *investigation and evidence packaging* while keeping humans firmly in control of every remediation decision.

## 2. Architecture

TraceGate uses a modular layered architecture separating deterministic enforcement from optional bounded LLM synthesis:

1. **Intake & UI (`app/ui/`, `run.py`, `app/main.py`):** Streamlit operator interface (scenario selector, safe `.zip`/`incident.json` upload, mode toggle, 7 inspection tabs, download buttons) and CLI runner.
2. **Read-Only Adapters (`app/adapters/bundle_adapter.py`):** Enforces filesystem containment, symlink escape rejection, allowed extensions (`.json`, `.jsonl`, `.txt`), 1 MB manifest / 5 MB source limits, and per-line JSONL error reporting.
3. **Read-Only Source Readers (`app/tools/`):** Six focused parsers (`log_reader`, `metrics_reader`, `history_reader`, `change_reader`, `dependency_reader`, `config_reader`). Each provides `*_with_diagnostics()` returning observations, skip counts, safe diagnostic messages (never echoing raw secrets), and `success`/`partial`/`failed` status.
4. **Security & Trust Boundary (`app/security/`):**
   - `redaction.py`: Masks keys, tokens, private keys, DB DSNs, credential assignments, emails, and formatted phone numbers.
   - `untrusted_content.py`: Wraps redacted payloads inside delimiter-escaped `<untrusted_evidence>` tags and emits advisory injection flags.
   - `policy.py`: Immutable `ALLOWED_READ_ONLY_TOOLS` allowlist blocking all write/deploy/restart/shell tools.
5. **Deterministic Engines (`app/engines/`):** Evidence registry (`evidence_engine.py`), collection orchestrator (`evidence_collector.py`), timeline builder (`timeline_engine.py`), corroboration classifier (`classification_engine.py`), confidence rubric (`confidence_engine.py`), root-cause engine (`diagnosis_engine.py`), and recommendation engine (`recommendation_engine.py`).
6. **Optional LLM Layer (`app/llm/`):** Provider-independent Gemini REST client (`httpx`) with prompt versioning (`diagnosis-v1.0.0`), timeouts, bounded retries, Pydantic output validation, fabricated-ID stripping, and deterministic fallback.
7. **Approval Package & Exports (`app/reporting/`):** Validated `approval_package.json` and 13-section `approval_package.md` written safely within the output directory.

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

Tested across **7 synthetic scenarios** (A–F plus unseen variant `UNSEEN-907`) and **106 automated pytest checks** (all passing). Full metrics are in `docs/evaluation.md`. See `docs/architecture.md` for the full 12-step HLD, caching, pagination, circuit breaker, and production target architecture.

**PDF framework compliance additions:** 9-class `PlaybookRegistry` with `generic_fallback` (`app/playbooks/`), bounded loop-back edge (`validate_diagnosis -> investigate` recorded in `loop_history`), read-only `code_reader` & `past_incidents_reader`, multi-hop BFS `dependency_graph` blast-radius tracer, `group_related_alerts()`, standalone `reasoning_trace.json` exports (tools called, evidence returned, hypotheses opened/closed, `seed`), non-applied `proposed_patch`/`target_file`/`impacted_components` fields, non-executing Human Decision Gate (`Approve`/`Reject`/`Request More Investigation`), and MIT `LICENSE`.

**Known limits:** Synthetic bundles only (no live production connectors); live Gemini API calls are not evaluated in this offline environment (verified via mocked transport); regex injection detection is advisory; confidence scores are uncalibrated engineering estimates; early-stop classifications emit structured `final_report` summaries instead of full remediation packages.
