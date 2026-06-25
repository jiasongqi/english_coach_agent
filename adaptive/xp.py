"""XPManager — experience points, level progression, and daily streak tracking.

Integrates with orchestrator to grant XP for actions:
  - message reply:     +5  XP
  - add to notebook:   +10 XP
  - master a word:     +15 XP
  - complete a scene:  +50 XP
  - daily checkin:     +20 XP

Level formula: level = floor(sqrt(total_xp / 100)) + 1
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MEMORY_PATH = os.path.join(_PROJECT_ROOT, "memory")


class XPAction(str, Enum):
    """Actions that grant XP."""
    MESSAGE = "message"            # +5   — replied to coach
    NOTEBOOK_ADD = "notebook_add"  # +10  — added word to mistake book
    WORD_MASTERED = "word_mastered"  # +15 — marked word as mastered
    SCENE_COMPLETE = "scene_complete"  # +50 — finished a scene
    DAILY_CHECKIN = "daily_checkin"    # +20 — logged in / completed first task


# XP rewards for each action
XP_REWARDS: dict[XPAction, int] = {
    XPAction.MESSAGE: 5,
    XPAction.NOTEBOOK_ADD: 10,
    XPAction.WORD_MASTERED: 15,
    XPAction.SCENE_COMPLETE: 50,
    XPAction.DAILY_CHECKIN: 20,
}


@dataclass
class XPRecord:
    """A single XP grant record."""
    action: str
    amount: int
    context: str  # e.g. scene_id, word, sentence snippet
    timestamp: str  # ISO format


@dataclass
class XPData:
    """Persistent XP state."""
    total_xp: int = 0
    current_level: int = 1
    level_progress: float = 0.0  # 0.0 ~ 1.0 within current level
    xp_to_next_level: int = 100
    recent_history: List[dict] = field(default_factory=list)
    daily_xp: dict = field(default_factory=dict)  # {"2026-06-25": 35}


class XPManager:
    """Manages XP accumulation and level progression."""

    # Maximum number of recent history entries to keep
    MAX_HISTORY = 50
    # Maximum number of days to keep daily XP records
    MAX_DAILY_DAYS = 90

    def __init__(self, base_path: str = _DEFAULT_MEMORY_PATH):
        self.base_path = base_path
        self.filepath = os.path.join(base_path, "xp.json")
        self.data = self._load()

    # ---- public API ----

    def grant(self, action: XPAction, context: str = "", timestamp: str = "") -> XPRecord:
        """Grant XP for an action and persist. Returns the XP record.

        Args:
            action: what the user did
            context: e.g. scene_id, word, or sentence snippet
            timestamp: ISO datetime string; auto-generated if empty

        Returns:
            XPRecord with action, amount, and new level info.
        """
        from datetime import datetime, timezone

        amount = XP_REWARDS.get(action, 0)
        if not timestamp:
            timestamp = datetime.now(timezone.utc).isoformat()

        self.data.total_xp += amount

        # Update daily XP
        day_key = timestamp[:10]  # "YYYY-MM-DD"
        self.data.daily_xp[day_key] = self.data.daily_xp.get(day_key, 0) + amount

        # Recalculate level
        self._recalc_level()

        # Record history
        record = {
            "action": action.value,
            "amount": amount,
            "context": context,
            "timestamp": timestamp,
        }
        self.data.recent_history.append(record)
        if len(self.data.recent_history) > self.MAX_HISTORY:
            self.data.recent_history = self.data.recent_history[-self.MAX_HISTORY:]

        # Prune old daily records
        if len(self.data.daily_xp) > self.MAX_DAILY_DAYS:
            sorted_days = sorted(self.data.daily_xp.keys())
            for old_day in sorted_days[:-self.MAX_DAILY_DAYS]:
                del self.data.daily_xp[old_day]

        self._save()
        return XPRecord(action=action.value, amount=amount, context=context, timestamp=timestamp)

    def get_level_info(self) -> dict:
        """Return current level, progress, XP summary for API."""
        return {
            "total_xp": self.data.total_xp,
            "current_level": self.data.current_level,
            "level_progress": round(self.data.level_progress, 3),
            "xp_to_next_level": self.data.xp_to_next_level,
            "xp_in_current_level": self.data.total_xp - self._base_xp_for_level(self.data.current_level),
        }

    def get_today_xp(self) -> int:
        """Return XP earned today."""
        from datetime import date
        today_str = date.today().isoformat()
        return self.data.daily_xp.get(today_str, 0)

    def get_recent_history(self, limit: int = 10) -> List[dict]:
        """Return most recent XP records."""
        return self.data.recent_history[-limit:]

    def get_daily_xp_series(self, days: int = 7) -> List[dict]:
        """Return XP per day for the last N days for charting."""
        from datetime import date, timedelta
        today = date.today()
        series = []
        for i in range(days - 1, -1, -1):
            day = today - timedelta(days=i)
            day_str = day.isoformat()
            series.append({
                "date": day_str,
                "xp": self.data.daily_xp.get(day_str, 0),
            })
        return series

    # ---- internal ----

    @staticmethod
    def _base_xp_for_level(level: int) -> int:
        """Total XP required to reach the START of a given level.

        Level 1:    0 XP
        Level 2:  100 XP
        Level 3:  400 XP
        Level 4:  900 XP
        Level 5: 1600 XP
        ...
        """
        if level <= 1:
            return 0
        return (level - 1) ** 2 * 100

    @staticmethod
    def _xp_for_next_level(level: int) -> int:
        """XP needed to go from current level to next level."""
        return level ** 2 * 100 - (level - 1) ** 2 * 100

    @staticmethod
    def _level_from_xp(total_xp: int) -> int:
        """level = floor(sqrt(total_xp / 100)) + 1"""
        if total_xp <= 0:
            return 1
        return int(math.sqrt(total_xp / 100)) + 1

    def _recalc_level(self) -> None:
        """Recalculate level and progress from current total_xp."""
        self.data.current_level = self._level_from_xp(self.data.total_xp)
        base = self._base_xp_for_level(self.data.current_level)
        needed = self._xp_for_next_level(self.data.current_level)
        earned_in_level = self.data.total_xp - base
        self.data.level_progress = min(1.0, earned_in_level / needed) if needed else 1.0
        self.data.xp_to_next_level = max(0, needed - earned_in_level)

    def _load(self) -> XPData:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                return XPData(
                    total_xp=raw.get("total_xp", 0),
                    current_level=raw.get("current_level", 1),
                    level_progress=raw.get("level_progress", 0.0),
                    xp_to_next_level=raw.get("xp_to_next_level", 100),
                    recent_history=raw.get("recent_history", []),
                    daily_xp=raw.get("daily_xp", {}),
                )
            except (json.JSONDecodeError, KeyError, TypeError):
                return XPData()
        return XPData()

    def _save(self) -> None:
        os.makedirs(self.base_path, exist_ok=True)
        payload = {
            "total_xp": self.data.total_xp,
            "current_level": self.data.current_level,
            "level_progress": round(self.data.level_progress, 3),
            "xp_to_next_level": self.data.xp_to_next_level,
            "recent_history": self.data.recent_history,
            "daily_xp": self.data.daily_xp,
        }
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
