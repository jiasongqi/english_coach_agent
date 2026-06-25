"""SessionSummaryGenerator — produces end-of-session feedback in Chinese."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Improvement:
    """A single item that improved during the session."""

    item: str
    label: str  # human-readable, e.g. "pizza", "I'd like"
    before: float
    after: float


@dataclass
class SessionSummary:
    """Structured summary shown to the user after a practice session."""

    session_id: str
    duration_seconds: int
    new_words_learned: List[str]
    patterns_practiced: List[str]
    improvements: List[Improvement]
    encouragement_zh: str
    shareable_sentence: Optional[str]  # "今天学会的句子"
    streak_days: int
    new_milestones: List[int]


# --- Encouragement templates (no LLM needed) ---

_ENCOURAGEMENTS = [
    "今天又进步了一点点，继续加油！💪",
    "每天练习一点，英语就会越来越好！✨",
    "你今天表现很棒，明天见！🌟",
    "坚持就是胜利，你做到了！🎉",
    "又学了新东西，你的词汇量在增长！📈",
    "一步一步来，你的进步肉眼可见！👏",
    "今天的努力会变成明天的自信！🔥",
    "学英语的路上，你从不孤单！🤝",
    "比昨天的自己多会了一点，这就够了！😊",
    "你已经比大多数人更努力了！⭐",
]

_STREAK_ENCOURAGEMENTS = {
    3: "连续3天学习，你开始养成好习惯了！🌱",
    7: "一周不间断！你太棒了！🏅",
    14: "两周坚持，你的毅力令人佩服！💎",
    30: "一个月！你已经是英语学习达人了！🏆",
}


class SessionSummaryGenerator:
    """Generates end-of-session summaries by comparing mastery snapshots."""

    def generate(
        self,
        session_id: str,
        duration_seconds: int,
        mastery_before: Dict[str, float],
        mastery_after: Dict[str, float],
        learning_events: List[dict],
        streak_days: int = 0,
        new_milestones: Optional[List[int]] = None,
    ) -> SessionSummary:
        """
        Generate a session summary.

        Args:
            session_id: Unique session identifier.
            duration_seconds: How long the session lasted.
            mastery_before: Mastery snapshot at session start.
            mastery_after: Mastery snapshot at session end.
            learning_events: List of learning events from this session.
            streak_days: Current streak count (post-checkin).
            new_milestones: Any new milestones achieved this session.
        """
        if new_milestones is None:
            new_milestones = []

        # Find improvements (items that gained mastery)
        improvements = []
        for item_id, after_score in mastery_after.items():
            before_score = mastery_before.get(item_id, 0.5)
            if after_score > before_score:
                label = self._extract_label(item_id)
                improvements.append(
                    Improvement(
                        item=item_id,
                        label=label,
                        before=round(before_score, 2),
                        after=round(after_score, 2),
                    )
                )

        # Extract new words and patterns from events
        new_words = set()
        patterns_practiced = set()
        shareable_sentence = None

        for event in learning_events:
            words = event.get("words", [])
            new_words.update(words)

            pattern = event.get("pattern")
            if pattern:
                patterns_practiced.add(pattern)

        # Generate shareable sentence from the best pattern + word combination
        if patterns_practiced and new_words:
            pattern = list(patterns_practiced)[0]
            word = list(new_words)[0]
            shareable_sentence = self._build_shareable(pattern, word)
        elif patterns_practiced:
            shareable_sentence = list(patterns_practiced)[0]

        # Pick encouragement
        encouragement = self._pick_encouragement(streak_days, new_milestones)

        return SessionSummary(
            session_id=session_id,
            duration_seconds=duration_seconds,
            new_words_learned=sorted(new_words),
            patterns_practiced=sorted(patterns_practiced),
            improvements=improvements,
            encouragement_zh=encouragement,
            shareable_sentence=shareable_sentence,
            streak_days=streak_days,
            new_milestones=new_milestones,
        )

    def _extract_label(self, item_id: str) -> str:
        """Extract human-readable label from item_id like 'vocab:pizza' → 'pizza'."""
        if ":" in item_id:
            return item_id.split(":", 1)[1]
        return item_id

    def _build_shareable(self, pattern: str, word: str) -> str:
        """Build a complete sentence from a pattern template and a word."""
        # Common pattern expansions
        if "I'd like" in pattern:
            return f"I'd like a {word}, please."
        elif "My name is" in pattern:
            return f"My name is ___."
        elif "Can I" in pattern:
            return f"Can I have a {word}?"
        elif "I want" in pattern:
            return f"I want a {word}."
        else:
            return f"{pattern} {word}"

    def _pick_encouragement(
        self, streak_days: int, new_milestones: List[int]
    ) -> str:
        """Pick an appropriate encouragement message."""
        # If a milestone was just achieved, use milestone-specific message
        for milestone in sorted(new_milestones, reverse=True):
            if milestone in _STREAK_ENCOURAGEMENTS:
                return _STREAK_ENCOURAGEMENTS[milestone]

        # Otherwise pick a random general encouragement
        return random.choice(_ENCOURAGEMENTS)

    def to_dict(self, summary: SessionSummary) -> dict:
        """Serialize summary for API response."""
        return {
            "session_id": summary.session_id,
            "duration_seconds": summary.duration_seconds,
            "new_words_learned": summary.new_words_learned,
            "patterns_practiced": summary.patterns_practiced,
            "improvements": [
                {
                    "item": imp.item,
                    "label": imp.label,
                    "before": imp.before,
                    "after": imp.after,
                }
                for imp in summary.improvements
            ],
            "encouragement_zh": summary.encouragement_zh,
            "shareable_sentence": summary.shareable_sentence,
            "streak_days": summary.streak_days,
            "new_milestones": summary.new_milestones,
        }
