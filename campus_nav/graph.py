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
