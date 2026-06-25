"""DailyTaskGenerator — generates micro-goals for daily practice."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from adaptive.knowledge_graph import KnowledgeGraph, KnowledgeNode, NodeType
from adaptive.scheduler import ReviewItem, SM2Scheduler

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MEMORY_PATH = os.path.join(_PROJECT_ROOT, "memory")


@dataclass
class DailyTask:
    """A single micro-task for the user's daily practice."""

    task_id: str
    task_type: str  # "review" | "learn_new" | "challenge"
    title_zh: str
    description_zh: str
    target_items: List[str]  # item_ids (e.g. "vocab:pizza", "pattern:I'd like")
    scene_id: str
    estimated_minutes: int
    completed: bool = False
    completed_at: Optional[str] = None


@dataclass
class DailyTaskSet:
    """The set of tasks for a given date."""

    date_str: str  # ISO format
    tasks: List[DailyTask] = field(default_factory=list)


# --- Default tasks for cold start (new users with no data) ---

_COLD_START_TASKS = [
    DailyTask(
        task_id="coldstart_intro",
        task_type="learn_new",
        title_zh="学习：自我介绍",
        description_zh="学会用英语说出你的名字，练习 'My name is ...' 句型",
        target_items=["pattern:My name is", "vocab:name"],
        scene_id="self_introduction_l1",
        estimated_minutes=3,
    ),
    DailyTask(
        task_id="coldstart_restaurant",
        task_type="learn_new",
        title_zh="学习：餐厅点餐",
        description_zh="学会说 'I'd like a ..., please.' 来点你想吃的食物",
        target_items=["pattern:I'd like", "vocab:pizza", "vocab:burger"],
        scene_id="restaurant_l1",
        estimated_minutes=4,
    ),
]

# --- Task title/description templates ---

_REVIEW_TEMPLATES = {
    "vocabulary": ("复习：词汇 {label}", "巩固你学过的单词 {label}，不要忘了哦"),
    "pattern": ("复习：{label} 句型", "再次练习 '{label}' 句型，加深记忆"),
}

_LEARN_TEMPLATES = {
    "vocabulary": ("学习：新词汇 {label}", "学习新单词 {label}，掌握它的用法"),
    "pattern": ("学习：{label} 句型", "学习新句型 '{label}'，试着用起来"),
}


class DailyTaskGenerator:
    """Generates daily micro-tasks based on SM-2 schedule and knowledge graph."""

    MAX_TASKS = 3
    MAX_TOTAL_MINUTES = 10

    def __init__(self, base_path: str = _DEFAULT_MEMORY_PATH):
        self.base_path = base_path
        self.filepath = os.path.join(base_path, "daily_tasks.json")

    def generate_daily_tasks(
        self,
        pending_reviews: List[ReviewItem],
        mastery_scores: Dict[str, float],
        graph: KnowledgeGraph,
        today: Optional[date] = None,
    ) -> DailyTaskSet:
        """
        Generate today's tasks. Returns cached result if already generated today.

        Priority:
        1. SM-2 pending reviews → review tasks
        2. Items with mastery < 0.3 → learn_new tasks
        3. Fill remaining with challenge tasks

        Constraints:
        - Max 3 tasks
        - Total estimated time ≤ 10 minutes
        """
        if today is None:
            today = date.today()

        today_str = today.isoformat()

        # Check cache — same day returns same tasks (idempotent)
        cached = self._load_cached(today_str)
        if cached is not None:
            return cached

        tasks: List[DailyTask] = []
        total_minutes = 0

        # Priority 1: Review tasks from SM-2 pending reviews
        for review_item in pending_reviews:
            if len(tasks) >= self.MAX_TASKS or total_minutes >= self.MAX_TOTAL_MINUTES:
                break

            node = graph.nodes.get(review_item.item_id)
            if node is None:
                continue

            task = self._create_review_task(review_item, node, graph)
            tasks.append(task)
            total_minutes += task.estimated_minutes

        # Priority 2: Weak items (mastery < 0.3) → learn_new
        weak_items = [
            (item_id, score)
            for item_id, score in mastery_scores.items()
            if score < 0.3 and item_id in graph.nodes
        ]
        weak_items.sort(key=lambda x: x[1])  # weakest first

        for item_id, _score in weak_items:
            if len(tasks) >= self.MAX_TASKS or total_minutes >= self.MAX_TOTAL_MINUTES:
                break
            # Skip if already covered by a review task
            if any(item_id in t.target_items for t in tasks):
                continue

            node = graph.nodes[item_id]
            task = self._create_learn_task(node, graph)
            tasks.append(task)
            total_minutes += task.estimated_minutes

        # Priority 3: Challenge task (if slots remain)
        if len(tasks) < self.MAX_TASKS and total_minutes < self.MAX_TOTAL_MINUTES:
            challenge = self._create_challenge_task(mastery_scores, graph)
            if challenge:
                tasks.append(challenge)

        # Cold start: no data at all → use default tasks
        if not tasks:
            tasks = [
                DailyTask(
                    task_id=f"{t.task_id}_{today_str}",
                    task_type=t.task_type,
                    title_zh=t.title_zh,
                    description_zh=t.description_zh,
                    target_items=t.target_items,
                    scene_id=t.scene_id,
                    estimated_minutes=t.estimated_minutes,
                )
                for t in _COLD_START_TASKS[:self.MAX_TASKS]
            ]

        task_set = DailyTaskSet(date_str=today_str, tasks=tasks)
        self._save_cached(task_set)
        return task_set

    def complete_task(self, task_id: str, today: Optional[date] = None) -> bool:
        """
        Mark a task as completed.

        Returns True if the task was found and marked, False otherwise.
        """
        if today is None:
            today = date.today()

        cached = self._load_cached(today.isoformat())
        if cached is None:
            return False

        for task in cached.tasks:
            if task.task_id == task_id and not task.completed:
                task.completed = True
                task.completed_at = today.isoformat()
                self._save_cached(cached)
                return True

        return False

    def get_completion_status(self, today: Optional[date] = None) -> dict:
        """Return task completion stats for today."""
        if today is None:
            today = date.today()

        cached = self._load_cached(today.isoformat())
        if cached is None:
            return {"total": 0, "completed": 0, "all_done": False}

        total = len(cached.tasks)
        completed = sum(1 for t in cached.tasks if t.completed)
        return {"total": total, "completed": completed, "all_done": completed >= 1}

    # --- Private helpers ---

    def _create_review_task(
        self, review_item: ReviewItem, node: KnowledgeNode, graph: KnowledgeGraph
    ) -> DailyTask:
        """Create a review task from a pending SM-2 review item."""
        item_type = node.node_type.value
        templates = _REVIEW_TEMPLATES.get(item_type, _REVIEW_TEMPLATES["vocabulary"])
        title = templates[0].format(label=node.label)
        desc = templates[1].format(label=node.label)

        # Find associated scene
        scene_id = self._find_scene_for_node(node.node_id, graph)

        return DailyTask(
            task_id=f"review_{uuid.uuid4().hex[:8]}",
            task_type="review",
            title_zh=title,
            description_zh=desc,
            target_items=[node.node_id],
            scene_id=scene_id,
            estimated_minutes=3,
        )

    def _create_learn_task(
        self, node: KnowledgeNode, graph: KnowledgeGraph
    ) -> DailyTask:
        """Create a learn_new task for a weak item."""
        item_type = node.node_type.value
        templates = _LEARN_TEMPLATES.get(item_type, _LEARN_TEMPLATES["vocabulary"])
        title = templates[0].format(label=node.label)
        desc = templates[1].format(label=node.label)

        scene_id = self._find_scene_for_node(node.node_id, graph)

        return DailyTask(
            task_id=f"learn_{uuid.uuid4().hex[:8]}",
            task_type="learn_new",
            title_zh=title,
            description_zh=desc,
            target_items=[node.node_id],
            scene_id=scene_id,
            estimated_minutes=4,
        )

    def _create_challenge_task(
        self, mastery_scores: Dict[str, float], graph: KnowledgeGraph
    ) -> Optional[DailyTask]:
        """Create a challenge task using items the user has moderate mastery of."""
        # Find items with mastery between 0.5 and 0.8 (know somewhat, not mastered)
        candidates = [
            item_id
            for item_id, score in mastery_scores.items()
            if 0.5 <= score < 0.8 and item_id in graph.nodes
        ]

        if not candidates:
            return None

        # Pick the one closest to promotion threshold
        candidates.sort(key=lambda x: mastery_scores.get(x, 0), reverse=True)
        target_id = candidates[0]
        node = graph.nodes[target_id]

        scene_id = self._find_scene_for_node(target_id, graph)

        return DailyTask(
            task_id=f"challenge_{uuid.uuid4().hex[:8]}",
            task_type="challenge",
            title_zh=f"挑战：用 {node.label} 完成对话",
            description_zh=f"试试在对话中使用 '{node.label}'，巩固你的掌握",
            target_items=[target_id],
            scene_id=scene_id,
            estimated_minutes=5,
        )

    def _find_scene_for_node(self, node_id: str, graph: KnowledgeGraph) -> str:
        """Find the scene associated with a node via 1-hop traversal."""
        neighbors = graph.edges.get(node_id, {})
        for neighbor_id in neighbors:
            neighbor_node = graph.nodes.get(neighbor_id)
            if neighbor_node and neighbor_node.node_type == NodeType.SCENE:
                # Return scene_id without the "scene:" prefix
                return neighbor_node.node_id.replace("scene:", "")

        # Fallback: first available scene
        for nid, node in graph.nodes.items():
            if node.node_type == NodeType.SCENE:
                return nid.replace("scene:", "")

        return "restaurant_l1"  # ultimate fallback

    def _load_cached(self, date_str: str) -> Optional[DailyTaskSet]:
        """Load cached tasks for a given date."""
        if not os.path.exists(self.filepath):
            return None

        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                raw = json.load(f)

            if raw.get("date") != date_str:
                return None

            tasks = [
                DailyTask(
                    task_id=t["task_id"],
                    task_type=t["task_type"],
                    title_zh=t["title_zh"],
                    description_zh=t["description_zh"],
                    target_items=t["target_items"],
                    scene_id=t["scene_id"],
                    estimated_minutes=t["estimated_minutes"],
                    completed=t.get("completed", False),
                    completed_at=t.get("completed_at"),
                )
                for t in raw.get("tasks", [])
            ]
            return DailyTaskSet(date_str=date_str, tasks=tasks)
        except (json.JSONDecodeError, KeyError, TypeError):
            return None

    def _save_cached(self, task_set: DailyTaskSet) -> None:
        """Save task set to cache file."""
        os.makedirs(self.base_path, exist_ok=True)
        payload = {
            "date": task_set.date_str,
            "tasks": [
                {
                    "task_id": t.task_id,
                    "task_type": t.task_type,
                    "title_zh": t.title_zh,
                    "description_zh": t.description_zh,
                    "target_items": t.target_items,
                    "scene_id": t.scene_id,
                    "estimated_minutes": t.estimated_minutes,
                    "completed": t.completed,
                    "completed_at": t.completed_at,
                }
                for t in task_set.tasks
            ],
        }
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
