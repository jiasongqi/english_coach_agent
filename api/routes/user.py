"""User API routes — basic info and memory."""

import os
import json
from fastapi import APIRouter

router = APIRouter(prefix="/api/user", tags=["user"])

MEMORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "memory")


def _load_json(filename: str) -> dict:
    path = os.path.join(MEMORY_DIR, filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


@router.get("")
@router.get("/profile")
def get_user():
    """Return UserBasic info."""
    profile = _load_json("profile.json")
    return {
        "userId": profile.get("user_id", "default"),
        "currentLevel": profile.get("current_level", "L1"),
        "streakDays": profile.get("streak_days", 0),
        "totalPracticeMinutes": profile.get("total_practice_minutes", 0),
    }


@router.get("/memory")
def get_user_memory():
    """Return UserMemory — vocabulary/grammar categorization."""
    mastery = _load_json("mastery.json")
    mistakes = _load_json("mistake.json")
    profile = _load_json("profile.json")

    vocab_raw = mastery.get("vocabulary", {})
    patterns_raw = mastery.get("patterns", {})

    def classify(score):
        if score >= 0.7:
            return "mastered"
        elif score >= 0.3:
            return "learning"
        return "weak"

    mastered = [w for w, s in vocab_raw.items() if classify(s) == "mastered"]
    learning = [w for w, s in vocab_raw.items() if classify(s) == "learning"]
    weak = [w for w, s in vocab_raw.items() if classify(s) == "weak"]

    mastered_patterns = [p for p, s in patterns_raw.items() if s >= 0.7]
    learning_patterns = [p for p, s in patterns_raw.items() if s < 0.7]

    error_counts = mistakes.get("error_type_counts", {})
    common_errors = sorted(error_counts, key=error_counts.get, reverse=True)[:5]

    return {
        "vocabulary": {
            "mastered": mastered,
            "learning": learning,
            "weak": weak,
        },
        "grammar": {
            "masteredPatterns": mastered_patterns,
            "learningPatterns": learning_patterns,
            "commonErrors": common_errors,
        },
        "phonetics": {"weakPhonemes": []},
        "sceneProgress": profile.get("scene_progress", {}),
        "recentErrors": profile.get("recent_errors", []),
    }
