from collections import deque
from typing import Any


def build_dependency_graph(
    evidence_records: list[dict[str, Any]],
    *,
    root_component: str = "unknown",
) -> dict[str, Any]:
    """
    Build a directed component dependency graph (`upstream -> downstream`) from
    retrieved `dependency_health` evidence records.
    """
    edges: list[dict[str, Any]] = []
    upstream_map: dict[str, set[str]] = {}
    downstream_map: dict[str, set[str]] = {}
    status_by_component: dict[str, str] = {}

    for rec in evidence_records:
        if not isinstance(rec, dict) or rec.get("source_type") != "dependency_health":
            continue
        meta = rec.get("metadata") if isinstance(rec.get("metadata"), dict) else {}
        dep_name = meta.get("dependency_name")
        if not isinstance(dep_name, str) or not dep_name.strip():
            continue

        owner = meta.get("component") if isinstance(meta.get("component"), str) and meta.get("component") != dep_name else root_component
        direction = str(meta.get("direction", "unknown")).lower()
        dep_status = str(meta.get("dependency_status", "UNKNOWN")).upper()
        status_by_component[dep_name] = dep_status

        if direction == "upstream":
            src, dst = dep_name, owner
        elif direction == "downstream":
            src, dst = owner, dep_name
        else:
            continue

        downstream_map.setdefault(src, set()).add(dst)
        upstream_map.setdefault(dst, set()).add(src)
        edges.append(
            {
                "from": src,
                "to": dst,
                "status": dep_status,
                "evidence_id": rec.get("evidence_id"),
            }
        )

    return {
        "root_component": root_component,
        "edges": edges,
        "upstream_map": {k: sorted(v) for k, v in upstream_map.items()},
        "downstream_map": {k: sorted(v) for k, v in downstream_map.items()},
        "status_by_component": status_by_component,
    }


def _bfs(start: str, adjacency: dict[str, list[str]]) -> list[str]:
    visited: set[str] = {start}
    ordered: list[str] = []
    queue: deque[str] = deque([start])
    while queue:
        node = queue.popleft()
        for neighbor in adjacency.get(node, []):
            if neighbor not in visited:
                visited.add(neighbor)
                ordered.append(neighbor)
                queue.append(neighbor)
    return ordered


def trace_blast_radius(graph: dict[str, Any], component: str) -> dict[str, Any]:
    """Cycle-safe multi-hop upstream & downstream blast-radius trace."""
    upstream = _bfs(component, graph.get("upstream_map", {}))
    downstream = _bfs(component, graph.get("downstream_map", {}))
    unhealthy_upstream = [
        name for name in upstream
        if graph.get("status_by_component", {}).get(name) in {"DEGRADED", "DOWN", "UNHEALTHY", "FAILED", "TIMEOUT", "RATE_LIMITED"}
    ]
    return {
        "component": component,
        "upstream_components": upstream,
        "downstream_components": downstream,
        "unhealthy_upstream": unhealthy_upstream,
        "blast_radius_count": len(set(downstream)),
        "edge_count": len(graph.get("edges", [])),
    }
