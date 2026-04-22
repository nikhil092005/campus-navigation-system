# Campus Navigation System — Python source (for project report)

This document bundles **all Python code** used in the project: the Flask web app, the `campus_nav` package (graph and pathfinding), optional GeoJSON processing, and dependencies.

The browser UI uses HTML/CSS/Leaflet and a small **client script** `js/app.js` only to draw the map and call the Python API. Pathfinding runs **server-side in Python**, not in JavaScript.

---

## Dependencies

`requirements.txt`:

```
flask>=3.0.0
```

Install: `python3 -m pip install -r requirements.txt`  
Run the app: `python3 app.py` and open `http://127.0.0.1:5000`.

---

## `app.py` — Flask server and `/api/find-route`

```python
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
```

---

## `campus_nav/__init__.py`

```python
from . import algorithms, graph

__all__ = ["algorithms", "graph"]
```

---

## `campus_nav/graph.py` — graph data structure and JSON loading

```python
from __future__ import annotations

import math
from typing import Any


class Graph:
    def __init__(self) -> None:
        self.nodes: dict[int, dict[str, Any]] = {}
        self.adjacency_list: dict[int, list[dict[str, Any]]] = {}

    def add_node(self, node: dict[str, Any] | None) -> None:
        if not node or node.get("id") is None:
            raise ValueError("Node must include a unique id.")
        if not isinstance(node.get("lat"), (int, float)) or not isinstance(
            node.get("lng"), (int, float)
        ):
            raise ValueError("Node coordinates must include numeric lat and lng.")
        node_id = int(node["id"])
        self.nodes[node_id] = node
        if node_id not in self.adjacency_list:
            self.adjacency_list[node_id] = []

    def add_edge(self, edge: dict[str, Any] | None) -> None:
        if not edge or edge.get("from") is None or edge.get("to") is None:
            raise ValueError("Edge must include from and to node ids.")
        e_from, e_to = int(edge["from"]), int(edge["to"])
        if e_from not in self.nodes or e_to not in self.nodes:
            raise ValueError("Both edge endpoints must exist in graph nodes.")

        if e_from not in self.adjacency_list:
            self.adjacency_list[e_from] = []

        from_node = self.nodes[e_from]
        to_node = self.nodes[e_to]
        euclidean = self.calculate_euclidean_distance(from_node, to_node)
        distance = float(edge["distance"]) if isinstance(edge.get("distance"), (int, float)) else euclidean

        self.adjacency_list[e_from].append(
            {
                "to": e_to,
                "distance": distance,
                "weight": distance,
                "accessible": edge.get("accessible") is not False,
            }
        )

    def get_node(self, node_id: int) -> dict[str, Any] | None:
        return self.nodes.get(node_id)

    def get_neighbors(self, node_id: int) -> list[dict[str, Any]]:
        return self.adjacency_list.get(node_id, [])

    @staticmethod
    def calculate_euclidean_distance(from_node: dict, to_node: dict) -> float:
        d_lat = float(to_node["lat"]) - float(from_node["lat"])
        d_lng = float(to_node["lng"]) - float(from_node["lng"])
        return math.sqrt(d_lat * d_lat + d_lng * d_lng)

    def heuristic(self, from_id: int, to_id: int) -> float:
        from_node = self.nodes.get(from_id)
        to_node = self.nodes.get(to_id)
        if not from_node or not to_node:
            return float("inf")
        return self.calculate_euclidean_distance(from_node, to_node)


def build_graph_from_json(data: dict[str, Any]) -> Graph:
    g = Graph()
    for node in data.get("nodes", []):
        g.add_node(node)
    for edge in data.get("edges", []):
        g.add_edge(edge)
    return g


def build_nodes_by_name(data: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    by_name: dict[str, list[dict[str, Any]]] = {}
    for node in data.get("nodes", []):
        name = (node.get("name") or "").strip()
        if name:
            by_name.setdefault(name, []).append(node)
    return by_name
```

---

## `campus_nav/algorithms.py` — BFS, DFS, A*, Greedy best-first

```python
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
```

---

## `processgeoJSON.py` — build `campus_nodes_edges.json` from `data.geojson`

**Note:** This is an **optional offline script** to convert raw GeoJSON into a node/edge JSON file. The live demo loads `chandigarh_nodes_edges.json` in `app.py`. Run this script only if you have `data.geojson` in the project directory (paths may need adjusting for your environment).

```python
import json
import math

def haversine_distance(coord1, coord2):
    """
    Calculate the Haversine distance between two points on the Earth's surface.
    """
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    R = 6371000  # Radius of Earth in meters

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)

    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c  # Distance in meters

def find_nearest_node(lat, lon, nodes, exclude_id=None, exclude_types=None):
    """
    Find the nearest node to the given latitude and longitude, excluding certain node IDs or types.
    """
    min_distance = float('inf')
    nearest_node_id = None
    for node_id, node in nodes.items():
        if exclude_id is not None and node_id == exclude_id:
            continue
        if exclude_types and node.get('type') in exclude_types:
            continue
        distance = haversine_distance((lat, lon), (node['lat'], node['lng']))
        if distance < min_distance:
            min_distance = distance
            nearest_node_id = node_id
    return nearest_node_id

def connect_node_to_nearest_node(node_id, lat, lon, nodes, edges, accessible, exclude_types=None):
    """
    Connects a node to the nearest node in the graph, excluding nodes of certain types.
    """
    if nodes:
        nearest_node_id = find_nearest_node(lat, lon, nodes, exclude_id=node_id, exclude_types=exclude_types)
        if nearest_node_id and nearest_node_id != node_id:
            from_node = nodes[node_id]
            to_node = nodes[nearest_node_id]

            distance = haversine_distance(
                (from_node['lat'], from_node['lng']),
                (to_node['lat'], to_node['lng'])
            )
            time = distance / 1.4  # Average walking speed in m/s

            # Create the edge from node to nearest node
            edge = {
                'from': node_id,
                'to': nearest_node_id,
                'distance': distance,
                'time': time,
                'accessible': accessible
            }
            edges.append(edge)

            # Also add the reverse edge if the graph is undirected
            reverse_edge = {
                'from': nearest_node_id,
                'to': node_id,
                'distance': distance,
                'time': time,
                'accessible': accessible
            }
            edges.append(reverse_edge)

# Check if a node exists within a threshold
def node_exists(lat, lon, nodes, threshold):
    for node in nodes.values():
        distance = haversine_distance((lat, lon), (node['lat'], node['lng']))
        if distance <= threshold:
            return node['id']
    return None

# Load the GeoJSON data
with open('data.geojson', 'r') as f:
    data = json.load(f)

nodes = {}
edges = []
node_id_counter = 1  # To assign unique IDs to nodes

# Define the distance threshold (in meters)
NODE_MATCH_THRESHOLD = 1.0

# Separate features by geometry type
line_features = []
polygon_features = []

for feature in data['features']:
    geometry_type = feature['geometry']['type']
    if geometry_type == 'LineString':
        line_features.append(feature)
    elif geometry_type == 'Polygon':
        polygon_features.append(feature)
    # You can add more geometry types if needed

# Process LineString features first (paths)
for feature in line_features:
    properties = feature.get('properties', {})
    tags = properties  # Assuming tags are directly in properties

    # Determine accessibility
    accessible = True

    coordinates = feature['geometry']['coordinates']
    nodes_in_way = []

    # Process each coordinate pair
    for coord in coordinates:
        lon, lat = coord  # GeoJSON uses [longitude, latitude]
        # Check if node already exists within threshold
        existing_node_id = node_exists(lat, lon, nodes, NODE_MATCH_THRESHOLD)
        if existing_node_id is not None:
            node_id = existing_node_id
        else:
            node_id = node_id_counter
            node_id_counter += 1
            nodes[node_id] = {
                'id': node_id,
                'name': '',  # Paths typically don't have names
                'lat': lat,
                'lng': lon,
                'accessible': accessible,
                'type': 'path'
            }
        nodes_in_way.append(node_id)

    # Create edges between consecutive nodes
    for i in range(len(nodes_in_way) - 1):
        from_node_id = nodes_in_way[i]
        to_node_id = nodes_in_way[i + 1]
        from_node = nodes[from_node_id]
        to_node = nodes[to_node_id]

        distance = haversine_distance(
            (from_node['lat'], from_node['lng']),
            (to_node['lat'], to_node['lng'])
        )
        time = distance / 1.4  # Average walking speed in m/s

        edge = {
            'from': from_node_id,
            'to': to_node_id,
            'distance': distance,
            'time': time,
            'accessible': accessible,
            'name': ''  # Paths typically don't have names
        }
        edges.append(edge)

# Process Polygon features next (buildings)
for feature in polygon_features:
    properties = feature.get('properties', {})
    tags = properties  # Assuming tags are directly in properties

    # Extract the name from properties
    feature_name = properties.get('name', '')

    # Only process named Polygons (buildings)
    if feature_name:
        # Determine accessibility
        accessible = True

        # Process the outer ring
        outer_ring = feature['geometry']['coordinates'][0]
        nodes_in_building = []

        # Process each coordinate pair in the outer ring
        for coord in outer_ring:
            lon, lat = coord
            # Check if node already exists within threshold
            existing_node_id = node_exists(lat, lon, nodes, NODE_MATCH_THRESHOLD)
            if existing_node_id is not None:
                node_id = existing_node_id
                if not nodes[node_id]['name']:
                    nodes[node_id]['name'] = feature_name
            else:
                node_id = node_id_counter
                node_id_counter += 1
                nodes[node_id] = {
                    'id': node_id,
                    'name': feature_name,
                    'lat': lat,
                    'lng': lon,
                    'accessible': accessible,
                    'type': 'building'
                }
            nodes_in_building.append(node_id)

            # Connect this node to the nearest node in the path network, excluding other building nodes
            connect_node_to_nearest_node(
                node_id, lat, lon, nodes, edges, accessible, exclude_types={'building'}
            )

        # Create edges between consecutive nodes (forming the building perimeter)
        for i in range(len(nodes_in_building)):
            from_node_id = nodes_in_building[i]
            to_node_id = nodes_in_building[(i + 1) % len(nodes_in_building)]
            from_node = nodes[from_node_id]
            to_node = nodes[to_node_id]

            distance = haversine_distance(
                (from_node['lat'], from_node['lng']),
                (to_node['lat'], to_node['lng'])
            )
            time = distance / 1.4  # Average walking speed in m/s

            edge = {
                'from': from_node_id,
                'to': to_node_id,
                'distance': distance,
                'time': time,
                'accessible': accessible,
                'name': feature_name
            }
            edges.append(edge)

# Build the final JSON structure
campus_data = {
    'nodes': list(nodes.values()),
    'edges': edges
}

# Save to JSON file
with open('campus_nodes_edges.json', 'w') as f:
    json.dump(campus_data, f, indent=2)

print("Data extraction and conversion complete.")
```

---

*End of Python submission. For a running application, also include `index.html`, `css/styles.css`, `chandigarh_nodes_edges.json`, and `js/app.js` in your project archive. Pathfinding logic is entirely in the Python files above.*
