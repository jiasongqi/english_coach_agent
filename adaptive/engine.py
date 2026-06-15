"""AdaptiveEngine — facade coordinating all adaptive components."""

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import List, Dict, Optional

from adaptive.ef_adjuster import EFAdjuster
from adaptive.knowledge_graph import KnowledgeGraph, NodeType
from adaptive.policy import LearningPolicy
from adaptive.scheduler import SM2Scheduler, ReviewItem, ReviewHistory
from models.schema import EvaluationResult

logger = logging.getLogger(__name__)


@dataclass
class DifficultyChange:
    """Event emitted when an item's difficulty level changes."""

    item_id: str
    previous_level: int
    new_level: int
    triggering_score: float
    change_type: str  # "promotion" | "demotion" | "mastered" | "remediation"


@dataclass
class Recommendation:
    """A practice recommendation with context."""

    target_item_id: str
    target_item_type: str  # "vocabulary" | "pattern" | "scene"
    reason: str  # e.g., "error_threshold_exceeded"
    error_count: int
    related_items: List[str]  # item_ids from 1-hop graph traversal
    suggestion: Optional[str] = None  # natural English alternative for translationese


@dataclass
class AdaptiveDecision:
    """The output of AdaptiveEngine.adapt() — consumed by the Orchestrator."""

    difficulty_changes: List[DifficultyChange] = field(default_factory=list)
    pending_reviews: List[ReviewItem] = field(default_factory=list)
    recommendations: List[Recommendation] = field(default_factory=list)
    updated_mastery: Dict[str, float] = field(default_factory=dict)


class AdaptiveEngine:
    """Facade coordinating all adaptive components. Entry point for the Orchestrator."""

    MIN_DIFFICULTY = 1
    MAX_DIFFICULTY = 5

    def __init__(self, policy: Optional[LearningPolicy] = None):
        from adaptive.recommender import RecommendationEngine

        self.policy = policy or LearningPolicy()
        self.ef_adjuster = EFAdjuster()
        self.scheduler = SM2Scheduler(self.policy, self.ef_adjuster)
        self.graph = KnowledgeGraph()
        self.recommender = RecommendationEngine(self.graph, self.policy)
        self.review_items: List[ReviewItem] = []
        self.review_history: List[ReviewHistory] = []  # accumulated for ML training
        self.session_errors: Dict[str, int] = {}
        self.translationese_errors: Dict[str, int] = {}

    def adapt(
        self, eval_result: EvaluationResult, mastery_state: Dict[str, float]
    ) -> AdaptiveDecision:
        """
        Core adaptive loop. Called by Orchestrator after Evaluator, before Coach.

        1. Apply mastery deltas from evaluation
        2. Track session errors
        3. Check promotion/demotion thresholds
        4. Update spaced repetition schedule (SM-2 + ML hybrid)
        5. Generate recommendations

        Returns:
            AdaptiveDecision with difficulty_changes, pending_reviews,
            recommendations, and updated_mastery.
        """
        difficulty_changes: List[DifficultyChange] = []
        updated_mastery = dict(mastery_state)

        # Step 1: Apply mastery deltas from evaluation
        for category, items in eval_result.mastery_updates.items():
            for item_key, delta in items.items():
                item_id = f"{category}:{item_key}" if ":" not in item_key else item_key
                old_score = updated_mastery.get(item_id, 0.5)
                new_score = max(0.0, min(1.0, old_score + delta))
                updated_mastery[item_id] = round(new_score, 3)

        # Step 2: Track session errors
        for mistake in eval_result.mistakes:
            self.session_errors[mistake] = self.session_errors.get(mistake, 0) + 1

        # Step 3: Check difficulty thresholds against graph nodes
        for item_id, score in updated_mastery.items():
            node = self.graph.nodes.get(item_id)
            if node is None:
                continue

            if score >= self.policy.promotion_threshold:
                if node.difficulty_level >= self.MAX_DIFFICULTY:
                    difficulty_changes.append(
                        DifficultyChange(
                            item_id=item_id,
                            previous_level=node.difficulty_level,
                            new_level=node.difficulty_level,
                            triggering_score=score,
                            change_type="mastered",
                        )
                    )
                else:
                    old_level = node.difficulty_level
                    node.difficulty_level += 1
                    difficulty_changes.append(
                        DifficultyChange(
                            item_id=item_id,
                            previous_level=old_level,
                            new_level=node.difficulty_level,
                            triggering_score=score,
                            change_type="promotion",
                        )
                    )
            elif score <= self.policy.demotion_threshold:
                if node.difficulty_level <= self.MIN_DIFFICULTY:
                    difficulty_changes.append(
                        DifficultyChange(
                            item_id=item_id,
                            previous_level=node.difficulty_level,
                            new_level=node.difficulty_level,
                            triggering_score=score,
                            change_type="remediation",
                        )
                    )
                else:
                    old_level = node.difficulty_level
                    node.difficulty_level -= 1
                    difficulty_changes.append(
                        DifficultyChange(
                            item_id=item_id,
                            previous_level=old_level,
                            new_level=node.difficulty_level,
                            triggering_score=score,
                            change_type="demotion",
                        )
                    )

        # Step 4: Update spaced repetition schedule (SM-2 + ML hybrid)
        quality = self._score_to_quality(eval_result)
        for item_id in updated_mastery:
            matching = [r for r in self.review_items if r.item_id == item_id]
            if matching:
                # Get item-specific history for ML adjustment
                item_history = [
                    h for h in self.review_history if h.item_id == item_id
                ]
                updated = self.scheduler.compute_next_review(
                    matching[0], quality, item_history
                )
                self.review_items = [
                    r if r.item_id != item_id else updated for r in self.review_items
                ]

                # Record review event for ML training
                self.review_history.append(
                    ReviewHistory(
                        item_id=item_id,
                        quality=quality,
                        interval_used=matching[0].interval,
                        easiness_factor=matching[0].easiness_factor,
                        passed=quality >= 3,
                    )
                )

        # Retrain ML model periodically (every 20 new reviews)
        if (
            len(self.review_history) % 20 == 0
            and len(self.review_history) >= EFAdjuster.MIN_TRAINING_SAMPLES
        ):
            self.ef_adjuster.train(self.review_history)

        pending_reviews = self.scheduler.get_pending_reviews(
            self.review_items, date.today()
        )

        # Step 5: Generate recommendations
        current_scene_items = [
            nid for nid, n in self.graph.nodes.items() if n.node_type != NodeType.SCENE
        ]
        recommendations = self.recommender.generate_recommendations(
            session_errors=self.session_errors,
            translationese_errors=self.translationese_errors,
            mastery_scores=updated_mastery,
            current_scene_items=current_scene_items,
        )

        return AdaptiveDecision(
            difficulty_changes=difficulty_changes,
            pending_reviews=pending_reviews,
            recommendations=recommendations,
            updated_mastery=updated_mastery,
        )

    def _score_to_quality(self, eval_result: EvaluationResult) -> int:
        """Map average evaluation score to SM-2 quality (0-5)."""
        avg = (
            eval_result.grammar_score
            + eval_result.vocab_score
            + eval_result.fluency_score
        ) / 3
        if avg >= 0.9:
            return 5
        elif avg >= 0.7:
            return 4
        elif avg >= 0.5:
            return 3
        elif avg >= 0.3:
            return 2
        else:
            return 1

    def reset_session_errors(self) -> None:
        """Reset per-session error counters (called at session start)."""
        self.session_errors = {}
        self.translationese_errors = {}

    def save_state(self, memory_agent) -> None:
        """
        Persist adaptive engine state to JSON via memory_agent.

        Serializes review_items, review_history, ef_model, session_errors,
        and translationese_errors to adaptive_schedule.json.
        Serializes the knowledge graph to knowledge_graph.json.
        """
        schedule_data = {
            "review_items": [
                {
                    "item_id": item.item_id,
                    "item_type": item.item_type,
                    "easiness_factor": item.easiness_factor,
                    "interval": item.interval,
                    "repetition_count": item.repetition_count,
                    "next_review_date": item.next_review_date.isoformat(),
                    "last_quality": item.last_quality,
                }
                for item in self.review_items
            ],
            "review_history": [
                {
                    "item_id": h.item_id,
                    "quality": h.quality,
                    "interval_used": h.interval_used,
                    "easiness_factor": h.easiness_factor,
                    "passed": h.passed,
                }
                for h in self.review_history
            ],
            "ef_model": self.ef_adjuster.save_model(),
            "session_errors": self.session_errors,
            "translationese_errors": self.translationese_errors,
        }
        memory_agent._save_json("adaptive_schedule.json", schedule_data)
        memory_agent._save_json("knowledge_graph.json", self.graph.to_dict())

    def load_state(self, memory_agent) -> None:
        """
        Load adaptive engine state from JSON via memory_agent.

        Restores review_items, review_history, ef_model, session_errors,
        and translationese_errors from adaptive_schedule.json.
        Restores the knowledge graph from knowledge_graph.json.
        On missing or corrupted data, keeps defaults and logs a warning.
        """
        # Load schedule data
        schedule_data = memory_agent._load_json("adaptive_schedule.json")
        if schedule_data:
            try:
                self.review_items = [
                    ReviewItem(
                        item_id=item["item_id"],
                        item_type=item["item_type"],
                        easiness_factor=item["easiness_factor"],
                        interval=item["interval"],
                        repetition_count=item["repetition_count"],
                        next_review_date=date.fromisoformat(item["next_review_date"]),
                        last_quality=item["last_quality"],
                    )
                    for item in schedule_data["review_items"]
                ]
                self.review_history = [
                    ReviewHistory(
                        item_id=h["item_id"],
                        quality=h["quality"],
                        interval_used=h["interval_used"],
                        easiness_factor=h["easiness_factor"],
                        passed=h["passed"],
                    )
                    for h in schedule_data["review_history"]
                ]
                self.ef_adjuster = EFAdjuster.load_model(schedule_data["ef_model"])
                self.scheduler.ef_adjuster = self.ef_adjuster
                self.session_errors = schedule_data.get("session_errors", {})
                self.translationese_errors = schedule_data.get("translationese_errors", {})
            except (KeyError, ValueError, TypeError) as e:
                logger.warning(
                    "Corrupted adaptive_schedule.json, using defaults: %s", e
                )
                self.review_items = []
                self.review_history = []
                self.session_errors = {}
                self.translationese_errors = {}
        else:
            logger.warning(
                "adaptive_schedule.json not found, using defaults"
            )

        # Load knowledge graph
        graph_data = memory_agent._load_json("knowledge_graph.json")
        if graph_data:
            try:
                self.graph = KnowledgeGraph.from_dict(graph_data)
                self.recommender.graph = self.graph
            except (KeyError, ValueError, TypeError) as e:
                logger.warning(
                    "Corrupted knowledge_graph.json, using defaults: %s", e
                )
                self.graph = KnowledgeGraph()
                self.recommender.graph = self.graph
        else:
            logger.warning(
                "knowledge_graph.json not found, using defaults"
            )
