"""API routes for learning metrics, reflexion stats, and paradigm info."""

import json
import os
import sys

from fastapi import APIRouter, Depends

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api.dependencies import get_memory_path

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


def _load_json(memory_dir: str, filename: str) -> dict | list:
    path = os.path.join(memory_dir, filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


@router.get("/learning")
async def get_learning_metrics(memory_dir: str = Depends(get_memory_path)):
    from adaptive.learning_metrics import LearningMetrics
    metrics_mgr = LearningMetrics(base_path=memory_dir)
    return metrics_mgr.get_summary()


@router.get("/velocity")
async def get_learning_velocity(memory_dir: str = Depends(get_memory_path)):
    from adaptive.learning_metrics import LearningMetrics
    metrics_mgr = LearningMetrics(base_path=memory_dir)
    velocity = metrics_mgr.get_velocity()
    return {
        "words_per_session": velocity.words_per_session,
        "patterns_per_session": velocity.patterns_per_session,
        "accuracy_trend": velocity.accuracy_trend,
        "improvement_rate": velocity.improvement_rate,
    }


@router.get("/errors")
async def get_error_analysis(memory_dir: str = Depends(get_memory_path)):
    mistakes = _load_json(memory_dir, "mistake.json")
    reflexion = _load_json(memory_dir, "reflexion.json")
    learning = _load_json(memory_dir, "learning_metrics.json")

    error_counts = mistakes.get("error_type_counts", {}) if isinstance(mistakes, dict) else {}

    reflexion_stats = {}
    if isinstance(reflexion, list):
        for mem in reflexion:
            if not mem.get("resolved", False):
                t = mem.get("error_type", "unknown")
                reflexion_stats[t] = reflexion_stats.get(t, 0) + 1

    session_errors = {}
    if isinstance(learning, dict):
        for session in learning.get("sessions", []):
            for etype, count in session.get("error_types", {}).items():
                session_errors[etype] = session_errors.get(etype, 0) + count

    return {
        "mistake_book_errors": error_counts,
        "reflexion_errors": reflexion_stats,
        "session_errors": session_errors,
        "total_reflexion_memories": len(reflexion) if isinstance(reflexion, list) else 0,
        "unresolved_memories": (
            sum(1 for m in reflexion if not m.get("resolved", False))
            if isinstance(reflexion, list) else 0
        ),
    }


@router.get("/effectiveness")
async def get_effectiveness(memory_dir: str = Depends(get_memory_path)):
    from adaptive.learning_metrics import LearningMetrics
    metrics_mgr = LearningMetrics(base_path=memory_dir)
    return {
        "effectiveness_score": metrics_mgr.get_effectiveness_score(),
        "total_sessions": len(metrics_mgr.sessions),
    }
