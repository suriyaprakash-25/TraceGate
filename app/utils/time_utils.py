from datetime import datetime, timezone
from typing import Any, Literal

TimestampStatus = Literal["aware", "naive", "missing"]


def parse_iso_datetime(value: Any) -> tuple[datetime | None, TimestampStatus]:
    """
    Parse an ISO-8601 timestamp string or datetime without inventing missing values.

    Returns `(datetime_or_none, status)` where `status` is `"aware"`, `"naive"`,
    or `"missing"`.
    """
    if isinstance(value, datetime):
        if value.tzinfo is not None and value.utcoffset() is not None:
            return value, "aware"
        return value, "naive"

    if not isinstance(value, str) or not value.strip():
        return None, "missing"

    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None, "missing"

    if parsed.tzinfo is not None and parsed.utcoffset() is not None:
        return parsed, "aware"
    return parsed, "naive"


def parse_optional_timestamp(value: Any) -> datetime | None:
    """Return parsed datetime (aware or naive), or `None` if absent/invalid."""
    parsed, _ = parse_iso_datetime(value)
    return parsed


def parse_utc_datetime(value: Any) -> datetime | None:
    """Return timezone-aware UTC datetime, or `None` if missing, invalid, or naive."""
    parsed, status = parse_iso_datetime(value)
    if status != "aware" or parsed is None:
        return None
    return parsed.astimezone(timezone.utc)


def format_utc_iso(dt: datetime) -> str:
    """Format a datetime as UTC ISO-8601 ending with `Z`."""
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted with trailing `Z`."""
    return format_utc_iso(datetime.now(timezone.utc))
