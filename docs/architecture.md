# TraceGate — System Architecture (12-Step HLD)

This document follows the 12-step High-Level Design process and **honestly separates** what is **implemented locally in this prototype** from the **production target architecture** for hosted multi-tenant deployment.

---

## Step 1 — Requirements

- **Functional:** Signal intake & validation (bundles + Raw Alert/Slack Paste), 4-label classification (with alert grouping & auto-justified severity), read-only multi-source evidence collection (**8 source types** including `code` and `past_incidents`), secret/PII redaction, chronological timeline, evidence-grounded RCA (`CodeSnippetEvaluator`, `PastIncidentEvaluator`, honest uncertainty), guarded non-executing recommendations (`ProposedChangeFixRule` with target file, diff preview, validation & rollback), JSON + 13-section Markdown approval packages + standalone `reasoning_trace.json` + **blameless postmortem `.md`**, **SHA-256 tamper-evident approval receipts**, modular 5-tab Streamlit UI (8 Lab tools, What-If simulator, Citation Provenance drawer, Dual-Lens toggle), optional bounded LLM synthesis, and decoupled `InvestigationAPIService`.
- **Non-Functional:**
  - *Performance:* `< 50 ms` deterministic P95 on standard bundles (`p50 = 20.68 ms`, `p95 = 26.47 ms` measured end-to-end across 42 runs; `3.21 / 5.11 ms` in-graph trace); linear scaling with bounded memory (`0.52 MB` peak).
  - *Security:* Zero write/shell/deploy tools, immutable 9-tool read-only allowlist, pre-LLM redaction, untrusted-data framing, path traversal/symlink/zip-slip/size guards, RBAC-protected approval service.
  - *Reliability:* Deterministic offline fallback, per-source fault isolation, bounded retries, circuit breaker, live Observer error isolation, stateless DI-friendly runs.
  - *Usability:* One-command Streamlit launch, 5 plain-English tabs (`app/ui/tabs/`), Proposed Change Preview, paginated clues, downloadable JSON/Markdown/ZIP.

## Step 2 — Estimate Scale

**Measured local prototype baseline (Apple Silicon, Python 3.11.18, deterministic mode, 14 bundles × 3 runs):**
- End-to-end (incl. disk I/O + LangGraph): `p50 = 20.68 ms`, `p95 = 26.47 ms`, `p99 = 27.21 ms`, `max = 27.38 ms`, `0.52 MB` peak memory, `50.5 inv/s` single-threaded.
- In-graph node trace sum: `3.21 ms` avg / `5.11 ms` max (vs. 15-minute / `900,000 ms` PDF budget).
- Large bundle (1,600 records): `~255 ms`, `4.65 MiB` peak memory.

**Hypothetical production scale target (for capacity planning):**
- 5,000 alerts/day (~0.06 avg RPS, ~2 RPS burst at 30x spike).
- Average bundle: 200 KB compressed / ~1 MB uncompressed → ~1 GB/day raw bundles (~365 GB/year in object storage).
- LLM budget (if enabled for 20% confirmed incidents = 1,000/day): ~2k input + 500 output tokens/call = ~2.5M tokens/day.

## Step 3 — Major Components

- **Implemented:** `app/ui/` (slim Streamlit shell with stale-module reload guard + modular `app/ui/tabs/` + `bonus_features.py`, `raw_alert_parser.py`, `standout_features.py`, `wave2_features.py` + static `assets/landing/` HTML/CSS/JS extracted from `landing_page.py`), `app/main.py` (Facade), `app/core/dependencies.py` (`InvestigationDependencies` DI container), `app/core/storage.py` (Store/Queue/RBAC Protocols + in-memory adapters), `app/api/` (`InvestigationAPIService` + optional `fastapi_app.py`), `app/graph/` (12-stage LangGraph orchestrator + live `InvestigationEventBus` Observer decorator), `app/adapters/` (`BundleAdapter`), `app/tools/` (**8 read-only readers**: `logs`, `metrics`, `execution_history`, `configuration`, `changes`, `dependencies`, `code`, `past_incidents` + `ReaderRegistry`), `app/engines/` (evidence, timeline, classification, alert grouping, confidence, Strategy-based diagnosis with `CodeSnippetEvaluator` + `PastIncidentEvaluator` & recommendations with `ProposedChangeFixRule`), `app/security/` (`redaction`, `untrusted_content`, `ToolPolicy`), `app/llm/` (`LLMClientFactory`, `GeminiClient`, versioned prompts), `app/reporting/` (JSON + Markdown + trace + `postmortem.py` + `integrity.py` SHA-256 receipts + `decision_gate`), `app/core/interfaces.py` (`Protocol` contracts), `app/utils/` (`time_utils`, `constants`, `BoundedTTLCache`, `paginate`, `CircuitBreaker`, `InvestigationEventBus`, `AsyncInvestigationDispatcher`).
- **Production deployment blueprint (`deploy/prod/`, `requirements-prod.txt`):** FastAPI stateless worker API (`/healthz`, `/readyz`, `202 Accepted` async `/v1/investigations`, RBAC `/v1/approvals/{id}/decision`), PostgreSQL 16 ACID schema (`postgres_schema.sql`), Redis 7 cache, Nginx L7 reverse proxy (`nginx.conf`), and `docker-compose.prod.yml`. *(Reference blueprint — Streamlit Community Cloud runs the self-contained prototype without external daemons.)*

## Step 4 — Data Flow

```text
Signal / Bundle -> Normalize -> Validate -> Load (RO Adapter + Cache)
  -> Single-Pass Redact & Untrusted Framing -> Classify (Deterministic Rules)
     |-- invalid / false_alarm / needs_human_review --> Finalize Early Report
     |-- policy_error --------------------------------> Safe Error Report
     |-- confirmed_incident --> Timeline -> Investigate -> Diagnose (Strategies + Optional LLM/CB)
                             -> Validate Evidence IDs -> Recommend (Strategy Rules)
                             -> Build & Validate Approval Package -> Finalize Report (JSON + MD)
```

## Step 5 — Choose Database

- **Prototype (implemented):** Stateless local filesystem bundles (`data/`) + JSON/Markdown exports (`outputs/`). No database dependency keeps setup one-command and reproducible.
- **Production target:**
  - **PostgreSQL** for structured incident metadata, investigation state, approval decisions, and audit traces (ACID transactions for human approval gate).
  - **Object Storage (S3/GCS)** for immutable raw/redacted bundles and exported packages.
  - **Recommended indexes:**
    - `investigations(incident_id, created_at DESC)`
    - `investigations(classification_label, status, created_at DESC)`
    - `approvals(status, requested_at ASC)` (partial index `WHERE status = 'pending'`)
    - `evidence_items(investigation_id, source_type, timestamp)`
    - GIN index on `evidence_items(metadata)` for component/run queries
  - **Read replicas:** Route dashboard list/search queries and historical analytics to read replicas; keep approval writes and investigation creation on the primary.

## Step 6 — Add Cache

- **Implemented:** `app/utils/cache.py` (`BoundedTTLCache`) — thread-safe LRU + TTL cache integrated optionally into `BundleAdapter` keyed by bundle directory path + file `(name, mtime_ns, size)` fingerprint (zero stale reads).
- **Production target:** Distributed **Redis** cache for repeated unchanged bundle hashes, read-only dashboard summaries, and idempotent deterministic/LLM response memoization keyed on `(bundle_sha256, prompt_version, model)`.

## Step 7 — Add Load Balancing

- **Prototype:** Single local Streamlit/Python process (documented limitation — no fake load balancer).
- **Production target:** Stateless API/worker replicas behind an L7 load balancer (ALB / Cloud Load Balancing / Envoy) with TLS termination, `/healthz` + `/readyz` probes, and autoscaling on queue depth / CPU.

## Step 8 — Add Messaging & Async Processing

- **Implemented:** `app/utils/async_runner.py` (`AsyncInvestigationDispatcher` using bounded `ThreadPoolExecutor`), `InvestigationEventBus` (live Observer pattern wired into `make_investigation_nodes()` decorator emitting one secret-free event per graph stage), and `InvestigationAPIService` (`202 Accepted` async intake publishing to `QueuePublisher`).
- **Production target:** Alert ingestion publishes to a durable queue (**Pub/Sub / SQS / Kafka**) so webhook intake returns `202 Accepted` in `< 50 ms` while worker consumers run bounded LLM investigations off the synchronous request path, with a Dead-Letter Queue (DLQ) for poison bundles.

## Step 9 — Handle Failures

- **Implemented:** Per-source fault isolation (corrupt/missing source yields `partial`/`failed` without crashing), bounded LLM timeouts & retries, **`CircuitBreaker`** (`closed -> open -> half_open`) preventing cascading waits on degraded LLM endpoints, automatic fallback to deterministic diagnosis, `safe_error_report` immediate abort on policy violation, observer error isolation.
- **Production target:** Persistent workflow checkpointing, exponential backoff with jitter, idempotency keys on alert ingestion, DLQ replay with human inspection.

## Step 10 — Security

- Immutable `ToolPolicy` read-only allowlist; zero write/shell/deploy tools.
- Single-pass pre-LLM and pre-export secret/PII redaction (`app/security/redaction.py`).
- `<untrusted_evidence>` delimiter escaping + advisory prompt-injection detection.
- Filesystem containment (`is_relative_to`), symlink escape blocking, zip-slip protection, size caps, and safe output filename validation.
- **Production target:** OIDC/SSO authentication, RBAC separating viewer vs approver roles, KMS/Secret Manager for API keys, mTLS between services, immutable append-only audit logs.

## Step 11 — Identify Bottlenecks

1. **External LLM latency** (`1–5 s` typical vs `~15 ms` deterministic core) — mitigated via `CircuitBreaker`, bounded timeouts, and async dispatch design.
2. **Regex redaction on large bundles** — mitigated by eliminating the double redaction pass in `redact_evidence_node()` (single pass via `build_untrusted_evidence_bundle()`).
3. **Unbounded UI table rendering** — mitigated via `app/utils/pagination.py` wired into Streamlit Evidence Explorer (25/50/100 rows/page).
4. **Single-process Streamlit runtime** — acceptable for solo demo; production splits UI from stateless FastAPI workers.

## Step 12 — Discuss Trade-offs

| Decision | Chosen | Alternative | Trade-off |
|---|---|---|---|
| Orchestration | Single LangGraph DAG | Autonomous multi-agent swarm | Simpler, cheaper, deterministic routing vs slightly less open-ended exploration |
| Reasoning core | Deterministic rules + optional bounded LLM | LLM-only agent | Zero hallucinated IDs, offline reproducibility vs less free-form prose |
| Confidence | Transparent capped rubric | Self-reported LLM % | Honest & auditable vs not statistically calibrated probability |
| Storage | Local bundles + JSON/MD | Embedded SQLite / Postgres | Zero-setup portability for judges vs no multi-user persistence |
| Execution model | Read-only advisor (`applied=False`) | Auto-remediation | Eliminates unsafe blast radius vs requires human operator to execute |
| Caching | In-process `BoundedTTLCache` | Redis | Zero external infra vs single-process cache scope |
