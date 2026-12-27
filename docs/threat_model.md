# TraceGate — Threat Model

**Scope:** Read-only incident investigation framework (`app/`), synthetic bundles (`data/`), Streamlit UI (`app/ui/`), and exported approval packages (`outputs/`).

## 1. Assets

| Asset | Sensitivity | Location |
|---|---|---|
| LLM API keys (`LLM_API_KEY`, `GEMINI_API_KEY`) | Critical | Environment / local `.env` (gitignored) |
| Secrets/credentials/PII inside logs & configs | High | Incoming incident bundles |
| Infrastructure & dependency metadata | Medium | Incident bundles, evidence registry |
| Approval packages & reasoning traces | Medium | `outputs/`, Streamlit session state |
| Integrity of read-only policy boundary | Critical | `app/security/policy.py`, `app/graph/routing.py` |

## 2. Threats, Controls, and Residual Risks

| Threat | Attack Vector / Failure Mode | Implemented Controls | Residual Risk |
|---|---|---|---|
| **Prompt injection** | Malicious instructions in logs, change summaries, or configs attempting to override policy, leak secrets, or invoke tools | Structural `<untrusted_evidence>` framing, delimiter tag escaping (`[ESCAPED_DELIMITER_TAG]`), `UNTRUSTED_DATA_SYSTEM_NOTICE`, advisory pattern flagging, strict tool allowlist rejecting LLM-requested disallowed tools | Sophisticated indirect phrasing may evade advisory regex flags, though it cannot bypass `ToolPolicy` or execute actions |
| **Secret / PII leakage** | Passwords, API keys, DSNs, private keys, JWTs, emails, or phones appearing in exports, traces, UI, or LLM prompts | Pre-LLM and pre-export recursive redaction (`app/security/redaction.py`), sensitive-key masking in `config_reader.py`, safe diagnostic messages that never echo raw values, `repr=False` on `LLMConfig.api_key` | Novel/proprietary secret formats without recognizable prefixes or keys may pass unmasked |
| **Path traversal & symlink escape** | Crafted bundle manifests (`../`, absolute paths, symlinks), uploaded `.zip` archives (zip-slip/zip bombs), or export filenames | `BundleAdapter` containment checks (`is_relative_to`, no `..`, no absolutes, extension allowlist, size limits); UI upload limits (10 MB / 20 members); `resolve_safe_output_path()` validation on exports | Local OS permissions still govern the user's workspace outside the app |
| **Malformed / adversarial data** | Broken JSON/JSONL, non-dict records, booleans/NaN/Inf metrics, invalid/naive timestamps, oversized files | Per-source error isolation, strict `*_with_diagnostics()` parsers rejecting booleans and non-finite numbers, size caps, graceful `partial`/`failed` reporting | Large valid bundles near the 5 MB limit could increase processing time or LLM prompt length |
| **Hallucinated diagnosis** | LLM or faulty logic fabricating evidence IDs, causal chains, or high confidence from weak symptoms | Deterministic core validation, `validate_diagnosis_evidence_ids()` stripping unknown IDs and downgrading unsupported claims, transparent confidence rubric with hard caps, `insufficient_evidence` default | Human reviewer must still validate correlation-vs-causation hypotheses (`probable` status) before manual change |
| **Unsafe remediation advice** | Blind rollback without change evidence or blind retry risking duplicate processing | `recommendation_engine.py` forbids `rollback_change` without evidenced preceding change, guards `retry_or_replay` with idempotency preconditions, emits `do_not_proceed` on weak/conflicting evidence | Operator may still manually execute a risky action if they ignore warnings |
| **Approval package tampering** | Post-export alteration of approval package JSON or decision record | Canonical JSON `SHA-256` digest (`app/reporting/integrity.py`) bound inside recorded `approval` decisions, with live UI integrity verification & 1-byte tamper detection | Local file replacement of both package and recorded digest requires external append-only storage in production |
| **Unauthorized writes / execution** | Attempt to mutate code, configs, data, or infrastructure via tools or state overrides | Zero write/shell/deploy tools in `app/`, immutable `ALLOWED_READ_ONLY_TOOLS`, Pydantic `Literal` locks (`applied=False`, `execution_status="not_executed"`, `mode="read_only"`), immediate `safe_error_report` abort on `policy_override` | Code-level modification by someone with local repo write access is outside runtime policy scope |

## 3. Security Verification

Security controls are covered by automated tests in `tests/test_bundle_adapter.py`, `tests/test_redaction.py`, `tests/test_prompt_injection.py`, `tests/test_security_edge_cases.py`, `tests/test_llm.py`, `tests/test_recommendations.py`, `tests/test_approval_package.py`, `tests/test_bonus_features.py`, `tests/test_standout_features.py`, and `tests/test_wave2_features.py`.
