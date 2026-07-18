"""Property-based tests for KnowledgeGraph.

Validates: Requirements 4.2, 4.3, 4.4, 4.5, 8.4
"""

import os

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

HYPOTHESIS_MAX_EXAMPLES = int(os.environ.get("HYPOTHESIS_MAX_EXAMPLES", "30"))

from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, KnowledgeEdge, NodeType
from models.schema import SceneDefinition


# --- Strategies ---

node_id_st = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_-"),
    min_size=1,
    max_size=20,
)

node_type_st = st.sampled_from([NodeType.VOCABULARY, NodeType.PATTERN, NodeType.SCENE])

label_st = st.text(min_size=1, max_size=30)

mastery_score_st = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)

difficulty_level_st = st.integers(min_value=1, max_value=5)

edge_weight_st = st.floats(min_value=0.1, max_value=10.0, allow_nan=False, allow_infinity=False)


@st.composite
def knowledge_nodes(draw):
    """Generate a valid KnowledgeNode."""
    return KnowledgeNode(
        node_id=draw(node_id_st),
        node_type=draw(node_type_st),
        label=draw(label_st),
        mastery_score=draw(mastery_score_st),
        difficulty_level=draw(difficulty_level_st),
    )


@st.composite
def distinct_node_id_pairs(draw):
    """Generate two distinct node_ids."""
    a = draw(node_id_st)
    b = draw(node_id_st)
    assume(a != b)
    return a, b


@st.composite
def scene_definitions(draw):
    """Generate a SceneDefinition with unique words and patterns."""
    scene_id = draw(st.text(
        alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_"),
        min_size=1,
        max_size=15,
    ))
    name = draw(st.text(min_size=1, max_size=30))
    # Generate unique words and patterns to avoid duplicates
    words = draw(st.lists(
        st.text(
            alphabet=st.characters(whitelist_categories=("L",), whitelist_characters="-"),
            min_size=1,
            max_size=15,
        ),
        min_size=0,
        max_size=10,
        unique=True,
    ))
    patterns = draw(st.lists(
        st.text(
            alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters=" _'"),
            min_size=1,
            max_size=20,
        ),
        min_size=0,
        max_size=10,
        unique=True,
    ))
    # Ensure no overlap between word-based IDs and pattern-based IDs
    # (they use different prefixes so no conflict in node_ids)
    return SceneDefinition(
        scene_id=scene_id,
        name=name,
        level="beginner",
        goal="practice",
        difficulty="easy",
        required_patterns=patterns,
        required_words=words,
        dialogue_script=[],
        success_condition={},
        progression=[],
        mode="guided",
    )


@st.composite
def connected_graphs(draw):
    """Generate a connected graph with known topology for BFS testing.

    Returns (graph, node_ids, adjacency_dict) where adjacency_dict maps
    each node_id to the set of its direct neighbors.
    """
    num_nodes = draw(st.integers(min_value=2, max_value=15))
    # Generate unique node_ids
    node_ids = []
    for i in range(num_nodes):
        node_ids.append(f"node_{i}")

    graph = KnowledgeGraph()
    adjacency = {nid: set() for nid in node_ids}

    # Add all nodes
    for nid in node_ids:
        graph.add_node(KnowledgeNode(
            node_id=nid,
            node_type=NodeType.VOCABULARY,
            label=f"label_{nid}",
        ))

    # Build a spanning tree first to ensure connectivity
    for i in range(1, num_nodes):
        # Connect node i to a random earlier node
        j = draw(st.integers(min_value=0, max_value=i - 1))
        graph.add_edge(node_ids[i], node_ids[j])
        adjacency[node_ids[i]].add(node_ids[j])
        adjacency[node_ids[j]].add(node_ids[i])

    # Add some extra random edges
    num_extra = draw(st.integers(min_value=0, max_value=min(num_nodes * 2, 20)))
    for _ in range(num_extra):
        a_idx = draw(st.integers(min_value=0, max_value=num_nodes - 1))
        b_idx = draw(st.integers(min_value=0, max_value=num_nodes - 1))
        if a_idx != b_idx:
            graph.add_edge(node_ids[a_idx], node_ids[b_idx])
            adjacency[node_ids[a_idx]].add(node_ids[b_idx])
            adjacency[node_ids[b_idx]].add(node_ids[a_idx])

    return graph, node_ids, adjacency


# --- Property 8: Knowledge graph bidirectionality ---

class TestKnowledgeGraphBidirectionality:
    """**Validates: Requirements 4.2**

    Property 8: For any edge added between nodes A and B, traversing from A shall
    include B in neighbors and traversing from B shall include A in neighbors.
    """

    @given(
        node_a_id=node_id_st,
        node_b_id=node_id_st,
        weight=edge_weight_st,
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_edge_bidirectional_in_neighbors(self, node_a_id, node_b_id, weight):
        """Adding edge(A, B) makes B reachable from A and A reachable from B."""
        assume(node_a_id != node_b_id)

        graph = KnowledgeGraph()
        graph.add_node(KnowledgeNode(node_id=node_a_id, node_type=NodeType.VOCABULARY, label="A"))
        graph.add_node(KnowledgeNode(node_id=node_b_id, node_type=NodeType.VOCABULARY, label="B"))
        graph.add_edge(node_a_id, node_b_id, weight)

        neighbors_of_a = graph.get_neighbors(node_a_id, max_hops=1)
        neighbors_of_b = graph.get_neighbors(node_b_id, max_hops=1)

        assert node_b_id in neighbors_of_a, (
            f"Node B ({node_b_id}) should be in neighbors of A ({node_a_id})"
        )
        assert node_a_id in neighbors_of_b, (
            f"Node A ({node_a_id}) should be in neighbors of B ({node_b_id})"
        )

    @given(
        node_a_id=node_id_st,
        node_b_id=node_id_st,
        weight=edge_weight_st,
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_edge_bidirectional_in_adjacency(self, node_a_id, node_b_id, weight):
        """Adding edge(A, B) stores weight in both directions in adjacency dict."""
        assume(node_a_id != node_b_id)

        graph = KnowledgeGraph()
        graph.add_node(KnowledgeNode(node_id=node_a_id, node_type=NodeType.VOCABULARY, label="A"))
        graph.add_node(KnowledgeNode(node_id=node_b_id, node_type=NodeType.VOCABULARY, label="B"))
        graph.add_edge(node_a_id, node_b_id, weight)

        assert node_b_id in graph.edges[node_a_id], (
            f"Edge A->B not found in adjacency"
        )
        assert node_a_id in graph.edges[node_b_id], (
            f"Edge B->A not found in adjacency"
        )
        assert graph.edges[node_a_id][node_b_id] == weight
        assert graph.edges[node_b_id][node_a_id] == weight


# --- Property 9: Knowledge graph no-duplicate edges ---

class TestKnowledgeGraphNoDuplicateEdges:
    """**Validates: Requirements 4.4**

    Property 9: For any pair of nodes (A, B), adding an edge between them N times
    (N >= 1) shall result in exactly one edge entry from A to B and one from B to A
    (with the latest weight value).
    """

    @given(
        node_a_id=node_id_st,
        node_b_id=node_id_st,
        weights=st.lists(edge_weight_st, min_size=1, max_size=20),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_repeated_edges_no_duplicates(self, node_a_id, node_b_id, weights):
        """Adding edge(A, B) N times results in exactly one entry with the last weight."""
        assume(node_a_id != node_b_id)

        graph = KnowledgeGraph()
        graph.add_node(KnowledgeNode(node_id=node_a_id, node_type=NodeType.VOCABULARY, label="A"))
        graph.add_node(KnowledgeNode(node_id=node_b_id, node_type=NodeType.PATTERN, label="B"))

        for w in weights:
            graph.add_edge(node_a_id, node_b_id, w)

        # Only one entry per direction
        assert len([k for k in graph.edges[node_a_id] if k == node_b_id]) == 1, (
            f"Expected exactly one edge A->B"
        )
        assert len([k for k in graph.edges[node_b_id] if k == node_a_id]) == 1, (
            f"Expected exactly one edge B->A"
        )

        # Weight is the latest value
        last_weight = weights[-1]
        assert graph.edges[node_a_id][node_b_id] == last_weight, (
            f"Expected weight {last_weight}, got {graph.edges[node_a_id][node_b_id]}"
        )
        assert graph.edges[node_b_id][node_a_id] == last_weight, (
            f"Expected weight {last_weight}, got {graph.edges[node_b_id][node_a_id]}"
        )

    @given(
        node_a_id=node_id_st,
        node_b_id=node_id_st,
        n=st.integers(min_value=1, max_value=50),
        weight=edge_weight_st,
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_same_weight_repeated_no_duplicates(self, node_a_id, node_b_id, n, weight):
        """Adding the same edge N times with the same weight yields one entry."""
        assume(node_a_id != node_b_id)

        graph = KnowledgeGraph()
        graph.add_node(KnowledgeNode(node_id=node_a_id, node_type=NodeType.VOCABULARY, label="A"))
        graph.add_node(KnowledgeNode(node_id=node_b_id, node_type=NodeType.VOCABULARY, label="B"))

        for _ in range(n):
            graph.add_edge(node_a_id, node_b_id, weight)

        # get_neighbors should return B exactly once from A
        neighbors_a = graph.get_neighbors(node_a_id, max_hops=1)
        assert node_b_id in neighbors_a
        # Adjacency dict has exactly one entry
        assert list(graph.edges[node_a_id].keys()).count(node_b_id) == 1


# --- Property 10: Knowledge graph scene extraction ---

class TestKnowledgeGraphSceneExtraction:
    """**Validates: Requirements 4.3**

    Property 10: For any SceneDefinition with required_words list W and
    required_patterns list P, calling load_scene() shall produce a graph containing
    exactly |W| vocabulary nodes, |P| pattern nodes, and 1 scene node, with edges
    connecting the scene to every vocabulary and pattern node.
    """

    @given(scene=scene_definitions())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_scene_node_counts(self, scene):
        """load_scene produces correct node counts by type."""
        graph = KnowledgeGraph()
        graph.load_scene(scene)

        vocab_nodes = [n for n in graph.nodes.values() if n.node_type == NodeType.VOCABULARY]
        pattern_nodes = [n for n in graph.nodes.values() if n.node_type == NodeType.PATTERN]
        scene_nodes = [n for n in graph.nodes.values() if n.node_type == NodeType.SCENE]

        assert len(vocab_nodes) == len(scene.required_words), (
            f"Expected {len(scene.required_words)} vocab nodes, got {len(vocab_nodes)}"
        )
        assert len(pattern_nodes) == len(scene.required_patterns), (
            f"Expected {len(scene.required_patterns)} pattern nodes, got {len(pattern_nodes)}"
        )
        assert len(scene_nodes) == 1, (
            f"Expected 1 scene node, got {len(scene_nodes)}"
        )

    @given(scene=scene_definitions())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_scene_edges_to_all_children(self, scene):
        """Scene node is connected to every vocabulary and pattern node."""
        graph = KnowledgeGraph()
        graph.load_scene(scene)

        scene_node_id = f"scene:{scene.scene_id}"

        # Scene must be neighbor of every vocab node
        for word in scene.required_words:
            vocab_id = f"vocab:{word}"
            assert vocab_id in graph.edges.get(scene_node_id, {}), (
                f"Scene not connected to vocab:{word}"
            )
            assert scene_node_id in graph.edges.get(vocab_id, {}), (
                f"vocab:{word} not connected back to scene"
            )

        # Scene must be neighbor of every pattern node
        for pattern in scene.required_patterns:
            pattern_id = f"pattern:{pattern}"
            assert pattern_id in graph.edges.get(scene_node_id, {}), (
                f"Scene not connected to pattern:{pattern}"
            )
            assert scene_node_id in graph.edges.get(pattern_id, {}), (
                f"pattern:{pattern} not connected back to scene"
            )

    @given(scene=scene_definitions())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_scene_total_node_count(self, scene):
        """Total nodes = |W| + |P| + 1 (the scene node)."""
        graph = KnowledgeGraph()
        graph.load_scene(scene)

        expected_total = len(scene.required_words) + len(scene.required_patterns) + 1
        assert len(graph.nodes) == expected_total, (
            f"Expected {expected_total} total nodes, got {len(graph.nodes)}"
        )


# --- Property 11: Knowledge graph traversal correctness ---

class TestKnowledgeGraphTraversalCorrectness:
    """**Validates: Requirements 4.5**

    Property 11: For any connected graph, source node S, and hop distance H,
    get_neighbors(S, H) shall return exactly the set of nodes reachable from S
    in at most H hops (excluding S itself).
    """

    @given(data=st.data(), graph_data=connected_graphs())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_bfs_matches_reference(self, data, graph_data):
        """get_neighbors(S, H) returns exactly nodes reachable in <= H hops."""
        graph, node_ids, adjacency = graph_data
        source_idx = data.draw(st.integers(min_value=0, max_value=len(node_ids) - 1))
        source = node_ids[source_idx]
        max_hops = data.draw(st.integers(min_value=1, max_value=min(5, len(node_ids))))

        # Reference BFS implementation
        expected = set()
        frontier = {source}
        for _ in range(max_hops):
            next_frontier = set()
            for nid in frontier:
                for neighbor in adjacency[nid]:
                    if neighbor != source and neighbor not in expected:
                        next_frontier.add(neighbor)
            expected.update(next_frontier)
            frontier = next_frontier

        result = graph.get_neighbors(source, max_hops=max_hops)

        assert result == expected, (
            f"BFS mismatch for source={source}, hops={max_hops}. "
            f"Expected {expected}, got {result}"
        )

    @given(data=st.data(), graph_data=connected_graphs())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_source_not_in_result(self, data, graph_data):
        """The source node itself is never in the get_neighbors result."""
        graph, node_ids, _ = graph_data
        source_idx = data.draw(st.integers(min_value=0, max_value=len(node_ids) - 1))
        source = node_ids[source_idx]
        max_hops = data.draw(st.integers(min_value=1, max_value=min(5, len(node_ids))))

        result = graph.get_neighbors(source, max_hops=max_hops)

        assert source not in result, (
            f"Source node {source} should not be in its own neighbors"
        )

    @given(data=st.data(), graph_data=connected_graphs())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_hop_1_equals_direct_neighbors(self, data, graph_data):
        """With max_hops=1, result equals the direct adjacency set minus source."""
        graph, node_ids, adjacency = graph_data
        source_idx = data.draw(st.integers(min_value=0, max_value=len(node_ids) - 1))
        source = node_ids[source_idx]

        result = graph.get_neighbors(source, max_hops=1)

        expected = adjacency[source] - {source}
        assert result == expected, (
            f"Hop-1 mismatch for source={source}. Expected {expected}, got {result}"
        )


# --- Property 18: Knowledge graph serialization round-trip ---

class TestKnowledgeGraphSerializationRoundTrip:
    """**Validates: Requirements 8.4**

    Property 18: For any valid KnowledgeGraph instance,
    KnowledgeGraph.from_dict(graph.to_dict()) shall produce a graph with identical
    nodes and edges.
    """

    @given(scene=scene_definitions())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_round_trip_preserves_scene_graph(self, scene):
        """Serialize and deserialize a scene-loaded graph, verify nodes and edges match."""
        graph = KnowledgeGraph()
        graph.load_scene(scene)

        serialized = graph.to_dict()
        restored = KnowledgeGraph.from_dict(serialized)

        # Same node set
        assert set(graph.nodes.keys()) == set(restored.nodes.keys()), (
            f"Node keys mismatch after round-trip"
        )

        # Same node properties
        for nid in graph.nodes:
            orig = graph.nodes[nid]
            rest = restored.nodes[nid]
            assert orig.node_id == rest.node_id
            assert orig.node_type == rest.node_type
            assert orig.label == rest.label
            assert orig.mastery_score == rest.mastery_score
            assert orig.difficulty_level == rest.difficulty_level

        # Same edge structure
        assert set(graph.edges.keys()) == set(restored.edges.keys()), (
            f"Edge keys mismatch after round-trip"
        )
        for source_id in graph.edges:
            assert graph.edges[source_id] == restored.edges[source_id], (
                f"Edges for {source_id} differ after round-trip"
            )

    @given(
        nodes=st.lists(knowledge_nodes(), min_size=1, max_size=10, unique_by=lambda n: n.node_id),
        data=st.data(),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_round_trip_preserves_arbitrary_graph(self, nodes, data):
        """Serialize and deserialize an arbitrary graph, verify identity."""
        graph = KnowledgeGraph()
        for node in nodes:
            graph.add_node(node)

        # Add random edges between existing nodes
        node_ids = [n.node_id for n in nodes]
        if len(node_ids) >= 2:
            num_edges = data.draw(st.integers(min_value=0, max_value=min(len(node_ids) * 2, 20)))
            for _ in range(num_edges):
                a = data.draw(st.sampled_from(node_ids))
                b = data.draw(st.sampled_from(node_ids))
                if a != b:
                    weight = data.draw(edge_weight_st)
                    graph.add_edge(a, b, weight)

        serialized = graph.to_dict()
        restored = KnowledgeGraph.from_dict(serialized)

        # Same nodes
        assert set(graph.nodes.keys()) == set(restored.nodes.keys())
        for nid in graph.nodes:
            orig = graph.nodes[nid]
            rest = restored.nodes[nid]
            assert orig.node_id == rest.node_id
            assert orig.node_type == rest.node_type
            assert orig.label == rest.label
            assert abs(orig.mastery_score - rest.mastery_score) < 1e-9
            assert orig.difficulty_level == rest.difficulty_level

        # Same edges
        assert set(graph.edges.keys()) == set(restored.edges.keys())
        for source_id in graph.edges:
            orig_neighbors = graph.edges[source_id]
            rest_neighbors = restored.edges[source_id]
            assert set(orig_neighbors.keys()) == set(rest_neighbors.keys())
            for target_id in orig_neighbors:
                assert abs(orig_neighbors[target_id] - rest_neighbors[target_id]) < 1e-9

    @given(scene=scene_definitions())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_round_trip_get_neighbors_consistent(self, scene):
        """After round-trip, get_neighbors returns same results as original graph."""
        graph = KnowledgeGraph()
        graph.load_scene(scene)

        restored = KnowledgeGraph.from_dict(graph.to_dict())

        # Check traversal consistency for all nodes
        for nid in graph.nodes:
            orig_neighbors = graph.get_neighbors(nid, max_hops=2)
            rest_neighbors = restored.get_neighbors(nid, max_hops=2)
            assert orig_neighbors == rest_neighbors, (
                f"Traversal mismatch for {nid} after round-trip"
            )
