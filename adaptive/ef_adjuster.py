"""EFAdjuster — lightweight ML layer for easiness factor tuning."""

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from adaptive.scheduler import ReviewHistory


class EFAdjuster:
    """
    Lightweight ML adjustment layer for SM-2 easiness factor.

    Strategy: SM-2 computes a base EF using its formula. EFAdjuster then
    applies a learned offset based on:
    - Item difficulty pattern (avg quality for this item type)
    - User's retention curve (how quality degrades with interval length)
    - Error momentum (recent error streak for this item)

    The adjustment is bounded to ±0.3 to prevent wild swings.
    Falls back to SM-2 pure formula when insufficient data (< 10 reviews).
    """

    MIN_TRAINING_SAMPLES = 10
    MAX_ADJUSTMENT = 0.3

    def __init__(self):
        self.weights: Optional[np.ndarray] = None  # [w_avg_quality, w_interval_ratio, w_error_momentum, bias]
        self.history: List[ReviewHistory] = []
        self.trained = False

    def adjust_ef(self, item_id: str, base_ef: float, item_history: List[ReviewHistory]) -> float:
        """
        Apply ML adjustment to the SM-2 base easiness factor.

        Returns adjusted EF, clamped to [1.3, base_ef ± MAX_ADJUSTMENT].
        Falls back to base_ef if model is not trained or insufficient data.
        """
        if not self.trained or len(item_history) < 3:
            return base_ef

        features = self._extract_features(item_history)
        adjustment = float(np.dot(self.weights[:3], features) + self.weights[3])
        adjustment = max(-self.MAX_ADJUSTMENT, min(self.MAX_ADJUSTMENT, adjustment))

        adjusted_ef = base_ef + adjustment
        return max(1.3, adjusted_ef)

    def train(self, all_history: List[ReviewHistory]) -> None:
        """
        Train the linear model on accumulated review history.

        Uses ordinary least squares to learn the relationship between
        review features and the optimal EF adjustment (target = actual_quality / 5 - 0.5).
        """
        if len(all_history) < self.MIN_TRAINING_SAMPLES:
            return

        X = []
        y = []

        # Group history by item
        item_histories: Dict[str, List[ReviewHistory]] = {}
        for h in all_history:
            item_histories.setdefault(h.item_id, []).append(h)

        for item_id, hist in item_histories.items():
            for i in range(3, len(hist)):
                features = self._extract_features(hist[:i])
                # Target: how much the actual outcome deviated from expected
                target = (hist[i].quality / 5.0) - 0.5
                X.append(features)
                y.append(target)

        if len(X) < self.MIN_TRAINING_SAMPLES:
            return

        X_arr = np.array(X)
        y_arr = np.array(y)

        # Add bias column
        X_bias = np.column_stack([X_arr, np.ones(len(X_arr))])

        # OLS: weights = (X^T X)^-1 X^T y via lstsq
        try:
            self.weights = np.linalg.lstsq(X_bias, y_arr, rcond=None)[0]
            self.trained = True
        except np.linalg.LinAlgError:
            self.trained = False

    def _extract_features(self, history: List[ReviewHistory]) -> List[float]:
        """Extract 3 features from item history."""
        if not history:
            return [0.0, 0.0, 0.0]

        # Feature 1: Average quality (normalized to 0-1)
        avg_quality = sum(h.quality for h in history) / (len(history) * 5.0)

        # Feature 2: Interval ratio (last interval / avg interval, captures retention curve)
        intervals = [h.interval_used for h in history if h.interval_used > 0]
        if len(intervals) >= 2:
            interval_ratio = intervals[-1] / (sum(intervals) / len(intervals))
        else:
            interval_ratio = 1.0

        # Feature 3: Error momentum (fraction of failures in last 3 reviews)
        recent = history[-3:]
        error_momentum = sum(1 for h in recent if not h.passed) / len(recent)

        return [avg_quality, interval_ratio, error_momentum]

    def save_model(self) -> Dict:
        """Serialize model state for persistence."""
        return {
            "weights": self.weights.tolist() if self.weights is not None else None,
            "trained": self.trained,
            "history_count": len(self.history),
        }

    @classmethod
    def load_model(cls, data: Dict) -> "EFAdjuster":
        """Deserialize model state."""
        adjuster = cls()
        if data.get("weights") is not None:
            adjuster.weights = np.array(data["weights"])
            adjuster.trained = data.get("trained", False)
        return adjuster
