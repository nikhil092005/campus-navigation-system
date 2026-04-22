from __future__ import annotations

import heapq
import math
from collections import deque
from typing import Any

from .graph import Graph


def _reconstruct_path(predecessor: dict[int, int | None], start_id: int, end_id: int) -> list[int]:
    path: list[int] = []
    current: int | None = end_id
    while current is not None:
        path.insert(0, current)
        if current == start_id:
            return path
        current = predecessor.get(current)  # type: ignore[assignment]
    return []


def _to_radians(degrees: float) -> float:
    return degrees * math.pi / 180.0


def haversine_distance_meters(node_a: dict, node_b: dict) -> float:
    r_earth = 6371000.0
    d_lat = _to_radians(float(node_b["lat"]) - float(node_a["lat"]))
    d_lng = _to_radians(float(node_b["lng"]) - float(node_a["lng"]))
    lat1 = _to_radians(float(node_a["lat"]))
    lat2 = _to_radians(float(node_b["lat"]))
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(d_lng / 2) ** 2
    )
    return r_earth * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def bfs(graph: Graph, start_id: int, end_id: int) -> dict[str, Any]:
    if start_id not in graph.nodes or end_id not in graph.nodes:
        return {"path": [], "nodes_visited": 0}
    if start_id == end_id:
        return {"path": [start_id], "nodes_visited": 1}

    q: deque[int] = deque([start_id])
    visited: set[int] = {start_id}
    predecessor: dict[int, int | None] = {start_id: None}

    while q:
        current = q.popleft()
        if current == end_id:
            break
        for neighbor in graph.get_neighbors(current):
            tid = int(neighbor["to"])
            if tid not in visited:
                visited.add(tid)
                predecessor[tid] = current
                q.append(tid)

    if end_id not in visited:
        return {"path": [], "nodes_visited": len(visited)}
    return {
        "path": _reconstruct_path(predecessor, start_id, end_id),
        "nodes_visited": len(visited),
    }


def dfs(graph: Graph, start_id: int, end_id: int) -> dict[str, Any]:
    if start_id not in graph.nodes or end_id not in graph.nodes:
        return {"path": [], "nodes_visited": 0}
    if start_id == end_id:
        return {"path": [start_id], "nodes_visited": 1}

    stack: list[int] = [start_id]
    visited: set[int] = set()
    predecessor: dict[int, int] = {}

    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        if current == end_id:
            break
        neighbors = graph.get_neighbors(current)
        for i in range(len(neighbors) - 1, -1, -1):
            neighbor = neighbors[i]
            nid = int(neighbor["to"])
            if nid not in visited and nid not in predecessor:
                predecessor[nid] = current
                stack.append(nid)

    if end_id not in visited:
        return {"path": [], "nodes_visited": len(visited)}
    full_pred: dict[int, int | None] = {**predecessor, start_id: None}
    return {
        "path": _reconstruct_path(full_pred, start_id, end_id),
        "nodes_visited": len(visited),
    }


def astar(
    graph: Graph, start_id: int, end_id: int, accessibility: bool = True
) -> dict[str, Any]:
    if start_id not in graph.nodes or end_id not in graph.nodes:
        return {"path": [], "nodes_visited": 0}
    if start_id == end_id:
        return {"path": [start_id], "nodes_visited": 1}

    goal_node = graph.nodes[end_id]
    predecessor: dict[int, int | None] = {}
    g_score: dict[int, float] = {start_id: 0.0}
    closed: set[int] = set()
    heap: list[tuple[float, int]] = []
    heapq.heappush(
        heap,
        (
            haversine_distance_meters(graph.nodes[start_id], goal_node),
            start_id,
        ),
    )

    while heap:
        _f, current = heapq.heappop(heap)

        if current == end_id:
            return {
                "path": _reconstruct_path({**predecessor, start_id: None}, start_id, end_id),
                "nodes_visited": len(closed) + 1,
            }

        if current in closed:
            continue
        closed.add(current)

        for neighbor in graph.get_neighbors(current):
            tid = int(neighbor["to"])
            if tid in closed:
                continue
            if accessibility and not neighbor.get("accessible", True):
                continue
            w = float(neighbor.get("weight", float("inf")))
            tentative = g_score.get(current, float("inf")) + w
            if tentative < g_score.get(tid, float("inf")):
                predecessor[tid] = current
                g_score[tid] = tentative
                h = haversine_distance_meters(graph.nodes[tid], goal_node)
                heapq.heappush(heap, (tentative + h, tid))

    return {"path": [], "nodes_visited": len(closed)}


def greedy_best_first(
    graph: Graph, start_id: int, end_id: int, accessibility: bool = True
) -> dict[str, Any]:
    if start_id not in graph.nodes or end_id not in graph.nodes:
        return {"path": [], "nodes_visited": 0}
    if start_id == end_id:
        return {"path": [start_id], "nodes_visited": 1}

    goal_node = graph.nodes[end_id]
    predecessor: dict[int, int | None] = {}
    closed: set[int] = set()
    heap: list[tuple[float, int]] = []
    heapq.heappush(
        heap,
        (
            haversine_distance_meters(graph.nodes[start_id], goal_node),
            start_id,
        ),
    )

    while heap:
        _hval, current_id = heapq.heappop(heap)

        if current_id == end_id:
            return {
                "path": _reconstruct_path(predecessor, start_id, end_id),
                "nodes_visited": len(closed) + 1,
            }

        if current_id in closed:
            continue
        closed.add(current_id)

        for neighbor in graph.get_neighbors(current_id):
            tid = int(neighbor["to"])
            if tid in closed:
                continue
            if accessibility and not neighbor.get("accessible", True):
                continue
            if tid not in predecessor:
                predecessor[tid] = current_id
            h = haversine_distance_meters(graph.nodes[tid], goal_node)
            heapq.heappush(heap, (h, tid))

    return {"path": [], "nodes_visited": len(closed)}
