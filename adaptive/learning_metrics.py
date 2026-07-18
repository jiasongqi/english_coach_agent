"""
Learning Metrics — tracks learning progress and effectiveness.

Based on Hello-Agents performance monitoring:
- Per-session metrics
- Error type distribution
- Learning velocity tracking
- Effectiveness scoring
"""

import json
import os
import time
from dataclasses import dataclass, asdict, field
from typing import Optional

from tools.file_lock import safe_write_json


@dataclass
class SessionMetrics:
    """Metrics for a single learning session."""
    session_id: str
    start_time: float
    end_time: float = 0
    total_rounds: int = 0
    correct_rounds: int = 0
    error_count: int = 0
    error_types: dict = field(default_factory=dict)  # type -> count
    new_words_learned: int = 0
    patterns_practiced: int = 0
    avg_response_time: float = 0
    level_changes: list = field(default_factory=list)


@dataclass
class LearningVelocity:
    """Tracks learning speed over time."""
    words_per_session: float = 0
    patterns_per_session: float = 0
    accuracy_trend: list = field(default_factory=list)  # last 10 sessions
    improvement_rate: float = 0  # -1 to 1


class LearningMetrics:
    """Tracks and analyzes learning progress."""

    HISTORY_SIZE = 50

    def __init__(self, base_path: str = "./memory"):
        self.base_path = base_path
        self.sessions: list[SessionMetrics] = []
        self.current_session: Optional[SessionMetrics] = None
        self._load()

    def _load(self):
        """Load metrics from file."""
        path = os.path.join(self.base_path, "learning_metrics.json")
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.sessions = [SessionMetrics(**s) for s in data.get("sessions", [])]
            except Exception:
                self.sessions = []

    def _save(self):
        """Save metrics to file."""
        path = os.path.join(self.base_path, "learning_metrics.json")
        safe_write_json(
            path,
            {"sessions": [asdict(s) for s in self.sessions[-self.HISTORY_SIZE:]]},
            indent=2,
        )

    def start_session(self, session_id: str):
        """Start tracking a new session."""
        self.current_session = SessionMetrics(
            session_id=session_id,
            start_time=time.time()
        )

    def record_round(
        self,
        correct: bool,
        error_type: Optional[str] = None,
        response_time: float = 0
    ):
        """Record a single practice round."""
        if not self.current_session:
            return

        self.current_session.total_rounds += 1
        if correct:
            self.current_session.correct_rounds += 1
        else:
            self.current_session.error_count += 1
            if error_type:
                self.current_session.error_types[error_type] = (
                    self.current_session.error_types.get(error_type, 0) + 1
                )

        # Update average response time
        n = self.current_session.total_rounds
        old_avg = self.current_session.avg_response_time
        self.current_session.avg_response_time = (
            (old_avg * (n - 1) + response_time) / n
        )

    def record_learning(self, new_words: int = 0, new_patterns: int = 0):
        """Record learning progress."""
        if not self.current_session:
            return
        self.current_session.new_words_learned += new_words
        self.current_session.patterns_practiced += new_patterns

    def end_session(self) -> Optional[SessionMetrics]:
        """End current session and save metrics."""
        if not self.current_session:
            return None

        self.current_session.end_time = time.time()
        self.sessions.append(self.current_session)

        # Trim history
        if len(self.sessions) > self.HISTORY_SIZE:
            self.sessions = self.sessions[-self.HISTORY_SIZE:]

        self._save()

        completed = self.current_session
        self.current_session = None
        return completed

    def get_velocity(self) -> LearningVelocity:
        """Calculate learning velocity from recent sessions."""
        if not self.sessions:
            return LearningVelocity()

        recent = self.sessions[-10:]

        # Words per session
        total_words = sum(s.new_words_learned for s in recent)
        words_per_session = total_words / len(recent)

        # Patterns per session
        total_patterns = sum(s.patterns_practiced for s in recent)
        patterns_per_session = total_patterns / len(recent)

        # Accuracy trend
        accuracy_trend = []
        for s in recent:
            if s.total_rounds > 0:
                accuracy = s.correct_rounds / s.total_rounds
                accuracy_trend.append(round(accuracy, 2))

        # Improvement rate (comparing first half to second half)
        improvement_rate = 0
        if len(accuracy_trend) >= 4:
            mid = len(accuracy_trend) // 2
            first_half_avg = sum(accuracy_trend[:mid]) / mid
            second_half_avg = sum(accuracy_trend[mid:]) / (len(accuracy_trend) - mid)
            improvement_rate = round(second_half_avg - first_half_avg, 2)

        return LearningVelocity(
            words_per_session=round(words_per_session, 1),
            patterns_per_session=round(patterns_per_session, 1),
            accuracy_trend=accuracy_trend,
            improvement_rate=improvement_rate
        )

    def get_error_distribution(self) -> dict:
        """Get error type distribution across all sessions."""
        distribution = {}
        for session in self.sessions:
            for error_type, count in session.error_types.items():
                distribution[error_type] = distribution.get(error_type, 0) + count
        return distribution

    def get_effectiveness_score(self) -> float:
        """Calculate overall learning effectiveness (0-100)."""
        if not self.sessions:
            return 0

        recent = self.sessions[-5:]
        if not recent:
            return 0

        # Factors:
        # 1. Accuracy (40%)
        avg_accuracy = sum(
            s.correct_rounds / max(1, s.total_rounds) for s in recent
        ) / len(recent)

        # 2. Learning velocity (30%)
        velocity = self.get_velocity()
        velocity_score = min(1.0, (velocity.words_per_session + velocity.patterns_per_session) / 10)

        # 3. Consistency (20%)
        consistency = 1.0 if len(self.sessions) >= 3 else len(self.sessions) / 3

        # 4. Improvement trend (10%)
        improvement_score = max(0, min(1, (velocity.improvement_rate + 1) / 2))

        effectiveness = (
            avg_accuracy * 40 +
            velocity_score * 30 +
            consistency * 20 +
            improvement_score * 10
        )

        return round(effectiveness, 1)

    def get_summary(self) -> dict:
        """Get comprehensive metrics summary."""
        velocity = self.get_velocity()
        error_dist = self.get_error_distribution()

        return {
            "total_sessions": len(self.sessions),
            "effectiveness_score": self.get_effectiveness_score(),
            "velocity": {
                "words_per_session": velocity.words_per_session,
                "patterns_per_session": velocity.patterns_per_session,
                "improvement_rate": velocity.improvement_rate,
            },
            "accuracy_trend": velocity.accuracy_trend,
            "error_distribution": error_dist,
            "recent_sessions": [
                {
                    "session_id": s.session_id,
                    "rounds": s.total_rounds,
                    "accuracy": round(s.correct_rounds / max(1, s.total_rounds), 2),
                    "new_words": s.new_words_learned,
                }
                for s in self.sessions[-5:]
            ]
        }
