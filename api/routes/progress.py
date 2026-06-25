"""Progress API routes — learning stats and mastery data."""

import os
import sys
import json
from fastapi import APIRouter

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

router = APIRouter(prefix="/api/progress", tags=["progress"])

MEMORY_DIR = os.path.join(PROJECT_ROOT, "memory")

from adaptive.xp import XPManager


def _load_json(filename: str) -> dict:
    path = os.path.join(MEMORY_DIR, filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _classify_mastery(score: float) -> str:
    if score >= 0.7:
        return "mastered"
    elif score >= 0.3:
        return "learning"
    return "weak"


@router.get("")
def get_progress():
    """Return ProgressData matching frontend types."""
    mastery = _load_json("mastery.json")
    mistakes = _load_json("mistake.json")
    profile = _load_json("profile.json")

    # Flatten vocabulary mastery
    vocab_raw = mastery.get("vocabulary", {})
    patterns_raw = mastery.get("patterns", {})

    vocab_items = []
    mastered_count = learning_count = weak_count = 0
    for word, score in vocab_raw.items():
        status = _classify_mastery(score)
        if status == "mastered":
            mastered_count += 1
        elif status == "learning":
            learning_count += 1
        else:
            weak_count += 1
        vocab_items.append({"word": word, "mastery": round(score, 2), "status": status})

    # Sort: weak first, then learning, then mastered
    order = {"weak": 0, "learning": 1, "mastered": 2}
    vocab_items.sort(key=lambda x: order.get(x["status"], 0))

    pattern_items = [
        {"pattern": p, "mastery": round(s, 2)}
        for p, s in patterns_raw.items()
    ]

    error_counts = mistakes.get("error_type_counts", {})
    error_dist = [{"tag": tag, "count": cnt} for tag, cnt in error_counts.items()]
    error_dist.sort(key=lambda x: x["count"], reverse=True)

    # Overall mastery = average of all vocab + pattern scores
    all_scores = list(vocab_raw.values()) + list(patterns_raw.values())
    overall = round(sum(all_scores) / len(all_scores), 2) if all_scores else 0.0

    return {
        "streakDays": profile.get("streak_days", 0),
        "totalPracticeMinutes": profile.get("total_practice_minutes", 0),
        "overallMastery": overall,
        "vocabMastered": mastered_count,
        "vocabLearning": learning_count,
        "vocabWeak": weak_count,
        "grammarPatterns": pattern_items,
        "errorDistribution": error_dist,
        "vocabulary": vocab_items,
        "xp": XPManager(base_path=MEMORY_DIR).get_level_info(),
    }
