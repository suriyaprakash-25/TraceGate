# TraceGate — Model, Tool & API Usage Declaration

**Event:** SHAASTRA 2027 / IITM FedEx SMART Center Hackathon — Self-Healing Platform  
**Team:** `ox1`  
**Repository:** https://github.com/suriyaprakash-25/TraceGate  
**Live Demo:** https://tracegate.streamlit.app/

## 1. Execution Modes & Models Used

| Mode | Provider | Model | Prompt Version | Tokens / Run | External API Calls | Latency (measured) |
|---|---|---|---|---:|---:|---|
| **Default (Deterministic / Evaluated)** | `none` | `none` | `none` | **0** | **0** | `3.21 ms` avg / `5.11 ms` max† |
| **Optional LLM Synthesis (on demand)** | Google Gemini REST | `gemini-3.5-flash-lite` | `diagnosis-v1.0.0` | `2,062` (`1,779` in + `283` out)* | `1` attempt* | `2.05 s`* |

*\*Measured on `INC-002` live smoke test (`fallback_used: false`). No API key is committed in this repository; Gemini is only called when `LLM_API_KEY` is supplied via `.env` or Streamlit Community Cloud Secrets.*  
*†From committed `submission_outputs/benchmark_report.json` across 14 bundles + 4 adversarial checks (PDF budget: 15 minutes / 900,000 ms).*

## 2. Tool Calls & Read-Only Boundary

- **Average read-only tool calls per bundle:** `6.4` (across all 14 synthetic & unseen practice bundles).
- **Allowlisted read-only tools (9):** `load_incident_bundle`, `read_logs`, `read_metrics`, `read_execution_history`, `read_configuration`, `read_change_history`, `read_dependencies`, `read_code`, `read_past_incidents`.
- **Write / execute / deploy / shell tool calls:** **`0`** (enforced by immutable `ToolPolicy` allowlist and Pydantic literal locks).

## 3. External Services & Data Protection

- **External services in default mode:** None (100% offline deterministic execution).
- **Optional external endpoint:** Google Gemini REST API (`generativelanguage.googleapis.com`), invoked strictly with redacted payloads wrapped in delimiter-escaped `<untrusted_evidence>` tags.
- **Secret / PII leak rate (canary benchmark):** **`0%`** (vs. `100%` raw unguarded telemetry).

## 4. Reproducibility & Open-Source Libraries

- **Random seed:** `seed = 0` (logged in `run_metadata` and every `reasoning_trace.json`).
- **Generated approval packages & reasoning traces:** [submission_outputs/](../submission_outputs/) (all 14 bundles + `benchmark_report.{json,md}`, verified `0` secret leaks). Blameless postmortem `.md` exports and tamper-evident `SHA-256` digests run 100% locally with `0` extra tokens/API calls.
- **Open-source stack (`requirements.txt`, MIT License):** `langgraph`, `pydantic`, `python-dotenv`, `streamlit`, `httpx`, `pytest`.
- **Automated verification:** **`153 / 153`** pytest checks passing (`0` warnings) as of commit `438afca`.
