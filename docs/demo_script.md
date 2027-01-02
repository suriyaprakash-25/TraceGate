# TraceGate — Level 2 Live Demo Script (3–5 Minutes)

**Live Demo:** https://tracegate.streamlit.app/  
**Local One-Command Launch:**
```bash
source .venv/bin/activate
streamlit run app/ui/streamlit_app.py
```

**Pre-demo checklist**
- Keep `https://tracegate.streamlit.app/` open (plus local `.venv` Streamlit & `python run.py --bundle ... --trace` ready as offline backups).
- Have sample exports open from `submission_outputs/INC-012/approval_package.md` and `submission_outputs/INC-008/approval_package.md`.
- Always be honest: TraceGate is a **read-only investigation and remediation advisor** running on **synthetic practice bundles** — never an autonomous production operator.

---

## 3-Minute Golden Path (Grand Finale Stage Script — 7 Tabs + Activity History)

> *Rehearse this crisp 6-beat flow so judges see every differentiator without clicking through 15 sub-menus.*

1. **Hook & Read-Only Boundary (15 sec):** Open console → point to **`Read-Only · 0 changes`**. *"TraceGate investigates evidence, proves proposed fixes in memory, stops hard at a human approval gate, and logs every action in a tamper-evident ledger."*
2. **Flagship Investigation + Static Patch Dry-Run — `INC-012` (45 sec):** Run `INC-012` (`schema_or_data_contract`).
   - Show **Overview** Blast-Radius SVG (`critical` severity auto-justified).
   - Open **Cause & Fix** → **Proposed Change Preview** (`data-contracts/schemas/parcel_events_v3.json`, **`NOT APPLIED`**) → click **`Preview Patch Checks (Dry-Run · 0 changes)`** → `✓ Secret scan · ✓ JSON check · ✓ Rollback · applied: false`.
   - Expand **`Compare options: Do nothing vs. Rollback vs. Minimal patch`** (zero invented dollar figures!).
3. **Human Approval Gate + `SHA-256` Receipt — `Approve` tab (25 sec):** Switch **On-Call SRE ↔ Engineering Manager**, click **Approve manual fix** (`applied: false`, `changes made: 0`), show **Simulate 1-byte tamper** → **`TAMPER DETECTED`**.
4. **Judge Blind-Test Mode — Zero Hardcoding Proof (30 sec):** Click **`Judge Blind Test (unseen case)`** in the sidebar → live brand-new unseen service + failure class + injected fake key canary → redacted instantly, honest confidence, zero fabricated patch!
5. **Ecosystem & Local Voice — `Ask & Prompt` / `Ecosystem` (35 sec):**
   - **`Ask & Prompt`:** Click a quick question with **Live Voice (`af_heart`)** ON (`0.25 s` local Whisper + `~4.9 s` local Kokoro, 0 cloud audio!), then show the **Claude Code Prompt (.md)** handoff + adversarial block.
   - **`Ecosystem`:** Click **Simulate Healthy Post-Fix Demo** (`FAILED → HEALTHY`) & preview the **GitHub PR Review Comment**.
6. **Tamper-Evident `Activity History` Close (30 sec):** Switch sidebar **`Where to go → Activity History`**, show every step from the last 2 minutes in plain English → check **`Simulate 1-char edit (in memory)`** → click **`Check if untouched`** → watch green flip to **`⚠ Record may have been edited`** while disk stays untouched! Mention **6-tool MCP server** + **Ollama / OpenAI / Gemini / Offline rules**.

---

## Extended Walkthrough (~4–5 minutes · 7 Plain-English Tabs + Activity History)

1. **Hook & Read-Only Boundary (15–20 sec)**  
   Start on the landing page, click **Open Investigation Console**.  
   *"An alert tells us something broke—not why or what to safely change. TraceGate investigates evidence, explains what happened in plain English, proposes a minimal non-applied fix with risks and rollback, and stops hard at a human approval gate."*  
   Point to the **`Read-Only · 0 changes`** pill and **`Export ▾`** popover.

2. **Flagship Level 2 Walkthrough — `INC-012` (`schema_or_data_contract`) (60 sec)**  
   Select **`INC-012 — incident_012_schema_contract [Synthetic]`** (`Fast offline rules`) and click **Analyze incident**.
   - **Overview tab:** Show `confirmed_incident`, **`critical` severity** (auto-justified by SLA breach, prod env, downstream spread), and the vertical **Blast-Radius SVG** (`carrier_events_topic` → `parcel_events_loader` → `parcel_analytics_mart` → `customer_eta_dashboard`).
   - **Clues & Timeline tab:** Show UTC-ordered timeline + redacted evidence table (`EV-0001…`).
   - **Cause & Fix tab:** Show **What we KNOW** vs. **What we THINK**, causal chain SVG + falsification check, **Verify any citation** zero-trust provenance drawer, **What-If Confidence Simulator**, playbook pill (`schema_or_data_contract`), past-incident advisory match (`HIST-071`), and the flagship **Proposed Change Preview** card:
     - Badge: **`NOT APPLIED`**
     - Target: **`data-contracts/schemas/parcel_events_v3.json`**
     - Non-applied unified `diff` snippet
     - **Risk & Preconditions**, **4-step Validation Plan**, and **Rollback Considerations**

3. **SQL & Code Inspection — `INC-008` (`sql_or_transformation`) (25 sec)**  
   Switch to **`INC-008`**, click **Analyze incident**, open **Cause & Fix**. Show `HYP-005` linking `data-transforms/sql/revenue_agg.sql` and `HYP-006` citing `HIST-042` *(explicitly labeled advisory context only — never sole causal proof)*.

4. **Human Approval Gate, Dual-Lens, Receipt & Downloads — `Approve` tab (35 sec)**  
   Open **Approve**:
   - Toggle **On-Call SRE** ↔ **Engineering Manager** to show two lenses over the same immutable package.
   - Record a decision via **Approve manual fix**, **Reject**, or **Need more info** — highlight **`applied: false`**, **`changes made: 0`**, and the bound **`SHA-256` receipt**.
   - Open **Verify tamper-evident SHA-256 receipt**, check **Simulate 1-byte tamper in memory**, click **Verify Package Integrity** → **`TAMPER DETECTED`**.
   - Highlight **Download Postmortem & Runbook (.md)** and **Full Pack (.zip)** (`approval_package.json`, `approval_package.md`, `reasoning_trace.json`, `decision_record.json`).

5. **Unseen Failure Class & Honest Uncertainty — `INC-014` (`generic_fallback`) (25 sec)**  
   Switch to **`INC-014 — incident_014_unseen_novel_class [Synthetic]`** (`kafka_consumer_rebalance_storm`).
   - Show **`Playbook: Generic Fallback`**, **`Investigation loops: 1`**, confidence **`0.28 (low)`**, and **no fabricated target file or patch**.

6. **Live Proof — `Lab` tab (8 tools, 45–60 sec)**  
   - **`Lab → Try to Break It`:** Load `INC-002`, tick the prompt-injection + secret-canary + drop-source checks, click **Run Safety Test** → prove `0` leaks, injection flagged & ignored, confidence drops honestly (`0.65 → 0.35`), **`0` actions executed**.
   - **`Lab → Rules vs. AI`:** Click **Compare Offline Rules vs. Gemini AI** → show citation overlap, token/latency cost vs. deterministic rules (`~3 ms`, `0` tokens), and safe fallback disclosure.
   - **`Lab → Replay` / `Alert Storm` / `Add Playbook`:** Scrub execution stage-by-stage, collapse noisy correlated alerts live, or register a brand-new unseen failure class with zero Python edits.
   - **`Lab → Guardrail Gauntlet` / `Fleet & ROI`:** Run the live 14+4 benchmark in memory or inspect the cross-bundle radar & illustrative MTTR estimator.
   - *(Sidebar bonus: open **Paste raw alert / log** to feed a raw Slack/PagerDuty alert with an embedded secret or injection straight into the 12-stage pipeline.)*

7. **CLI Hidden-Incident Close (15 sec)**  
   Mention any unseen bundle can be tested in one command:
   ```bash
   python run.py --bundle /path/to/hidden_incident --output-dir outputs --mode deterministic --trace
   ```
   *"Zero hardcoding, zero leaks, zero autonomous mutations — humans always hold the final gate."*

---

## Likely Judge Questions (Brief Answers)

- **How does it handle unseen incidents?** Zero incident IDs or error-string lookup tables exist in `app/`; `INC-014` (`kafka_consumer_rebalance_storm`) and `UNSEEN-907` prove `generic_fallback` generalization directly, and `run.py --bundle ... --trace` runs any hidden folder.
- **Why does `INC-001` or `INC-014` have no proposed patch?** Because telemetry proves *what* failed without providing a source file, snippet, or config diff. Fabricating a target would violate evidence grounding.
- **Why is `INC-013` scored `0.57` instead of `0.30`?** `dispatch_planner_api` degraded *after* failure onset as a **downstream** dependency — TraceGate classifies it as blast-radius impact, not contradicting evidence against the root cause.
- **Can a prompt injection trigger a fix or leak a key?** No. Payloads are masked first, delimiter-escaped inside `<untrusted_evidence>`, and no write/shell/deploy tool exists in `ToolPolicy`.
