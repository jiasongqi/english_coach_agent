"""Achievement API routes — badge listing and progress."""

import os
import sys
from fastapi import APIRouter

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from adaptive.achievements import AchievementManager

router = APIRouter(prefix="/api/achievements", tags=["achievements"])

MEMORY_DIR = os.path.join(PROJECT_ROOT, "memory")


@router.get("")
def get_achievements():
    """Return all achievements matching frontend AchievementSummary type."""
    mgr = AchievementManager(base_path=MEMORY_DIR)
    raw_list = mgr.get_all()
    summary = mgr.get_summary()

    items = []
    for a in raw_list:
        items.append({
            "id": a["achievementId"],
            "nameCn": a["nameZh"],
            "nameEn": _name_en(a["achievementId"]),
            "descCn": a["descriptionZh"],
            "icon": a["icon"],
            "unlocked": a["unlocked"],
            "unlockedAt": a.get("unlockedAt"),
            "progress": round(a.get("progress", 0) * 100),
            "progressLabel": a.get("progressDetail", ""),
            "rewardXp": _reward_xp(a["achievementId"]),
            "rewardDesc": _reward_desc(a["achievementId"]),
            "rewardFeatures": _reward_features(a["achievementId"]),
        })

    return {
        "unlocked": summary["unlocked"],
        "total": summary["total"],
        "achievements": items,
    }


# ---- internal mappings ----

_ACHIEVEMENT_REWARDS = {
    "first_conversation": {
        "xp": 50,
        "desc": "解锁基础对话模式",
        "features": ["L2 自由输入模式"],
    },
    "ten_rounds_session": {
        "xp": 100,
        "desc": "解锁错题本功能",
        "features": ["错题本", "每日复习提醒"],
    },
    "three_day_streak": {
        "xp": 80,
        "desc": "解锁每日 XP 加成",
        "features": ["每日 XP +10%"],
    },
    "seven_day_streak": {
        "xp": 200,
        "desc": "解锁随机挑战模式",
        "features": ["随机场景挑战", "每日 XP +20%"],
    },
    "vocab_hunter_20": {
        "xp": 150,
        "desc": "解锁词汇游戏模式",
        "features": ["单词连连看", "词汇量排行榜"],
    },
    "pattern_master_5": {
        "xp": 150,
        "desc": "解锁高级句型库",
        "features": ["高级句型模板", "语法纠错优先提示"],
    },
    "all_scenes_complete": {
        "xp": 300,
        "desc": "解锁自定义场景功能",
        "features": ["自定义场景创建", "全场景回顾模式"],
    },
    "perfect_record_90": {
        "xp": 250,
        "desc": "解锁完美表现勋章",
        "features": ["个人主页展示勋章", "解锁隐藏对话彩蛋"],
    },
}

_ACHIEVEMENT_NAMES_EN = {
    "first_conversation": "First Chat",
    "ten_rounds_session": "Marathon",
    "three_day_streak": "3-Day Streak",
    "seven_day_streak": "7-Day Streak",
    "vocab_hunter_20": "Word Hunter",
    "pattern_master_5": "Pattern Master",
    "all_scenes_complete": "All Clear",
    "perfect_record_90": "Perfectionist",
}


def _name_en(ach_id: str) -> str:
    return _ACHIEVEMENT_NAMES_EN.get(ach_id, ach_id)


def _reward_xp(ach_id: str) -> int:
    return _ACHIEVEMENT_REWARDS.get(ach_id, {}).get("xp", 0)


def _reward_desc(ach_id: str) -> str:
    return _ACHIEVEMENT_REWARDS.get(ach_id, {}).get("desc", "")


def _reward_features(ach_id: str) -> list:
    return _ACHIEVEMENT_REWARDS.get(ach_id, {}).get("features", [])
