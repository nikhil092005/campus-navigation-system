"""
Campus Navigation web app: serves the UI and runs pathfinding in Python.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_from_directory

from campus_nav import algorithms, graph as graph_mod

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "chandigarh_nodes_edges.json"

_graph: graph_mod.Graph | None = None
_data: dict[str, Any] = {}
_nodes_by_name: dict[str, list[dict[str, Any]]] = {}


def _load_campus() -> None:
    global _graph, _data, _nodes_by_name
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        _data = json.load(f)
    _graph = graph_mod.build_graph_from_json(_data)
    _nodes_by_name = graph_mod.build_nodes_by_name(_data)


def _path_distance(g: graph_mod.Graph, path: list[int]) -> float:
    if len(path) < 2:
        return 0.0
    total = 0.0
    for i in range(len(path) - 1):
        a, b = path[i], path[i + 1]
        edges = g.get_neighbors(a)
        found: float | None = None
        for e in edges:
            if int(e["to"]) == b:
                w = float(e.get("weight", 0.0))
                found = w
                break
        if found is None:
            return float("inf")
        total += found
    return total


def _find_best_path(
    g: graph_mod.Graph,
    start_ids: list[int],
    end_ids: list[int],
    algorithm: str,
    accessibility: bool,
) -> tuple[list[int] | None, int, float]:
    shortest: list[int] | None = None
    shortest_d = float("inf")
    total_visited = 0
    t0 = time.perf_counter()
    for s in start_ids:
        for e in end_ids:
            result: dict[str, Any]
            if algorithm == "bfs":
                result = algorithms.bfs(g, s, e)
            elif algorithm == "dfs":
                result = algorithms.dfs(g, s, e)
            elif algorithm == "astar":
                result = algorithms.astar(g, s, e, accessibility)
            else:  # greedy
                result = algorithms.greedy_best_first(g, s, e, accessibility)
            total_visited += int(result.get("nodes_visited", 0))
            p: list[int] = result.get("path") or []
            if p:
                d = _path_distance(g, p)
                if d < shortest_d:
                    shortest_d = d
                    shortest = p
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return shortest, total_visited, elapsed_ms


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_url_path="",
        static_folder=str(ROOT),
    )

    @app.route("/")
    def index() -> Any:
        return send_from_directory(ROOT, "index.html")

    @app.post("/api/find-route")
    def find_route() -> Any:
        if _graph is None:
            return jsonify({"ok": False, "error": "Campus data not loaded."}), 500
        body = request.get_json(silent=True) or {}
        start_name = (body.get("start") or "").strip()
        end_name = (body.get("end") or "").strip()
        algorithm = (body.get("algorithm") or "").strip()
        accessibility = bool(body.get("accessibility", True))

        if not start_name or not end_name or not algorithm:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "start, end, and algorithm are required.",
                    }
                ),
                400,
            )
        if start_name == end_name:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Start and end locations cannot be the same.",
                    }
                ),
                400,
            )
        if algorithm not in ("bfs", "dfs", "astar", "greedy"):
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Invalid algorithm. Use bfs, dfs, astar, or greedy.",
                    }
                ),
                400,
            )

        start_nodes = _nodes_by_name.get(start_name) or []
        end_nodes = _nodes_by_name.get(end_name) or []
        if not start_nodes or not end_nodes:
            return (
                jsonify({"ok": False, "error": "Unknown start or end location name."}),
                400,
            )

        start_ids = [int(n["id"]) for n in start_nodes]
        end_ids = [int(n["id"]) for n in end_nodes]

        path, nodes_visited, time_ms = _find_best_path(
            _graph, start_ids, end_ids, algorithm, accessibility
        )
        if not path:
            return jsonify(
                {
                    "ok": True,
                    "found": False,
                    "path_points": [],
                    "distance_m": None,
                    "nodes_visited": nodes_visited,
                    "time_ms": time_ms,
                }
            )

        points: list[dict[str, Any]] = []
        for nid in path:
            node = _graph.nodes.get(nid) if _graph else None
            if not node:
                continue
            points.append(
                {
                    "id": nid,
                    "name": node.get("name", ""),
                    "lat": float(node["lat"]),
                    "lng": float(node["lng"]),
                }
            )
        dist = _path_distance(_graph, path)
        return jsonify(
            {
                "ok": True,
                "found": True,
                "path": path,
                "path_points": points,
                "distance_m": dist if dist != float("inf") else None,
                "nodes_visited": nodes_visited,
                "time_ms": time_ms,
            }
        )

    return app


# Load data at import so first request is fast; fail clearly if file missing
if DATA_FILE.is_file():
    _load_campus()
else:
    _graph = None
    _data = {}
    _nodes_by_name = {}

app = create_app()

if __name__ == "__main__":
    if _graph is None:
        print(f"Missing campus data: {DATA_FILE}")
    app.run(host="127.0.0.1", port=5000, debug=True)
