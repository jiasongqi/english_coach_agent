"""Daily Tasks API routes — micro-goals for daily practice."""

import os
import sys
from datetime import date
from fastapi import APIRouter, HTTPException

# Ensure project root importable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from adaptive.daily_tasks import DailyTaskGenerator
from adaptive.knowledge_graph import KnowledgeGraph
from adaptive.scheduler import SM2Scheduler, ReviewItem
from adaptive.streak import StreakManager
from agents.memory_agent import MemoryAgent

router = APIRouter(prefix="/api/daily-tasks", tags=["daily-tasks"])

MEMORY_DIR = os.path.join(PROJECT_ROOT, "memory")


def _get_task_generator() -> DailyTaskGenerator:
    return DailyTaskGenerator(base_path=MEMORY_DIR)


def _get_pending_reviews() -> list:
    """Load review items and return those pending today."""
    import json

    schedule_path = os.path.join(MEMORY_DIR, "adaptive_schedule.json")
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


def _get_mastery_scores() -> dict:
    """Load mastery scores flattened."""
    import json

    mastery_path = os.path.join(MEMORY_DIR, "mastery.json")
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


def _get_knowledge_graph() -> KnowledgeGraph:
    """Load knowledge graph from file."""
    import json

    graph_path = os.path.join(MEMORY_DIR, "knowledge_graph.json")
    if not os.path.exists(graph_path):
        return KnowledgeGraph()

    try:
        with open(graph_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return KnowledgeGraph.from_dict(data)
    except (json.JSONDecodeError, KeyError, TypeError):
        return KnowledgeGraph()


@router.get("")
def get_daily_tasks():
    """Get today's micro-tasks."""
    generator = _get_task_generator()
    pending = _get_pending_reviews()
    mastery = _get_mastery_scores()
    graph = _get_knowledge_graph()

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
def complete_task(task_id: str):
    """Mark a task as completed and trigger streak checkin."""
    generator = _get_task_generator()
    success = generator.complete_task(task_id)

    if not success:
        raise HTTPException(status_code=404, detail="Task not found or already completed")

    # Trigger streak checkin
    streak_mgr = StreakManager(base_path=MEMORY_DIR)
    new_milestones = streak_mgr.checkin()

    return {
        "success": True,
        "taskId": task_id,
        "streak": streak_mgr.get_streak_info(),
        "newMilestones": new_milestones,
        "completion": generator.get_completion_status(),
    }
