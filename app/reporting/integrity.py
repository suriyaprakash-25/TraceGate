"""Tamper-evident SHA-256 content receipt for TraceGate approval packages."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_package_sha256(package_dict: dict[str, Any]) -> str:
    """
    Compute a deterministic canonical SHA-256 digest over an approval package body.

    Excludes the transient `approval` record so binding a human decision receipt
    to the package hash never invalidates the underlying package digest.
    """
    if not isinstance(package_dict, dict):
        raise TypeError("package_dict must be a dict")
    immutable_body = {k: v for k, v in package_dict.items() if k != "approval"}
    canonical = json.dumps(immutable_body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def verify_package_integrity(
    package_dict: dict[str, Any],
    expected_digest: str,
) -> dict[str, Any]:
    """Verify a package matches its recorded SHA-256 receipt (detects even 1-byte tampering)."""
    actual = compute_package_sha256(package_dict)
    clean_expected = (expected_digest or "").strip()
    valid = bool(clean_expected) and (actual == clean_expected)
    return {
        "valid": valid,
        "status": "verified" if valid else "tampered",
        "expected": clean_expected,
        "actual": actual,
    }
