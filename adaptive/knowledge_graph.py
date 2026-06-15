"""KnowledgeGraph — in-memory node/edge store + traversal."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Dict, Set

if TYPE_CHECKING:
    from models.schema import SceneDefinition


class NodeType(Enum):
    """Types of nodes in the knowledge graph."""

    VOCABULARY = "vocabulary"
    PATTERN = "pattern"
    SCENE = "scene"


@dataclass
class KnowledgeNode:
    """A node in the knowledge graph."""

    node_id: str
    node_type: NodeType
    label: str  # human-readable label (the word, pattern text, or scene name)
    mastery_score: float = 0.5  # 0.0 - 1.0
    difficulty_level: int = 1  # 1 (basic) to 5 (advanced)


@dataclass
class KnowledgeEdge:
    """A bidirectional association between two nodes."""

    source_id: str
    target_id: str
    weight: float = 1.0  # association strength


class KnowledgeGraph:
    """Lightweight in-memory graph using adjacency list representation."""

    def __init__(self) -> None:
        self.nodes: Dict[str, KnowledgeNode] = {}
        self.edges: Dict[str, Dict[str, float]] = {}  # node_id -> {neighbor_id: weight}

    def add_node(self, node: KnowledgeNode) -> None:
        """Add or update a node. Initializes edge dict if new."""
        self.nodes[node.node_id] = node
        if node.node_id not in self.edges:
            self.edges[node.node_id] = {}

    def add_edge(self, source_id: str, target_id: str, weight: float = 1.0) -> None:
        """Add or update a bidirectional edge. No duplicates created."""
        self.edges.setdefault(source_id, {})[target_id] = weight
        self.edges.setdefault(target_id, {})[source_id] = weight

    def get_neighbors(self, node_id: str, max_hops: int = 1) -> Set[str]:
        """BFS traversal returning all node_ids within max_hops from source (excluding source)."""
        visited: Set[str] = set()
        frontier: Set[str] = {node_id}
        for _ in range(max_hops):
            next_frontier: Set[str] = set()
            for nid in frontier:
                for neighbor in self.edges.get(nid, {}):
                    if neighbor not in visited and neighbor != node_id:
                        next_frontier.add(neighbor)
            visited.update(next_frontier)
            frontier = next_frontier
        return visited

    def load_scene(self, scene: "SceneDefinition") -> None:
        """Extract vocabulary and pattern nodes from a scene definition, creating edges."""
        scene_node = KnowledgeNode(
            node_id=f"scene:{scene.scene_id}",
            node_type=NodeType.SCENE,
            label=scene.name,
        )
        self.add_node(scene_node)

        for word in scene.required_words:
            vocab_node = KnowledgeNode(
                node_id=f"vocab:{word}",
                node_type=NodeType.VOCABULARY,
                label=word,
            )
            self.add_node(vocab_node)
            self.add_edge(scene_node.node_id, vocab_node.node_id)

        for pattern in scene.required_patterns:
            pattern_node = KnowledgeNode(
                node_id=f"pattern:{pattern}",
                node_type=NodeType.PATTERN,
                label=pattern,
            )
            self.add_node(pattern_node)
            self.add_edge(scene_node.node_id, pattern_node.node_id)

    def to_dict(self) -> Dict:
        """Serialize graph to JSON-compatible dict."""
        return {
            "nodes": {
                nid: {
                    "node_id": n.node_id,
                    "node_type": n.node_type.value,
                    "label": n.label,
                    "mastery_score": n.mastery_score,
                    "difficulty_level": n.difficulty_level,
                }
                for nid, n in self.nodes.items()
            },
            "edges": self.edges,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "KnowledgeGraph":
        """Deserialize graph from JSON-compatible dict."""
        graph = cls()
        for nid, ndata in data.get("nodes", {}).items():
            graph.add_node(
                KnowledgeNode(
                    node_id=ndata["node_id"],
                    node_type=NodeType(ndata["node_type"]),
                    label=ndata["label"],
                    mastery_score=ndata.get("mastery_score", 0.5),
                    difficulty_level=ndata.get("difficulty_level", 1),
                )
            )
        for source_id, neighbors in data.get("edges", {}).items():
            for target_id, weight in neighbors.items():
                graph.edges.setdefault(source_id, {})[target_id] = weight
        return graph
