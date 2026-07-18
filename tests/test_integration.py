"""Integration tests for Orchestrator adaptive pipeline.

Tests the full pipeline ordering: TranslationDetector → Evaluator → adapt() → Coach.
Validates that pending_reviews, recommendations, and translationese detection all
flow correctly through the Orchestrator into the adaptive engine and coach state.

Validates: Requirements 6.1, 7.1, 7.4, 7.5
"""

import json
import os
import tempfile
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest

from adaptive.engine import AdaptiveEngine, AdaptiveDecision, Recommendation
from adaptive.scheduler import ReviewItem
from models.schema import EvaluationResult
from orchestrator import Orchestrator, State


# --- Fixtures ---


def make_eval_result(
    pass_=True,
    mistakes=None,
    translationese=False,
    grammar_score=0.8,
    vocab_score=0.8,
    fluency_score=0.8,
    current_step="order_food",
    scene_complete=False,
    mastery_updates=None,
):
    """Helper to build an EvaluationResult with sensible defaults."""
    return EvaluationResult(
        pass_=pass_,
        mistakes=mistakes or [],
        translationese=translationese,
        improvement_point="Good job!",
        grammar_score=grammar_score,
        vocab_score=vocab_score,
        fluency_score=fluency_score,
        current_step=current_step,
        scene_complete=scene_complete,
        mastery_updates=mastery_updates or {},
    )


def make_orchestrator(evaluator_return=None, coach_return="Coach response"):
    """Create an Orchestrator with mocked agents ready for testing.

    Returns:
        tuple: (orchestrator, mock_coach, mock_evaluator, mock_memory)
    """
    mock_coach = MagicMock()
    mock_coach.reply = MagicMock(return_value=coach_return)

    mock_evaluator = MagicMock()
    if evaluator_return is None:
        evaluator_return = make_eval_result()
    mock_evaluator.reply = MagicMock(return_value=evaluator_return)

    mock_memory = MagicMock()
    mock_memory.mastery = {}
    mock_memory._save_json = MagicMock()
    mock_memory._load_json = MagicMock(return_value={})
    # Use a real temp directory as base_path so persistence helpers don't try
    # to create a directory named after the MagicMock object.
    mock_memory.base_path = tempfile.mkdtemp()

    orchestrator = Orchestrator(
        coach=mock_coach,
        evaluator=mock_evaluator,
        memory=mock_memory,
    )
    return orchestrator, mock_coach, mock_evaluator, mock_memory


def set_orchestrator_idle(orchestrator):
    """Set the orchestrator into IDLE state with minimal context so run() processes input."""
    orchestrator.current_state = State.IDLE
    orchestrator.context = {
        "scene_id": "restaurant_l1",
        "name": "Fast Food Ordering",
        "level": "L1",
        "goal": "Order one food and one drink",
        "required_patterns": ["I'd like ..."],
        "required_words": ["pizza", "juice", "burger"],
        "progression": [{"id": "order_food"}],
        "success_condition": {"patterns_matched": 1, "words_matched": 2, "max_rounds": 6},
        "mode": "choice",
        "current_step": "order_food",
        "scene_complete": False,
        "improvement_point": "No previous feedback.",
        "consecutive_fail": 0,
    }


# --- Test 1: Pipeline ordering ---


class TestPipelineOrdering:
    """Test that the pipeline executes in the correct order:
    TranslationDetector → Evaluator → adapt() → Coach.

    Validates: Requirements 6.1, 7.1
    """

    def test_translation_detector_called_before_evaluator(self):
        """TranslationDetector.detect() is called on user input before evaluator."""
        eval_result = make_eval_result(pass_=True)
        orchestrator, mock_coach, mock_evaluator, _ = make_orchestrator(
            evaluator_return=eval_result
        )
        set_orchestrator_idle(orchestrator)

        # Spy on translation_detector.detect
        orchestrator.translation_detector.detect = MagicMock(
            return_value={"has_translation_tone": False, "pattern": None, "suggestion": None}
        )

        orchestrator.run("i want eat pizza")

        # TranslationDetector was called with the user input
        orchestrator.translation_detector.detect.assert_called_once_with("i want eat pizza")
        # Evaluator was also called
        mock_evaluator.reply.assert_called_once()

    def test_adapt_called_after_evaluator_before_coach(self):
        """adaptive_engine.adapt() is called after evaluator, before coach."""
        eval_result = make_eval_result(pass_=True)
        orchestrator, mock_coach, mock_evaluator, _ = make_orchestrator(
            evaluator_return=eval_result
        )
        set_orchestrator_idle(orchestrator)

        # Track call order
        call_order = []
        original_adapt = orchestrator.adaptive_engine.adapt

        def tracked_evaluator(*args, **kwargs):
            call_order.append("evaluator")
            return eval_result

        def tracked_adapt(*args, **kwargs):
            call_order.append("adapt")
            return original_adapt(*args, **kwargs)

        def tracked_coach(*args, **kwargs):
            call_order.append("coach")
            return "Coach response"

        mock_evaluator.reply = tracked_evaluator
        orchestrator.adaptive_engine.adapt = tracked_adapt
        mock_coach.reply = tracked_coach

        orchestrator.run("I'd like a pizza, please.")

        assert call_order == ["evaluator", "adapt", "coach"], (
            f"Expected order [evaluator, adapt, coach], got {call_order}"
        )

    def test_translationese_input_triggers_detection_and_adapt(self):
        """Input with translationese triggers detection, then flows through adapt."""
        eval_result = make_eval_result(pass_=False, mistakes=["grammar"])
        orchestrator, mock_coach, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        # Use a known translationese pattern
        orchestrator.run("i want eat pizza")

        # Verify translationese was detected and recorded
        assert "i want eat" in orchestrator.adaptive_engine.translationese_errors
        assert orchestrator.adaptive_engine.translationese_errors["i want eat"] == 1

        # Coach was still called (pipeline completed)
        mock_coach.reply.assert_called_once()


# --- Test 2: TranslationDetector wiring ---


class TestTranslationDetectorWiring:
    """Test that TranslationDetector results wire into adaptive_engine.translationese_errors.

    Validates: Requirements 6.1
    """

    def test_known_pattern_increments_translationese_errors(self):
        """'i want eat' is a known pattern — should increment translationese_errors."""
        eval_result = make_eval_result()
        orchestrator, _, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        orchestrator.run("i want eat something")

        assert orchestrator.adaptive_engine.translationese_errors.get("i want eat") == 1

    def test_multiple_translationese_inputs_accumulate(self):
        """Multiple translationese inputs increment the same pattern counter."""
        eval_result = make_eval_result()
        orchestrator, _, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        orchestrator.run("i want eat pizza")
        orchestrator.run("i want eat burger")
        orchestrator.run("i want eat juice")

        assert orchestrator.adaptive_engine.translationese_errors["i want eat"] == 3

    def test_non_translationese_input_no_increment(self):
        """Normal English input does not create translationese_errors entries."""
        eval_result = make_eval_result()
        orchestrator, _, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        orchestrator.run("I'd like a pizza, please.")

        assert len(orchestrator.adaptive_engine.translationese_errors) == 0

    def test_different_patterns_tracked_separately(self):
        """Different translationese patterns are tracked independently."""
        eval_result = make_eval_result()
        orchestrator, _, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        orchestrator.run("i want eat pizza")
        orchestrator.run("i very like this food")

        assert orchestrator.adaptive_engine.translationese_errors.get("i want eat") == 1
        assert orchestrator.adaptive_engine.translationese_errors.get("i very like") == 1


# --- Test 3: Pending reviews flow to coach_state ---


class TestPendingReviewsFlowToCoachState:
    """Test that pending_reviews from AdaptiveDecision flow into coach_state with priority='review'.

    Validates: Requirements 7.4
    """

    def test_pending_reviews_passed_to_coach_state(self):
        """When engine has pending reviews, coach receives them in state."""
        eval_result = make_eval_result()
        orchestrator, mock_coach, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        # Inject a past-due review item into the engine
        past_due_review = ReviewItem(
            item_id="vocab:pizza",
            item_type="vocabulary",
            easiness_factor=2.5,
            interval=1,
            repetition_count=1,
            next_review_date=date.today() - timedelta(days=1),  # past due
            last_quality=4,
        )
        orchestrator.adaptive_engine.review_items = [past_due_review]

        orchestrator.run("I'd like a pizza, please.")

        # Verify coach was called with pending_reviews in state
        mock_coach.reply.assert_called_once()
        coach_call_kwargs = mock_coach.reply.call_args
        coach_state = coach_call_kwargs[1]["state"] if "state" in coach_call_kwargs[1] else coach_call_kwargs[0][1] if len(coach_call_kwargs[0]) > 1 else None

        # Get the state from the call args
        call_args = mock_coach.reply.call_args
        # coach.reply(user_input, state=coach_state) — state is keyword arg
        if call_args.kwargs and "state" in call_args.kwargs:
            coach_state = call_args.kwargs["state"]
        else:
            # Positional arg
            coach_state = call_args.args[1] if len(call_args.args) > 1 else None

        assert coach_state is not None, "Coach was not called with state"
        assert "pending_reviews" in coach_state, "pending_reviews not in coach_state"
        assert len(coach_state["pending_reviews"]) > 0, "pending_reviews should not be empty"
        assert coach_state["priority"] == "review", "priority should be 'review' when reviews pending"

    def test_no_pending_reviews_no_priority_flag(self):
        """When no reviews are pending, coach_state has no 'priority' key set to 'review'."""
        eval_result = make_eval_result()
        orchestrator, mock_coach, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        # No review items — so no pending reviews
        orchestrator.adaptive_engine.review_items = []

        orchestrator.run("I'd like a pizza, please.")

        mock_coach.reply.assert_called_once()
        call_args = mock_coach.reply.call_args
        if call_args.kwargs and "state" in call_args.kwargs:
            coach_state = call_args.kwargs["state"]
        else:
            coach_state = call_args.args[1] if len(call_args.args) > 1 else None

        assert coach_state is not None
        assert coach_state.get("priority") != "review", (
            "priority should not be 'review' when no pending reviews"
        )


# --- Test 4: Recommendations flow to coach_state ---


class TestRecommendationsFlowToCoachState:
    """Test that recommendations from AdaptiveDecision flow into coach_state.

    Validates: Requirements 7.5
    """

    def test_recommendations_passed_to_coach_when_errors_exceed_threshold(self):
        """When session errors exceed thresholds, recommendations appear in coach_state."""
        eval_result = make_eval_result(mistakes=["vocab:pizza"])
        orchestrator, mock_coach, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        # Pre-populate session_errors above threshold (vocab threshold = 3)
        orchestrator.adaptive_engine.session_errors = {"vocab:pizza": 3}

        # Add the node to the graph so recommender can find it
        from adaptive.knowledge_graph import KnowledgeNode, NodeType
        orchestrator.adaptive_engine.graph.add_node(KnowledgeNode(
            node_id="vocab:pizza",
            node_type=NodeType.VOCABULARY,
            label="pizza",
            mastery_score=0.4,
            difficulty_level=1,
        ))

        orchestrator.run("I want pizza")

        mock_coach.reply.assert_called_once()
        call_args = mock_coach.reply.call_args
        if call_args.kwargs and "state" in call_args.kwargs:
            coach_state = call_args.kwargs["state"]
        else:
            coach_state = call_args.args[1] if len(call_args.args) > 1 else None

        assert coach_state is not None
        assert "recommendations" in coach_state, "recommendations not in coach_state"
        assert len(coach_state["recommendations"]) > 0, (
            "recommendations should not be empty when errors exceed threshold"
        )

    def test_empty_recommendations_when_no_errors(self):
        """When no errors exceed thresholds, recommendations list is empty."""
        eval_result = make_eval_result(mistakes=[])
        orchestrator, mock_coach, _, _ = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        orchestrator.run("I'd like a pizza, please.")

        mock_coach.reply.assert_called_once()
        call_args = mock_coach.reply.call_args
        if call_args.kwargs and "state" in call_args.kwargs:
            coach_state = call_args.kwargs["state"]
        else:
            coach_state = call_args.args[1] if len(call_args.args) > 1 else None

        assert coach_state is not None
        assert "recommendations" in coach_state
        assert len(coach_state["recommendations"]) == 0


# --- Test 5: ML model persistence across sessions ---


class TestMLModelPersistenceAcrossSessions:
    """Test that EFAdjuster state persists and reloads correctly across sessions.

    Validates: Requirements 7.1, 7.5 (persistence integration)
    """

    def test_adaptive_state_saved_after_run(self):
        """After run(), adaptive_engine.save_state() is called via memory agent."""
        eval_result = make_eval_result()
        orchestrator, _, _, mock_memory = make_orchestrator(evaluator_return=eval_result)
        set_orchestrator_idle(orchestrator)

        orchestrator.run("I'd like a pizza, please.")

        # Verify _save_json was called (save_state persists to memory)
        assert mock_memory._save_json.called, "save_state should persist via memory._save_json"
        # Should save both adaptive_schedule.json and knowledge_graph.json
        save_calls = [call[0][0] for call in mock_memory._save_json.call_args_list]
        assert "adaptive_schedule.json" in save_calls
        assert "knowledge_graph.json" in save_calls

    def test_ef_adjuster_state_persists_and_reloads(self):
        """EFAdjuster model state can be saved and reloaded in a new engine."""
        import numpy as np
        from adaptive.ef_adjuster import EFAdjuster

        # Create an engine with a trained EFAdjuster
        engine1 = AdaptiveEngine()
        engine1.ef_adjuster.weights = np.array([0.1, -0.05, 0.2, 0.01])
        engine1.ef_adjuster.trained = True

        # Use a real temporary directory for persistence
        with tempfile.TemporaryDirectory() as tmpdir:
            from agents.memory_agent import MemoryAgent
            memory = MemoryAgent(name="test_user", base_path=tmpdir)

            # Save state from engine1
            engine1.save_state(memory)

            # Create a new engine and load state
            engine2 = AdaptiveEngine()
            engine2.load_state(memory)

            # Verify EFAdjuster state was restored
            assert engine2.ef_adjuster.trained is True
            assert engine2.ef_adjuster.weights is not None
            np.testing.assert_array_almost_equal(
                engine2.ef_adjuster.weights,
                np.array([0.1, -0.05, 0.2, 0.01]),
            )

    def test_review_items_persist_and_reload(self):
        """Review items persist across sessions via save/load state."""
        engine1 = AdaptiveEngine()
        review_item = ReviewItem(
            item_id="vocab:pizza",
            item_type="vocabulary",
            easiness_factor=2.6,
            interval=6,
            repetition_count=2,
            next_review_date=date.today() + timedelta(days=6),
            last_quality=4,
        )
        engine1.review_items = [review_item]

        with tempfile.TemporaryDirectory() as tmpdir:
            from agents.memory_agent import MemoryAgent
            memory = MemoryAgent(name="test_user", base_path=tmpdir)

            engine1.save_state(memory)

            engine2 = AdaptiveEngine()
            engine2.load_state(memory)

            assert len(engine2.review_items) == 1
            loaded = engine2.review_items[0]
            assert loaded.item_id == "vocab:pizza"
            assert loaded.easiness_factor == 2.6
            assert loaded.interval == 6
            assert loaded.repetition_count == 2
            assert loaded.last_quality == 4

    def test_session_errors_persist_across_sessions(self):
        """Session errors and translationese errors persist and reload."""
        engine1 = AdaptiveEngine()
        engine1.session_errors = {"vocab:pizza": 5, "pattern:I'd like": 2}
        engine1.translationese_errors = {"i want eat": 3}

        with tempfile.TemporaryDirectory() as tmpdir:
            from agents.memory_agent import MemoryAgent
            memory = MemoryAgent(name="test_user", base_path=tmpdir)

            engine1.save_state(memory)

            engine2 = AdaptiveEngine()
            engine2.load_state(memory)

            assert engine2.session_errors == {"vocab:pizza": 5, "pattern:I'd like": 2}
            assert engine2.translationese_errors == {"i want eat": 3}
