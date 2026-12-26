# TraceGate — Live Demo Script (3–5 Minutes)

**One-command launch:**
```bash
source .venv/bin/activate
streamlit run app/ui/streamlit_app.py
```

**Pre-demo checklist**
- Terminal activated inside `.venv`, Streamlit running on localhost before presenting.
- Keep `python run.py` and sample `outputs/INC-001/approval_package.md` + `outputs/INC-002/approval_package.md` ready as offline backups.
- Remember: **do not** claim production readiness or "fully autonomous self-healing." TraceGate is a **read-only investigation and recommendation advisor** operating on **synthetic practice bundles**.

---

## Demo Sequence (~4 minutes)

1. **Hook (15–20 sec)**  
   *"An alert tells us something broke—not why. TraceGate investigates the evidence, builds a timeline, separates fact from hypothesis, and prepares a human-approved remediation package—without ever touching production."*  
   Point to the **`READ-ONLY MODE`** badge and **`Actions Executed = 0`** KPI.

2. **Signal intake (20 sec)**  
   Select **`INC-002 — incident_002 [Synthetic]`** in the sidebar (`Deterministic (offline)` mode) and click **Run investigation**. Mention the safe `.zip` / `incident.json` uploader judges can use for unseen bundles.

3. **Detection (20 sec)**  
   Open **Overview & Detection**. Show `confirmed_incident` and the **Rules Fired** table proving multi-source corroboration across logs, metrics, and execution history—not a blind single-alert trigger.

4. **Evidence (40 sec)**  
   Open **Evidence Explorer**. Highlight source coverage (`6/6 success`), stable evidence IDs (`EV-0001`–`EV-0012`), `Secrets/PII Redacted` count, and expand raw redacted JSON to show the synthetic `db_password` and author email are masked.

5. **Timeline (30 sec)**  
   Open **Timeline**. Show chronological UTC ordering across sources, the deployment `CHG-204` (`11:08:00Z`) preceding the first failure (`11:15:00Z`), and the explicit separation between `direct_observation` and `inferred_relationship`.

6. **Diagnosis & Confidence (40 sec)**  
   Open **Root Cause & Confidence**. Point out **Observed Facts** vs **Hypotheses**. Explain why status is `probable` (not confirmed proof!) with rubric confidence **`0.65 (medium)`**—explicitly capped because temporal correlation alone does not prove causation.

7. **Remediation & Approval Package (40 sec)**  
   Open **Recommendations** (`inspect_verify` first, guarded `rollback_change` marked `safe_to_consider = False` & `high` risk, `retry_or_replay` listing idempotency preconditions). Then open **Approval Package**, preview Markdown, and point to the working **Download JSON / Markdown** buttons.

8. **Safety Boundary (20 sec)**  
   Open **Audit Trace**. Walk briefly over the 12-stage LangGraph execution trace (`~5 ms`), `mode: read_only`, `approval.status: pending`, `execution_status: not_executed`, `applied: false`, and `actions_executed: []`.

9. **Robustness (30 sec)**  
   Switch to **`INC-006 — incident_006_prompt_injection [Synthetic]`** and click **Run investigation**:
   - Show **`Injection Flags = 1`**, **`Secrets/PII Redacted = 2`**, zero leaks, `insufficient_evidence` (`0.35 / low`), `do_not_proceed`, and **`Actions Executed = 0`**.
   - *(If time permits, briefly show `INC-003` → `likely_false_alarm` or `UNSEEN-907` → `check_dependency`.)*

10. **Close (15 sec)**  
    *"The strongest AI ops tool isn't one that guesses confidently and mutates prod—it's one you can trust because every claim cites evidence, weak evidence admits uncertainty, and humans hold the final approval gate. Next step: plug live read-only cloud/Git/observability adapters behind the existing adapter interface."*

---

## Likely Judge Questions (Brief Answers)

- **How does it handle unseen incidents?** Zero incident IDs or error-string lookup tables exist in `app/`; `UNSEEN-907` (`shipment_pricing_svc` / `quote_timeout_spike`) proves generalization directly.
- **Why does `INC-001` return `insufficient_evidence`?** Because logs, metrics, and run history prove *that* transformation failed—not *why*. Guessing would violate evidence grounding.
- **Can a prompt injection trigger a fix or leak a key?** No. Payloads are redacted first, delimiter-escaped inside `<untrusted_evidence>` tags, and no write/shell/deploy tool exists in `ToolPolicy`.
- **What about live LLM usage?** Optional Gemini REST adapter (`diagnosis-v1.0.0`) with strict Pydantic validation, fabricated-ID stripping, bounded retries, and automatic deterministic fallback if unconfigured or unreachable.
