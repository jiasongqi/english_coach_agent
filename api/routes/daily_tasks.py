"""Daily Tasks API routes — micro-goals for daily practice."""

import json
import os
import sys
from datetime import date

from fastapi import APIRouter, Depends, HTTPException

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from adaptive.daily_tasks import DailyTaskGenerator
from adaptive.knowledge_graph import KnowledgeGraph
from adaptive.scheduler import SM2Scheduler, ReviewItem
from adaptive.streak import StreakManager
from api.dependencies import get_memory_path

router = APIRouter(prefix="/api/daily-tasks", tags=["daily-tasks"])


def _get_pending_reviews(memory_dir: str) -> list:
    schedule_path = os.path.join(memory_dir, "adaptive_schedule.json")
    if not os.path.exists(schedule_path):
        return []

    try:
        with open(schedule_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        items = [
            ReviewItem(
                item_id=item["item_id"],
                item_type=item["item_type"],
                easiness_factor=item["easiness_factor"],
                interval=item["interval"],
                repetition_count=item["repetition_count"],
                next_review_date=date.fromisoformat(item["next_review_date"]),
                last_quality=item["last_quality"],
            )
            for item in data.get("review_items", [])
        ]
        return [item for item in items if item.next_review_date <= date.today()]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def _get_mastery_scores(memory_dir: str) -> dict:
    mastery_path = os.path.join(memory_dir, "mastery.json")
    if not os.path.exists(mastery_path):
        return {}

    try:
        with open(mastery_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        scores = {}
        for category, items in raw.items():
            for key, score in items.items():
                scores[f"{category}:{key}"] = score
        return scores
    except (json.JSONDecodeError, KeyError, TypeError):
        return {}


def _get_knowledge_graph(memory_dir: str) -> KnowledgeGraph:
    graph_path = os.path.join(memory_dir, "knowledge_graph.json")
    if not os.path.exists(graph_path):
        return KnowledgeGraph()

    try:
        with open(graph_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return KnowledgeGraph.from_dict(data)
    except (json.JSONDecodeError, KeyError, TypeError):
        return KnowledgeGraph()


@router.get("")
def get_daily_tasks(memory_dir: str = Depends(get_memory_path)):
    """Get today's micro-tasks."""
    generator = DailyTaskGenerator(base_path=memory_dir)
    pending = _get_pending_reviews(memory_dir)
    mastery = _get_mastery_scores(memory_dir)
    graph = _get_knowledge_graph(memory_dir)

    task_set = generator.generate_daily_tasks(pending, mastery, graph)

    return {
        "date": task_set.date_str,
        "tasks": [
            {
                "taskId": t.task_id,
                "taskType": t.task_type,
                "titleZh": t.title_zh,
                "descriptionZh": t.description_zh,
                "targetItems": t.target_items,
                "sceneId": t.scene_id,
                "estimatedMinutes": t.estimated_minutes,
                "completed": t.completed,
                "completedAt": t.completed_at,
            }
            for t in task_set.tasks
        ],
        "completion": generator.get_completion_status(),
    }


@router.post("/{task_id}/complete")
def complete_task(task_id: str, memory_dir: str = Depends(get_memory_path)):
    """Mark a task as completed and trigger streak checkin."""
    generator = DailyTaskGenerator(base_path=memory_dir)
    success = generator.complete_task(task_id)

    if not success:
        raise HTTPException(status_code=404, detail="Task not found or already completed")

    streak_mgr = StreakManager(base_path=memory_dir)
    new_milestones = streak_mgr.checkin()

    return {
        "success": True,
        "taskId": task_id,
        "streak": streak_mgr.get_streak_info(),
        "newMilestones": new_milestones,
        "completion": generator.get_completion_status(),
    }
