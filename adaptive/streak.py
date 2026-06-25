"""StreakManager — tracks learning continuity and milestones."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MEMORY_PATH = os.path.join(_PROJECT_ROOT, "memory")


@dataclass
class StreakData:
    """Persistent streak state for a user."""

    current_streak: int = 0
    longest_streak: int = 0
    last_checkin_date: Optional[str] = None  # ISO format "YYYY-MM-DD"
    total_days_learned: int = 0
    milestones_achieved: List[int] = field(default_factory=list)


class StreakManager:
    """Manages daily streak logic: checkin, reset, milestones."""

    MILESTONES = [3, 7, 14, 30, 60, 100, 200, 365]

    def __init__(self, base_path: str = _DEFAULT_MEMORY_PATH):
        self.base_path = base_path
        self.filepath = os.path.join(base_path, "streak.json")
        self.data = self._load()

    def _load(self) -> StreakData:
        """Load streak data from JSON file."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                return StreakData(
                    current_streak=raw.get("current_streak", 0),
                    longest_streak=raw.get("longest_streak", 0),
                    last_checkin_date=raw.get("last_checkin_date"),
                    total_days_learned=raw.get("total_days_learned", 0),
                    milestones_achieved=raw.get("milestones_achieved", []),
                )
            except (json.JSONDecodeError, KeyError, TypeError):
                return StreakData()
        return StreakData()

    def _save(self) -> None:
        """Persist streak data to JSON file."""
        os.makedirs(self.base_path, exist_ok=True)
        payload = {
            "current_streak": self.data.current_streak,
            "longest_streak": self.data.longest_streak,
            "last_checkin_date": self.data.last_checkin_date,
            "total_days_learned": self.data.total_days_learned,
            "milestones_achieved": self.data.milestones_achieved,
        }
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

    def checkin(self, today: Optional[date] = None) -> List[int]:
        """
        Record a daily checkin.

        Rules:
        - Already checked in today → no-op, return []
        - Last checkin was yesterday → streak +1
        - Last checkin was >1 day ago → streak resets to 1

        Returns:
            List of newly achieved milestones (may be empty).
        """
        if today is None:
            today = date.today()

        today_str = today.isoformat()

        # Already checked in today
        if self.data.last_checkin_date == today_str:
            return []

        # Determine streak behavior
        if self.data.last_checkin_date is None:
            # First ever checkin
            self.data.current_streak = 1
        else:
            last_date = date.fromisoformat(self.data.last_checkin_date)
            gap = (today - last_date).days

            if gap == 1:
                # Consecutive day
                self.data.current_streak += 1
            elif gap == 0:
                # Same day (shouldn't reach here due to guard above)
                return []
            else:
                # Streak broken
                self.data.current_streak = 1

        # Update records
        self.data.last_checkin_date = today_str
        self.data.total_days_learned += 1

        if self.data.current_streak > self.data.longest_streak:
            self.data.longest_streak = self.data.current_streak

        # Check milestones
        new_milestones = []
        for milestone in self.MILESTONES:
            if (
                self.data.current_streak >= milestone
                and milestone not in self.data.milestones_achieved
            ):
                self.data.milestones_achieved.append(milestone)
                new_milestones.append(milestone)

        self._save()
        return new_milestones

    def get_streak_info(self) -> dict:
        """Return streak data as a dict for API responses."""
        return {
            "current_streak": self.data.current_streak,
            "longest_streak": self.data.longest_streak,
            "last_checkin_date": self.data.last_checkin_date,
            "total_days_learned": self.data.total_days_learned,
            "milestones_achieved": self.data.milestones_achieved,
        }
