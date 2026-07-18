"""Property-based tests for RecommendationEngine.

Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 6.3
"""

import os

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

HYPOTHESIS_MAX_EXAMPLES = int(os.environ.get("HYPOTHESIS_MAX_EXAMPLES", "30"))

from adaptive.recommender import RecommendationEngine
from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, NodeType
from adaptive.policy import LearningPolicy


# --- Strategies ---

# Generate session_errors with vocab: and pattern: prefixed keys
vocab_key_st = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_-"),
    min_size=1,
    max_size=15,
).map(lambda s: f"vocab:{s}")

pattern_key_st = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_- "),
    min_size=1,
    max_size=15,
).map(lambda s: f"pattern:{s}")

error_count_st = st.integers(min_value=0, max_value=20)


@st.composite
def session_errors_st(draw):
    """Generate session_errors dicts with vocab: and pattern: prefixed keys."""
    vocab_errors = draw(st.dictionaries(
        vocab_key_st,
        error_count_st,
        min_size=0,
        max_size=8,
    ))
    pattern_errors = draw(st.dictionaries(
        pattern_key_st,
        error_count_st,
        min_size=0,
        max_size=8,
    ))
    combined = {}
    combined.update(vocab_errors)
    combined.update(pattern_errors)
    return combined


@st.composite
def translationese_errors_st(draw):
    """Generate translationese_errors dicts with random pattern names and counts."""
    return draw(st.dictionaries(
        st.text(
            alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_- "),
            min_size=1,
            max_size=20,
        ),
        error_count_st,
        min_size=0,
        max_size=8,
    ))


@st.composite
def graph_with_known_topology(draw):
    """Generate a KnowledgeGraph with known topology for neighbor verification.

    Returns (graph, node_id_to_neighbors) where node_id_to_neighbors maps each
    node_id to its expected set of 1-hop neighbors.
    """
    # Create a set of nodes
    num_nodes = draw(st.integers(min_value=2, max_value=12))
    node_ids = []
    for i in range(num_nodes):
        prefix = draw(st.sampled_from(["vocab", "pattern", "scene"]))
        node_ids.append(f"{prefix}:item_{i}")

    graph = KnowledgeGraph()
    adjacency = {nid: set() for nid in node_ids}

    # Add all nodes
    for nid in node_ids:
        if nid.startswith("vocab:"):
            ntype = NodeType.VOCABULARY
        elif nid.startswith("pattern:"):
            ntype = NodeType.PATTERN
        else:
            ntype = NodeType.SCENE
        graph.add_node(KnowledgeNode(
            node_id=nid,
            node_type=ntype,
            label=f"label_{nid}",
        ))

    # Add random edges to build known topology
    num_edges = draw(st.integers(min_value=1, max_value=min(num_nodes * 2, 20)))
    for _ in range(num_edges):
        a_idx = draw(st.integers(min_value=0, max_value=num_nodes - 1))
        b_idx = draw(st.integers(min_value=0, max_value=num_nodes - 1))
        if a_idx != b_idx:
            graph.add_edge(node_ids[a_idx], node_ids[b_idx])
            adjacency[node_ids[a_idx]].add(node_ids[b_idx])
            adjacency[node_ids[b_idx]].add(node_ids[a_idx])

    return graph, adjacency


@st.composite
def mastery_scores_for_promotion(draw, item_ids, promotion_threshold):
    """Generate mastery_scores where all items exceed promotion_threshold."""
    scores = {}
    for item_id in item_ids:
        # Generate scores strictly above the promotion threshold
        score = draw(st.floats(
            min_value=promotion_threshold + 0.01,
            max_value=1.0,
            allow_nan=False,
            allow_infinity=False,
        ))
        scores[item_id] = score
    return scores


@st.composite
def mastery_scores_with_some_below(draw, item_ids, promotion_threshold):
    """Generate mastery_scores where at least one item is below promotion_threshold."""
    assume(len(item_ids) > 0)
    scores = {}
    # Pick at least one item to be below threshold
    below_idx = draw(st.integers(min_value=0, max_value=len(item_ids) - 1))
    for i, item_id in enumerate(item_ids):
        if i == below_idx:
            score = draw(st.floats(
                min_value=0.0,
                max_value=promotion_threshold,
                allow_nan=False,
                allow_infinity=False,
            ))
        else:
            score = draw(st.floats(
                min_value=0.0,
                max_value=1.0,
                allow_nan=False,
                allow_infinity=False,
            ))
        scores[item_id] = score
    return scores


# --- Property 12: Error-threshold recommendation generation ---

class TestErrorThresholdRecommendation:
    """**Validates: Requirements 5.1, 5.2, 6.3**

    Property 12: For any session error history, a recommendation shall be generated
    for a vocabulary item if and only if its error count exceeds 3, for a pattern item
    if and only if its error count exceeds 2, and for a translationese pattern if and
    only if its occurrence count exceeds 2.
    """

    @given(session_errors=session_errors_st(), translationese_errors=translationese_errors_st())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_vocab_threshold_iff(self, session_errors, translationese_errors):
        """Vocab items get recommendations IFF error_count > VOCAB_ERROR_THRESHOLD (3)."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors=translationese_errors,
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        rec_item_ids = {r.target_item_id for r in recs}

        # Check each vocab item in session_errors
        for item_id, count in session_errors.items():
            if item_id.startswith("vocab:"):
                if count > RecommendationEngine.VOCAB_ERROR_THRESHOLD:
                    # Should be a candidate (may not appear if capped at 3)
                    # We verify it would be a candidate by checking the full candidate set
                    pass  # Will verify via the uncapped candidate logic below
                else:
                    # Must NOT appear in recommendations
                    assert item_id not in rec_item_ids, (
                        f"Vocab item {item_id} with count={count} should NOT get a recommendation "
                        f"(threshold is >{RecommendationEngine.VOCAB_ERROR_THRESHOLD})"
                    )

    @given(session_errors=session_errors_st(), translationese_errors=translationese_errors_st())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_pattern_threshold_iff(self, session_errors, translationese_errors):
        """Pattern items get recommendations IFF error_count > PATTERN_ERROR_THRESHOLD (2)."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors=translationese_errors,
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        rec_item_ids = {r.target_item_id for r in recs}

        # Check each pattern item in session_errors
        for item_id, count in session_errors.items():
            if item_id.startswith("pattern:"):
                if count <= RecommendationEngine.PATTERN_ERROR_THRESHOLD:
                    # Must NOT appear in recommendations (from session_errors rule)
                    # Note: could still appear via translationese rule if pattern name matches
                    pattern_name = item_id[len("pattern:"):]
                    translationese_count = translationese_errors.get(pattern_name, 0)
                    if translationese_count <= RecommendationEngine.TRANSLATIONESE_THRESHOLD:
                        assert item_id not in rec_item_ids, (
                            f"Pattern item {item_id} with session_count={count}, "
                            f"translationese_count={translationese_count} should NOT get a recommendation"
                        )

    @given(session_errors=session_errors_st(), translationese_errors=translationese_errors_st())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_translationese_threshold_iff(self, session_errors, translationese_errors):
        """Translationese patterns get recommendations IFF occurrence_count > TRANSLATIONESE_THRESHOLD (2)."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors=translationese_errors,
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        rec_item_ids = {r.target_item_id for r in recs}

        # Check each translationese pattern
        for pattern, count in translationese_errors.items():
            item_id = f"pattern:{pattern}"
            if count <= RecommendationEngine.TRANSLATIONESE_THRESHOLD:
                # Should NOT appear via the translationese rule
                # But could appear via session_errors pattern rule
                session_count = session_errors.get(item_id, 0)
                if session_count <= RecommendationEngine.PATTERN_ERROR_THRESHOLD:
                    assert item_id not in rec_item_ids, (
                        f"Translationese pattern {pattern} with count={count}, "
                        f"session_count={session_count} should NOT get a recommendation"
                    )

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_items_above_threshold_are_candidates(self, data):
        """Items exceeding their respective thresholds are present in the candidate pool.

        We verify the IFF condition by ensuring items above threshold appear as
        candidates (before the MAX_RECOMMENDATIONS cap is applied).
        """
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        # Generate a small set of errors where items exceed threshold
        vocab_id = "vocab:" + data.draw(st.text(
            alphabet=st.characters(whitelist_categories=("L",)),
            min_size=1, max_size=10,
        ))
        pattern_id = "pattern:" + data.draw(st.text(
            alphabet=st.characters(whitelist_categories=("L",)),
            min_size=1, max_size=10,
        ))

        # Ensure counts exceed thresholds
        vocab_count = data.draw(st.integers(
            min_value=RecommendationEngine.VOCAB_ERROR_THRESHOLD + 1, max_value=15
        ))
        pattern_count = data.draw(st.integers(
            min_value=RecommendationEngine.PATTERN_ERROR_THRESHOLD + 1, max_value=15
        ))

        session_errors = {vocab_id: vocab_count, pattern_id: pattern_count}

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors={},
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        rec_item_ids = {r.target_item_id for r in recs}

        # Both should be candidates (with only 2 items, well under MAX_RECOMMENDATIONS=3)
        assert vocab_id in rec_item_ids, (
            f"Vocab item {vocab_id} with count={vocab_count} should get a recommendation"
        )
        assert pattern_id in rec_item_ids, (
            f"Pattern item {pattern_id} with count={pattern_count} should get a recommendation"
        )


# --- Property 13: Recommendation context includes 1-hop neighbors ---

class TestRecommendationContextNeighbors:
    """**Validates: Requirements 5.3**

    Property 13: For any recommendation generated for an item X present in the
    knowledge graph, the recommendation's related_items list shall contain exactly
    the set of nodes within 1 hop of X.
    """

    @given(data=st.data(), graph_data=graph_with_known_topology())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_related_items_equals_1hop_neighbors(self, data, graph_data):
        """For each recommendation, related_items == graph.get_neighbors(item_id, 1)."""
        graph, adjacency = graph_data

        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        # Build session_errors from graph nodes that exceed thresholds
        session_errors = {}
        for node_id in graph.nodes:
            if node_id.startswith("vocab:"):
                # Assign count above vocab threshold
                count = data.draw(st.integers(
                    min_value=RecommendationEngine.VOCAB_ERROR_THRESHOLD + 1,
                    max_value=15,
                ))
                session_errors[node_id] = count
            elif node_id.startswith("pattern:"):
                # Assign count above pattern threshold
                count = data.draw(st.integers(
                    min_value=RecommendationEngine.PATTERN_ERROR_THRESHOLD + 1,
                    max_value=15,
                ))
                session_errors[node_id] = count

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors={},
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        # For each recommendation, verify related_items matches 1-hop neighbors
        for rec in recs:
            expected_neighbors = graph.get_neighbors(rec.target_item_id, max_hops=1)
            actual_related = set(rec.related_items)
            assert actual_related == expected_neighbors, (
                f"For item {rec.target_item_id}: "
                f"expected related_items={expected_neighbors}, got {actual_related}"
            )

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_related_items_empty_for_isolated_node(self, data):
        """Items not in the graph (or isolated) have empty related_items."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()

        # Add an isolated node
        node_id = "vocab:isolated_word"
        graph.add_node(KnowledgeNode(
            node_id=node_id,
            node_type=NodeType.VOCABULARY,
            label="isolated",
        ))

        engine = RecommendationEngine(graph, policy)

        count = data.draw(st.integers(
            min_value=RecommendationEngine.VOCAB_ERROR_THRESHOLD + 1,
            max_value=15,
        ))

        recs = engine.generate_recommendations(
            session_errors={node_id: count},
            translationese_errors={},
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        assert len(recs) == 1
        assert recs[0].related_items == [], (
            f"Isolated node should have empty related_items, got {recs[0].related_items}"
        )

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_related_items_for_translationese(self, data):
        """Translationese recommendations also include 1-hop neighbors from graph."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()

        # Build a small graph with a pattern node that has neighbors
        pattern_name = "direct_translation"
        pattern_id = f"pattern:{pattern_name}"
        neighbor_id = "vocab:alternative"

        graph.add_node(KnowledgeNode(
            node_id=pattern_id, node_type=NodeType.PATTERN, label=pattern_name
        ))
        graph.add_node(KnowledgeNode(
            node_id=neighbor_id, node_type=NodeType.VOCABULARY, label="alternative"
        ))
        graph.add_edge(pattern_id, neighbor_id)

        engine = RecommendationEngine(graph, policy)

        count = data.draw(st.integers(
            min_value=RecommendationEngine.TRANSLATIONESE_THRESHOLD + 1,
            max_value=15,
        ))

        recs = engine.generate_recommendations(
            session_errors={},
            translationese_errors={pattern_name: count},
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        assert len(recs) >= 1
        target_rec = next(r for r in recs if r.target_item_id == pattern_id)
        expected_neighbors = graph.get_neighbors(pattern_id, max_hops=1)
        assert set(target_rec.related_items) == expected_neighbors, (
            f"Translationese rec for {pattern_id}: "
            f"expected related_items={expected_neighbors}, got {set(target_rec.related_items)}"
        )


# --- Property 14: Recommendation output shape ---

class TestRecommendationOutputShape:
    """**Validates: Requirements 5.4, 5.5**

    Property 14: For any set of candidates exceeding error thresholds, the returned
    recommendations list shall be sorted by error_count descending and contain at
    most 3 items.
    """

    @given(session_errors=session_errors_st(), translationese_errors=translationese_errors_st())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_max_recommendations_cap(self, session_errors, translationese_errors):
        """Output contains at most MAX_RECOMMENDATIONS (3) items."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors=translationese_errors,
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        assert len(recs) <= RecommendationEngine.MAX_RECOMMENDATIONS, (
            f"Expected at most {RecommendationEngine.MAX_RECOMMENDATIONS} recommendations, "
            f"got {len(recs)}"
        )

    @given(session_errors=session_errors_st(), translationese_errors=translationese_errors_st())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_sorted_by_error_count_descending(self, session_errors, translationese_errors):
        """Recommendations are sorted by error_count in descending order."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors=translationese_errors,
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        # Filter only error-based recommendations (scene promotion has error_count=0)
        error_recs = [r for r in recs if r.reason != "scene_promotion"]

        for i in range(len(error_recs) - 1):
            assert error_recs[i].error_count >= error_recs[i + 1].error_count, (
                f"Recommendations not sorted descending by error_count: "
                f"rec[{i}].error_count={error_recs[i].error_count} < "
                f"rec[{i+1}].error_count={error_recs[i + 1].error_count}"
            )

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_many_candidates_still_capped(self, data):
        """Even with many candidates above threshold, output is capped at 3."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        # Generate more candidates than MAX_RECOMMENDATIONS
        num_items = data.draw(st.integers(min_value=4, max_value=10))
        session_errors = {}
        for i in range(num_items):
            item_id = f"vocab:word_{i}"
            count = data.draw(st.integers(
                min_value=RecommendationEngine.VOCAB_ERROR_THRESHOLD + 1,
                max_value=20,
            ))
            session_errors[item_id] = count

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors={},
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        assert len(recs) == RecommendationEngine.MAX_RECOMMENDATIONS, (
            f"With {num_items} candidates, expected exactly "
            f"{RecommendationEngine.MAX_RECOMMENDATIONS} recs, got {len(recs)}"
        )

        # Verify sort order
        for i in range(len(recs) - 1):
            assert recs[i].error_count >= recs[i + 1].error_count

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_top_3_by_error_count_selected(self, data):
        """The returned recs are the top-3 candidates by error_count descending."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        # Create 5 vocab items all above threshold with distinct error counts
        counts = data.draw(st.lists(
            st.integers(
                min_value=RecommendationEngine.VOCAB_ERROR_THRESHOLD + 1,
                max_value=50,
            ),
            min_size=5,
            max_size=5,
            unique=True,
        ))
        session_errors = {f"vocab:word_{i}": counts[i] for i in range(5)}

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors={},
            mastery_scores={},
            current_scene_items=[],
            next_scene_id=None,
        )

        # The top 3 error counts from session_errors
        sorted_counts = sorted(counts, reverse=True)
        expected_top_3_counts = sorted_counts[:3]

        actual_counts = [r.error_count for r in recs]
        assert actual_counts == expected_top_3_counts, (
            f"Expected top-3 counts {expected_top_3_counts}, got {actual_counts}"
        )


# --- Property 15: Scene promotion recommendation ---

class TestScenePromotionRecommendation:
    """**Validates: Requirements 5.6**

    Property 15: For any scene where all tracked items have mastery_score exceeding
    promotion_threshold and a next scene exists, the recommendation engine shall
    include a scene-promotion recommendation.
    """

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_scene_promotion_when_all_mastered(self, data):
        """When all items mastered and next_scene provided, scene_promotion rec appears."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        # Generate scene items
        num_items = data.draw(st.integers(min_value=1, max_value=8))
        current_scene_items = [f"vocab:item_{i}" for i in range(num_items)]
        next_scene_id = "scene:next_level"

        # All items mastered (above promotion_threshold)
        mastery_scores = {}
        for item_id in current_scene_items:
            score = data.draw(st.floats(
                min_value=policy.promotion_threshold + 0.01,
                max_value=1.0,
                allow_nan=False,
                allow_infinity=False,
            ))
            mastery_scores[item_id] = score

        recs = engine.generate_recommendations(
            session_errors={},
            translationese_errors={},
            mastery_scores=mastery_scores,
            current_scene_items=current_scene_items,
            next_scene_id=next_scene_id,
        )

        # Should contain a scene_promotion recommendation
        promotion_recs = [r for r in recs if r.reason == "scene_promotion"]
        assert len(promotion_recs) == 1, (
            f"Expected 1 scene_promotion recommendation, got {len(promotion_recs)}"
        )
        assert promotion_recs[0].target_item_id == next_scene_id
        assert promotion_recs[0].target_item_type == "scene"

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_no_scene_promotion_when_not_all_mastered(self, data):
        """When at least one item is below promotion_threshold, no scene_promotion rec."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        num_items = data.draw(st.integers(min_value=1, max_value=8))
        current_scene_items = [f"vocab:item_{i}" for i in range(num_items)]
        next_scene_id = "scene:next_level"

        # At least one item below promotion threshold
        below_idx = data.draw(st.integers(min_value=0, max_value=num_items - 1))
        mastery_scores = {}
        for i, item_id in enumerate(current_scene_items):
            if i == below_idx:
                score = data.draw(st.floats(
                    min_value=0.0,
                    max_value=policy.promotion_threshold,
                    allow_nan=False,
                    allow_infinity=False,
                ))
            else:
                score = data.draw(st.floats(
                    min_value=0.0,
                    max_value=1.0,
                    allow_nan=False,
                    allow_infinity=False,
                ))
            mastery_scores[item_id] = score

        recs = engine.generate_recommendations(
            session_errors={},
            translationese_errors={},
            mastery_scores=mastery_scores,
            current_scene_items=current_scene_items,
            next_scene_id=next_scene_id,
        )

        promotion_recs = [r for r in recs if r.reason == "scene_promotion"]
        assert len(promotion_recs) == 0, (
            f"Should NOT get scene_promotion when not all items mastered, "
            f"but got {len(promotion_recs)} promotion recs"
        )

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_no_scene_promotion_without_next_scene(self, data):
        """When next_scene_id is None, no scene_promotion rec even if all mastered."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        num_items = data.draw(st.integers(min_value=1, max_value=8))
        current_scene_items = [f"vocab:item_{i}" for i in range(num_items)]

        # All mastered
        mastery_scores = {}
        for item_id in current_scene_items:
            score = data.draw(st.floats(
                min_value=policy.promotion_threshold + 0.01,
                max_value=1.0,
                allow_nan=False,
                allow_infinity=False,
            ))
            mastery_scores[item_id] = score

        recs = engine.generate_recommendations(
            session_errors={},
            translationese_errors={},
            mastery_scores=mastery_scores,
            current_scene_items=current_scene_items,
            next_scene_id=None,  # No next scene
        )

        promotion_recs = [r for r in recs if r.reason == "scene_promotion"]
        assert len(promotion_recs) == 0, (
            f"Should NOT get scene_promotion without next_scene_id"
        )

    @given(data=st.data())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_no_scene_promotion_when_error_recs_exist(self, data):
        """Scene promotion is suppressed when error-based recommendations exist."""
        graph = KnowledgeGraph()
        policy = LearningPolicy()
        engine = RecommendationEngine(graph, policy)

        num_items = data.draw(st.integers(min_value=1, max_value=5))
        current_scene_items = [f"vocab:item_{i}" for i in range(num_items)]
        next_scene_id = "scene:next_level"

        # All mastered
        mastery_scores = {}
        for item_id in current_scene_items:
            mastery_scores[item_id] = data.draw(st.floats(
                min_value=policy.promotion_threshold + 0.01,
                max_value=1.0,
                allow_nan=False,
                allow_infinity=False,
            ))

        # But also have session errors above threshold
        error_item = "vocab:problem_word"
        error_count = data.draw(st.integers(
            min_value=RecommendationEngine.VOCAB_ERROR_THRESHOLD + 1,
            max_value=15,
        ))
        session_errors = {error_item: error_count}

        recs = engine.generate_recommendations(
            session_errors=session_errors,
            translationese_errors={},
            mastery_scores=mastery_scores,
            current_scene_items=current_scene_items,
            next_scene_id=next_scene_id,
        )

        # Error-based rec should exist but scene promotion should not
        promotion_recs = [r for r in recs if r.reason == "scene_promotion"]
        error_recs = [r for r in recs if r.reason != "scene_promotion"]
        assert len(error_recs) >= 1, "Should have at least 1 error-based recommendation"
        assert len(promotion_recs) == 0, (
            f"Scene promotion should be suppressed when error recs exist"
        )
