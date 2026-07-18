"""
Reflexion Memory — tracks common mistakes to avoid repetition.

Based on Hello-Agents Reflexion pattern:
- Record failure trajectories (error type + context + correction)
- Inject relevant failures into coaching prompts
- Auto-expire old memories
"""

import json
import os
import time
from dataclasses import dataclass, asdict
from typing import Optional

from tools.file_lock import safe_write_json


@dataclass
class FailureMemory:
    """A single failure memory entry."""
    id: str
    error_type: str          # grammar, vocab, pronunciation, translationese
    error_pattern: str       # e.g., "I want" instead of "I'd like"
    context: str             # scene or situation
    correction: str          # correct form
    timestamp: float
    user_id: str = "default"
    resolved: bool = False


class ReflexionMemory:
    """Manages failure memories for learning optimization."""

    MAX_MEMORIES = 100
    EXPIRATION_DAYS = 30

    def __init__(self, base_path: str = "./memory"):
        self.base_path = base_path
        self.memories: list[FailureMemory] = []
        self._load()

    def _load(self):
        """Load memories from file."""
        path = os.path.join(self.base_path, "reflexion.json")
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.memories = [FailureMemory(**m) for m in data]
            except Exception:
                self.memories = []

    def _save(self):
        """Save memories to file."""
        path = os.path.join(self.base_path, "reflexion.json")
        safe_write_json(path, [asdict(m) for m in self.memories], indent=2)

    def record_failure(
        self,
        error_type: str,
        error_pattern: str,
        context: str,
        correction: str,
        user_id: str = "default"
    ) -> FailureMemory:
        """Record a new failure memory."""
        memory = FailureMemory(
            id=f"fail_{int(time.time() * 1000)}",
            error_type=error_type,
            error_pattern=error_pattern,
            context=context,
            correction=correction,
            timestamp=time.time(),
            user_id=user_id
        )
        self.memories.append(memory)

        # Trim to max size
        if len(self.memories) > self.MAX_MEMORIES:
            self.memories = self.memories[-self.MAX_MEMORIES:]

        self._save()
        return memory

    def get_relevant_memories(
        self,
        error_type: Optional[str] = None,
        context: Optional[str] = None,
        limit: int = 5
    ) -> list[FailureMemory]:
        """Get relevant failure memories for prompt injection."""
        # Filter by expiration
        cutoff = time.time() - (self.EXPIRATION_DAYS * 86400)
        valid = [m for m in self.memories if m.timestamp > cutoff and not m.resolved]

        # Filter by type or context
        if error_type:
            valid = [m for m in valid if m.error_type == error_type]
        if context:
            valid = [m for m in valid if context.lower() in m.context.lower()]

        # Sort by recency
        valid.sort(key=lambda m: m.timestamp, reverse=True)
        return valid[:limit]

    def format_for_prompt(self, memories: list[FailureMemory]) -> str:
        """Format memories for prompt injection."""
        if not memories:
            return ""

        lines = ["【常见错误提醒】"]
        lines.append("请注意避免以下已犯过的错误：")

        for i, m in enumerate(memories, 1):
            lines.append(f"{i}. 错误：{m.error_pattern}")
            lines.append(f"   正确：{m.correction}")

        return "\n".join(lines)

    def mark_resolved(self, memory_id: str) -> bool:
        """Mark a memory as resolved (user mastered this)."""
        for m in self.memories:
            if m.id == memory_id:
                m.resolved = True
                self._save()
                return True
        return False

    def get_error_stats(self) -> dict:
        """Get error statistics for analysis."""
        stats = {}
        for m in self.memories:
            if m.resolved:
                continue
            stats[m.error_type] = stats.get(m.error_type, 0) + 1
        return stats

    def cleanup_expired(self):
        """Remove expired memories."""
        cutoff = time.time() - (self.EXPIRATION_DAYS * 86400)
        before = len(self.memories)
        self.memories = [m for m in self.memories if m.timestamp > cutoff]
        after = len(self.memories)
        if before != after:
            self._save()
        return before - after
