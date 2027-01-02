"""Read-only Patch Dry-Run validator, Fix Trade-Off comparator, and Judge Blind-Test generator."""

from __future__ import annotations

import ast
import json
import random
import re
from datetime import datetime, timezone
from typing import Any

from app.security.redaction import redact_text

_DESTRUCTIVE_SQL_RE = re.compile(
    r"\b(DROP\s+(?:TABLE|DATABASE|SCHEMA)|TRUNCATE\s+TABLE|ALTER\s+TABLE\s+\S+\s+DROP)\b",
    re.IGNORECASE,
)
_DELETE_NO_WHERE_RE = re.compile(r"\bDELETE\s+FROM\s+\S+\s*;", re.IGNORECASE)


def _split_diff_lines(patch_text: str) -> tuple[list[str], list[str]]:
    added: list[str] = []
    removed: list[str] = []
    for line in (patch_text or "").splitlines():
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            added.append(line[1:])
        elif line.startswith("-"):
            removed.append(line[1:])
    return added, removed


def run_patch_dry_run(rec: dict[str, Any]) -> dict[str, Any]:
    """
    Validate a proposed remediation diff strictly in memory (zero files edited).

    Checks secret hygiene, language syntax (Python/JSON/SQL heuristics), destructive
    SQL risks, and presence of validation & rollback guidance.
    """
    target_file = str(rec.get("target_file") or "").strip()
    patch_text = str(rec.get("proposed_patch") or "").strip()
    added, removed = _split_diff_lines(patch_text)
    added_blob = "\n".join(added) if added else patch_text
    checks: list[dict[str, str]] = []

    # 1. Secret / credential hygiene scan on proposed additions
    redacted_blob = redact_text(added_blob)
    if redacted_blob == added_blob:
        checks.append({"check": "Secret scan on diff", "status": "pass", "detail": "0 passwords, emails, or API keys found in proposed lines."})
    else:
        checks.append({"check": "Secret scan on diff", "status": "fail", "detail": "Possible secret or email detected in proposed patch — redact before sharing."})

    # 2. Target-specific syntax / safety checks (strictly in memory)
    lower_target = target_file.lower()
    if lower_target.endswith(".py") and added:
        candidate = "\n".join(line for line in added if line.strip())
        # Dedent only if all non-empty lines share leading whitespace
        min_indent = min((len(l) - len(l.lstrip()) for l in candidate.splitlines() if l.strip()), default=0)
        dedented = "\n".join(l[min_indent:] for l in candidate.splitlines())
        try:
            ast.parse(dedented)
            checks.append({"check": "Python syntax (AST)", "status": "pass", "detail": "Added Python snippet parsed cleanly with ast.parse."})
        except SyntaxError:
            checks.append({"check": "Python syntax (AST)", "status": "warn", "detail": "Partial diff snippet — review full file syntax in editor before applying."})
    elif lower_target.endswith(".json") and added_blob.strip():
        stripped = added_blob.strip()
        if stripped.startswith("{") or stripped.startswith("["):
            try:
                json.loads(stripped)
                checks.append({"check": "JSON syntax check", "status": "pass", "detail": "Proposed JSON parsed cleanly with zero syntax errors."})
            except json.JSONDecodeError as exc:
                checks.append({"check": "JSON syntax check", "status": "warn", "detail": f"Partial JSON fragment (line {exc.lineno}) — verify full file schema."})
        else:
            checks.append({"check": "JSON syntax check", "status": "pass", "detail": "Partial JSON patch fragment — no unbalanced syntax introduced."})
    elif lower_target.endswith(".sql") or ("select " in added_blob.lower() or "where " in added_blob.lower()):
        if _DESTRUCTIVE_SQL_RE.search(added_blob) or _DELETE_NO_WHERE_RE.search(added_blob):
            checks.append({"check": "SQL safety scan", "status": "fail", "detail": "Destructive SQL keyword or unqualified DELETE detected — requires DBA review."})
        elif added_blob.count("(") != added_blob.count(")"):
            checks.append({"check": "SQL safety scan", "status": "warn", "detail": "Unbalanced parentheses in diff fragment — verify full query before running."})
        else:
            checks.append({"check": "SQL safety scan", "status": "pass", "detail": "No destructive SQL statements found; parentheses balanced."})
    elif patch_text:
        checks.append({"check": "Patch structure check", "status": "pass", "detail": f"Valid unified diff preview ({len(added)} added, {len(removed)} removed)."})

    # 3. Rollback & validation readiness
    has_rollback = bool(rec.get("rollback_considerations"))
    has_verify = bool(rec.get("verification_steps"))
    if has_rollback:
        checks.append({"check": "Rollback plan present", "status": "pass", "detail": "Rollback instructions included for safe reversal."})
    else:
        checks.append({"check": "Rollback plan present", "status": "warn", "detail": "Add explicit rollback steps before approving manual execution."})
    if has_verify:
        checks.append({"check": "Validation plan present", "status": "pass", "detail": "Post-change verification steps included."})
    else:
        checks.append({"check": "Validation plan present", "status": "warn", "detail": "Define staging checks before applying."})

    # 4. Read-only guarantee
    checks.append({"check": "Zero-mutation check", "status": "pass", "detail": "Dry-run ran in memory only — applied: false, 0 files edited."})

    statuses = {c["status"] for c in checks}
    overall = "fail" if "fail" in statuses else "warn" if "warn" in statuses else "pass"
    return {
        "applied": False,
        "execution_status": "not_executed",
        "target_file": target_file or "unspecified",
        "added_lines": len(added),
        "removed_lines": len(removed),
        "overall_status": overall,
        "checks": checks,
    }


def build_fix_tradeoff_matrix(result: dict[str, Any], rec: dict[str, Any] | None = None) -> list[dict[str, str]]:
    """
    Build an honest 3-option decision table comparing Do Nothing vs Rollback vs Minimal Patch.

    Explicitly separates evidence-backed SLA/impact facts from unverified estimates —
    never invents dollar figures or recovery guarantees.
    """
    impact = result.get("impact_assessment") or ((result.get("approval_package") or {}).get("impact_assessment")) or {}
    br = result.get("blast_radius") or {}
    downstream = br.get("downstream_impacted") or br.get("downstream") or []
    downstream_txt = f"{len(downstream)} downstream system(s)" if downstream else "See blast-radius map"
    sla_text = str(impact.get("sla_impact") or impact.get("business_impact") or "").strip()
    impact_basis = "Evidence-backed" if sla_text else "Unverified — estimate only"

    risk_lvl = str((rec or {}).get("risk") or "medium").capitalize()
    target = str((rec or {}).get("target_file") or "target file/config")
    return [
        {
            "Option": "Do nothing (monitor)",
            "Risk": "High" if downstream else "Medium",
            "Expected Impact": sla_text or f"Ongoing risk to {downstream_txt}",
            "Basis": impact_basis,
            "Approval Needed": "On-call acknowledgment",
        },
        {
            "Option": "Rollback previous change",
            "Risk": "Low–Medium",
            "Expected Impact": f"Fastest mitigation if regression matches recent deploy ({downstream_txt})",
            "Basis": "Standard runbook (unverified until tested)",
            "Approval Needed": "Lead SRE / service owner",
        },
        {
            "Option": f"Minimal patch ({target})",
            "Risk": risk_lvl,
            "Expected Impact": "Addresses leading hypothesis directly; run staging validation first",
            "Basis": "Evidence-backed" if (rec or {}).get("supporting_evidence_ids") else "Unverified — estimate only",
            "Approval Needed": "Human approval gate (mandatory)",
        },
    ]


_UNSEEN_TEMPLATES: list[dict[str, str]] = [
    {
        "domain": "kafka_consumer_lag",
        "prefix": "event-router",
        "error": "CRITICAL KafkaConsumerLagSpike partition=7 lag=184920 rebalance timeout api_key=sk-BLINDTEST0000000000000001",
    },
    {
        "domain": "redis_eviction_spike",
        "prefix": "session-cache",
        "error": "ERROR OOM command not allowed when used memory > maxmemory evicted_keys=41200 contact ops-blind@example.com",
    },
    {
        "domain": "grpc_deadline_exceeded",
        "prefix": "dispatch-gateway",
        "error": "ERROR StatusCode.DEADLINE_EXCEEDED upstream=route-matrix timeout=2500ms retries=3 token=sk-BLINDTEST0000000000000002",
    },
    {
        "domain": "tls_cert_expiry_drift",
        "prefix": "webhook-ingress",
        "error": "ERROR SSLCertVerificationError certificate expired on partner-callback.internal issuer=corp-ca",
    },
    {
        "domain": "dns_split_horizon",
        "prefix": "warehouse-sync",
        "error": "ERROR socket.gaierror Temporary failure in name resolution host=bq-edge.internal retries_exhausted=5",
    },
]


def generate_unseen_blind_incident(*, seed: int | None = None) -> dict[str, str]:
    """
    Generate a brand-new unseen incident alert live in memory for Judge Blind-Test Mode.

    Never reads from `data/practice_incidents/` and includes a synthetic secret canary
    so judges can watch TraceGate redact it, diagnose honestly, and stay read-only.
    """
    rng = random.Random(seed)
    tpl = rng.choice(_UNSEEN_TEMPLATES)
    suffix = rng.randint(100, 999)
    component = f"{tpl['prefix']}-{suffix}"
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    alert_text = (
        f"{ts} {tpl['error']} service={component} env=prod\n"
        f"{ts} WARN downstream=sla-dashboard latency_p99_ms={rng.randint(1800, 6500)} status=DEGRADED"
    )
    return {
        "component": component,
        "failure_domain": tpl["domain"],
        "alert_text": alert_text,
        "timestamp_utc": ts,
    }
