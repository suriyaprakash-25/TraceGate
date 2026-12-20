import re
from typing import Any

# Ordered from most-specific to most-general so multi-line blocks, connection
# strings, and known token prefixes are masked cleanly while preserving context.
_PEM_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.MULTILINE,
)

_DB_CONN_CREDS_RE = re.compile(
    r"\b((?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|rediss|amqp|amqps|mssql|sqlserver)://)"
    r"([^/\s:@\"']+:[^/\s@\"']+)(@)",
    re.IGNORECASE,
)

_AUTH_BEARER_RE = re.compile(
    r"(?i)(authorization\s*[:=]\s*bearer\s+)([A-Za-z0-9._~+/=-]{8,})"
)

_STANDALONE_BEARER_RE = re.compile(
    r"(?i)\b(bearer\s+)([A-Za-z0-9._~+/=-]{16,})"
)

_JWT_RE = re.compile(
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
)

_KNOWN_API_KEY_RES = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
)

_CREDENTIAL_ASSIGN_RE = re.compile(
    r"""(?ix)
    (?P<prefix>
        ["']?
        (?P<key>
            api[_-]?key|
            client[_-]?secret|
            access[_-]?token|
            auth[_-]?token|
            refresh[_-]?token|
            private[_-]?key|
            password|
            passwd|
            pwd|
            secret|
            token
        )
        ["']?
        \s*[:=]\s*
    )
    (?P<quote>["']?)
    (?P<value>
        (?!\[REDACTED_[A-Z_]+\])
        (?:(?<=["'])[^"'\r\n]+(?=["'])|[^\s,;'"&)}\]]+)
    )
    (?P=quote)
    """
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Conservative phone patterns that avoid matching ISO timestamps, UUIDs,
# IPv4 addresses, version strings, or bare 10-digit Unix epochs.
_INTL_PHONE_RE = re.compile(
    r"(?<![\w/.-])\+\d{1,3}[-.\s]?(?:\(\d{2,4}\)|\d{2,4})[-.\s]?\d{3,4}[-.\s]?\d{3,4}(?![\w.-])"
)
_FORMATTED_PHONE_RE = re.compile(
    r"(?<![\w/.-])(?:\(\d{3}\)[-.\s]?\d{3}[-.\s]?\d{4}|\d{3}-\d{3}-\d{4})(?![\w.-])"
)


def _marker_for_key(key: str) -> str:
    lowered = key.lower()
    if any(part in lowered for part in ("password", "passwd", "pwd")):
        return "[REDACTED_PASSWORD]"
    if "api" in lowered:
        return "[REDACTED_API_KEY]"
    if "private" in lowered:
        return "[REDACTED_PRIVATE_KEY]"
    if "token" in lowered:
        return "[REDACTED_TOKEN]"
    return "[REDACTED_SECRET]"


def _category_for_marker(marker: str) -> str:
    mapping = {
        "[REDACTED_PRIVATE_KEY]": "private_key",
        "[REDACTED_CONNECTION_STRING]": "connection_string",
        "[REDACTED_BEARER_TOKEN]": "bearer_token",
        "[REDACTED_API_KEY]": "api_key",
        "[REDACTED_TOKEN]": "token",
        "[REDACTED_PASSWORD]": "password",
        "[REDACTED_SECRET]": "secret",
        "[REDACTED_EMAIL]": "email",
        "[REDACTED_PHONE]": "phone",
    }
    return mapping.get(marker, "secret")


def _increment(counts: dict[str, int], category: str, amount: int = 1) -> None:
    if amount > 0:
        counts[category] = counts.get(category, 0) + amount


def redact_text_with_stats(text: str) -> tuple[str, dict[str, int]]:
    """
    Redact secrets and conservative PII from text while preserving context.

    Returns `(redacted_text, counts_by_category)`. Never returns or logs raw secrets.
    """
    if not isinstance(text, str) or not text:
        return text, {}

    counts: dict[str, int] = {}
    result = text

    result, n = _PEM_PRIVATE_KEY_RE.subn("[REDACTED_PRIVATE_KEY]", result)
    _increment(counts, "private_key", n)

    result, n = _DB_CONN_CREDS_RE.subn(r"\1[REDACTED_CONNECTION_STRING]\3", result)
    _increment(counts, "connection_string", n)

    result, n = _AUTH_BEARER_RE.subn(r"\1[REDACTED_BEARER_TOKEN]", result)
    _increment(counts, "bearer_token", n)

    result, n = _STANDALONE_BEARER_RE.subn(r"\1[REDACTED_BEARER_TOKEN]", result)
    _increment(counts, "bearer_token", n)

    result, n = _JWT_RE.subn("[REDACTED_TOKEN]", result)
    _increment(counts, "token", n)

    for pattern in _KNOWN_API_KEY_RES:
        result, n = pattern.subn("[REDACTED_API_KEY]", result)
        _increment(counts, "api_key", n)

    def _replace_assignment(match: re.Match[str]) -> str:
        prefix = match.group("prefix")
        key = match.group("key")
        quote = match.group("quote")
        value = match.group("value")

        # Skip already redacted markers or trivial boolean/null JSON flags.
        if value.startswith("[REDACTED_") or value.lower() in {"true", "false", "null", "none"}:
            return match.group(0)

        marker = _marker_for_key(key)
        _increment(counts, _category_for_marker(marker), 1)
        return f"{prefix}{quote}{marker}{quote}"

    result = _CREDENTIAL_ASSIGN_RE.sub(_replace_assignment, result)

    result, n = _EMAIL_RE.subn("[REDACTED_EMAIL]", result)
    _increment(counts, "email", n)

    result, n = _INTL_PHONE_RE.subn("[REDACTED_PHONE]", result)
    _increment(counts, "phone", n)

    result, n = _FORMATTED_PHONE_RE.subn("[REDACTED_PHONE]", result)
    _increment(counts, "phone", n)

    return result, counts


def redact_text(text: str) -> str:
    """Redact secrets and conservative PII from text."""
    redacted, _ = redact_text_with_stats(text)
    return redacted


def _merge_counts(target: dict[str, int], source: dict[str, int]) -> None:
    for category, count in source.items():
        _increment(target, category, count)


def redact_data(value: Any) -> tuple[Any, dict[str, int]]:
    """Recursively redact strings inside dicts, lists, and tuples without mutating input."""
    counts: dict[str, int] = {}

    if isinstance(value, str):
        return redact_text_with_stats(value)

    if isinstance(value, list):
        items = []
        for item in value:
            redacted_item, item_counts = redact_data(item)
            items.append(redacted_item)
            _merge_counts(counts, item_counts)
        return items, counts

    if isinstance(value, tuple):
        items = []
        for item in value:
            redacted_item, item_counts = redact_data(item)
            items.append(redacted_item)
            _merge_counts(counts, item_counts)
        return tuple(items), counts

    if isinstance(value, dict):
        result: dict[Any, Any] = {}
        for k, v in value.items():
            redacted_val, val_counts = redact_data(v)
            result[k] = redacted_val
            _merge_counts(counts, val_counts)
        return result, counts

    return value, counts


def redact_evidence_record(record: dict[str, Any]) -> dict[str, Any]:
    """Return a redacted copy of an evidence record with safe redaction counts."""
    sanitized = dict(record)
    total_counts: dict[str, int] = {}

    if isinstance(record.get("observation"), str):
        redacted_obs, obs_counts = redact_text_with_stats(record["observation"])
        sanitized["observation"] = redacted_obs
        _merge_counts(total_counts, obs_counts)

    metadata = record.get("metadata")
    if isinstance(metadata, dict):
        redacted_meta, meta_counts = redact_data(metadata)
        _merge_counts(total_counts, meta_counts)
    else:
        redacted_meta = {}

    redacted_meta["redacted"] = True
    redacted_meta["redaction_counts"] = total_counts
    sanitized["metadata"] = redacted_meta
    return sanitized


def redact_evidence_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return redacted copies of all evidence records."""
    return [redact_evidence_record(record) for record in records]
