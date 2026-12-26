# TraceGate — System Architecture (12-Step HLD)

This document follows the 12-step High-Level Design process and **honestly separates** what is **implemented locally in this prototype** from the **production target architecture** for hosted multi-tenant deployment.

---

## Step 1 — Requirements

- **Functional:** Signal intake & validation, 4-label classification, read-only multi-source evidence collection (6 source types), secret/PII redaction, chronological timeline, evidence-grounded RCA with honest uncertainty, guarded non-executing recommendations, JSON + 13-section Markdown approval packages, Streamlit UI, optional bounded LLM synthesis.
- **Non-Functional:**
  - *Performance:* `< 50 ms` deterministic P95 on standard bundles (`~15–20 ms` measured); linear scaling with bounded memory.
  - *Security:* Zero write/shell/deploy tools, immutable read-only allowlist, pre-LLM redaction, untrusted-data framing, path traversal/symlink/zip-slip/size guards.
  - *Reliability:* Deterministic offline fallback, per-source fault isolation, bounded retries, circuit breaker, thread-safe stateless runs.
  - *Usability:* One-command Streamlit launch, paginated evidence explorer, downloadable JSON/Markdown.

## Step 2 — Estimate Scale

**Measured local prototype baseline (Apple Silicon, Python 3.11.18, deterministic mode):**
- Standard practice bundle (3–12 records): `5.5–20.6 ms` mean, `339 KiB` peak memory, `~77.6 inv/s` single-threaded, `~255 inv/s` (4 threads).
- Large bundle (1,600 records): `~255 ms`, `4.65 MiB` peak memory.

**Hypothetical production scale target (for capacity planning):**
- 5,000 alerts/day (~0.06 avg RPS, ~2 RPS burst at 30x spike).
- Average bundle: 200 KB compressed / ~1 MB uncompressed → ~1 GB/day raw bundles (~365 GB/year in object storage).
- LLM budget (if enabled for 20% confirmed incidents = 1,000/day): ~2k input + 500 output tokens/call = ~2.5M tokens/day.

## Step 3 — Major Components

- **Implemented:** `app/ui/` (Streamlit), `app/main.py` (Facade), `app/graph/` (12-stage LangGraph orchestrator), `app/adapters/` (`BundleAdapter`), `app/tools/` (6 readers + `ReaderRegistry`), `app/engines/` (evidence, timeline, classification, confidence, Strategy-based diagnosis & recommendations), `app/security/` (`redaction`, `untrusted_content`, `ToolPolicy`), `app/llm/` (`LLMClientFactory`, `GeminiClient`, versioned prompts), `app/reporting/` (JSON + Markdown exporters), `app/core/interfaces.py` (`Protocol` contracts), `app/utils/` (`time_utils`, `constants`, `BoundedTTLCache`, `paginate`, `CircuitBreaker`, `InvestigationEventBus`, `AsyncInvestigationDispatcher`).
- **Production target additions:** FastAPI stateless API tier, background worker pool, Postgres + object storage, Redis cache, OIDC/SSO gateway.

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

- **Implemented:** `app/utils/async_runner.py` (`AsyncInvestigationDispatcher` using bounded `ThreadPoolExecutor`) for non-blocking concurrent batch investigations and `InvestigationEventBus` (Observer pattern) for decoupled telemetry/audit listeners.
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
