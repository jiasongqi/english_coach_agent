"""Streak API routes — learning continuity tracking."""

import os
import sys
from fastapi import APIRouter

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from adaptive.streak import StreakManager

router = APIRouter(prefix="/api/streak", tags=["streak"])

MEMORY_DIR = os.path.join(PROJECT_ROOT, "memory")


@router.get("")
def get_streak():
    """Get current streak data."""
    mgr = StreakManager(base_path=MEMORY_DIR)
    return mgr.get_streak_info()


@router.post("/checkin")
def manual_checkin():
    """Manual streak checkin (backup — normally triggered by task completion)."""
    mgr = StreakManager(base_path=MEMORY_DIR)
    new_milestones = mgr.checkin()
    return {
        "streak": mgr.get_streak_info(),
        "newMilestones": new_milestones,
    }
