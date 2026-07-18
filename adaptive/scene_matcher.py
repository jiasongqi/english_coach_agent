"""SceneMatcher — intelligent scene selection for the frontend.

Three modes:
  1. random      — pure random (slot machine effect)
  2. weak_area   — recommend scenes where user mastery is lowest
  3. custom      — user types a free-text scenario description

Each scene has optional theme/immersion metadata for the frontend
to render immersive backgrounds.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

from tools.file_lock import safe_write_json

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MEMORY_PATH = os.path.join(_PROJECT_ROOT, "memory")

# Scene theme colors (CS gradients) for immersive backgrounds
SCENE_THEMES: Dict[str, dict] = {
    "work_meeting": {
        "gradient": "linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%)",
        "accent": "#4fc3f7",
        "vibe": "会议室冷静感",
        "immersion_description": "You are in a Monday morning team sync. Your manager just asked for a project status update.",
        "pain_points": ["不敢在会上发言", "怕说错被同事笑话"],
        "difficulty": "B1",
        "estimated_minutes": 10,
    },
    "job_interview": {
        "gradient": "linear-gradient(135deg, #1a1124 0%, #2d1b69 50%, #4a148c 100%)",
        "accent": "#ce93d8",
        "vibe": "面试高压感",
        "immersion_description": "You are in a job interview at a tech company. The interviewer asks: 'Tell me about yourself.'",
        "pain_points": ["自我介绍卡壳", "项目经历说不清楚"],
        "difficulty": "B2",
        "estimated_minutes": 15,
    },
    "coffee_chat": {
        "gradient": "linear-gradient(135deg, #1a1410 0%, #3e2723 50%, #5d4037 100%)",
        "accent": "#ffb74d",
        "vibe": "咖啡店放松感",
        "immersion_description": "You are grabbing coffee with a new colleague. They ask: 'How was your weekend?'",
        "pain_points": ["不知道聊什么", "怕冷场尴尬"],
        "difficulty": "A2",
        "estimated_minutes": 8,
    },
    "phone_call": {
        "gradient": "linear-gradient(135deg, #1a0a2e 0%, #311b92 50%, #4527a0 100%)",
        "accent": "#b39ddb",
        "vibe": "电话紧张感",
        "immersion_description": "You need to call customer service about a delayed delivery. No body language — voice only.",
        "pain_points": ["看不到表情心里没底", "电话里听起来更紧张"],
        "difficulty": "B1",
        "estimated_minutes": 8,
    },
    "speech": {
        "gradient": "linear-gradient(135deg, #1a001a 0%, #4a0028 50%, #880e4f 100%)",
        "accent": "#f06292",
        "vibe": "舞台聚光感",
        "immersion_description": "You are giving a short presentation at a team offsite. 20 colleagues are watching.",
        "pain_points": ["上台就大脑空白", "紧张到语速太快"],
        "difficulty": "B2",
        "estimated_minutes": 12,
    },
    "travel": {
        "gradient": "linear-gradient(135deg, #001a33 0%, #01579b 50%, #0288d1 100%)",
        "accent": "#4fc3f7",
        "vibe": "机场明亮感",
        "immersion_description": "Your flight is delayed. You need to talk to the airline staff at the counter.",
        "pain_points": ["不知道改签怎么说", "听不懂对方语速太快"],
        "difficulty": "A2",
        "estimated_minutes": 8,
    },
    "business_negotiation": {
        "gradient": "linear-gradient(135deg, #1a1a00 0%, #33691e 50%, #558b2f 100%)",
        "accent": "#aed581",
        "vibe": "谈判博弈感",
        "immersion_description": "You are negotiating a project timeline with a client. They want it faster; you need to push back politely.",
        "pain_points": ["不知道怎么委婉拒绝", "商务词汇不够"],
        "difficulty": "C1",
        "estimated_minutes": 15,
    },
    "social_dating": {
        "gradient": "linear-gradient(135deg, #1a0011 0%, #6a1b3d 50%, #ad1457 100%)",
        "accent": "#ff80ab",
        "vibe": "约会氛围感",
        "immersion_description": "You are on a first date at a nice restaurant. They ask: 'What do you do for fun?'",
        "pain_points": ["社交恐惧", "不知道怎么接话"],
        "difficulty": "B1",
        "estimated_minutes": 10,
    },
}

# Scene display names
SCENE_NAMES: Dict[str, str] = {
    "work_meeting": "工作周会发言",
    "job_interview": "英文面试",
    "coffee_chat": "同事闲聊",
    "phone_call": "电话沟通",
    "speech": "英文演讲",
    "travel": "出国旅行",
    "business_negotiation": "商务谈判",
    "social_dating": "社交约会",
}

SCENE_ICONS: Dict[str, str] = {
    "work_meeting": "💼",
    "job_interview": "🎯",
    "coffee_chat": "💬",
    "phone_call": "📞",
    "speech": "🎤",
    "travel": "✈️",
    "business_negotiation": "🤝",
    "social_dating": "💕",
}

# Map theme/meta-scenes to an actual YAML scene id so practice can load real content.
THEME_TO_YAML: Dict[str, str] = {
    "work_meeting": "presentation_l3",
    "job_interview": "job_interview_l2",
    "coffee_chat": "coffee_shop_l1",
    "phone_call": "phone_call_l1",
    "speech": "presentation_l3",
    "travel": "travel_l1",
    "business_negotiation": "negotiation_l3",
    "social_dating": "making_friends_l2",
}

# Display names for real YAML scenes (used when theme meta is missing).
YAML_SCENE_NAMES: Dict[str, str] = {
    "restaurant_l1": "餐厅点餐",
    "coffee_shop_l1": "咖啡店点单",
    "supermarket_shopping_l1": "超市购物",
    "self_introduction_l1": "自我介绍",
    "travel_l1": "机场值机",
    "hotel_checkin_l1": "酒店入住",
    "banking_l1": "银行开户",
    "phone_call_l1": "电话沟通",
    "asking_directions_l1": "问路指路",
    "shopping_clothes_l1": "买衣服",
    "at_the_gym_l1": "健身房",
    "doctor_visit_l2": "看医生",
    "job_interview_l2": "英文面试",
    "ordering_delivery_l2": "点外卖",
    "making_friends_l2": "交友闲聊",
    "presentation_l3": "项目汇报",
    "negotiation_l3": "商务谈判",
}

YAML_SCENE_ICONS: Dict[str, str] = {
    "restaurant_l1": "🍔",
    "coffee_shop_l1": "☕",
    "supermarket_shopping_l1": "🛒",
    "self_introduction_l1": "👋",
    "travel_l1": "✈️",
    "hotel_checkin_l1": "🏨",
    "banking_l1": "🏦",
    "phone_call_l1": "📞",
    "asking_directions_l1": "🗺️",
    "shopping_clothes_l1": "👗",
    "at_the_gym_l1": "🏋️",
    "doctor_visit_l2": "🩺",
    "job_interview_l2": "🎯",
    "ordering_delivery_l2": "🛵",
    "making_friends_l2": "🎉",
    "presentation_l3": "📊",
    "negotiation_l3": "🤝",
}

# Bilingual keywords for free-text custom matching -> YAML scene ids.
# Longer / more specific phrases score higher. Avoid ultra-generic tokens
# like "work" / "name" / "from" that false-match almost everything.
CUSTOM_SCENE_KEYWORDS: List[Tuple[str, List[str]]] = [
    ("presentation_l3", [
        "项目汇报", "项目延期", "周会", "站会", "演示", "演讲", "汇报项目",
        "presentation", "standup", "keynote", "status update", "project delay",
        "汇报", "延期", "老板", "meeting", "deadline", "present",
    ]),
    ("job_interview_l2", [
        "英文面试", "求职面试", "自我介绍面试", "面试", "求职", "简历",
        "interview", "resume", "salary", "hire", "job interview",
    ]),
    ("coffee_shop_l1", [
        "星巴克", "咖啡店", "燕麦拿铁", "点咖啡", "咖啡师",
        "coffee shop", "starbucks", "latte", "cappuccino", "cafe", "oatmeal",
        "咖啡", "拿铁",
    ]),
    ("phone_call_l1", [
        "客服电话", "打电话", "电话沟通", "热线",
        "customer service", "hotline", "phone call", "call support",
        "电话", "客服",
    ]),
    ("travel_l1", [
        "机场值机", "登机", "航班延误", "出国旅行",
        "airport", "check-in", "check in", "flight", "boarding", "luggage",
        "机场", "航班", "旅行", "机票",
    ]),
    ("hotel_checkin_l1", [
        "酒店入住", "宾馆入住", "酒店前台", "订房",
        "hotel check", "check-in hotel", "reservation", "front desk",
        "酒店", "入住", "宾馆",
    ]),
    ("negotiation_l3", [
        "商务谈判", "谈价格", "谈合同", "砍价商务",
        "negotiate", "negotiation", "contract", "discount", "budget", "client deal",
        "谈判", "合同", "折扣",
    ]),
    ("making_friends_l2", [
        "交朋友", "派对聊天", "社交约会", "初次见面闲聊",
        "make friends", "party", "dating", "first date", "social",
        "交友", "约会", "派对", "朋友",
    ]),
    ("restaurant_l1", [
        "餐厅点餐", "点外卖到店", "服务员", "菜单",
        "restaurant", "waiter", "menu", "pizza", "burger", "order food",
        "餐厅", "点餐", "汉堡", "披萨",
    ]),
    ("supermarket_shopping_l1", [
        "超市购物", "逛超市", "买菜",
        "supermarket", "grocery", "shopping aisle",
        "超市", "买牛奶", "买水果",
    ]),
    ("doctor_visit_l2", [
        "看医生", "医院挂号", "描述症状",
        "doctor", "hospital", "symptom", "appointment", "clinic",
        "医生", "医院", "生病", "感冒", "症状",
    ]),
    ("at_the_gym_l1", [
        "健身房", "办会员", "锻炼",
        "gym", "workout", "fitness", "membership", "exercise",
        "健身", "运动",
    ]),
    ("banking_l1", [
        "银行开户", "去银行", "存款取款",
        "bank account", "deposit", "withdraw", "open an account",
        "银行", "开户", "存款",
    ]),
    ("asking_directions_l1", [
        "问路", "怎么走", "迷路", "地铁站在哪",
        "ask for directions", "lost", "where is the", "train station",
        "指路", "地铁站", "怎么去",
    ]),
    ("shopping_clothes_l1", [
        "买衣服", "试衣服", "服装店",
        "clothes", "dress", "shirt", "pants", "size", "fitting room",
        "衣服", "尺码", "裙子",
    ]),
    ("ordering_delivery_l2", [
        "点外卖", "外卖配送", "外卖",
        "food delivery", "takeout", "delivery app",
        "外卖", "送餐",
    ]),
    ("self_introduction_l1", [
        "自我介绍", "介绍自己", "我叫",
        "introduce myself", "self introduction", "my name is",
        "介绍一下",
    ]),
]


class MatchMode(str, Enum):
    RANDOM = "random"
    WEAK_AREA = "weak_area"
    CUSTOM = "custom"


@dataclass
class SceneMatchResult:
    """Result of a scene match request."""
    scene_id: str
    name: str
    icon: str
    theme: dict  # gradient, accent, vibe, immersion_description, pain_points
    difficulty: str
    estimated_minutes: int
    match_mode: MatchMode
    match_reason: str  # e.g. "random match" or "your weakest skill"


@dataclass
class SceneMatcherState:
    """Persistent matcher state — tracks which scenes have been recently matched."""
    last_matched_scene: Optional[str] = None
    recently_matched: List[str] = field(default_factory=list)  # last 4 to avoid repeats
    total_matches: int = 0


class SceneMatcher:
    """Intelligent scene selection for the frontend."""

    MAX_RECENT = 4  # avoid repeating within last N matches

    def __init__(self, base_path: str = _DEFAULT_MEMORY_PATH):
        self.base_path = base_path
        self.filepath = os.path.join(base_path, "scene_matcher.json")
        self.state = self._load()
        self.all_scene_ids = list(SCENE_THEMES.keys())

    # ---- public API ----

    def match(self, mode: MatchMode = MatchMode.RANDOM, mastery_data: Optional[dict] = None) -> SceneMatchResult:
        """Match a scene based on the given mode.

        Args:
            mode: random, weak_area, or custom
            mastery_data: optional dict {scene_id: average_mastery_score} for weak_area mode

        Returns:
            SceneMatchResult with full scene info.
        """
        if mode == MatchMode.WEAK_AREA and mastery_data:
            theme_scene_id = self._match_weak_area(mastery_data)
            reason = "这是你最需要提升的场景"
        elif mode == MatchMode.CUSTOM:
            # In custom mode, the frontend sends user's free-text description.
            # custom_match() should be used instead; this branch is a safe fallback.
            theme_scene_id = self._match_random()
            reason = "AI 根据你的描述匹配了这个场景"
        else:
            theme_scene_id = self._match_random()
            reason = "随机匹配"

        # Map theme/meta scene to a real YAML scene id
        scene_id = THEME_TO_YAML.get(theme_scene_id, theme_scene_id)

        # Update state with the actual scene that will be practiced
        self.state.last_matched_scene = scene_id
        self.state.total_matches += 1
        if scene_id and scene_id not in self.state.recently_matched:
            self.state.recently_matched.append(scene_id)
            if len(self.state.recently_matched) > self.MAX_RECENT:
                self.state.recently_matched = self.state.recently_matched[-self.MAX_RECENT:]
        self._save()

        return self._build_result(scene_id, mode, reason, theme_scene_id=theme_scene_id)

    def get_all_scenes(self, user_progress: Optional[Dict[str, float]] = None) -> List[dict]:
        """Return all scenes with theme/metadata for the scene selection page.

        Args:
            user_progress: optional {scene_id: completion_percentage} dict

        Returns:
            List of scene info dicts for frontend rendering.
        """
        result = []
        for scene_id in self.all_scene_ids:
            item = {
                "sceneId": scene_id,
                "name": SCENE_NAMES.get(scene_id, scene_id),
                "icon": SCENE_ICONS.get(scene_id, "💬"),
                "theme": self._frontend_theme(scene_id),
                "difficulty": SCENE_THEMES.get(scene_id, {}).get("difficulty", "B1"),
                "estimatedMinutes": SCENE_THEMES.get(scene_id, {}).get("estimated_minutes", 10),
                "painPoints": SCENE_THEMES.get(scene_id, {}).get("pain_points", []),
                "immersionDescription": SCENE_THEMES.get(scene_id, {}).get("immersion_description", ""),
                "progress": user_progress.get(scene_id, 0.0) if user_progress else 0.0,
            }
            result.append(item)
        return result

    def get_scene_detail(self, scene_id: str) -> Optional[dict]:
        """Return full detail for a single scene."""
        if scene_id not in SCENE_THEMES:
            return None
        theme = SCENE_THEMES[scene_id]
        return {
            "sceneId": scene_id,
            "name": SCENE_NAMES.get(scene_id, scene_id),
            "icon": SCENE_ICONS.get(scene_id, "💬"),
            "theme": self._frontend_theme(scene_id),
            "difficulty": theme["difficulty"],
            "estimatedMinutes": theme["estimated_minutes"],
            "painPoints": theme["pain_points"],
            "immersionDescription": theme["immersion_description"],
        }

    def custom_match(self, user_prompt: str) -> SceneMatchResult:
        """Match a scene based on user's free-text description (ZH/EN).

        Uses scored bilingual keyword matching against real YAML scenes.
        Falls back to random only when nothing scores above the threshold.
        """
        yaml_scene_id, score = self._score_custom_prompt(user_prompt)

        if yaml_scene_id and score > 0:
            theme_scene_id = next(
                (t for t, y in THEME_TO_YAML.items() if y == yaml_scene_id),
                None,
            )
            scene_label = (
                YAML_SCENE_NAMES.get(yaml_scene_id)
                or SCENE_NAMES.get(theme_scene_id or "", "")
                or yaml_scene_id
            )
            reason = f"根据描述匹配到「{scene_label}」"
        else:
            theme_scene_id = self._match_random()
            yaml_scene_id = THEME_TO_YAML.get(theme_scene_id, theme_scene_id)
            reason = "没找到很贴合的场景，先为你随机推荐一个（可再描述得更具体些）"

        self.state.last_matched_scene = yaml_scene_id
        self.state.total_matches += 1
        if yaml_scene_id not in self.state.recently_matched:
            self.state.recently_matched.append(yaml_scene_id)
            if len(self.state.recently_matched) > self.MAX_RECENT:
                self.state.recently_matched = self.state.recently_matched[-self.MAX_RECENT:]
        self._save()

        return self._build_result(
            yaml_scene_id, MatchMode.CUSTOM, reason, theme_scene_id=theme_scene_id
        )

    def _score_custom_prompt(self, user_prompt: str) -> Tuple[Optional[str], float]:
        """Return (best_scene_id, score). Score 0 means no usable match."""
        prompt = (user_prompt or "").strip().lower()
        if not prompt:
            return None, 0.0

        scores: Dict[str, float] = {}
        for scene_id, keywords in CUSTOM_SCENE_KEYWORDS:
            total = 0.0
            for kw in keywords:
                needle = kw.lower()
                if not needle:
                    continue
                if needle in prompt:
                    # Longer / more specific phrases weigh more.
                    total += max(1.0, len(needle) / 2.0)
            if total > 0:
                scores[scene_id] = total

        if not scores:
            return None, 0.0

        best_scene, best_score = max(scores.items(), key=lambda x: x[1])
        return best_scene, best_score

    # ---- internal ----

    def _match_random(self) -> str:
        """Pick a random scene, avoiding recent repeats."""
        candidates = [sid for sid in self.all_scene_ids if sid not in self.state.recently_matched]
        if not candidates:
            candidates = self.all_scene_ids  # fallback if all are recent
        return random.choice(candidates)

    def _match_weak_area(self, mastery_data: Dict[str, float]) -> str:
        """Pick the scene with the lowest average mastery score."""
        if not mastery_data:
            return self._match_random()

        # Find scene with minimum score
        best_scene = min(mastery_data.items(), key=lambda x: x[1], default=(self._match_random(), 1.0))
        scene_id = best_scene[0]
        if scene_id not in SCENE_THEMES:
            return self._match_random()
        return scene_id

    def _build_result(
        self,
        scene_id: str,
        mode: MatchMode,
        reason: str,
        theme_scene_id: Optional[str] = None,
    ) -> SceneMatchResult:
        # Prefer theme metadata when available; otherwise use YAML scene labels.
        theme_key = theme_scene_id if theme_scene_id in SCENE_THEMES else None
        name = (
            (SCENE_NAMES.get(theme_key) if theme_key else None)
            or YAML_SCENE_NAMES.get(scene_id)
            or scene_id
        )
        icon = (
            (SCENE_ICONS.get(theme_key) if theme_key else None)
            or YAML_SCENE_ICONS.get(scene_id)
            or "💬"
        )
        theme_for_ui = theme_key or scene_id
        return SceneMatchResult(
            scene_id=scene_id,
            name=name,
            icon=icon,
            theme=self._frontend_theme(theme_for_ui),
            difficulty=SCENE_THEMES.get(theme_key or "", {}).get("difficulty", "B1"),
            estimated_minutes=SCENE_THEMES.get(theme_key or "", {}).get("estimated_minutes", 10),
            match_mode=mode,
            match_reason=reason,
        )

    def _frontend_theme(self, scene_id: str) -> dict:
        """Return a theme dict matching the frontend SceneThemeData type."""
        theme = SCENE_THEMES.get(scene_id, {})
        accent = theme.get("accent", "#888")
        return {
            "backgroundGradient": theme.get("gradient", ""),
            "accentColor": accent,
            "textColor": "#FFFFFF",
            "particleColor": accent + "80",
            "immersionDescription": theme.get("immersion_description", ""),
            "emoji": SCENE_ICONS.get(scene_id, "💬"),
        }

    def _load(self) -> SceneMatcherState:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                return SceneMatcherState(
                    last_matched_scene=raw.get("last_matched_scene"),
                    recently_matched=raw.get("recently_matched", []),
                    total_matches=raw.get("total_matches", 0),
                )
            except (json.JSONDecodeError, KeyError, TypeError):
                return SceneMatcherState()
        return SceneMatcherState()

    def _save(self) -> None:
        payload = {
            "last_matched_scene": self.state.last_matched_scene,
            "recently_matched": self.state.recently_matched,
            "total_matches": self.state.total_matches,
        }
        safe_write_json(self.filepath, payload, indent=2)
