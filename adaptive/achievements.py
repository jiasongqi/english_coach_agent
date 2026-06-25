"""AchievementManager — achievement tracking and unlocking.

Defines 8 achievements across 4 categories:
  Milestone:  first_conversation, ten_rounds_session
  Streak:     three_day_streak, seven_day_streak
  Collection: vocab_hunter_20, pattern_master_5
  Mastery:    all_scenes_complete, perfect_record_90

Each achievement has check logic and a badge display config.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional, Any

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MEMORY_PATH = os.path.join(_PROJECT_ROOT, "memory")


class AchievementCategory(str, Enum):
    MILESTONE = "milestone"    # 🏅 milestones
    STREAK = "streak"           # 🔥 streaks
    COLLECTION = "collection"   # 📚 collection
    MASTERY = "mastery"         # ⭐ mastery


@dataclass
class AchievementDef:
    """Stateless definition of an achievement."""
    achievement_id: str
    name_zh: str
    description_zh: str
    category: AchievementCategory
    icon: str  # emoji
    hint_zh: str  # hint when not yet unlocked


# ---- Achievement Definitions ----

ACHIEVEMENTS: Dict[str, AchievementDef] = {
    "first_conversation": AchievementDef(
        achievement_id="first_conversation",
        name_zh="初次开口",
        description_zh="完成你的第一轮对话",
        category=AchievementCategory.MILESTONE,
        icon="🎤",
        hint_zh="开始一次对话就能解锁！",
    ),
    "ten_rounds_session": AchievementDef(
        achievement_id="ten_rounds_session",
        name_zh="对话马拉松",
        description_zh="单次会话中完成 10 轮对话",
        category=AchievementCategory.MILESTONE,
        icon="🏃",
        hint_zh="在一次练习中坚持 10 轮对话",
    ),
    "three_day_streak": AchievementDef(
        achievement_id="three_day_streak",
        name_zh="三日坚持",
        description_zh="连续学习 3 天",
        category=AchievementCategory.STREAK,
        icon="🔥",
        hint_zh="连续 3 天打卡就能解锁",
    ),
    "seven_day_streak": AchievementDef(
        achievement_id="seven_day_streak",
        name_zh="一周之星",
        description_zh="连续学习 7 天",
        category=AchievementCategory.STREAK,
        icon="⭐",
        hint_zh="连续 7 天打卡就能解锁",
    ),
    "vocab_hunter_20": AchievementDef(
        achievement_id="vocab_hunter_20",
        name_zh="词汇猎人",
        description_zh="收集 20 个重点词汇到错题本",
        category=AchievementCategory.COLLECTION,
        icon="📖",
        hint_zh="在对话中标记 20 个不会的单词",
    ),
    "pattern_master_5": AchievementDef(
        achievement_id="pattern_master_5",
        name_zh="句型达人",
        description_zh="掌握 5 个地道句型",
        category=AchievementCategory.COLLECTION,
        icon="💬",
        hint_zh="让 5 个句型达到 70% 以上掌握度",
    ),
    "all_scenes_complete": AchievementDef(
        achievement_id="all_scenes_complete",
        name_zh="全场景通关",
        description_zh="完成所有场景的对话练习",
        category=AchievementCategory.MASTERY,
        icon="🏆",
        hint_zh="通关每一个场景",
    ),
    "perfect_record_90": AchievementDef(
        achievement_id="perfect_record_90",
        name_zh="完美表现",
        description_zh="获得 90 分以上的评分",
        category=AchievementCategory.MASTERY,
        icon="👑",
        hint_zh="在一次回答中获得 90 分以上的评分",
    ),
}


@dataclass
class AchievementState:
    """Mutable state for a single achievement."""
    unlocked: bool = False
    unlocked_at: Optional[str] = None  # ISO datetime
    progress: float = 0.0  # 0.0 ~ 1.0
    progress_detail: str = ""  # e.g. "3/7 days"


@dataclass
class AchievementData:
    """Persistent state for all achievements."""
    achievements: Dict[str, AchievementState] = field(default_factory=dict)
    total_unlocked: int = 0


class AchievementManager:
    """Manages achievement checking, unlocking, and persistence."""

    def __init__(self, base_path: str = _DEFAULT_MEMORY_PATH):
        self.base_path = base_path
        self.filepath = os.path.join(base_path, "achievements.json")
        self.data = self._load()

        # Ensure all defined achievements have state entries
        for ach_id in ACHIEVEMENTS:
            if ach_id not in self.data.achievements:
                self.data.achievements[ach_id] = AchievementState()

    # ---- public API ----

    def check_all(
        self,
        context: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Check all achievement conditions against current context.

        Args:
            context: snapshot of user state passed from orchestrator, containing:
                - session_rounds: int — rounds in current session
                - total_rounds: int — lifetime rounds
                - streak_days: int — current streak
                - notebook_word_count: int — words in mistake book
                - mastered_pattern_count: int — patterns >= 0.7 mastery
                - completed_scene_count: int — unique scenes completed
                - all_scene_count: int — total available scenes
                - last_eval_scores: dict — {grammar, vocab, fluency}

        Returns:
            List of newly unlocked achievement info dicts (may be empty).
        """
        newly_unlocked = []

        checks = [
            ("first_conversation", lambda c: c.get("total_rounds", 0) >= 1),
            ("ten_rounds_session", lambda c: c.get("session_rounds", 0) >= 10),
            ("three_day_streak", lambda c: c.get("streak_days", 0) >= 3),
            ("seven_day_streak", lambda c: c.get("streak_days", 0) >= 7),
            ("vocab_hunter_20", lambda c: c.get("notebook_word_count", 0) >= 20),
            ("pattern_master_5", lambda c: c.get("mastered_pattern_count", 0) >= 5),
            ("all_scenes_complete", self._check_all_scenes),
            ("perfect_record_90", self._check_perfect_90),
        ]

        for ach_id, condition in checks:
            state = self.data.achievements.get(ach_id)
            if state is None or state.unlocked:
                continue

            if condition(context):
                from datetime import datetime, timezone
                now = datetime.now(timezone.utc).isoformat()
                state.unlocked = True
                state.unlocked_at = now
                state.progress = 1.0
                self.data.total_unlocked += 1
                newly_unlocked.append(self._to_info(ach_id))

        if newly_unlocked:
            self._save()

        # Update progress for unlocked-but-not-complete achievements
        self._update_progress(context)

        return newly_unlocked

    def get_all(self) -> List[Dict[str, Any]]:
        """Return all achievements with status."""
        return [self._to_info(ach_id) for ach_id in ACHIEVEMENTS]

    def get_summary(self) -> Dict[str, Any]:
        """Return achievement summary for home screen."""
        total = len(ACHIEVEMENTS)
        return {
            "total": total,
            "unlocked": self.data.total_unlocked,
            "percentage": round(self.data.total_unlocked / total * 100) if total else 0,
        }

    # ---- internal ----

    def _check_all_scenes(self, context: Dict[str, Any]) -> bool:
        completed = context.get("completed_scene_count", 0)
        total = context.get("all_scene_count", 0)
        return completed >= total and total > 0

    def _check_perfect_90(self, context: Dict[str, Any]) -> bool:
        scores = context.get("last_eval_scores", {})
        avg = (
            scores.get("grammar", 0)
            + scores.get("vocab", 0)
            + scores.get("fluency", 0)
        ) / 3
        return avg >= 0.9

    def _update_progress(self, context: Dict[str, Any]) -> None:
        """Update progress bars for in-progress achievements."""
        progress_updates = {
            "three_day_streak": min(1.0, context.get("streak_days", 0) / 3),
            "seven_day_streak": min(1.0, context.get("streak_days", 0) / 7),
            "vocab_hunter_20": min(1.0, context.get("notebook_word_count", 0) / 20),
            "ten_rounds_session": min(1.0, context.get("session_rounds", 0) / 10),
            "pattern_master_5": min(1.0, context.get("mastered_pattern_count", 0) / 5),
        }

        # Progress detail strings
        detail_map = {
            "three_day_streak": lambda c: f"{min(c.get('streak_days',0),3)}/3 days",
            "seven_day_streak": lambda c: f"{min(c.get('streak_days',0),7)}/7 days",
            "vocab_hunter_20": lambda c: f"{min(c.get('notebook_word_count',0),20)}/20 words",
            "ten_rounds_session": lambda c: f"{min(c.get('session_rounds',0),10)}/10 rounds",
            "pattern_master_5": lambda c: f"{min(c.get('mastered_pattern_count',0),5)}/5 patterns",
        }

        for ach_id, progress in progress_updates.items():
            state = self.data.achievements.get(ach_id)
            if state and not state.unlocked:
                state.progress = progress
                state.progress_detail = detail_map.get(ach_id, lambda c: "")(context)

    def _to_info(self, ach_id: str) -> Dict[str, Any]:
        """Build achievement info dict for API response."""
        definition = ACHIEVEMENTS.get(ach_id)
        state = self.data.achievements.get(ach_id, AchievementState())
        return {
            "achievementId": ach_id,
            "nameZh": definition.name_zh if definition else ach_id,
            "descriptionZh": definition.description_zh if definition else "",
            "category": definition.category.value if definition else "",
            "icon": definition.icon if definition else "🏅",
            "hintZh": definition.hint_zh if definition else "",
            "unlocked": state.unlocked,
            "unlockedAt": state.unlocked_at,
            "progress": state.progress,
            "progressDetail": state.progress_detail,
        }

    def _load(self) -> AchievementData:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                states = {}
                for ach_id, state_raw in raw.get("achievements", {}).items():
                    states[ach_id] = AchievementState(
                        unlocked=state_raw.get("unlocked", False),
                        unlocked_at=state_raw.get("unlocked_at"),
                        progress=state_raw.get("progress", 0.0),
                        progress_detail=state_raw.get("progress_detail", ""),
                    )
                return AchievementData(
                    achievements=states,
                    total_unlocked=raw.get("total_unlocked", 0),
                )
            except (json.JSONDecodeError, KeyError, TypeError):
                return AchievementData()
        return AchievementData()

    def _save(self) -> None:
        os.makedirs(self.base_path, exist_ok=True)
        payload = {
            "achievements": {
                ach_id: {
                    "unlocked": state.unlocked,
                    "unlocked_at": state.unlocked_at,
                    "progress": state.progress,
                    "progress_detail": state.progress_detail,
                }
                for ach_id, state in self.data.achievements.items()
            },
            "total_unlocked": self.data.total_unlocked,
        }
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
