"""
Coaching Paradigm Selector — selects optimal coaching strategy based on learner level.

Based on Hello-Agents Paradigm Selection:
- Beginner (L1): Structured guidance with choices
- Intermediate (L2): Guided practice with feedback
- Advanced (L3): Free practice with minimal intervention
- Expert (L4): Autonomous practice with reflection
"""

from enum import Enum
from typing import Optional


class CoachingParadigm(Enum):
    """Coaching paradigms for different learner levels."""
    GUIDED = "guided"           # L1: Heavy guidance, A/B/C choices
    SCAFFOLDED = "scaffolded"   # L2: Structured practice with hints
    FACILITATED = "facilitated" # L3: Free practice with feedback
    AUTONOMOUS = "autonomous"   # L4: Self-directed with reflection


class ParadigmSelector:
    """Selects optimal coaching paradigm based on learner characteristics."""

    # Level to paradigm mapping
    LEVEL_PARADIGMS = {
        "L1": CoachingParadigm.GUIDED,
        "L2": CoachingParadigm.SCAFFOLDED,
        "L3": CoachingParadigm.FACILITATED,
        "L4": CoachingParadigm.AUTONOMOUS,
    }

    # Paradigm configurations
    PARADIGM_CONFIG = {
        CoachingParadigm.GUIDED: {
            "show_choices": True,
            "feedback_detail": "high",
            "error_tolerance": "low",
            "hint_frequency": "always",
            "encouragement": "frequent",
            "max_retries": 3,
        },
        CoachingParadigm.SCAFFOLDED: {
            "show_choices": False,
            "feedback_detail": "medium",
            "error_tolerance": "medium",
            "hint_frequency": "on_error",
            "encouragement": "moderate",
            "max_retries": 2,
        },
        CoachingParadigm.FACILITATED: {
            "show_choices": False,
            "feedback_detail": "concise",
            "error_tolerance": "high",
            "hint_frequency": "rare",
            "encouragement": "occasional",
            "max_retries": 1,
        },
        CoachingParadigm.AUTONOMOUS: {
            "show_choices": False,
            "feedback_detail": "minimal",
            "error_tolerance": "very_high",
            "hint_frequency": "never",
            "encouragement": "achievement_based",
            "max_retries": 0,
        },
    }

    def select(
        self,
        level: str,
        consecutive_fail: int = 0,
        mastery_score: float = 0,
        error_streak: int = 0
    ) -> CoachingParadigm:
        """Select paradigm based on learner state."""
        # Base paradigm from level
        paradigm = self.LEVEL_PARADIGMS.get(level, CoachingParadigm.GUIDED)

        # Adjust based on performance
        if consecutive_fail >= 3 or error_streak >= 5:
            # Struggling: downgrade to more guided
            paradigm = self._downgrade(paradigm)
        elif mastery_score > 0.8 and consecutive_fail == 0:
            # Excelling: upgrade to more autonomous
            paradigm = self._upgrade(paradigm)

        return paradigm

    def _downgrade(self, paradigm: CoachingParadigm) -> CoachingParadigm:
        """Downgrade to more guided paradigm."""
        order = [
            CoachingParadigm.AUTONOMOUS,
            CoachingParadigm.FACILITATED,
            CoachingParadigm.SCAFFOLDED,
            CoachingParadigm.GUIDED,
        ]
        idx = order.index(paradigm)
        return order[min(idx + 1, len(order) - 1)]

    def _upgrade(self, paradigm: CoachingParadigm) -> CoachingParadigm:
        """Upgrade to more autonomous paradigm."""
        order = [
            CoachingParadigm.GUIDED,
            CoachingParadigm.SCAFFOLDED,
            CoachingParadigm.FACILITATED,
            CoachingParadigm.AUTONOMOUS,
        ]
        idx = order.index(paradigm)
        return order[min(idx + 1, len(order) - 1)]

    def get_config(self, paradigm: CoachingParadigm) -> dict:
        """Get configuration for a paradigm."""
        return self.PARADIGM_CONFIG.get(paradigm, self.PARADIGM_CONFIG[CoachingParadigm.GUIDED])

    def get_prompt_instructions(self, paradigm: CoachingParadigm) -> str:
        """Get prompt instructions for the selected paradigm."""
        config = self.get_config(paradigm)

        instructions = []

        if config["show_choices"]:
            instructions.append("提供 A/B/C 选项供学员选择。")

        if config["feedback_detail"] == "high":
            instructions.append("提供详细的反馈，包括正确/错误原因分析。")
        elif config["feedback_detail"] == "medium":
            instructions.append("提供简洁的反馈，指出关键改进点。")
        elif config["feedback_detail"] == "concise":
            instructions.append("仅在错误时提供简短反馈。")

        if config["hint_frequency"] == "always":
            instructions.append("每轮都提供提示和例句。")
        elif config["hint_frequency"] == "on_error":
            instructions.append("仅在学员犯错时提供提示。")

        if config["encouragement"] == "frequent":
            instructions.append("频繁给予鼓励和表扬。")
        elif config["encouragement"] == "moderate":
            instructions.append("在学员取得进步时给予鼓励。")

        return " ".join(instructions)
