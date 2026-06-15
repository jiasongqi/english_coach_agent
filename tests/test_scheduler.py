"""Property-based tests for SM2Scheduler and EFAdjuster.

Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7
"""

import pytest
from datetime import date, timedelta
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from adaptive.policy import LearningPolicy
from adaptive.scheduler import SM2Scheduler, ReviewItem, ReviewHistory
from adaptive.ef_adjuster import EFAdjuster


# --- Strategies ---

valid_easiness_factor = st.floats(min_value=1.3, max_value=5.0, allow_nan=False, allow_infinity=False)
valid_interval = st.integers(min_value=1, max_value=365)
valid_quality = st.integers(min_value=0, max_value=5)
valid_repetition_count = st.integers(min_value=0, max_value=100)


@st.composite
def review_items(draw):
    """Generate a valid ReviewItem with valid EF (>= 1.3), positive interval, etc."""
    return ReviewItem(
        item_id=draw(st.text(alphabet=st.characters(whitelist_categories=("L", "N")), min_size=1, max_size=10)),
        item_type=draw(st.sampled_from(["vocabulary", "pattern", "scene"])),
        easiness_factor=draw(valid_easiness_factor),
        interval=draw(valid_interval),
        repetition_count=draw(valid_repetition_count),
        next_review_date=draw(st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31))),
        last_quality=draw(valid_quality),
    )


@st.composite
def valid_policies(draw):
    """Generate a valid LearningPolicy with consistent bounds."""
    min_int = draw(st.integers(min_value=1, max_value=30))
    max_int = draw(st.integers(min_value=min_int, max_value=365))
    demotion = draw(st.floats(min_value=0.05, max_value=0.4, allow_nan=False, allow_infinity=False))
    promotion = draw(st.floats(min_value=demotion + 0.01, max_value=1.0, allow_nan=False, allow_infinity=False))
    easiness = draw(st.floats(min_value=1.3, max_value=5.0, allow_nan=False, allow_infinity=False))
    return LearningPolicy(
        promotion_threshold=promotion,
        demotion_threshold=demotion,
        initial_easiness=easiness,
        minimum_interval=min_int,
        maximum_interval=max_int,
    )


@st.composite
def review_history_entries(draw):
    """Generate a valid ReviewHistory entry."""
    quality = draw(valid_quality)
    return ReviewHistory(
        item_id=draw(st.text(alphabet=st.characters(whitelist_categories=("L", "N")), min_size=1, max_size=10)),
        quality=quality,
        interval_used=draw(st.integers(min_value=1, max_value=365)),
        easiness_factor=draw(valid_easiness_factor),
        passed=quality >= 3,
    )


@st.composite
def review_history_for_item(draw, item_id_st=st.just("item1")):
    """Generate a list of ReviewHistory entries for a specific item."""
    item_id = draw(item_id_st)
    count = draw(st.integers(min_value=1, max_value=20))
    entries = []
    for _ in range(count):
        quality = draw(valid_quality)
        entries.append(ReviewHistory(
            item_id=item_id,
            quality=quality,
            interval_used=draw(st.integers(min_value=1, max_value=365)),
            easiness_factor=draw(valid_easiness_factor),
            passed=quality >= 3,
        ))
    return entries


# --- Property 4: SM-2 interval computation ---

class TestSM2IntervalComputation:
    """**Validates: Requirements 3.1, 3.2**

    Property 4: For any ReviewItem and quality score >= 3 with repetition_count >= 2,
    the SM2Scheduler shall produce a new interval equal to round(previous_interval *
    easiness_factor_after_update) (before clamping). For any quality score < 3, the
    interval shall reset to 1 regardless of previous state.
    """

    @given(item=review_items(), quality=st.integers(min_value=3, max_value=5))
    @settings(max_examples=200)
    def test_interval_computation_quality_gte_3_rep_gte_2(self, item, quality):
        """When quality >= 3 and repetition_count >= 2, raw interval = round(interval * updated_ef)."""
        assume(item.repetition_count >= 2)

        # Use a policy with wide bounds so clamping doesn't interfere
        policy = LearningPolicy(
            minimum_interval=1,
            maximum_interval=100000,
        )
        scheduler = SM2Scheduler(policy, ef_adjuster=None)

        result = scheduler.compute_next_review(item, quality)

        # Compute expected EF after SM-2 update
        expected_ef = item.easiness_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        expected_ef = max(expected_ef, 1.3)

        # Expected raw interval before clamping
        expected_interval = round(item.interval * expected_ef)
        # Clamp to policy bounds
        expected_interval = max(policy.minimum_interval, min(expected_interval, policy.maximum_interval))

        assert result.interval == expected_interval, (
            f"Expected interval {expected_interval}, got {result.interval}. "
            f"item.interval={item.interval}, ef_after={expected_ef}"
        )

    @given(item=review_items(), quality=st.integers(min_value=0, max_value=2))
    @settings(max_examples=200)
    def test_interval_resets_for_quality_lt_3(self, item, quality):
        """When quality < 3, interval resets to minimum_interval (clamped to >= 1)."""
        policy = LearningPolicy(
            minimum_interval=1,
            maximum_interval=100000,
        )
        scheduler = SM2Scheduler(policy, ef_adjuster=None)

        result = scheduler.compute_next_review(item, quality)

        # quality < 3 -> interval resets to 1, clamped to minimum_interval
        expected_interval = max(policy.minimum_interval, 1)
        assert result.interval == expected_interval, (
            f"Expected interval {expected_interval} for quality < 3, got {result.interval}"
        )

    @given(item=review_items(), quality=st.integers(min_value=3, max_value=5))
    @settings(max_examples=200)
    def test_interval_rep_0_is_1(self, item, quality):
        """When quality >= 3 and repetition_count == 0, interval is 1."""
        item.repetition_count = 0
        policy = LearningPolicy(minimum_interval=1, maximum_interval=100000)
        scheduler = SM2Scheduler(policy, ef_adjuster=None)

        result = scheduler.compute_next_review(item, quality)
        assert result.interval == 1

    @given(item=review_items(), quality=st.integers(min_value=3, max_value=5))
    @settings(max_examples=200)
    def test_interval_rep_1_is_6(self, item, quality):
        """When quality >= 3 and repetition_count == 1, interval is 6."""
        item.repetition_count = 1
        policy = LearningPolicy(minimum_interval=1, maximum_interval=100000)
        scheduler = SM2Scheduler(policy, ef_adjuster=None)

        result = scheduler.compute_next_review(item, quality)
        assert result.interval == 6


# --- Property 5: SM-2 easiness factor update ---

class TestSM2EasinessFactorUpdate:
    """**Validates: Requirements 3.3, 3.4**

    Property 5: For any ReviewItem and quality score >= 3, the SM2Scheduler shall
    produce an updated easiness_factor equal to EF + (0.1 - (5 - quality) *
    (0.08 + (5 - quality) * 0.02)), clamped to a minimum of 1.3.
    """

    @given(item=review_items(), quality=st.integers(min_value=3, max_value=5))
    @settings(max_examples=200)
    def test_ef_update_formula(self, item, quality):
        """EF is updated using the SM-2 formula and clamped to >= 1.3."""
        policy = LearningPolicy(minimum_interval=1, maximum_interval=100000)
        scheduler = SM2Scheduler(policy, ef_adjuster=None)

        result = scheduler.compute_next_review(item, quality)

        expected_ef = item.easiness_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        expected_ef = max(expected_ef, 1.3)

        assert abs(result.easiness_factor - expected_ef) < 1e-9, (
            f"Expected EF {expected_ef}, got {result.easiness_factor}. "
            f"Original EF={item.easiness_factor}, quality={quality}"
        )

    @given(item=review_items(), quality=st.integers(min_value=0, max_value=2))
    @settings(max_examples=200)
    def test_ef_unchanged_for_quality_lt_3(self, item, quality):
        """EF remains unchanged when quality < 3."""
        policy = LearningPolicy(minimum_interval=1, maximum_interval=100000)
        scheduler = SM2Scheduler(policy, ef_adjuster=None)

        result = scheduler.compute_next_review(item, quality)

        assert result.easiness_factor == item.easiness_factor, (
            f"EF should be unchanged for quality < 3. "
            f"Expected {item.easiness_factor}, got {result.easiness_factor}"
        )


# --- Property 6: SM-2 bounds invariant ---

class TestSM2BoundsInvariant:
    """**Validates: Requirements 3.4, 3.5, 3.6**

    Property 6: For any sequence of quality scores applied to a ReviewItem, the
    resulting interval shall always satisfy minimum_interval <= interval <= maximum_interval
    and easiness_factor >= 1.3.
    """

    @given(
        item=review_items(),
        policy=valid_policies(),
        quality_sequence=st.lists(valid_quality, min_size=1, max_size=20),
    )
    @settings(max_examples=200)
    def test_bounds_hold_after_sequence(self, item, policy, quality_sequence):
        """After any sequence of reviews, interval and EF stay within bounds."""
        scheduler = SM2Scheduler(policy, ef_adjuster=None)

        current_item = item
        for quality in quality_sequence:
            current_item = scheduler.compute_next_review(current_item, quality)

            # Interval must be within policy bounds
            assert current_item.interval >= policy.minimum_interval, (
                f"Interval {current_item.interval} < minimum_interval {policy.minimum_interval}"
            )
            assert current_item.interval <= policy.maximum_interval, (
                f"Interval {current_item.interval} > maximum_interval {policy.maximum_interval}"
            )

            # EF must be >= 1.3
            assert current_item.easiness_factor >= 1.3, (
                f"EF {current_item.easiness_factor} < 1.3"
            )


# --- Property 7: Pending reviews due-date filtering ---

class TestPendingReviewsDueDateFiltering:
    """**Validates: Requirements 3.7**

    Property 7: For any set of ReviewItems and a reference date,
    get_pending_reviews() shall return exactly those items whose
    next_review_date <= reference_date.
    """

    @given(
        items=st.lists(review_items(), min_size=0, max_size=30),
        reference_date=st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31)),
    )
    @settings(max_examples=200)
    def test_pending_reviews_exact_filter(self, items, reference_date):
        """get_pending_reviews returns exactly items with next_review_date <= reference_date."""
        policy = LearningPolicy()
        scheduler = SM2Scheduler(policy)

        result = scheduler.get_pending_reviews(items, reference_date)

        # Expected: all items whose next_review_date <= reference_date
        expected = [item for item in items if item.next_review_date <= reference_date]

        # Same set of items (order preserved)
        assert len(result) == len(expected), (
            f"Expected {len(expected)} pending items, got {len(result)}"
        )
        for r, e in zip(result, expected):
            assert r.item_id == e.item_id and r.next_review_date == e.next_review_date

    @given(
        items=st.lists(review_items(), min_size=1, max_size=20),
        reference_date=st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31)),
    )
    @settings(max_examples=200)
    def test_no_future_items_in_pending(self, items, reference_date):
        """No item with next_review_date > reference_date appears in pending reviews."""
        policy = LearningPolicy()
        scheduler = SM2Scheduler(policy)

        result = scheduler.get_pending_reviews(items, reference_date)

        for item in result:
            assert item.next_review_date <= reference_date, (
                f"Item {item.item_id} with date {item.next_review_date} should not be pending "
                f"as of {reference_date}"
            )


# --- Property 19: ML adjustment bounded invariant ---

class TestMLAdjustmentBoundedInvariant:
    """**Validates: Requirements 3.3, 3.4, 3.5**

    Property 19: For any EFAdjuster output, the adjustment applied to base EF shall
    be bounded to ±0.3, and final adjusted EF shall always be >= 1.3. When untrained
    or item history < 3, adjustment is 0.
    """

    @given(
        base_ef=valid_easiness_factor,
        item_history=st.lists(review_history_entries(), min_size=0, max_size=2),
    )
    @settings(max_examples=200)
    def test_untrained_returns_base_ef(self, base_ef, item_history):
        """When EFAdjuster is untrained, adjust_ef returns base_ef unchanged."""
        adjuster = EFAdjuster()
        # Not trained, so should return base_ef
        result = adjuster.adjust_ef("item1", base_ef, item_history)
        assert result == base_ef, (
            f"Untrained adjuster should return base_ef={base_ef}, got {result}"
        )

    @given(
        base_ef=valid_easiness_factor,
        item_history=st.lists(review_history_entries(), min_size=0, max_size=2),
    )
    @settings(max_examples=200)
    def test_insufficient_history_returns_base_ef(self, base_ef, item_history):
        """When item_history < 3 entries, adjust_ef returns base_ef unchanged."""
        import numpy as np
        adjuster = EFAdjuster()
        # Force trained state
        adjuster.trained = True
        adjuster.weights = np.array([0.1, -0.05, 0.2, 0.01])

        result = adjuster.adjust_ef("item1", base_ef, item_history)
        assert result == base_ef, (
            f"With history < 3, should return base_ef={base_ef}, got {result}"
        )

    @given(
        base_ef=valid_easiness_factor,
        item_history=st.lists(review_history_entries(), min_size=4, max_size=20),
    )
    @settings(max_examples=200)
    def test_trained_adjustment_bounded(self, base_ef, item_history):
        """When trained with sufficient history, adjustment is bounded to ±0.3 and EF >= 1.3."""
        import numpy as np
        adjuster = EFAdjuster()
        # Set up a trained model with arbitrary weights
        adjuster.trained = True
        adjuster.weights = np.array([0.5, -0.3, 0.4, 0.1])

        result = adjuster.adjust_ef("item1", base_ef, item_history)

        # Result must be >= 1.3
        assert result >= 1.3, (
            f"Adjusted EF {result} < 1.3"
        )

        # Adjustment must be within ±0.3 (or clamped to 1.3)
        adjustment = result - base_ef
        # The adjustment itself is bounded to ±0.3, but final value is also clamped to >= 1.3
        # So adjustment could be < -0.3 only if that brings it to exactly 1.3
        if result > 1.3:
            assert -0.3 - 1e-9 <= adjustment <= 0.3 + 1e-9, (
                f"Adjustment {adjustment} out of bounds ±0.3"
            )

    @given(
        base_ef=valid_easiness_factor,
        weights=st.lists(
            st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False),
            min_size=4, max_size=4,
        ),
        item_history=st.lists(review_history_entries(), min_size=4, max_size=15),
    )
    @settings(max_examples=200)
    def test_any_weights_adjustment_bounded(self, base_ef, weights, item_history):
        """For any trained weights, the output is still bounded."""
        import numpy as np
        adjuster = EFAdjuster()
        adjuster.trained = True
        adjuster.weights = np.array(weights)

        result = adjuster.adjust_ef("item1", base_ef, item_history)

        # Final EF must always be >= 1.3
        assert result >= 1.3, (
            f"Adjusted EF {result} < 1.3 with weights={weights}"
        )

        # If result > 1.3, the effective adjustment from base must be within ±0.3
        if result > 1.3:
            adjustment = result - base_ef
            assert adjustment <= 0.3 + 1e-9, (
                f"Positive adjustment {adjustment} exceeds +0.3"
            )
            assert adjustment >= -0.3 - 1e-9, (
                f"Negative adjustment {adjustment} exceeds -0.3"
            )


# --- Property 20: ML fallback to pure SM-2 ---

class TestMLFallbackToPureSM2:
    """**Validates: Requirements 3.3, 3.5**

    Property 20: When EFAdjuster has fewer than MIN_TRAINING_SAMPLES (10) entries,
    SM2Scheduler results shall be identical to pure SM-2 without ML adjustment.
    """

    @given(
        item=review_items(),
        quality=valid_quality,
        history=st.lists(review_history_entries(), min_size=0, max_size=9),
    )
    @settings(max_examples=200)
    def test_untrained_adjuster_identical_to_no_adjuster(self, item, quality, history):
        """With untrained EFAdjuster (< 10 samples), results match pure SM-2."""
        policy = LearningPolicy(minimum_interval=1, maximum_interval=100000)

        # Scheduler without EFAdjuster (pure SM-2)
        scheduler_pure = SM2Scheduler(policy, ef_adjuster=None)
        result_pure = scheduler_pure.compute_next_review(item, quality)

        # Scheduler with untrained EFAdjuster
        adjuster = EFAdjuster()
        # Train with fewer than MIN_TRAINING_SAMPLES — should not actually train
        adjuster.train(history)
        assert not adjuster.trained, "Adjuster should not be trained with < 10 samples"

        scheduler_ml = SM2Scheduler(policy, ef_adjuster=adjuster)
        result_ml = scheduler_ml.compute_next_review(item, quality, item_history=history)

        # Results must be identical
        assert result_pure.easiness_factor == result_ml.easiness_factor, (
            f"EF mismatch: pure={result_pure.easiness_factor}, ml={result_ml.easiness_factor}"
        )
        assert result_pure.interval == result_ml.interval, (
            f"Interval mismatch: pure={result_pure.interval}, ml={result_ml.interval}"
        )
        assert result_pure.repetition_count == result_ml.repetition_count, (
            f"Rep count mismatch: pure={result_pure.repetition_count}, ml={result_ml.repetition_count}"
        )

    @given(
        item=review_items(),
        quality=st.integers(min_value=3, max_value=5),
    )
    @settings(max_examples=200)
    def test_fresh_adjuster_returns_same_ef(self, item, quality):
        """A fresh (never trained) EFAdjuster produces the same EF as no adjuster."""
        policy = LearningPolicy(minimum_interval=1, maximum_interval=100000)

        adjuster = EFAdjuster()
        scheduler = SM2Scheduler(policy, ef_adjuster=adjuster)
        result_with_adjuster = scheduler.compute_next_review(item, quality, item_history=[])

        scheduler_pure = SM2Scheduler(policy, ef_adjuster=None)
        result_pure = scheduler_pure.compute_next_review(item, quality)

        assert abs(result_with_adjuster.easiness_factor - result_pure.easiness_factor) < 1e-9
        assert result_with_adjuster.interval == result_pure.interval
