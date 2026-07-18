"""Scene API routes — list and detail endpoints."""

import os
import sys
import yaml
from fastapi import APIRouter, HTTPException

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from tools.validation import validate_scene_id, validate_description, ValidationError

router = APIRouter(prefix="/api/scenes", tags=["scenes"])

SCENES_DIR = os.path.join(PROJECT_ROOT, "scenes")

# Import scene themes from SceneMatcher
from adaptive.scene_matcher import SCENE_THEMES, SceneMatcher

# Scene icon mapping
SCENE_ICONS = {
    "restaurant": "\U0001f354",   # 🍔
    "fast_food": "\U0001f354",    # 🍔
    "coffee": "\u2615",           # ☕
    "supermarket": "\U0001f6d2",  # 🛒
    "shopping": "\U0001f6cd",     # 🛍
    "introduction": "\U0001f44b", # 👋
    "self_intro": "\U0001f44b",   # 👋
    "travel": "\u2708",           # ✈
    "hotel": "\U0001f3e8",        # 🏨
    "doctor": "\U0001fa7a",       # 🩺
    "weather": "\u2600",          # ☀
    "bank": "\U0001f3e6",         # 🏦
    "phone": "\U0001f4de",        # 📞
    "interview": "\U0001f3af",    # 🎯
    "presentation": "\U0001f4ca", # 📊
    "negotiation": "\U0001f91d",  # 🤝
    "job": "\U0001f4bc",          # 💼
    "directions": "\U0001f5fa",   # 🗺
    "clothes": "\U0001f457",      # 👗
    "gym": "\U0001f3cb",          # 🏋
    "delivery": "\U0001f697",     # 🚗
    "party": "\U0001f389",        # 🎉
    "friends": "\U0001f91d",      # 🤝
}


def _guess_icon(scene_id: str) -> str:
    """Guess an emoji icon from the scene_id prefix."""
    for key, icon in SCENE_ICONS.items():
        if key in scene_id.lower():
            return icon
    return "\U0001f4ac"  # 💬 default


def _load_all_scenes() -> list[dict]:
    """Load all YAML scene files and return SceneSummary dicts with theme data."""
    matcher = SceneMatcher()
    all_themed = {s["sceneId"]: s for s in matcher.get_all_scenes()}
    scenes = []
    if not os.path.isdir(SCENES_DIR):
        return scenes
    for fname in sorted(os.listdir(SCENES_DIR)):
        if not fname.endswith(".yaml"):
            continue
        path = os.path.join(SCENES_DIR, fname)
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        scene_id = data.get("scene_id", fname.replace(".yaml", ""))
        themed = all_themed.get(scene_id, {})
        scenes.append({
            "sceneId": scene_id,
            "name": data.get("name", scene_id),
            "level": data.get("level", "L1"),
            "goal": data.get("goal", ""),
            "icon": themed.get("icon", _guess_icon(scene_id)),
            "difficulty": themed.get("difficulty", "basic"),
            "painLevel": themed.get("painLevel", "daily"),
            "estimatedMinutes": themed.get("estimatedMinutes", 5),
            "theme": themed.get("theme", {}),
            "progress": 0,  # TODO: read from memory
        })
    return scenes


def _load_scene_detail(scene_id: str) -> dict:
    """Load a single scene YAML and return camelCase SceneDefinition."""
    try:
        scene_id = validate_scene_id(scene_id)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    path = os.path.join(SCENES_DIR, f"{scene_id}.yaml")
    if not os.path.exists(path):
        return _build_synthetic_scene(scene_id)

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    # Map snake_case YAML → camelCase for frontend
    progression = []
    for step in data.get("progression", []):
        progression.append({
            "id": step.get("id", ""),
            "requiredWords": step.get("required_words", []),
            "requiredPatterns": step.get("required_patterns", []),
        })

    dialogue_script = []
    for line in data.get("dialogue_script", []):
        entry = {"role": line.get("role", "coach")}
        if "text" in line:
            entry["text"] = line["text"]
        if "expected" in line:
            entry["expected"] = line["expected"]
        dialogue_script.append(entry)

    sc = data.get("success_condition", {})
    themed = SCENE_THEMES.get(scene_id, {})
    return {
        "sceneId": data.get("scene_id", scene_id),
        "name": data.get("name", scene_id),
        "level": data.get("level", "L1"),
        "goal": data.get("goal", ""),
        "difficulty": data.get("difficulty", "basic"),
        "requiredPatterns": data.get("required_patterns", []),
        "requiredWords": data.get("required_words", []),
        "dialogueScript": dialogue_script,
        "successCondition": {
            "patternsMatched": sc.get("patterns_matched", 1),
            "wordsMatched": sc.get("words_matched", 2),
            "maxRounds": sc.get("max_rounds", 6),
        },
        "progression": progression,
        "mode": data.get("mode", "choice"),
        "theme": themed,  # gradient, accent, vibe, immersionDescription
    }


def _build_synthetic_scene(scene_id: str) -> dict:
    """Generate a SceneDefinition for scenes defined in SCENE_THEMES but without YAML files."""
    matcher = SceneMatcher()
    detail = matcher.get_scene_detail(scene_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Scene '{scene_id}' not found")

    theme = SCENE_THEMES.get(scene_id, {})
    default_steps = [
        {"id": "warmup", "requiredWords": [], "requiredPatterns": []},
        {"id": "practice", "requiredWords": [], "requiredPatterns": []},
        {"id": "challenge", "requiredWords": [], "requiredPatterns": []},
    ]
    return {
        "sceneId": scene_id,
        "name": detail["name"],
        "level": _difficulty_to_level(detail["difficulty"]),
        "goal": theme.get("immersion_description", ""),
        "difficulty": detail["difficulty"],
        "requiredPatterns": [],
        "requiredWords": [],
        "dialogueScript": [],
        "successCondition": {
            "patternsMatched": 1,
            "wordsMatched": 2,
            "maxRounds": 6,
        },
        "progression": default_steps,
        "mode": "chat",
        "theme": {
            "gradient": detail["theme"]["gradient"],
            "accent": detail["theme"]["accent"],
            "vibe": detail["theme"]["vibe"],
            "immersionDescription": theme.get("immersion_description", ""),
            "painPoints": theme.get("pain_points", []),
        },
    }


def _difficulty_to_level(difficulty: str) -> str:
    """Map CEFR difficulty to scene level string."""
    mapping = {
        "A1": "L1", "A2": "L1",
        "B1": "L2",
        "B2": "L3",
        "C1": "L4", "C2": "L4",
    }
    return mapping.get(difficulty, "L2")


@router.get("")
def list_scenes():
    return _load_all_scenes()


@router.get("/random")
def get_random_scene():
    """Match a random scene via SceneMatcher and return its info."""
    from adaptive.scene_matcher import MatchMode
    matcher = SceneMatcher()
    result = matcher.match(MatchMode.RANDOM)
    return {
        "sceneId": result.scene_id,
        "sceneName": result.name,
        "mode": "random",
        "icon": result.icon,
        "difficulty": result.difficulty,
        "painLevel": _difficulty_to_pain(result.difficulty),
        "estimatedMinutes": result.estimated_minutes,
        "theme": result.theme,
    }


@router.post("/custom")
def create_custom_scene(payload: dict):
    """Match a custom scene based on user description."""
    user_desc = payload.get("description", "")
    try:
        user_desc = validate_description(user_desc)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    matcher = SceneMatcher()
    result = matcher.custom_match(user_desc)
    return {
        "sceneId": result.scene_id,
        "sceneName": result.name,
        "description": user_desc,
        "mode": "custom",
        "icon": result.icon,
        "difficulty": result.difficulty,
        "painLevel": _difficulty_to_pain(result.difficulty),
        "estimatedMinutes": result.estimated_minutes,
        "theme": result.theme,
    }


def _difficulty_to_pain(difficulty: str) -> str:
    """Map CEFR difficulty level to a human-readable pain level."""
    mapping = {
        "A1": "easy", "A2": "easy",
        "B1": "medium",
        "B2": "hard",
        "C1": "expert", "C2": "expert",
    }
    return mapping.get(difficulty, "medium")


@router.get("/{scene_id}")
def get_scene(scene_id: str):
    return _load_scene_detail(scene_id)
