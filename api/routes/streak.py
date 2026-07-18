"""Streak API routes — learning continuity tracking."""

import os
import sys

from fastapi import APIRouter, Depends

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from adaptive.streak import StreakManager
from api.dependencies import get_memory_path

router = APIRouter(prefix="/api/streak", tags=["streak"])


@router.get("")
def get_streak(memory_dir: str = Depends(get_memory_path)):
    """Get current streak data."""
    mgr = StreakManager(base_path=memory_dir)
    return mgr.get_streak_info()


@router.post("/checkin")
def manual_checkin(memory_dir: str = Depends(get_memory_path)):
    """Manual streak checkin (backup — normally triggered by task completion)."""
    mgr = StreakManager(base_path=memory_dir)
    new_milestones = mgr.checkin()
    return {
        "streak": mgr.get_streak_info(),
        "newMilestones": new_milestones,
    }
