import re
from typing import Any

from app.security.redaction import redact_text
from app.utils.time_utils import parse_optional_timestamp

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> set[str]:
    return {tok for tok in _TOKEN_RE.findall(text.lower()) if len(tok) >= 3}


def read_past_incidents_with_diagnostics(source: dict[str, Any]) -> dict[str, Any]:
    """
    Read-only loader for historical incident summaries used for comparison.

    Accepts `{"incidents": [{"incident_id": ..., "component": ..., "failure_domain": ..., "summary": ..., "resolution_note": ..., "timestamp": ...}]}`.
    """
    if not isinstance(source, dict):
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Past incidents source payload must be an object"],
            "status": "failed",
        }

    data = source.get("data", {})
    if isinstance(data, list):
        incidents = data
    elif isinstance(data, dict):
        incidents = data.get("incidents")
        if not isinstance(incidents, list):
            return {
                "observations": [],
                "skipped_count": 0,
                "diagnostics": ["Past incidents source 'data.incidents' must be a list"],
                "status": "failed",
            }
    else:
        return {
            "observations": [],
            "skipped_count": 0,
            "diagnostics": ["Past incidents source 'data' must be a list or object with 'incidents'"],
            "status": "failed",
        }

    observations: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    skipped_count = 0

    for index, item in enumerate(incidents, start=1):
        if not isinstance(item, dict):
            skipped_count += 1
            diagnostics.append(f"Past incident #{index} skipped: expected object")
            continue

        hist_id = item.get("incident_id") or item.get("id")
        if not isinstance(hist_id, str) or not hist_id.strip():
            skipped_count += 1
            diagnostics.append(f"Past incident #{index} skipped: missing or invalid 'incident_id'")
            continue

        summary = redact_text(str(item.get("summary") or "").strip())
        resolution = redact_text(str(item.get("resolution_note") or "").strip())
        component = item.get("component") if isinstance(item.get("component"), str) else None
        domain = item.get("failure_domain") if isinstance(item.get("failure_domain"), str) else "unknown"
        parsed_ts = parse_optional_timestamp(item.get("timestamp"))

        observation = f"Historical incident '{hist_id}' (domain: {domain})"
        if component:
            observation += f" on '{component}'"
        if summary:
            observation += f": {summary}"

        observations.append(
            {
                "source_type": "past_incident",
                "timestamp": parsed_ts,
                "observation": observation,
                "relevance": "medium",
                "metadata": {
                    "historical_incident_id": hist_id,
                    "component": component,
                    "failure_domain": domain,
                    "resolution_note": resolution or None,
                    "source_provenance": source.get("source_name"),
                    "record_number": index,
                    "untrusted_content": True,
                },
            }
        )

    if not observations and (skipped_count > 0 or diagnostics):
        status = "failed"
    elif skipped_count > 0 or diagnostics:
        status = "partial"
    else:
        status = "success"

    return {
        "observations": observations,
        "skipped_count": skipped_count,
        "diagnostics": diagnostics,
        "status": status,
    }


def match_similar_past_incidents(
    current_incident: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    *,
    min_similarity: float = 0.15,
) -> list[dict[str, Any]]:
    """
    Generic Jaccard token-overlap comparison against retrieved `past_incident` records.

    Never treats a historical match as proof of the current root cause.
    """
    signal = current_incident.get("signal") if isinstance(current_incident.get("signal"), dict) else {}
    context = current_incident.get("context") if isinstance(current_incident.get("context"), dict) else {}
    current_text = f"{signal.get('name', '')} {context.get('component', '')} {context.get('failure_domain', '')}"
    current_tokens = _tokenize(current_text)

    matches: list[dict[str, Any]] = []
    for rec in evidence_records:
        if not isinstance(rec, dict) or rec.get("source_type") != "past_incident":
            continue
        meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
        hist_text = f"{rec.get('observation', '')} {meta.get('component', '')} {meta.get('failure_domain', '')}"
        hist_tokens = _tokenize(hist_text)
        if not current_tokens or not hist_tokens:
            continue
        overlap = current_tokens & hist_tokens
        union = current_tokens | hist_tokens
        score = round(len(overlap) / len(union), 3) if union else 0.0
        if score >= min_similarity:
            matches.append(
                {
                    "evidence_id": rec.get("evidence_id"),
                    "historical_incident_id": meta.get("historical_incident_id"),
                    "failure_domain": meta.get("failure_domain"),
                    "similarity_score": score,
                    "note": "Historical similarity is context only — not proof of the current cause.",
                }
            )

    matches.sort(key=lambda item: (-item["similarity_score"], str(item["evidence_id"])))
    return matches


def read_past_incidents(source: dict[str, Any]) -> list[dict[str, Any]]:
    return read_past_incidents_with_diagnostics(source)["observations"]
