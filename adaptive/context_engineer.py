"""
Context Engineer — optimizes context assembly for coaching prompts.

Based on Hello-Agents Context Engineering:
- Relevance scoring for dialogue history
- Dynamic context budget allocation
- Token-aware budget enforcement via tiktoken
- Key information extraction
"""

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# Try tiktoken for accurate token counting; fall back to heuristic
try:
    import tiktoken
    _ENCODER = tiktoken.get_encoding("cl100k_base")
except Exception:
    _ENCODER = None


def _count_tokens(text: str) -> int:
    """Count tokens using tiktoken if available, else approximate (1 token ≈ 4 chars)."""
    if _ENCODER:
        return len(_ENCODER.encode(text))
    return max(1, len(text) // 4)


def _truncate_to_tokens(text: str, max_tokens: int) -> str:
    """Truncate text to fit within max_tokens."""
    if _count_tokens(text) <= max_tokens:
        return text
    if _ENCODER:
        tokens = _ENCODER.encode(text)
        truncated = tokens[:max_tokens]
        return _ENCODER.decode(truncated)
    # Heuristic: truncate by characters
    max_chars = max_tokens * 4
    return text[:max_chars] + "..."


@dataclass
class ContextBudget:
    """Token budget allocation for different context layers."""
    think_layer: int = 500       # Scene/goal/level (always full)
    recent_dialogue: int = 800   # Recent 8 turns
    learning_summary: int = 300  # Compressed old dialogue
    reflexion_memory: int = 200  # Failure memories
    recommendations: int = 200   # Adaptive recommendations
    total: int = 2000            # Total budget


class ContextEngineer:
    """Optimizes context assembly with relevance scoring and dynamic budgeting."""

    # Query type to budget allocation mapping
    BUDGET_PRESETS = {
        "practice": ContextBudget(
            think_layer=500, recent_dialogue=800,
            learning_summary=300, reflexion_memory=200,
            recommendations=200, total=2000
        ),
        "review": ContextBudget(
            think_layer=400, recent_dialogue=600,
            learning_summary=400, reflexion_memory=400,
            recommendations=200, total=2000
        ),
        "new_topic": ContextBudget(
            think_layer=600, recent_dialogue=400,
            learning_summary=200, reflexion_memory=200,
            recommendations=600, total=2000
        ),
    }

    def __init__(self):
        self.current_budget = self.BUDGET_PRESETS["practice"]

    def classify_query(self, user_input: str, context: dict) -> str:
        """Classify the query type for budget allocation."""
        if context.get("pending_reviews"):
            return "review"
        if context.get("scene_complete"):
            return "new_topic"
        return "practice"

    def get_budget(self, query_type: str) -> ContextBudget:
        """Get budget allocation for query type."""
        return self.BUDGET_PRESETS.get(query_type, self.BUDGET_PRESETS["practice"])

    def score_relevance(self, dialogue_entry: str, current_topic: str) -> float:
        """Score relevance of a dialogue entry to current topic (0-1)."""
        if not dialogue_entry or not current_topic:
            return 0.5

        entry_words = set(dialogue_entry.lower().split())
        topic_words = set(current_topic.lower().split())

        if not entry_words or not topic_words:
            return 0.5

        overlap = len(entry_words & topic_words)
        total = len(topic_words)

        return min(1.0, overlap / max(1, total) + 0.3)

    def select_relevant_dialogue(
        self,
        dialogue_history: list[str],
        current_topic: str,
        max_tokens: int = 800
    ) -> list[str]:
        """Select most relevant dialogue entries that fit within token budget."""
        if not dialogue_history:
            return []

        # If everything fits, return all
        total_tokens = sum(_count_tokens(e) for e in dialogue_history)
        if total_tokens <= max_tokens:
            return dialogue_history

        # Score each entry
        scored = []
        for i, entry in enumerate(dialogue_history):
            recency_score = i / len(dialogue_history)
            relevance_score = self.score_relevance(entry, current_topic)
            combined_score = (recency_score * 0.6) + (relevance_score * 0.4)
            scored.append((combined_score, i, entry))

        # Sort by score descending, take entries that fit budget
        scored.sort(key=lambda x: x[0], reverse=True)
        selected = []
        used_tokens = 0
        for _, idx, entry in scored:
            entry_tokens = _count_tokens(entry)
            if used_tokens + entry_tokens <= max_tokens:
                selected.append((idx, entry))
                used_tokens += entry_tokens
            else:
                # Try to fit a truncated version
                remaining = max_tokens - used_tokens
                if remaining > 20:
                    selected.append((idx, _truncate_to_tokens(entry, remaining)))
                break

        # Restore chronological order
        selected.sort(key=lambda x: x[0])
        return [entry for _, entry in selected]

    def extract_key_info(self, context: dict) -> dict:
        """Extract key information for context prioritization."""
        return {
            "level": context.get("level", "L1"),
            "scene": context.get("name", ""),
            "goal": context.get("goal", ""),
            "current_step": context.get("current_step", ""),
            "required_patterns": context.get("required_patterns", []),
            "required_words": context.get("required_words", []),
            "consecutive_fail": context.get("consecutive_fail", 0),
        }

    def build_optimized_context(
        self,
        context: dict,
        dialogue_history: list[str],
        learning_summary: str,
        reflexion_context: str,
        recommendations: str = ""
    ) -> str:
        """Build optimized context with budget-aware assembly.

        Each layer is truncated to its token budget. Total stays within budget.
        """
        query_type = self.classify_query("", context)
        budget = self.get_budget(query_type)
        key_info = self.extract_key_info(context)

        parts = []

        # Layer 1: Think (always full, never compressed)
        think_text = (
            f"[场景] {key_info['scene']} | "
            f"[等级] {key_info['level']} | "
            f"[目标] {key_info['goal']} | "
            f"[步骤] {key_info['current_step']} | "
            f"[要求句型] {key_info['required_patterns']} | "
            f"[要求词汇] {key_info['required_words']}"
        )
        parts.append(_truncate_to_tokens(think_text, budget.think_layer))

        # Layer 2: Recent dialogue (relevance-scored, token-bounded)
        current_topic = f"{key_info['scene']} {key_info['goal']}"
        relevant_dialogue = self.select_relevant_dialogue(
            dialogue_history, current_topic, max_tokens=budget.recent_dialogue
        )
        if relevant_dialogue:
            parts.append("[最近对话]\n" + "\n".join(relevant_dialogue))

        # Layer 3: Learning summary
        if learning_summary:
            parts.append(_truncate_to_tokens(
                f"[学习进度摘要]\n{learning_summary}",
                budget.learning_summary
            ))

        # Layer 4: Reflexion memory (if available)
        if reflexion_context:
            parts.append(_truncate_to_tokens(reflexion_context, budget.reflexion_memory))

        # Layer 5: Recommendations (if available)
        if recommendations:
            parts.append(_truncate_to_tokens(
                f"[学习建议]\n{recommendations}",
                budget.recommendations
            ))

        result = "\n\n".join(parts)

        # Final safety: ensure total doesn't exceed budget
        if _count_tokens(result) > budget.total:
            result = _truncate_to_tokens(result, budget.total)

        return result
