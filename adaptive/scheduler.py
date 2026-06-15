"""SM2Scheduler — interval & EF computation + ML adjustment."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from adaptive.ef_adjuster import EFAdjuster

from adaptive.policy import LearningPolicy


@dataclass
class ReviewItem:
    """A single item in the spaced repetition schedule."""

    item_id: str
    item_type: str  # "vocabulary" | "pattern" | "scene"
    easiness_factor: float  # >= 1.3
    interval: int  # days until next review
    repetition_count: int  # number of successful consecutive reviews
    next_review_date: date
    last_quality: int  # 0-5 quality score from last review


@dataclass
class ReviewHistory:
    """A single review event for ML training."""

    item_id: str
    quality: int  # 0-5
    interval_used: int  # days since last review
    easiness_factor: float  # EF at time of review
    passed: bool  # whether quality >= 3


class SM2Scheduler:
    """Spaced repetition scheduler implementing SM-2 algorithm with optional ML adjustment."""

    def __init__(
        self, policy: LearningPolicy, ef_adjuster: Optional["EFAdjuster"] = None
    ):
        self.policy = policy
        self.ef_adjuster = ef_adjuster

    def compute_next_review(
        self,
        item: ReviewItem,
        quality: int,
        item_history: Optional[List[ReviewHistory]] = None,
    ) -> ReviewItem:
        """
        Compute updated ReviewItem after a practice event.

        Args:
            item: Current review state for the item.
            quality: Evaluation quality score (0-5).
            item_history: Optional review history for ML-based EF adjustment.

        Returns:
            Updated ReviewItem with new interval, EF, and next_review_date.
        """
        ef = item.easiness_factor

        if quality < 3:
            # Failed review: reset interval and repetition count, keep EF unchanged
            new_interval = 1
            new_repetition = 0
        else:
            # Successful review: update EF using SM-2 formula
            ef = ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
            ef = max(ef, 1.3)

            # Apply ML adjustment if EFAdjuster is available and history provided
            if self.ef_adjuster and item_history:
                ef = self.ef_adjuster.adjust_ef(item.item_id, ef, item_history)

            # Compute interval based on repetition count
            if item.repetition_count == 0:
                new_interval = 1
            elif item.repetition_count == 1:
                new_interval = 6
            else:
                new_interval = round(item.interval * ef)

            new_repetition = item.repetition_count + 1

        # Clamp interval to policy bounds
        new_interval = max(
            self.policy.minimum_interval,
            min(new_interval, self.policy.maximum_interval),
        )

        # Compute next review date
        next_date = date.today() + timedelta(days=new_interval)

        return ReviewItem(
            item_id=item.item_id,
            item_type=item.item_type,
            easiness_factor=ef,
            interval=new_interval,
            repetition_count=new_repetition,
            next_review_date=next_date,
            last_quality=quality,
        )

    def get_pending_reviews(
        self, items: List[ReviewItem], as_of: date
    ) -> List[ReviewItem]:
        """Return all items whose next_review_date is at or before as_of."""
        return [item for item in items if item.next_review_date <= as_of]
