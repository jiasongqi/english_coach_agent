"""RecommendationEngine — threshold rules + graph context."""

from typing import Dict, List, Optional

from adaptive.engine import Recommendation
from adaptive.knowledge_graph import KnowledgeGraph
from adaptive.policy import LearningPolicy


class RecommendationEngine:
    """Rule-based engine using error thresholds and graph context."""

    VOCAB_ERROR_THRESHOLD = 3
    PATTERN_ERROR_THRESHOLD = 2
    TRANSLATIONESE_THRESHOLD = 2
    MAX_RECOMMENDATIONS = 3

    def __init__(self, graph: KnowledgeGraph, policy: LearningPolicy) -> None:
        self.graph = graph
        self.policy = policy

    def generate_recommendations(
        self,
        session_errors: Dict[str, int],
        translationese_errors: Dict[str, int],
        mastery_scores: Dict[str, float],
        current_scene_items: List[str],
        next_scene_id: Optional[str] = None,
    ) -> List[Recommendation]:
        """Generate up to MAX_RECOMMENDATIONS ranked by error frequency.

        Rules applied in order:
        1. Vocabulary items exceeding VOCAB_ERROR_THRESHOLD -> focused drill
        2. Pattern items exceeding PATTERN_ERROR_THRESHOLD -> pattern practice
        3. Translationese patterns exceeding TRANSLATIONESE_THRESHOLD -> natural alternative
        4. Scene promotion when all current items mastered and no error-based recs exist
        """
        candidates: List[Recommendation] = []

        # Rule 1: Vocabulary items exceeding error threshold
        for item_id, count in session_errors.items():
            if item_id.startswith("vocab:") and count > self.VOCAB_ERROR_THRESHOLD:
                related = list(self.graph.get_neighbors(item_id, max_hops=1))
                candidates.append(
                    Recommendation(
                        target_item_id=item_id,
                        target_item_type="vocabulary",
                        reason="error_threshold_exceeded",
                        error_count=count,
                        related_items=related,
                    )
                )

        # Rule 2: Pattern items exceeding error threshold
        for item_id, count in session_errors.items():
            if item_id.startswith("pattern:") and count > self.PATTERN_ERROR_THRESHOLD:
                related = list(self.graph.get_neighbors(item_id, max_hops=1))
                candidates.append(
                    Recommendation(
                        target_item_id=item_id,
                        target_item_type="pattern",
                        reason="error_threshold_exceeded",
                        error_count=count,
                        related_items=related,
                    )
                )

        # Rule 3: Translationese patterns exceeding threshold
        for pattern, count in translationese_errors.items():
            if count > self.TRANSLATIONESE_THRESHOLD:
                item_id = f"pattern:{pattern}"
                related = list(self.graph.get_neighbors(item_id, max_hops=1))
                candidates.append(
                    Recommendation(
                        target_item_id=item_id,
                        target_item_type="pattern",
                        reason="translationese_pattern",
                        error_count=count,
                        related_items=related,
                        suggestion=None,  # filled by TranslationDetector suggestion
                    )
                )

        # Sort by error frequency descending, cap at MAX_RECOMMENDATIONS
        candidates.sort(key=lambda r: r.error_count, reverse=True)
        result = candidates[: self.MAX_RECOMMENDATIONS]

        # Rule 4: Scene promotion — only if no error-based recommendations
        if not result and next_scene_id:
            all_mastered = all(
                mastery_scores.get(item_id, 0.0) > self.policy.promotion_threshold
                for item_id in current_scene_items
            )
            if all_mastered:
                result.append(
                    Recommendation(
                        target_item_id=next_scene_id,
                        target_item_type="scene",
                        reason="scene_promotion",
                        error_count=0,
                        related_items=[],
                    )
                )

        return result
