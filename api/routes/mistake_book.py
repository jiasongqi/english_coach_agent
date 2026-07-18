"""Mistake Book API routes — per-scene vocabulary notebook."""

import os
import sys

from fastapi import APIRouter, Depends, HTTPException

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from adaptive.mistake_book import MistakeBookManager
from api.dependencies import get_memory_path
from tools.validation import validate_scene_id, ValidationError

router = APIRouter(prefix="/api/mistakes", tags=["mistakes"])


@router.get("")
def list_mistakes(memory_dir: str = Depends(get_memory_path)):
    """Return flat mistakes summary matching frontend MistakesSummary type."""
    mgr = MistakeBookManager(base_path=memory_dir)
    raw_scenes = mgr.get_all_scenes_summary()

    total_mistakes = 0
    total_corrected = 0
    scenes_out = []
    all_entries = []

    for s in raw_scenes:
        sid = s["sceneId"]
        total = s["totalEntries"]
        corrected = s["masteredEntries"]
        total_mistakes += total
        total_corrected += corrected
        scenes_out.append({
            "sceneId": sid,
            "sceneName": _scene_name(sid),
            "total": total,
            "corrected": corrected,
        })
        for e in s.get("entries", []):
            all_entries.append({
                "id": e["entryId"],
                "sceneId": e["sceneId"],
                "sceneName": _scene_name(e["sceneId"]),
                "userInput": e["fullSentence"],
                "correction": "",
                "keyWords": e["words"],
                "grammarNotes": "",
                "corrected": e["mastered"],
                "createdAt": e["timestamp"],
                "correctedAt": e.get("masteredAt"),
            })

    return {
        "totalMistakes": total_mistakes,
        "totalCorrected": total_corrected,
        "scenes": scenes_out,
        "entries": all_entries,
    }


def _scene_name(scene_id: str) -> str:
    import yaml
    path = os.path.join(os.path.dirname(__file__), "..", "..", "scenes", f"{scene_id}.yaml")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            return data.get("name", scene_id)
    return scene_id


@router.get("/{scene_id}")
def get_scene_mistakes(scene_id: str, memory_dir: str = Depends(get_memory_path)):
    """Return mistake entries for a specific scene."""
    try:
        scene_id = validate_scene_id(scene_id)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    mgr = MistakeBookManager(base_path=memory_dir)
    return mgr.get_by_scene(scene_id)


@router.post("/{entry_id}/master")
def mark_entry_mastered(entry_id: str, memory_dir: str = Depends(get_memory_path)):
    """Mark a notebook entry as mastered."""
    mgr = MistakeBookManager(base_path=memory_dir)
    ok = mgr.mark_mastered(entry_id)
    if not ok:
        raise HTTPException(
            status_code=404,
            detail=f"Entry '{entry_id}' not found or already mastered",
        )
    return {"success": True, "entryId": entry_id}
