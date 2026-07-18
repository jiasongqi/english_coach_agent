"""XP API routes — experience points, level, and daily stats."""

import os
import sys

from fastapi import APIRouter, Depends

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from adaptive.xp import XPManager
from api.dependencies import get_memory_path

router = APIRouter(prefix="/api/xp", tags=["xp"])


@router.get("")
def get_xp(memory_dir: str = Depends(get_memory_path)):
    """Return XP info matching frontend XpInfo type."""
    mgr = XPManager(base_path=memory_dir)
    info = mgr.get_level_info()
    today = mgr.get_today_xp()
    level = info["current_level"]
    return {
        "totalXp": info["total_xp"],
        "level": level,
        "levelTitle": _level_title(level),
        "progressPct": round(info["level_progress"] * 100, 1),
        "todayXp": today,
        "xpToNextLevel": info["xp_to_next_level"],
    }


@router.get("/history")
def get_xp_history(limit: int = 10, memory_dir: str = Depends(get_memory_path)):
    """Return recent XP history as array matching XpHistoryItem[]."""
    mgr = XPManager(base_path=memory_dir)
    records = mgr.get_recent_history(limit)
    return [
        {
            "date": r["timestamp"][:10],
            "xp": r["amount"],
            "action": r["action"],
            "scene": r.get("context", ""),
        }
        for r in records
    ]


def _level_title(level: int) -> str:
    titles = {
        1: "Beginner",
        2: "Learner",
        3: "Explorer",
        4: "Practitioner",
        5: "Speaker",
        6: "Communicator",
        7: "Fluent",
        8: "Expert",
        9: "Master",
        10: "Legend",
    }
    return titles.get(level, f"Lv.{level}")
