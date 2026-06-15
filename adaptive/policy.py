"""LearningPolicy dataclass and validation logic."""

from dataclasses import dataclass
from typing import Dict


@dataclass
class LearningPolicy:
    """Configurable thresholds and SM-2 parameters with sensible defaults."""

    promotion_threshold: float = 0.8
    demotion_threshold: float = 0.3
    initial_easiness: float = 2.5
    minimum_interval: int = 1  # days
    maximum_interval: int = 60  # days

    def __post_init__(self):
        if self.promotion_threshold <= self.demotion_threshold:
            raise ValueError(
                f"Invalid field 'promotion_threshold': must be greater than "
                f"demotion_threshold ({self.demotion_threshold}), got {self.promotion_threshold}"
            )
        if self.initial_easiness < 1.3:
            raise ValueError(
                f"Invalid field 'initial_easiness': must be >= 1.3, got {self.initial_easiness}"
            )
        if self.minimum_interval < 1:
            raise ValueError(
                f"Invalid field 'minimum_interval': must be >= 1, got {self.minimum_interval}"
            )
        if self.maximum_interval < self.minimum_interval:
            raise ValueError(
                f"Invalid field 'maximum_interval': must be >= minimum_interval "
                f"({self.minimum_interval}), got {self.maximum_interval}"
            )

    @classmethod
    def from_override(cls, overrides: Dict) -> "LearningPolicy":
        """Create a LearningPolicy by merging overrides onto defaults."""
        defaults = {
            "promotion_threshold": 0.8,
            "demotion_threshold": 0.3,
            "initial_easiness": 2.5,
            "minimum_interval": 1,
            "maximum_interval": 60,
        }
        defaults.update(overrides)
        return cls(**defaults)
