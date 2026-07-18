"""Property-based tests for AdaptiveEngine.

Validates: Requirements 2.1, 2.2, 2.5, 7.3
"""

import os

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

HYPOTHESIS_MAX_EXAMPLES = int(os.environ.get("HYPOTHESIS_MAX_EXAMPLES", "30"))

from adaptive.engine import AdaptiveEngine, AdaptiveDecision, DifficultyChange
from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, NodeType
from adaptive.policy import LearningPolicy
from models.schema import EvaluationResult


# --- Strategies ---

valid_mastery_score = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
valid_difficulty_level = st.integers(min_value=1, max_value=5)
valid_score = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)


@st.composite
def node_ids(draw):
    """Generate valid node_ids with a prefix."""
    prefix = draw(st.sampled_from(["vocab:", "pattern:"]))
    name = draw(st.text(
        alphabet=st.characters(whitelist_categories=("L", "N")),
        min_size=1,
        max_size=8,
    ))
    return prefix + name


@st.composite
def evaluation_results(draw):
    """Generate a valid EvaluationResult with random scores and mastery_updates."""
    grammar = draw(valid_score)
    vocab = draw(valid_score)
    fluency = draw(valid_score)
    mistakes = draw(st.lists(st.text(min_size=1, max_size=10), min_size=0, max_size=3))

    return EvaluationResult(
        pass_=draw(st.booleans()),
        mistakes=mistakes,
        translationese=draw(st.booleans()),
        improvement_point=draw(st.text(min_size=0, max_size=20)),
        grammar_score=grammar,
        vocab_score=vocab,
        fluency_score=fluency,
        current_step=draw(st.text(min_size=1, max_size=10)),
        scene_complete=draw(st.booleans()),
        mastery_updates={},
    )


@st.composite
def evaluation_results_with_no_mastery_updates(draw):
    """Generate EvaluationResult that won't change mastery state (empty mastery_updates)."""
    return EvaluationResult(
        pass_=draw(st.booleans()),
        mistakes=[],
        translationese=False,
        improvement_point="",
        grammar_score=draw(valid_score),
        vocab_score=draw(valid_score),
        fluency_score=draw(valid_score),
        current_step="step1",
        scene_complete=False,
        mastery_updates={},
    )


# --- Helper to build engine with pre-populated graph ---


def build_engine_with_node(
    node_id: str,
    node_type: NodeType,
    difficulty_level: int,
    policy: LearningPolicy = None,
) -> AdaptiveEngine:
    """Create an AdaptiveEngine with a single pre-populated node in its graph."""
    engine = AdaptiveEngine(policy=policy or LearningPolicy())
    node = KnowledgeNode(
        node_id=node_id,
        node_type=node_type,
        label=node_id.split(":")[-1] if ":" in node_id else node_id,
        mastery_score=0.5,
        difficulty_level=difficulty_level,
    )
    engine.graph.add_node(node)
    return engine


# --- Property 3: Difficulty adjustment correctness ---


class TestDifficultyAdjustmentCorrectness:
    """**Validates: Requirements 2.1, 2.2, 2.5**

    Property 3: For any knowledge item with a mastery score at or above
    promotion_threshold (and not at max level), the adapt() call shall produce a
    DifficultyChange with change_type "promotion" and new_level = previous_level + 1.
    Symmetrically, for any item with mastery score at or below demotion_threshold
    (and not at min level), the result shall contain a DifficultyChange with
    change_type "demotion" and new_level = previous_level − 1.
    """

    @given(
        difficulty_level=st.integers(min_value=1, max_value=4),
        mastery_score=st.floats(min_value=0.8, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_promotion_when_score_at_or_above_threshold(self, difficulty_level, mastery_score):
        """Item at/above promotion_threshold (not max level) gets promoted."""
        node_id = "vocab:testword"
        policy = LearningPolicy()  # promotion_threshold=0.8

        assume(mastery_score >= policy.promotion_threshold)

        engine = build_engine_with_node(
            node_id=node_id,
            node_type=NodeType.VOCABULARY,
            difficulty_level=difficulty_level,
            policy=policy,
        )

        # Create an EvaluationResult with empty mastery_updates so we control state via mastery_state
        eval_result = EvaluationResult(
            pass_=True,
            mistakes=[],
            translationese=False,
            improvement_point="",
            grammar_score=0.9,
            vocab_score=0.9,
            fluency_score=0.9,
            current_step="step1",
            scene_complete=False,
            mastery_updates={},
        )

        mastery_state = {node_id: mastery_score}
        decision = engine.adapt(eval_result, mastery_state)

        # Find the DifficultyChange for our node
        changes_for_item = [c for c in decision.difficulty_changes if c.item_id == node_id]
        assert len(changes_for_item) == 1, (
            f"Expected exactly 1 DifficultyChange for {node_id}, got {len(changes_for_item)}"
        )

        change = changes_for_item[0]
        assert change.change_type == "promotion", (
            f"Expected change_type='promotion', got '{change.change_type}'"
        )
        assert change.previous_level == difficulty_level, (
            f"Expected previous_level={difficulty_level}, got {change.previous_level}"
        )
        assert change.new_level == difficulty_level + 1, (
            f"Expected new_level={difficulty_level + 1}, got {change.new_level}"
        )
        assert change.triggering_score == mastery_score, (
            f"Expected triggering_score={mastery_score}, got {change.triggering_score}"
        )

    @given(
        difficulty_level=st.integers(min_value=2, max_value=5),
        mastery_score=st.floats(min_value=0.0, max_value=0.3, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_demotion_when_score_at_or_below_threshold(self, difficulty_level, mastery_score):
        """Item at/below demotion_threshold (not min level) gets demoted."""
        node_id = "pattern:testpattern"
        policy = LearningPolicy()  # demotion_threshold=0.3

        assume(mastery_score <= policy.demotion_threshold)

        engine = build_engine_with_node(
            node_id=node_id,
            node_type=NodeType.PATTERN,
            difficulty_level=difficulty_level,
            policy=policy,
        )

        eval_result = EvaluationResult(
            pass_=False,
            mistakes=[],
            translationese=False,
            improvement_point="",
            grammar_score=0.5,
            vocab_score=0.5,
            fluency_score=0.5,
            current_step="step1",
            scene_complete=False,
            mastery_updates={},
        )

        mastery_state = {node_id: mastery_score}
        decision = engine.adapt(eval_result, mastery_state)

        changes_for_item = [c for c in decision.difficulty_changes if c.item_id == node_id]
        assert len(changes_for_item) == 1, (
            f"Expected exactly 1 DifficultyChange for {node_id}, got {len(changes_for_item)}"
        )

        change = changes_for_item[0]
        assert change.change_type == "demotion", (
            f"Expected change_type='demotion', got '{change.change_type}'"
        )
        assert change.previous_level == difficulty_level, (
            f"Expected previous_level={difficulty_level}, got {change.previous_level}"
        )
        assert change.new_level == difficulty_level - 1, (
            f"Expected new_level={difficulty_level - 1}, got {change.new_level}"
        )
        assert change.triggering_score == mastery_score, (
            f"Expected triggering_score={mastery_score}, got {change.triggering_score}"
        )

    @given(
        mastery_score=st.floats(min_value=0.8, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_mastered_at_max_difficulty(self, mastery_score):
        """Item at max level (5) with score >= promotion_threshold yields 'mastered'."""
        node_id = "vocab:advanced"
        policy = LearningPolicy()

        assume(mastery_score >= policy.promotion_threshold)

        engine = build_engine_with_node(
            node_id=node_id,
            node_type=NodeType.VOCABULARY,
            difficulty_level=5,  # MAX_DIFFICULTY
            policy=policy,
        )

        eval_result = EvaluationResult(
            pass_=True,
            mistakes=[],
            translationese=False,
            improvement_point="",
            grammar_score=0.9,
            vocab_score=0.9,
            fluency_score=0.9,
            current_step="step1",
            scene_complete=False,
            mastery_updates={},
        )

        mastery_state = {node_id: mastery_score}
        decision = engine.adapt(eval_result, mastery_state)

        changes_for_item = [c for c in decision.difficulty_changes if c.item_id == node_id]
        assert len(changes_for_item) == 1, (
            f"Expected exactly 1 DifficultyChange for {node_id}, got {len(changes_for_item)}"
        )

        change = changes_for_item[0]
        assert change.change_type == "mastered", (
            f"Expected change_type='mastered' at max level, got '{change.change_type}'"
        )
        assert change.new_level == 5, (
            f"At max level, new_level should stay 5, got {change.new_level}"
        )
        assert change.previous_level == 5, (
            f"previous_level should be 5, got {change.previous_level}"
        )

    @given(
        mastery_score=st.floats(min_value=0.0, max_value=0.3, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_remediation_at_min_difficulty(self, mastery_score):
        """Item at min level (1) with score <= demotion_threshold yields 'remediation'."""
        node_id = "pattern:basic"
        policy = LearningPolicy()

        assume(mastery_score <= policy.demotion_threshold)

        engine = build_engine_with_node(
            node_id=node_id,
            node_type=NodeType.PATTERN,
            difficulty_level=1,  # MIN_DIFFICULTY
            policy=policy,
        )

        eval_result = EvaluationResult(
            pass_=False,
            mistakes=[],
            translationese=False,
            improvement_point="",
            grammar_score=0.5,
            vocab_score=0.5,
            fluency_score=0.5,
            current_step="step1",
            scene_complete=False,
            mastery_updates={},
        )

        mastery_state = {node_id: mastery_score}
        decision = engine.adapt(eval_result, mastery_state)

        changes_for_item = [c for c in decision.difficulty_changes if c.item_id == node_id]
        assert len(changes_for_item) == 1, (
            f"Expected exactly 1 DifficultyChange for {node_id}, got {len(changes_for_item)}"
        )

        change = changes_for_item[0]
        assert change.change_type == "remediation", (
            f"Expected change_type='remediation' at min level, got '{change.change_type}'"
        )
        assert change.new_level == 1, (
            f"At min level, new_level should stay 1, got {change.new_level}"
        )
        assert change.previous_level == 1, (
            f"previous_level should be 1, got {change.previous_level}"
        )

    @given(
        difficulty_level=valid_difficulty_level,
        mastery_score=st.floats(min_value=0.31, max_value=0.79, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_no_change_in_middle_range(self, difficulty_level, mastery_score):
        """Items with scores between thresholds produce no difficulty changes."""
        node_id = "vocab:neutral"
        policy = LearningPolicy()  # promotion=0.8, demotion=0.3

        # Ensure score is strictly between thresholds
        assume(mastery_score > policy.demotion_threshold)
        assume(mastery_score < policy.promotion_threshold)

        engine = build_engine_with_node(
            node_id=node_id,
            node_type=NodeType.VOCABULARY,
            difficulty_level=difficulty_level,
            policy=policy,
        )

        eval_result = EvaluationResult(
            pass_=True,
            mistakes=[],
            translationese=False,
            improvement_point="",
            grammar_score=0.7,
            vocab_score=0.7,
            fluency_score=0.7,
            current_step="step1",
            scene_complete=False,
            mastery_updates={},
        )

        mastery_state = {node_id: mastery_score}
        decision = engine.adapt(eval_result, mastery_state)

        changes_for_item = [c for c in decision.difficulty_changes if c.item_id == node_id]
        assert len(changes_for_item) == 0, (
            f"Expected no DifficultyChange for score {mastery_score} between thresholds, "
            f"got {len(changes_for_item)}: {changes_for_item}"
        )


# --- Property 16: AdaptiveDecision structure completeness ---


class TestAdaptiveDecisionStructureCompleteness:
    """**Validates: Requirements 7.3**

    Property 16: For any valid EvaluationResult and mastery state, adapt() shall
    return an AdaptiveDecision containing all four fields (difficulty_changes,
    pending_reviews, recommendations, updated_mastery) as non-None values.
    """

    @given(
        eval_result=evaluation_results(),
        mastery_scores=st.dictionaries(
            keys=node_ids(),
            values=valid_mastery_score,
            min_size=0,
            max_size=10,
        ),
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_all_fields_are_non_none(self, eval_result, mastery_scores):
        """adapt() always returns AdaptiveDecision with all 4 fields non-None."""
        engine = AdaptiveEngine()

        # Pre-populate graph with nodes matching mastery_scores keys
        for item_id in mastery_scores:
            if item_id.startswith("vocab:"):
                node_type = NodeType.VOCABULARY
            elif item_id.startswith("pattern:"):
                node_type = NodeType.PATTERN
            else:
                node_type = NodeType.SCENE
            node = KnowledgeNode(
                node_id=item_id,
                node_type=node_type,
                label=item_id.split(":")[-1] if ":" in item_id else item_id,
                mastery_score=0.5,
                difficulty_level=3,
            )
            engine.graph.add_node(node)

        decision = engine.adapt(eval_result, mastery_scores)

        # Verify the return type
        assert isinstance(decision, AdaptiveDecision), (
            f"Expected AdaptiveDecision, got {type(decision)}"
        )

        # All four fields must be non-None
        assert decision.difficulty_changes is not None, (
            "difficulty_changes must not be None"
        )
        assert decision.pending_reviews is not None, (
            "pending_reviews must not be None"
        )
        assert decision.recommendations is not None, (
            "recommendations must not be None"
        )
        assert decision.updated_mastery is not None, (
            "updated_mastery must not be None"
        )

        # All four fields must be proper collection types (list or dict)
        assert isinstance(decision.difficulty_changes, list), (
            f"difficulty_changes must be a list, got {type(decision.difficulty_changes)}"
        )
        assert isinstance(decision.pending_reviews, list), (
            f"pending_reviews must be a list, got {type(decision.pending_reviews)}"
        )
        assert isinstance(decision.recommendations, list), (
            f"recommendations must be a list, got {type(decision.recommendations)}"
        )
        assert isinstance(decision.updated_mastery, dict), (
            f"updated_mastery must be a dict, got {type(decision.updated_mastery)}"
        )

    @given(eval_result=evaluation_results())
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_empty_mastery_state_still_complete(self, eval_result):
        """adapt() with empty mastery_state still returns complete structure."""
        engine = AdaptiveEngine()
        decision = engine.adapt(eval_result, {})

        assert decision.difficulty_changes is not None
        assert decision.pending_reviews is not None
        assert decision.recommendations is not None
        assert decision.updated_mastery is not None

        assert isinstance(decision.difficulty_changes, list)
        assert isinstance(decision.pending_reviews, list)
        assert isinstance(decision.recommendations, list)
        assert isinstance(decision.updated_mastery, dict)

    @given(
        mastery_scores=st.dictionaries(
            keys=node_ids(),
            values=valid_mastery_score,
            min_size=1,
            max_size=15,
        ),
        grammar=valid_score,
        vocab=valid_score,
        fluency=valid_score,
    )
    @settings(max_examples=HYPOTHESIS_MAX_EXAMPLES)
    def test_updated_mastery_contains_all_input_items(self, mastery_scores, grammar, vocab, fluency):
        """updated_mastery in the result contains at least all items from input mastery_state."""
        engine = AdaptiveEngine()

        # Pre-populate graph with nodes
        for item_id in mastery_scores:
            if item_id.startswith("vocab:"):
                node_type = NodeType.VOCABULARY
            elif item_id.startswith("pattern:"):
                node_type = NodeType.PATTERN
            else:
                node_type = NodeType.SCENE
            node = KnowledgeNode(
                node_id=item_id,
                node_type=node_type,
                label=item_id.split(":")[-1] if ":" in item_id else item_id,
                mastery_score=0.5,
                difficulty_level=3,
            )
            engine.graph.add_node(node)

        eval_result = EvaluationResult(
            pass_=True,
            mistakes=[],
            translationese=False,
            improvement_point="",
            grammar_score=grammar,
            vocab_score=vocab,
            fluency_score=fluency,
            current_step="step1",
            scene_complete=False,
            mastery_updates={},
        )

        decision = engine.adapt(eval_result, mastery_scores)

        # All input mastery items should be present in updated_mastery
        for item_id in mastery_scores:
            assert item_id in decision.updated_mastery, (
                f"Item {item_id} from input mastery_state missing from updated_mastery"
            )
