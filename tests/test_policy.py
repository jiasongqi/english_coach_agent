"""Property-based tests for LearningPolicy.

Validates: Requirements 1.2, 1.3, 1.4
"""

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from adaptive.policy import LearningPolicy


# --- Strategies ---

# Valid field value strategies
valid_promotion = st.floats(min_value=0.01, max_value=1.0, allow_nan=False, allow_infinity=False)
valid_demotion = st.floats(min_value=0.0, max_value=0.99, allow_nan=False, allow_infinity=False)
valid_easiness = st.floats(min_value=1.3, max_value=5.0, allow_nan=False, allow_infinity=False)
valid_min_interval = st.integers(min_value=1, max_value=365)
valid_max_interval = st.integers(min_value=1, max_value=365)

# All policy fields and their defaults
POLICY_DEFAULTS = {
    "promotion_threshold": 0.8,
    "demotion_threshold": 0.3,
    "initial_easiness": 2.5,
    "minimum_interval": 1,
    "maximum_interval": 60,
}

# Strategy that generates a valid override subset
@st.composite
def valid_override_subset(draw):
    """Generate a random subset of LearningPolicy fields with valid values.

    Ensures that the combination of overridden and default values forms a valid policy:
    - promotion_threshold > demotion_threshold
    - initial_easiness >= 1.3
    - minimum_interval >= 1
    - maximum_interval >= minimum_interval
    """
    # Decide which fields to include in override
    fields_to_override = draw(st.sets(
        st.sampled_from(list(POLICY_DEFAULTS.keys())),
        min_size=0,
        max_size=5,
    ))

    overrides = {}

    # Determine demotion threshold (override or default)
    if "demotion_threshold" in fields_to_override:
        demotion = draw(st.floats(min_value=0.0, max_value=0.7, allow_nan=False, allow_infinity=False))
        overrides["demotion_threshold"] = demotion
    else:
        demotion = POLICY_DEFAULTS["demotion_threshold"]

    # Determine promotion threshold (must be > demotion)
    if "promotion_threshold" in fields_to_override:
        promotion = draw(st.floats(
            min_value=demotion + 0.01,
            max_value=1.0,
            allow_nan=False,
            allow_infinity=False,
        ))
        overrides["promotion_threshold"] = promotion
    else:
        # Default promotion is 0.8, ensure it's > demotion
        assume(POLICY_DEFAULTS["promotion_threshold"] > demotion)

    # Determine initial_easiness
    if "initial_easiness" in fields_to_override:
        overrides["initial_easiness"] = draw(valid_easiness)

    # Determine minimum_interval
    if "minimum_interval" in fields_to_override:
        min_int = draw(valid_min_interval)
        overrides["minimum_interval"] = min_int
    else:
        min_int = POLICY_DEFAULTS["minimum_interval"]

    # Determine maximum_interval (must be >= minimum_interval)
    if "maximum_interval" in fields_to_override:
        max_int = draw(st.integers(min_value=min_int, max_value=365))
        overrides["maximum_interval"] = max_int
    else:
        # Default max is 60, ensure it's >= min_int
        assume(POLICY_DEFAULTS["maximum_interval"] >= min_int)

    return overrides


# --- Property 1: Policy override preserves unspecified defaults ---

class TestPolicyOverridePreservesDefaults:
    """**Validates: Requirements 1.2**

    Property 1: For any subset of LearningPolicy fields provided as overrides,
    LearningPolicy.from_override() shall produce a policy where every overridden
    field matches the provided value and every non-overridden field equals its
    documented default.
    """

    @given(overrides=valid_override_subset())
    @settings(max_examples=200)
    def test_overridden_fields_match_provided_values(self, overrides):
        """Overridden fields in the resulting policy must equal the provided values."""
        policy = LearningPolicy.from_override(overrides)

        for field_name, value in overrides.items():
            actual = getattr(policy, field_name)
            assert actual == value, (
                f"Overridden field '{field_name}' should be {value}, got {actual}"
            )

    @given(overrides=valid_override_subset())
    @settings(max_examples=200)
    def test_non_overridden_fields_equal_defaults(self, overrides):
        """Non-overridden fields in the resulting policy must equal their defaults."""
        policy = LearningPolicy.from_override(overrides)

        for field_name, default_value in POLICY_DEFAULTS.items():
            if field_name not in overrides:
                actual = getattr(policy, field_name)
                assert actual == default_value, (
                    f"Non-overridden field '{field_name}' should be default {default_value}, "
                    f"got {actual}"
                )


# --- Property 2: Policy validation rejects invalid configurations ---

class TestPolicyValidationRejectsInvalid:
    """**Validates: Requirements 1.3, 1.4**

    Property 2: For any invalid configuration (promotion_threshold <= demotion_threshold,
    initial_easiness < 1.3, minimum_interval < 1, maximum_interval < minimum_interval),
    constructing a LearningPolicy shall raise a ValueError whose message identifies
    the invalid field.
    """

    @given(
        promotion=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        demotion=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    )
    @settings(max_examples=200)
    def test_promotion_leq_demotion_raises_valueerror(self, promotion, demotion):
        """When promotion_threshold <= demotion_threshold, ValueError is raised."""
        assume(promotion <= demotion)

        with pytest.raises(ValueError) as exc_info:
            LearningPolicy(
                promotion_threshold=promotion,
                demotion_threshold=demotion,
                initial_easiness=2.5,
                minimum_interval=1,
                maximum_interval=60,
            )

        assert "promotion_threshold" in str(exc_info.value)

    @given(
        easiness=st.floats(
            min_value=-10.0, max_value=1.29999,
            allow_nan=False, allow_infinity=False,
        ),
    )
    @settings(max_examples=200)
    def test_easiness_below_minimum_raises_valueerror(self, easiness):
        """When initial_easiness < 1.3, ValueError is raised."""
        with pytest.raises(ValueError) as exc_info:
            LearningPolicy(
                promotion_threshold=0.8,
                demotion_threshold=0.3,
                initial_easiness=easiness,
                minimum_interval=1,
                maximum_interval=60,
            )

        assert "initial_easiness" in str(exc_info.value)

    @given(
        min_interval=st.integers(min_value=-100, max_value=0),
    )
    @settings(max_examples=200)
    def test_min_interval_below_one_raises_valueerror(self, min_interval):
        """When minimum_interval < 1, ValueError is raised."""
        with pytest.raises(ValueError) as exc_info:
            LearningPolicy(
                promotion_threshold=0.8,
                demotion_threshold=0.3,
                initial_easiness=2.5,
                minimum_interval=min_interval,
                maximum_interval=60,
            )

        assert "minimum_interval" in str(exc_info.value)

    @given(
        min_interval=st.integers(min_value=2, max_value=365),
        max_interval=st.integers(min_value=1, max_value=365),
    )
    @settings(max_examples=200)
    def test_max_interval_below_min_raises_valueerror(self, min_interval, max_interval):
        """When maximum_interval < minimum_interval, ValueError is raised."""
        assume(max_interval < min_interval)

        with pytest.raises(ValueError) as exc_info:
            LearningPolicy(
                promotion_threshold=0.8,
                demotion_threshold=0.3,
                initial_easiness=2.5,
                minimum_interval=min_interval,
                maximum_interval=max_interval,
            )

        assert "maximum_interval" in str(exc_info.value)
