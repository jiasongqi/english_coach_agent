"""Property-based tests for AdaptiveEngine state persistence round-trip.

**Validates: Requirements 8.2**

Property 17: State persistence round-trip — For any adaptive state (review_items list +
session_errors + translationese_errors), serializing to JSON and deserializing shall
produce an equivalent state.
"""

import os

import pytest
import numpy as np
from datetime import date
from hypothesis import given, settings, assume
from hypothesis import strategies as st

HYPOTHESIS_MAX_EXAMPLES = int(os.environ.get("HYPOTHESIS_MAX_EXAMPLES", "30"))

from adaptive.engine import AdaptiveEngine
from adaptive.scheduler import ReviewItem, ReviewHistory
from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, NodeType
from adaptive.ef_adjuster import EFAdjuster


# --- FakeMemoryAgent ---


class FakeMemoryAgent:
    """A fake memory agent that stores data in a dict, mimicking Memory_Agent."""

    def __init__(self):
        self.store = {}

    def _save_json(self, filename, data):
        self.store[filename] = data

    def _load_json(self, filename):
        return self.store.get(filename, {})


# --- Strategies ---

item_id_st = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_:-"),
    min_size=1,
    max_size=30,
)

item_type_st = st.sampled_from(["vocabulary", "pattern", "scene"])

easiness_factor_st = st.floats(min_value=1.3, max_value=5.0, allow_nan=False, allow_infinity=False)

interval_st = st.integers(min_value=1, max_value=60)

repetition_count_st = st.integers(min_value=0, max_value=50)

quality_st = st.integers(min_value=0, max_value=5)

date_st = st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31))

node_type_st = st.sampled_from([NodeType.VOCABULARY, NodeType.PATTERN, NodeType.SCENE])

label_st = st.text(min_size=1, max_size=30)

mastery_score_st = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)

difficulty_level_st = st.integers(min_value=1, max_value=5)

edge_weight_st = st.floats(min_value=0.1, max_value=10.0, allow_nan=False, allow_infinity=False)

error_count_st = st.integers(min_value=0, max_value=100)

error_key_st = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_: -"),
    min_size=1,
    max_size=30,
)


@st.composite
def review_items(draw):
    """Generate a valid ReviewItem."""
    return ReviewItem(
        item_id=draw(item_id_st),
        item_type=draw(item_type_st),
        easiness_factor=draw(easiness_factor_st),
        interval=draw(interval_st),
        repetition_count=draw(repetition_count_st),
        next_review_date=draw(date_st),
        last_quality=draw(quality_st),
    )


@st.composite
def review_histories(draw):
    """Generate a valid ReviewHistory entry."""
    quality = draw(quality_st)
    return ReviewHistory(
        item_id=draw(item_id_st),
        quality=quality,
        interval_used=draw(interval_st),
        easiness_factor=draw(easiness_factor_st),
        passed=quality >= 3,
    )


@st.composite
def knowledge_nodes_st(draw):
    """Generate a valid KnowledgeNode."""
    return KnowledgeNode(
        node_id=draw(item_id_st),
        node_type=draw(node_type_st),
        label=draw(label_st),
        mastery_score=draw(mastery_score_st),
        difficulty_level=draw(difficulty_level_st),
    )


@st.composite
def knowledge_graphs(draw):
    """Generate a random KnowledgeGraph with nodes and edges."""
    num_nodes = draw(st.integers(min_value=0, max_value=10))
    nodes = draw(
        st.lists(
            knowledge_nodes_st(),
            min_size=num_nodes,
            max_size=num_nodes,
            unique_by=lambda n: n.node_id,
        )
    )

    graph = KnowledgeGraph()
    for node in nodes:
        graph.add_node(node)

    # Add random edges between existing nodes
    node_ids = [n.node_id for n in nodes]
    if len(node_ids) >= 2:
        num_edges = draw(st.integers(min_value=0, max_value=min(len(node_ids) * 2, 15)))
        for _ in range(num_edges):
            a = draw(st.sampled_from(node_ids))
            b = draw(st.sampled_from(node_ids))
            if a != b:
                weight = draw(edge_weight_st)
                graph.add_edge(a, b, weight)

    return graph


@st.composite
def ef_adjuster_states(draw):
    """Generate a random EFAdjuster state (trained or untrained)."""
    adjuster = EFAdjuster()
    trained = draw(st.booleans())
    if trained:
        # Generate random weights (4 values: w_avg_quality, w_interval_ratio, w_error_momentum, bias)
        weights = draw(
            st.lists(
                st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                min_size=4,
                max_size=4,
            )
        )
        adjuster.weights = np.array(weights)
        adjuster.trained = True
    else:
        adjuster.trained = False
        adjuster.weights = None
    return adjuster


@st.composite
def session_errors_dicts(draw):
    """Generate a random session_errors dict."""
    num_entries = draw(st.integers(min_value=0, max_value=10))
    keys = draw(
        st.lists(error_key_st, min_size=num_entries, max_size=num_entries, unique=True)
    )
    values = draw(
        st.lists(
            st.integers(min_value=1, max_value=50),
            min_size=num_entries,
            max_size=num_entries,
        )
    )
    return dict(zip(keys, values))


@st.composite
def adaptive_engine_states(draw):
    """Generate a full random AdaptiveEngine state for persistence testing."""
    engine = AdaptiveEngine()

    # Random review_items (unique by item_id)
    engine.review_items = draw(
        st.lists(review_items(), min_size=0, max_size=10, unique_by=lambda r: r.item_id)
    )

    # Random review_history
    engine.review_history = draw(
        st.lists(review_histories(), min_size=0, max_size=15)
    )

    # Random session_errors and translationese_errors
    engine.session_errors = draw(session_errors_dicts())
    engine.translationese_errors = draw(session_errors_dicts())

    # Random knowledge graph
    engine.graph = draw(knowledge_graphs())
    engine.recommender.graph = engine.graph

    # Random EFAdjuster state
    engine.ef_adjuster = draw(ef_adjuster_states())
    engine.scheduler.ef_adjuster = engine.ef_adjuster

    return engine


# --- Property 17: State persistence round-trip ---


class TestStatePersistenceRoundTrip:
    """**Validates: Requirements 8.2**

    Property 17: For any adaptive state (review_items list + session_errors +
    translationese_errors), serializing to JSON and deserializing shall produce
    an equivalent state.
    """

    @given(engine=adaptive_engine_states())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_review_items_round_trip(self, engine):
        """save_state → load_state preserves review_items with matching fields."""
        memory = FakeMemoryAgent()
        engine.save_state(memory)

        restored = AdaptiveEngine()
        restored.load_state(memory)

        assert len(restored.review_items) == len(engine.review_items), (
            f"Expected {len(engine.review_items)} review_items, got {len(restored.review_items)}"
        )

        # Sort both by item_id for consistent comparison
        orig_sorted = sorted(engine.review_items, key=lambda r: r.item_id)
        rest_sorted = sorted(restored.review_items, key=lambda r: r.item_id)

        for orig, rest in zip(orig_sorted, rest_sorted):
            assert orig.item_id == rest.item_id
            assert orig.item_type == rest.item_type
            assert abs(orig.easiness_factor - rest.easiness_factor) < 1e-9
            assert orig.interval == rest.interval
            assert orig.repetition_count == rest.repetition_count
            assert orig.next_review_date == rest.next_review_date
            assert orig.last_quality == rest.last_quality

    @given(engine=adaptive_engine_states())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_review_history_round_trip(self, engine):
        """save_state → load_state preserves review_history entries."""
        memory = FakeMemoryAgent()
        engine.save_state(memory)

        restored = AdaptiveEngine()
        restored.load_state(memory)

        assert len(restored.review_history) == len(engine.review_history), (
            f"Expected {len(engine.review_history)} history entries, "
            f"got {len(restored.review_history)}"
        )

        for orig, rest in zip(engine.review_history, restored.review_history):
            assert orig.item_id == rest.item_id
            assert orig.quality == rest.quality
            assert orig.interval_used == rest.interval_used
            assert abs(orig.easiness_factor - rest.easiness_factor) < 1e-9
            assert orig.passed == rest.passed

    @given(engine=adaptive_engine_states())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_session_errors_round_trip(self, engine):
        """save_state → load_state preserves session_errors dict."""
        memory = FakeMemoryAgent()
        engine.save_state(memory)

        restored = AdaptiveEngine()
        restored.load_state(memory)

        assert restored.session_errors == engine.session_errors, (
            f"session_errors mismatch: expected {engine.session_errors}, "
            f"got {restored.session_errors}"
        )

    @given(engine=adaptive_engine_states())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_translationese_errors_round_trip(self, engine):
        """save_state → load_state preserves translationese_errors dict."""
        memory = FakeMemoryAgent()
        engine.save_state(memory)

        restored = AdaptiveEngine()
        restored.load_state(memory)

        assert restored.translationese_errors == engine.translationese_errors, (
            f"translationese_errors mismatch: expected {engine.translationese_errors}, "
            f"got {restored.translationese_errors}"
        )

    @given(engine=adaptive_engine_states())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_knowledge_graph_round_trip(self, engine):
        """save_state → load_state preserves knowledge graph nodes and edges."""
        memory = FakeMemoryAgent()
        engine.save_state(memory)

        restored = AdaptiveEngine()
        restored.load_state(memory)

        # Same node set
        assert set(engine.graph.nodes.keys()) == set(restored.graph.nodes.keys()), (
            f"Graph node keys mismatch after round-trip"
        )

        # Same node properties
        for nid in engine.graph.nodes:
            orig = engine.graph.nodes[nid]
            rest = restored.graph.nodes[nid]
            assert orig.node_id == rest.node_id
            assert orig.node_type == rest.node_type
            assert orig.label == rest.label
            assert abs(orig.mastery_score - rest.mastery_score) < 1e-9
            assert orig.difficulty_level == rest.difficulty_level

        # Same edge structure (use to_dict comparison)
        orig_dict = engine.graph.to_dict()
        rest_dict = restored.graph.to_dict()
        assert set(orig_dict["edges"].keys()) == set(rest_dict["edges"].keys())
        for source_id in orig_dict["edges"]:
            orig_neighbors = orig_dict["edges"][source_id]
            rest_neighbors = rest_dict["edges"][source_id]
            assert set(orig_neighbors.keys()) == set(rest_neighbors.keys()), (
                f"Edge neighbors mismatch for {source_id}"
            )
            for target_id in orig_neighbors:
                assert abs(orig_neighbors[target_id] - rest_neighbors[target_id]) < 1e-9

    @given(engine=adaptive_engine_states())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_ef_adjuster_round_trip(self, engine):
        """save_state → load_state preserves EFAdjuster trained state and weights."""
        memory = FakeMemoryAgent()
        engine.save_state(memory)

        restored = AdaptiveEngine()
        restored.load_state(memory)

        assert restored.ef_adjuster.trained == engine.ef_adjuster.trained, (
            f"EFAdjuster trained mismatch: expected {engine.ef_adjuster.trained}, "
            f"got {restored.ef_adjuster.trained}"
        )

        if engine.ef_adjuster.weights is not None:
            assert restored.ef_adjuster.weights is not None, (
                "EFAdjuster weights should not be None after round-trip"
            )
            assert np.allclose(
                restored.ef_adjuster.weights, engine.ef_adjuster.weights
            ), (
                f"EFAdjuster weights mismatch: expected {engine.ef_adjuster.weights}, "
                f"got {restored.ef_adjuster.weights}"
            )
        else:
            assert restored.ef_adjuster.weights is None, (
                "EFAdjuster weights should be None for untrained model"
            )

    @given(engine=adaptive_engine_states())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_full_state_equivalence(self, engine):
        """save_state → load_state produces a fully equivalent engine state."""
        memory = FakeMemoryAgent()
        engine.save_state(memory)

        restored = AdaptiveEngine()
        restored.load_state(memory)

        # Review items count and IDs match
        orig_ids = sorted(r.item_id for r in engine.review_items)
        rest_ids = sorted(r.item_id for r in restored.review_items)
        assert orig_ids == rest_ids

        # Review history count matches
        assert len(restored.review_history) == len(engine.review_history)

        # Error dicts match
        assert restored.session_errors == engine.session_errors
        assert restored.translationese_errors == engine.translationese_errors

        # Graph equivalence via to_dict
        orig_graph_dict = engine.graph.to_dict()
        rest_graph_dict = restored.graph.to_dict()
        assert orig_graph_dict["nodes"] == rest_graph_dict["nodes"]

        # EFAdjuster state matches
        assert restored.ef_adjuster.trained == engine.ef_adjuster.trained
        if engine.ef_adjuster.weights is not None:
            assert np.allclose(restored.ef_adjuster.weights, engine.ef_adjuster.weights)

        # Scheduler's ef_adjuster is the restored one
        assert restored.scheduler.ef_adjuster is restored.ef_adjuster
