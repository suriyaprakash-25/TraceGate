from typing import Any

from app.models.evidence import Evidence


class EvidenceRegistry:
    """Central registry storing traceable evidence items with unique IDs."""

    def __init__(self) -> None:
        self._counter: int = 0
        self._evidence: dict[str, Evidence] = {}

    def register(self, source_name: str, observation: dict[str, Any]) -> Evidence:
        """Assign a unique ID and register a single evidence observation."""
        text = observation.get("observation")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Observation must include a non-empty 'observation' string")

        self._counter += 1
        evidence_id = f"EV-{self._counter:04d}"

        while evidence_id in self._evidence:
            self._counter += 1
            evidence_id = f"EV-{self._counter:04d}"

        evidence = Evidence(
            evidence_id=evidence_id,
            source_type=observation.get("source_type", "unknown"),
            source_name=source_name,
            timestamp=observation.get("timestamp"),
            observation=text,
            relevance=observation.get("relevance", "unknown"),
            retrieval_status=observation.get("retrieval_status", "success"),
            metadata=observation.get("metadata", {}),
        )
        self._evidence[evidence_id] = evidence
        return evidence

    def register_many(
        self,
        source_name: str,
        observations: list[dict[str, Any]],
    ) -> list[Evidence]:
        """Register multiple observations from the same source."""
        return [
            self.register(source_name, observation)
            for observation in observations
        ]

    def get(self, evidence_id: str) -> Evidence | None:
        return self._evidence.get(evidence_id)

    def get_all(self) -> list[Evidence]:
        return list(self._evidence.values())

    def count(self) -> int:
        return len(self._evidence)

    def export(self) -> list[dict[str, Any]]:
        return [item.model_dump(mode="json") for item in self._evidence.values()]
