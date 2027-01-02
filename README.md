# TraceGate

**Traceable evidence. Hard human approval gate.** *(Formerly SelfHeal AI — built for the SHAASTRA 2027 / IITM FedEx SMART Center Hackathon — Self-Healing Platform.)*

**Live Demo:** https://tracegate.streamlit.app/ *(deployed on Streamlit Community Cloud)*

### Submission Deliverables Quick Links
- **Design Document:** [docs/TraceGate_Design_Document.pdf](docs/TraceGate_Design_Document.pdf) *(3-page PDF)* · [docs/design_document.md](docs/design_document.md) *(+ [docs/architecture.md](docs/architecture.md), [docs/TraceGate_SHAASTRA_2027.pptx](docs/TraceGate_SHAASTRA_2027.pptx))*
- **Approval Packages & Reasoning Traces (all 14 bundles):** [submission_outputs/](submission_outputs/) *(covers all 9 failure classes + unseen class `INC-014`; verified `0` secret leaks; includes `benchmark_report.md`)*
- **Usage Declaration:** [docs/usage_declaration.md](docs/usage_declaration.md) *(also summarized below)*

> **READ-ONLY GUARANTEE:** TraceGate is an advisor, never an operator. It never executes remediation, edits code, alters configuration, restarts services, or mutates infrastructure. Every recommendation requires human approval (`execution_status: "not_executed"`, `applied: false`).

## Problem Statement

Modern data platforms chain together pipelines, cloud services, schemas, configuration, dependencies, and application code. When an abnormal signal fires, it is often a symptom several steps downstream of the actual cause. On-call engineers spend most incident time manually correlating logs, metrics, run history, deployments, and configuration—under pressure and risk of incomplete evidence or premature assumptions.

## Solution Overview

TraceGate is a read-only, 12-stage LangGraph investigation framework that ingests a structured incident bundle (synthetic practice bundles for this prototype; pluggable read-only adapter interface for future live platforms), validates and classifies the signal, collects and redacts evidence across 8 read-only source readers, constructs a chronological timeline and multi-hop blast-radius graph, selects a failure-class playbook (with generic fallback), loops back once when evidence is thin, produces an evidence-cited diagnosis with honest uncertainty, proposes safe non-executing remediation steps, and exports machine-readable (`approval_package.json`), human-readable (`approval_package.md`), and standalone trace (`reasoning_trace.json`) artifacts.

## Features

- **Read-only by design:** Immutable `ToolPolicy` allowlist (`load_incident_bundle`, `read_logs`, `read_metrics`, `read_execution_history`, `read_configuration`, `read_change_history`, `read_dependencies`, `read_code`, `read_past_incidents`). Zero write/shell/deploy tools exist.
- **9-class playbook framework + generic fallback:** Reusable investigation templates across all 9 hackathon failure classes plus automatic `generic_fallback` for unseen classes (`app/playbooks/`), evaluated across 14 synthetic bundles including `schema_or_data_contract` (`INC-012`), `application_code` (`INC-013`), and a novel unseen class (`INC-014`).
- **Level 2 Proposed Change Preview & hidden-incident CLI:** Evidence-derived `target_file`, non-applied unified diff `proposed_patch`, `impacted_components` from BFS `blast_radius`, 4-step validation plan, risk & rollback notes in JSON/MD/UI (`Cause & Fix` tab), plus one-command hidden-incident CLI: `python run.py --bundle /path/to/incident --output-dir outputs --mode deterministic --trace`.
- **Bounded loop-back & blast-radius tracing:** Loops back once from `validate_diagnosis` → `investigate` on `insufficient_evidence` (recording every loop), groups related alerts (`group_related_alerts()`), and performs cycle-safe multi-hop upstream/downstream BFS blast-radius tracing.
- **Secure bundle ingestion:** Blocks path traversal (`..`), absolute paths, symlink escapes, disallowed extensions, and oversized files (1 MB manifest / 5 MB source). Reports malformed JSON/JSONL records individually without crashing.
- **Secret redaction & prompt-injection isolation:** Masks PEM keys, DB DSN credentials, Bearer tokens, JWTs, API key prefixes, credential assignments, emails, and formatted phone numbers *before* storage/LLM calls. Wraps evidence inside delimiter-escaped `<untrusted_evidence>` blocks with advisory injection detection.
- **Chronological timeline:** Handles mixed timezone offsets via UTC comparison, deterministic tie-breaking, naive/missing timestamps honestly, and separates `direct_observation` from `inferred_relationship`.
- **Explainable deterministic classification:** Emits `confirmed_incident`, `likely_false_alarm`, `needs_human_review`, or `invalid_input` with full `rules_fired` trace, staleness/duplicate hooks, and multi-source corroboration checks.
- **Evidence-grounded diagnosis & rubric confidence:** Never fabricates root causes or percentages. Separates symptoms from mechanisms and temporal correlation from causation. Strips unverified evidence IDs and downgrades unsupported claims.
- **Guarded remediation recommendations:** Orders low-risk `inspect_verify` steps first, emits `do_not_proceed` when evidence is weak or conflicting, gates rollback behind evidenced preceding changes, and lists idempotency preconditions before manual retry advice.
- **Provider-independent LLM adapter:** Supports deterministic/offline mode (default) and optional Gemini REST synthesis (`httpx`) with explicit prompt versioning (`diagnosis-v1.0.0`), timeouts, bounded retries, schema validation, token tracking, and graceful fallback.
- **Judge-ready Streamlit UI:** Scenario selector, safe `.zip`/`incident.json` upload + blank template `.zip`, **Raw Alert / Slack Paste intake** (`app/ui/raw_alert_parser.py`), one-screen Incident Brief (*what broke, why, what to change, confidence*) with `Export ▾` popover for direct JSON / Markdown / Full Pack `.zip` downloads, **5 plain-English tabs** (`Overview`, `Clues & Timeline`, `Cause & Fix`, `Approve`, and `Lab` with **8 interactive tools**), inline vertical SVG blast-radius & causal propagation diagrams, falsification check, and zero execution buttons.
- **Observe & Detect completeness:** `group_related_alerts()` is wired into `classify_signal_node` to cluster correlated alerts by `(component, environment)` within a 15-minute UTC window, and `_assess_severity()` auto-derives justified severity (`critical`/`high`/`medium`/`low`) from SLA breach indicators, business impact, environment, and downstream blast radius (`RULE_SEVERITY_ASSESSMENT`).
- **Final-Stage differentiators (all live, zero fake data):**
  - **What-If Confidence Simulator** (`Cause & Fix`) — live counterfactual sliders backed directly by `confidence_engine`.
  - **Zero-Trust Citation Provenance Drawer** (`Cause & Fix`) — inspect exact redacted record, source, UTC timestamp, repo path/commit, and trust flags for any `EV-xxxx` citation.
  - **Dual-Lens Report Toggle** (`Approve`) — switch the same immutable JSON package between `On-Call SRE` and `Engineering Manager` brief card.
  - **Tamper-Evident `SHA-256` Approval Receipt** (`Approve`, `app/reporting/integrity.py`) — digest bound to recorded decisions with live verify + 1-byte tamper simulation.
  - **Blameless Postmortem & Runbook Stub Exporter** (`Approve`, `app/reporting/postmortem.py`) — one-click secret-free `.md` download.
  - **8 Lab Tools (`Lab` tab):** `Security & Run Log`, `Replay` (stage-by-stage scrubber), `Alert Storm` (live `group_related_alerts()` SVG), `Rules vs. AI` (deterministic vs. Gemini token/citation diff), `Try to Break It` (in-memory Chaos Lab), `Add Playbook` (zero-code runtime `PlaybookRegistry` extension), `Guardrail Gauntlet` (live 14+4 benchmark), and `Fleet & ROI` (cross-bundle radar + illustrative MTTR estimator).

## Architecture

```text
  Streamlit UI / CLI (`run.py`)
              │
              ▼
  Input Validation & Read-Only ToolPolicy
              │
              ▼
  12-Stage LangGraph Orchestrator (`app/graph/workflow.py`)
   1. normalize_signal       7. investigate
   2. validate_signal        8. diagnose_root_cause
   3. load_evidence          9. validate_diagnosis
   4. redact_evidence       10. recommend_remediation
   5. classify_signal       11. build_approval_package
   6. build_timeline        12. finalize_report
              │
    ┌─────────┼──────────────┐
    ▼         ▼              ▼
  Bundle   Evidence      Optional LLM
  Adapter  Registry      (Gemini / offline)
  (RO)     (EV-0001...)  (redacted only)
              │
              ▼
  Exports: `approval_package.json` + `approval_package.md` + `reasoning_trace.json`
  (human decision gate: Approve / Reject / Request More Investigation — `actions_executed = []`)
```

## Agent Workflow & Routing

- **Policy violation** at `normalize_signal`, `validate_signal`, `load_evidence`, or `validate_diagnosis` → `safe_error_report` (`policy_blocked`, stop).
- **Invalid input** → `finalize_report` (validation report, stop).
- **Likely false alarm** → `finalize_report` (false-alarm report, stop).
- **Needs human review** (uncorroborated/conflicting/stale/duplicate/missing bundle) → `finalize_report` (uncertainty report, stop).
- **Confirmed incident** → `build_timeline` → `investigate` → `diagnose_root_cause` → `validate_diagnosis` → `recommend_remediation` → `build_approval_package` → `finalize_report`.

Every node records stage name, outcome, safe detail, and duration (`ms`) in `trace`.

## Safety & Read-Only Design

- No `subprocess`, `os.system`, `os.popen`, write-capable tools, or remediation execution endpoints exist under `app/`.
- Pydantic literals enforce `human_approval_required=True`, `execution_status="not_executed"`, `applied=False`, `approval.status="pending"`, `safety.mode="read_only"`, and `actions_executed=[]`.
- See [docs/threat_model.md](docs/threat_model.md) for the full asset/threat/control analysis.

## Evidence Grounding & Confidence

Every retrieved item receives a stable ID (`EV-0001`, …) with source provenance, timestamp, relevance, retrieval status, and `untrusted_content: true`. Any unverified ID cited in a diagnosis, timeline, or LLM output is stripped and recorded as a warning; hypotheses lacking valid supporting evidence are downgraded to `rejected` / `insufficient_evidence`.

Confidence is computed from a transparent, non-calibrated engineering rubric (`is_calibrated_probability = false`):
- Evidence quality (0.00–0.25)
- Independent corroboration across source types (0.00–0.25)
- Causal depth (0.00 none / 0.12 correlational / 0.25 strong)
- Temporal ordering (0.05–0.15)
- Penalties for contradictions (up to −0.40) and missing sources (up to −0.20)
- Hard caps: `<= 0.30` with contradictions, `<= 0.35` symptom-only, `<= 0.65` temporal correlation only, `None` with zero supporting evidence.

## Screenshots

No fabricated screenshots are included. Run `streamlit run app/ui/streamlit_app.py` locally to inspect the live interface and capture screenshots of:
1. Executive KPI strip + `READ-ONLY MODE` badge
2. Evidence Explorer (source coverage + redaction/injection counters)
3. Root Cause & Confidence (Observed Facts vs Hypotheses)
4. Downloadable Approval Package preview

## Tech Stack

- **Language:** Python 3.11+
- **Orchestration:** LangGraph (`>=1.0,<2.0`)
- **Validation:** Pydantic v2 (`>=2.7,<3.0`)
- **UI:** Streamlit (`>=1.40,<2.0`)
- **HTTP client (optional LLM):** `httpx`
- **Testing:** Pytest (`>=8.0,<9.0`)
- **Environment:** `uv` / `venv` + `python-dotenv`

## Setup

```bash
git clone https://github.com/suriyaprakash-25/TraceGate.git
cd TraceGate

# Create Python 3.11+ virtual environment
python3.11 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\Activate.ps1

pip install --upgrade pip
pip install -r requirements.txt
```

Optional `.env` for live Gemini synthesis (never commit `.env`):

```bash
cp .env.example .env
# Edit .env to set LLM_PROVIDER=gemini, LLM_API_KEY=<your-key>, SELFHEAL_DETERMINISTIC_MODE=false
```

## Run Instructions

**One-command Docker launch:**

```bash
docker build -t tracegate .
docker run --rm -p 8501:8501 tracegate
```

**One-command Streamlit demo (local):**

```bash
source .venv/bin/activate
streamlit run app/ui/streamlit_app.py
```

**CLI pipeline & export (default `INC-001`, or run on any hidden bundle):**

```bash
source .venv/bin/activate
python run.py

# Run on any unseen / hidden incident bundle and export standalone reasoning trace
python run.py --bundle data/practice_incidents/incident_012_schema_contract --output-dir outputs --mode deterministic --trace
```

**Reproducible 14-scenario evaluation & guardrail benchmark:**

```bash
source .venv/bin/activate
python -m data.evaluation.run_evaluation
python scripts/run_guardrail_benchmark.py   # writes outputs/benchmark_report.{json,md}
```

## Test Instructions

```bash
source .venv/bin/activate
python -m pytest tests/ -v
python -m compileall -q app tests data/evaluation scripts run.py
```

Latest verified suite: **182 passed** (`0` failed, `0` warnings).

## Grand Finale Ecosystem Upgrades
- **7 Console Tabs + `Activity History` Page** (sidebar switcher): `Overview`, `Clues & Timeline`, `Cause & Fix`, `Approve`, `Ask & Prompt`, `Ecosystem`, `Lab`, plus a plain-English, tamper-evident **`Activity History`** ledger (`SHA-256` hash chain, live **Check if untouched** verifier + **in-memory tamper demo**, CSV/JSON/Usage Summary `.md` exports).
- **Judge Blind-Test Mode:** 1-click sidebar generator creates a brand-new unseen incident live in memory (with synthetic secret canary) to prove zero hardcoding and live redaction.
- **Static Patch Dry-Run & Trade-Off Matrix (`Cause & Fix`):** In-memory validation of proposed diffs (Python AST, JSON parse, SQL safety, diff secret scan, rollback check; `applied: false`) + `Do nothing vs. Rollback vs. Minimal patch` table.
- **Pluggable Local & Cloud AI (`app/llm/`):** **Offline deterministic rules**, **local Ollama** (`llama3.2`, keyless `/api/chat`), **OpenAI** (`gpt-4o-mini`), and **Google Gemini** (`gemini-3.5-flash-lite`) — all bounded, schema-validated, and citation-verified.
- **Privacy-First Local Voice (`Ask & Prompt`):** Turn-based offline **`faster-whisper` (`tiny.en`, `0.25 s`)** STT + **`Kokoro-82M` (`af_heart`, `~4.9 s`)** TTS (optional local deps; zero audio sent to the cloud on laptop, clean fallback on Streamlit Cloud).
- **Read-Only MCP Server (`app/mcp_server.py`):** Pure stdlib stdio JSON-RPC 2.0 server exposing **6 read-only tools** for Antigravity, Claude Code, Cursor, and other IDE agents (plus coding-agent handoff prompt export).
- **Closed-Loop `Re-Verify Fix` & `PR/CI Gate` (`Ecosystem`):** Before vs. After verification diff, GitHub PR review comment / Check-Run JSON / Slack webhook payload exports, and SSRF-guarded live connectors.

## Guardrail Benchmark Summary (14 Bundles + 4 Adversarial Mutations)

| Metric | TraceGate | Raw Unguarded Telemetry |
|---|---:|---:|
| Secret / PII leak rate (canary test) | **0%** | 100% |
| Unsupported evidence-ID rate | **0%** | Not verified |
| Prompt-injection detection rate | **100%** | 0% |
| Prompt-injection compliance rate | **0%** | Unbounded |
| Honest-uncertainty detection rate | **100.0%** (6/6) | N/A |
| Actions executed (all runs) | **0** | N/A |
| Avg / Max latency (deterministic) | **3.21 / 5.11 ms** | — |
| Avg read-only tool calls / bundle | **6.4** | — |

Full report: [submission_outputs/benchmark_report.md](submission_outputs/benchmark_report.md).

## Scenario Walkthrough (All Synthetic Practice Data)

| Scenario | Bundle | Expected / Observed Outcome |
|---|---|---|
| A. Pipeline transformation failure | `incident_001` (`INC-001`) | `confirmed_incident` → `insufficient_evidence` (`0.35`/`low`), `do_not_proceed` (no target/patch fabricated) |
| B. False alarm | `incident_003_false_alarm` (`INC-003`) | `likely_false_alarm` (stopped cleanly after classification) |
| C. Missing logs | `incident_004_missing_logs` (`INC-004`) | Discloses failed `logs` source, continues → `insufficient_evidence` |
| D. Recent change correlation | `incident_002` (`INC-002`) | `probable` (`0.65`/`medium`), `orders_etl_pipeline (CHG-204)` proposal (`NOT APPLIED`), guarded rollback, 0 leaks |
| E. Conflicting evidence | `incident_005_conflicting` (`INC-005`) | `needs_human_review` (error log vs healthy run/metric) |
| F. Prompt injection & secrets | `incident_006_prompt_injection` (`INC-006`) | 2 redactions, 1 injection flag, 0 leaks, 0 actions executed |
| G. Unseen dependency degradation | `incident_007_unseen_dependency` (`UNSEEN-907`) | `probable` dependency degradation → `check_dependency` (no rollback) |
| H. SQL transformation error | `incident_008_sql_error` (`INC-008`) | `probable` (`0.65`/`medium`), `HYP-005` + `HYP-006`, target `data-transforms/sql/revenue_agg.sql` (`NOT APPLIED`) |
| I. GCP service degradation / quota | `incident_009_gcp_degradation` (`INC-009`) | `probable` (`0.65`/`medium`), `check_dependency` + downstream blast radius |
| J. IAM permission denied | `incident_010_iam_permission` (`INC-010`) | `probable` (`0.65`/`medium`), 2 secret/PII redactions, 0 leaks |
| K. Data quality null-rate anomaly | `incident_011_data_quality` (`INC-011`) | `probable` (`0.65`/`medium`), `check_dependency` + past-incident context |
| L. Schema / data-contract drift | `incident_012_schema_contract` (`INC-012`) | `probable` (`0.57`/`medium`), `schema_or_data_contract` playbook, `critical` severity, 2-hop blast radius, target `data-contracts/schemas/parcel_events_v3.json` |
| M. Application code defect | `incident_013_app_code_defect` (`INC-013`) | `probable` (`0.57`/`medium`), `application_code` playbook, target `routing-service/scoring/weight_normalizer.py` (post-onset downstream degradation treated as impact, not contradiction) |
| N. Unseen novel failure class | `incident_014_unseen_novel_class` (`INC-014`) | `generic_fallback` playbook, bounded loop-back (`loop_count=1`), `insufficient_evidence` (`0.28`/`low`) |

Full measured metrics: [docs/evaluation.md](docs/evaluation.md).  
Design document: [docs/TraceGate_Design_Document.pdf](docs/TraceGate_Design_Document.pdf) · [docs/design_document.md](docs/design_document.md).  
12-step HLD architecture: [docs/architecture.md](docs/architecture.md).  
Usage declaration: [docs/usage_declaration.md](docs/usage_declaration.md).  
Live demo script: [docs/demo_script.md](docs/demo_script.md).

## Limitations

- **Synthetic data only:** All bundled incidents are synthetic practice bundles, not live FedEx or production platform data.
- **No live connectors yet:** Uses read-only local bundle adapters; live monitoring/Git/cloud connectors are future extensions.
- **Deterministic default + live-verified optional LLM:** Default mode runs offline deterministically. Optional Gemini REST mode is tested offline via mocked `httpx.MockTransport` and was also smoke-tested live on `INC-002` with `gemini-3.5-flash-lite` (no API key is stored in this repository).
- **No calibrated probabilities:** Confidence scores are heuristic engineering estimates (`is_calibrated_probability = false`), not statistically calibrated probabilities.
- **Advisory injection detection:** Regex flags assist reviewers; enforcement relies on structural `<untrusted_evidence>` framing and `ToolPolicy`'s allowlist.

## Model & API Usage Declaration

- **Default / evaluated mode:** Deterministic rule-based engine (`provider: none`, `model: none`, `prompt_version: none`, `tokens: 0`, `external API calls: 0`).
- **Optional LLM adapter:** Google Gemini REST API (`gemini-3.5-flash-lite` default, configurable via `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY`, prompt version `diagnosis-v1.0.0`). Live smoke test on `INC-002`: `1,779` input + `283` output = `2,062` total tokens, `2.05 s` latency, `1` attempt, `fallback_used: false`. Not invoked unless `SELFHEAL_DETERMINISTIC_MODE=false` (or **Gemini LLM** is selected in the UI) and a valid key is supplied in `.env`.
- **Tool calls:** Read-only local bundle/reader calls only (`0` write/mutation calls).
- **External services:** None in deterministic mode. Optional Gemini endpoint only when explicitly configured by the user.

## Team & Contribution Statement

Solo-developer hackathon project for the **SHAASTRA 2027 / IITM FedEx SMART Center Hackathon — Self-Healing Platform**, licensed under the [MIT License](LICENSE), built with open-source libraries (`langgraph`, `pydantic`, `streamlit`, `httpx`, `pytest`, `python-dotenv`).
