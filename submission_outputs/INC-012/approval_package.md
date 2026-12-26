# TraceGate — Incident Approval Package (INC-012)

> **READ-ONLY GUARANTEE:** Read-only — recommendations only. Actions executed: **0**. Human approval: **PENDING**.

- **Investigation ID:** `INV-4C9330765A`
- **Generated At:** `2026-12-26T01:12:06.005561Z`
- **Schema Version:** `1.0`

## 1. Incident Summary

- **Incident ID:** `INC-012`
- **Component:** `parcel_events_loader`
- **Environment:** `production`
- **Signal:** `schema_contract_violation` (source: `data_contract_monitor`, time: `2026-12-21T08:15:00Z`)
- **Data Type:** Synthetic practice data
- **Summary:** Retrieved 10 evidence record(s). Failure symptoms were observed across application_log, execution_history (earliest failure: EV-0002).

## 2. Classification and Reasons

- **Label:** `confirmed_incident`
- **Is Incident:** `True`
- **Reason:** Abnormal signal is corroborated across multiple independent sources (application_log, execution_history).

| Rule | Outcome | Detail |
|---|---|---|
| `RULE_REQUIRED_FIELDS` | `pass` | All required incident and signal fields present |
| `RULE_SIGNAL_TYPE_AND_SOURCE` | `pass` | Validated signal 'schema_contract_violation' from source 'data_contract_monitor' |
| `RULE_TIMESTAMP_FORMAT` | `pass` | Signal timestamp parsed as timezone-aware UTC |
| `RULE_SOURCE_AVAILABILITY` | `info` | 6 available source(s), 10 evidence record(s) |
| `RULE_EVIDENCE_CORROBORATION` | `confirmed` | Failure corroborated across 2 independent source types: application_log, execution_history |
| `RULE_SEVERITY_ASSESSMENT` | `info` | Severity 'critical': Derived from: SLA breach detected (+2); environment=production (+1); downstream spread=2 component(s) (+1) (score=4). |
| `RULE_ALERT_GROUPING` | `info` | Grouped 1 alert(s) into GRP-001 for (parcel_events_loader, production). |

## 3. Severity and Impact Estimate

- **Severity:** `critical`
- **Basis:** Derived from: SLA breach detected (+2); environment=production (+1); downstream spread=2 component(s) (+1) (score=4).
- **Downstream Impact:** 2 downstream component(s): parcel_analytics_mart, customer_eta_dashboard
- **Caveat:** Impact estimate is limited to available bundle metadata; live SLA breach and downstream consumer counts are not independently verified.

### Blast-Radius Graph Summary

- **Upstream Dependencies:** `carrier_events_topic`
- **Downstream Impacted:** `parcel_analytics_mart`, `customer_eta_dashboard`
- **Unhealthy Upstream:** `carrier_events_topic`

## 4. Timeline

| Timestamp | Type | Observation | Evidence |
|---|---|---|---|
| `2026-10-18T11:20:00Z` | `observation` | Historical incident 'HIST-071' (domain: schema_or_data_contract) on 'parcel_events_loader': Upstream carrier schema bump changed numeric field encoding to string before consumer migration | `EV-0010` |
| `2026-12-21T07:55:00Z` | `change_event` | Change 'CHG-412' (schema_migration) on component 'parcel_events_loader' version v3.1 -> v3.2: Upstream carrier feed serialized weight_kg as quoted string in contract v3.2 | `EV-0005` |
| `2026-12-21T07:55:00Z` | `observation` | Source file 'schemas/parcel_events_v3.json' in repository 'data-contracts' (commit c9f12a3b4d5e): Strict FLOAT64 enforcement on weight_kg rejected quoted string payloads from v3.2 producer | `EV-0009` |
| `2026-12-21T08:05:00Z` | `dependency_degraded` | Dependency 'carrier_events_topic' (upstream) reported status DEGRADED | `EV-0006` |
| `2026-12-21T08:12:00Z` | `observation` | Started loading parcel_events partition 2026-12-21 | `EV-0001` |
| `2026-12-21T08:14:30Z` | `failure` | Contract validation failed: column 'weight_kg' expected FLOAT64, received STRING | `EV-0002` |
| `2026-12-21T08:15:00Z` | `failure` | Batch aborted to protect downstream parcel_analytics_mart | `EV-0003` |
| `2026-12-21T08:16:00Z` | `dependency_degraded` | Dependency 'parcel_analytics_mart' (downstream) reported status DEGRADED | `EV-0007` |
| `2026-12-21T08:17:00Z` | `dependency_degraded` | Dependency 'customer_eta_dashboard' (downstream) reported status DEGRADED | `EV-0008` |
| `unknown-time` | `failed_run` | Execution run 'RUN-1201' for component 'parcel_events_loader' ended with status FAILED | `EV-0004` |

## 5. Root-Cause Hypothesis and Causal Chain

- **Diagnosis Status:** `probable`
- **Failure Domain:** `schema_or_data_contract`
- **Playbook Used:** `schema_or_data_contract` | **Investigation Loops:** `0`
- **Earliest Failure Evidence:** `EV-0002`
- **Root-Cause Hypothesis:** A recent change occurred prior to failure onset and is the leading candidate cause (temporally associated, not yet confirmed).

### Similar Past Incidents (Advisory Context Only)

- **`EV-0010`** (evidence: `EV-0010`, score: `n/a`): Historical overlap

### Causal Chain

1. **[direct_observation]** Change 'CHG-412' (schema_migration) on component 'parcel_events_loader' version v3.1 -> v3.2: Upstream carrier feed serialized weight_kg as quoted string in contract v3.2 *(evidence: `EV-0005`)*
2. **[direct_observation]** Source file 'schemas/parcel_events_v3.json' in repository 'data-contracts' (commit c9f12a3b4d5e): Strict FLOAT64 enforcement on weight_kg rejected quoted string payloads from v3.2 producer *(evidence: `EV-0009`)*
3. **[direct_observation]** Dependency 'carrier_events_topic' (upstream) reported status DEGRADED *(evidence: `EV-0006`)*
4. **[direct_observation]** Contract validation failed: column 'weight_kg' expected FLOAT64, received STRING *(evidence: `EV-0002`)*
5. **[direct_observation]** Batch aborted to protect downstream parcel_analytics_mart *(evidence: `EV-0003`)*
6. **[direct_observation]** Dependency 'parcel_analytics_mart' (downstream) reported status DEGRADED *(evidence: `EV-0007`)*
7. **[direct_observation]** Dependency 'customer_eta_dashboard' (downstream) reported status DEGRADED *(evidence: `EV-0008`)*
8. **[direct_observation]** Execution run 'RUN-1201' for component 'parcel_events_loader' ended with status FAILED *(evidence: `EV-0004`)*

### Correlation vs. Causation Notes

- A recorded change occurred before or at the first observed failure; this is a temporal association, not confirmed proof of causation.
- Dependency degradation precedes or aligns with failure onset; verify error propagation before confirming root cause.
- Retrieved source file(s) (data-contracts/schemas/parcel_events_v3.json) precede or align with failure onset; verify code/SQL diff before confirming causation.
- Historical context: 1 similar past incident record(s) retrieved (EV-0010). Similarity is advisory context only and does not prove causation.

## 6. Confidence Assessment

- **Score:** `0.57` (**medium**)
- **Calibrated Probability:** `False` (transparent engineering estimate)
- **Rationale:** Score 0.57 (medium) from transparent rubric: evidence quality 0.25, independent corroboration 0.25 (3 source type(s)), causal depth 0.12 (correlational), temporal ordering 0.05, contradiction penalty -0.00, missing-source penalty -0.10.

## 7. Supporting and Contradicting Evidence

### Supporting Evidence

- **`EV-0005`** (`changes` / `change_history`, `2026-12-21T07:55:00Z`): Change 'CHG-412' (schema_migration) on component 'parcel_events_loader' version v3.1 -> v3.2: Upstream carrier feed serialized weight_kg as quoted string in contract v3.2
- **`EV-0002`** (`logs` / `application_log`, `2026-12-21T08:14:30Z`): Contract validation failed: column 'weight_kg' expected FLOAT64, received STRING
- **`EV-0003`** (`logs` / `application_log`, `2026-12-21T08:15:00Z`): Batch aborted to protect downstream parcel_analytics_mart
- **`EV-0004`** (`execution_history` / `execution_history`, `unknown-time`): Execution run 'RUN-1201' for component 'parcel_events_loader' ended with status FAILED

### Contradicting Evidence

_None identified._

## 8. Missing Evidence

- `metrics`
- `configuration`

## 9. Recommended Next Steps & 10. Risk, Preconditions, Rollback, Verification

### REC-001: Verify the leading hypothesis before making any change

- **Category:** `inspect_verify` | **Risk:** `low` | **Safe to consider:** `True`
- **Target Component:** `parcel_events_loader`
- **Target File / Config:** `none identified in evidence` | **Patch Status:** `proposed_not_applied`
- **Impacted Components:** `parcel_analytics_mart`, `customer_eta_dashboard`
- **Execution Status:** `not_executed` | **Applied:** `False` | **Human Approval Required:** `True`
- **Description:** Perform read-only verification of the leading candidate cause, inspecting diffs, detailed error output, and impacted downstream components.
- **Rationale:** A recent change occurred prior to failure onset and is the leading candidate cause (temporally associated, not yet confirmed).
- **Evidence References:** `EV-0005`, `EV-0002`, `EV-0003`, `EV-0004`
- **Expected Outcome:** Confirm or rule out the leading hypothesis with minimal risk.
- **Risk Notes:** Read-only verification introduces no production mutation risk.
- **Preconditions:** Read-only access to detailed logs, diffs, and downstream checks.
- **Rollback Considerations:** Not applicable — no changes are performed.
- **Verification Steps:** Confirm the observed failure matches the suspected mechanism.; Record findings and confirm blast radius before seeking remediation approval.

### REC-002: Review minimal proposed change for data-contracts/schemas/parcel_events_v3.json (not applied)

- **Category:** `correct_data_or_schema` | **Risk:** `medium` | **Safe to consider:** `False`
- **Target Component:** `parcel_events_loader`
- **Target File / Config:** `data-contracts/schemas/parcel_events_v3.json` | **Patch Status:** `proposed_not_applied`
- **Impacted Components:** `parcel_analytics_mart`, `customer_eta_dashboard`
- **Execution Status:** `not_executed` | **Applied:** `False` | **Human Approval Required:** `True`
- **Description:** Evidence-grounded proposal targeting `data-contracts/schemas/parcel_events_v3.json` based on read-only repository inspection. Validate and refine the minimal fix manually in a non-production branch before requesting deployment approval.
- **Rationale:** Target `data-contracts/schemas/parcel_events_v3.json` is directly derived from retrieved read-only evidence (EV-0009, EV-0005, EV-0002, EV-0003, EV-0004). Proposal only — TraceGate never edits files or executes changes.
- **Evidence References:** `EV-0009`, `EV-0005`, `EV-0002`, `EV-0003`, `EV-0004`
- **Expected Outcome:** Address the evidenced defect with minimal blast radius after human review and validation.
- **Risk Notes:** Change proposal carries medium operational risk pending manual diff review. Traced downstream impact (2): parcel_analytics_mart, customer_eta_dashboard. Mandatory human approval required.
- **Preconditions:** Verify the cited evidence and exact target `data-contracts/schemas/parcel_events_v3.json` with the component owner.; Confirm schema, contract, and backward compatibility against downstream consumers.; Obtain explicit human approval before editing any repository, config, or deployment.
- **Rollback Considerations:** Preserve the previous commit/version of `data-contracts/schemas/parcel_events_v3.json` before any approved change. If validation or post-change checks fail, revert to the prior artifact subject to engineer approval.
- **Verification Steps:** Test the proposed change against representative input data covering the failing condition.; Verify schema and interface compatibility with upstream/downstream components.; Execute a dry run in a non-production/staging environment.; Confirm output data quality, error rate, and pipeline completion before production sign-off.

```diff
--- a/data-contracts/schemas/parcel_events_v3.json
+++ b/data-contracts/schemas/parcel_events_v3.json
@@ commit:c9f12a3b4d5e (EV-0009) @@
- {"name": "weight_kg", "type": "FLOAT64", "mode": "REQUIRED"}
+ # REVIEW (schema_or_data_contract): validate & propose minimal safe fix
+ # Evidence note: Source file 'schemas/parcel_events_v3.json' in repository 'data-contracts' (commit c9f12a3b4d5e): Strict FLOAT64 enforcement on weight_kg rejected quoted string
# STATUS: PROPOSED ONLY — NOT APPLIED (human approval required)
```

### REC-003: Consider rolling back the evidenced recent change (recommendation only)

- **Category:** `rollback_change` | **Risk:** `high` | **Safe to consider:** `False`
- **Target Component:** `parcel_events_loader`
- **Target File / Config:** `parcel_events_loader (CHG-412)` | **Patch Status:** `proposed_not_applied`
- **Impacted Components:** `parcel_analytics_mart`, `customer_eta_dashboard`
- **Execution Status:** `not_executed` | **Applied:** `False` | **Human Approval Required:** `True`
- **Description:** If human review confirms the preceding change introduced the failure, prepare a controlled rollback to the previous known-good version. TraceGate will NOT execute this rollback.
- **Rationale:** Change-history evidence precedes failure onset. Note: current evidence shows temporal correlation only, not confirmed causation.
- **Evidence References:** `EV-0005`
- **Expected Outcome:** Restore prior known-good behavior if the recent change caused the regression.
- **Risk Notes:** WARNING: Rollback is potentially disruptive and may revert unrelated fixes or fail if schema/data migrations are not backward compatible. Traced downstream impact (2): parcel_analytics_mart, customer_eta_dashboard. Mandatory human approval required.
- **Preconditions:** Confirm via change diff and logs that the change actually caused the failure.; Verify the previous version is available and compatible with current data/schema state.; Obtain explicit human approval from the service owner before executing manually.
- **Rollback Considerations:** If rolling back introduces new issues, keep the failed release artifact available for controlled roll-forward after patching.
- **Verification Steps:** Validate health in staging/non-production first when feasible.; Monitor failure metrics and execution status after approved manual rollback.

```diff
--- a/parcel_events_loader
+++ b/parcel_events_loader
@@ change:CHG-412 (EV-0005) @@
- version: v3.2
+ version: v3.1  # candidate rollback (manual review required)
# STATUS: PROPOSED ONLY — NOT APPLIED (human approval required)
```

### REC-004: Consider a manual retry only after confirming idempotency (recommendation only)

- **Category:** `retry_or_replay` | **Risk:** `medium` | **Safe to consider:** `False`
- **Target Component:** `parcel_events_loader`
- **Target File / Config:** `none identified in evidence` | **Patch Status:** `proposed_not_applied`
- **Impacted Components:** `parcel_analytics_mart`, `customer_eta_dashboard`
- **Execution Status:** `not_executed` | **Applied:** `False` | **Human Approval Required:** `True`
- **Description:** Only after the underlying issue is understood and addressed, a human engineer may consider re-running the failed job manually. Do not retry blindly.
- **Rationale:** Retrying before fixing the cause or confirming idempotency can duplicate records or corrupt downstream data.
- **Evidence References:** `EV-0005`, `EV-0002`, `EV-0003`, `EV-0004`
- **Expected Outcome:** Recover missed processing once the root condition is resolved.
- **Risk Notes:** WARNING: Duplicate processing and data-integrity risks are unknown unless idempotency/deduplication is confirmed by the component owner.
- **Preconditions:** Confirm the underlying failure cause has been resolved or mitigated.; Verify job idempotency, transactional guarantees, and partial-write state.; Confirm downstream consumers can safely handle replay if partial output exists.
- **Rollback Considerations:** Capture pre-retry row counts/checkpoints so any unintended duplicates can be isolated.
- **Verification Steps:** Validate record counts, schema conformance, and pipeline completion status in a non-production check first.; Confirm no duplicate keys or corrupted aggregates appear downstream.

## 11. Human Approval Status

- **Approval Required:** `True`
- **Status:** `pending`
- **Approved By:** `None`
- **Approved At:** `None`

## 12. Read-Only Guarantee

- **Mode:** `read_only` (Read-only — recommendations only)
- **Remediation Execution Enabled:** `False`
- **Actions Executed:** `[]`

## 13. Model, Run Metadata and Limitations

- **Execution Mode:** `deterministic`
- **Model Provider:** `none`
- **Model Name:** `none (deterministic rules)`
- **Prompt Version:** `none`
- **Evidence Count:** `10`

### Limitations

- Unavailable/failed evidence source(s): metrics.
- Not configured source(s): configuration.
- Duplicate signal check skipped (no prior signal history supplied).
- Staleness check skipped (no deterministic reference_time supplied).
- 1 evidence record(s) lacked valid timestamps and were placed last without inventing times.
- Read-only advisor: no code, configuration, or infrastructure changes are executed.
- Approval package requires human review before any manual action is taken.
- Scenario uses synthetic practice data — not live production telemetry.
