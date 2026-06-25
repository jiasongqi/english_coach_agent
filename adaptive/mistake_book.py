"""MistakeBookManager — per-scene vocabulary/phrase notebook.

Organised by scene_id. Each entry stores:
  - full_sentence:  the complete sentence context
  - words:          list of words/phrases the user didn't know
  - translation:    Chinese translation of the full sentence
  - mastered:       whether the user has marked it as learned
  - timestamp:      when it was added
  - mastered_at:    when it was marked as mastered
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MEMORY_PATH = os.path.join(_PROJECT_ROOT, "memory")


@dataclass
class MistakeEntry:
    """A single mistake entry in the notebook."""
    entry_id: str
    scene_id: str
    full_sentence: str          # complete sentence the user saw
    words: List[str]             # highlighted words user didn't know
    translation: str            # Chinese translation
    mastered: bool = False
    timestamp: str = ""         # ISO datetime added
    mastered_at: Optional[str] = None  # ISO datetime when mastered


@dataclass
class MistakeBookData:
    """Persistent state for the mistake notebook."""
    entries: Dict[str, MistakeEntry] = field(default_factory=dict)  # entry_id -> entry
    total_words_collected: int = 0  # distinct words across all entries
    scenes_covered: List[str] = field(default_factory=list)


class MistakeBookManager:
    """Manages the per-scene mistake notebook."""

    def __init__(self, base_path: str = _DEFAULT_MEMORY_PATH):
        self.base_path = base_path
        self.filepath = os.path.join(base_path, "mistake_book.json")
        self.data = self._load()

    # ---- public API ----

    def add_entry(
        self,
        scene_id: str,
        full_sentence: str,
        words: List[str],
        translation: str = "",
        timestamp: str = "",
    ) -> MistakeEntry:
        """Add a new mistake entry to the notebook.

        Args:
            scene_id: the scene where the mistake occurred
            full_sentence: the complete sentence (English)
            words: list of words/phrases the user didn't know
            translation: Chinese translation of the sentence
            timestamp: ISO datetime string; auto-generated if empty

        Returns:
            The created MistakeEntry.
        """
        from datetime import datetime, timezone
        import uuid

        if not timestamp:
            timestamp = datetime.now(timezone.utc).isoformat()

        # Generate a stable entry_id based on sentence hash to avoid duplicates
        entry_id = str(uuid.uuid4())[:8]

        entry = MistakeEntry(
            entry_id=entry_id,
            scene_id=scene_id,
            full_sentence=full_sentence,
            words=list(words),
            translation=translation or self._translate(sentence=full_sentence, words=words),
            mastered=False,
            timestamp=timestamp,
        )

        # Avoid exact duplicates (same scene + same sentence)
        for existing in self.data.entries.values():
            if existing.scene_id == scene_id and existing.full_sentence.strip().lower() == full_sentence.strip().lower():
                # Merge new words
                for w in words:
                    if w not in existing.words:
                        existing.words.append(w)
                self._recalc_counts()
                self._save()
                return existing

        self.data.entries[entry_id] = entry
        if scene_id not in self.data.scenes_covered:
            self.data.scenes_covered.append(scene_id)

        self._recalc_counts()
        self._save()
        return entry

    def mark_mastered(self, entry_id: str) -> bool:
        """Mark a mistake entry as mastered. Returns True if successful."""
        entry = self.data.entries.get(entry_id)
        if not entry:
            return False

        from datetime import datetime, timezone
        entry.mastered = True
        entry.mastered_at = datetime.now(timezone.utc).isoformat()
        self._save()
        return True

    def toggle_word_mastered(self, entry_id: str, word: str) -> Optional[bool]:
        """Toggle a specific word's mastered status within an entry.

        Returns the new mastered status, or None if entry not found.
        """
        entry = self.data.entries.get(entry_id)
        if not entry:
            return None

        # The word mastering is tracked by whether it's still in the words list.
        # When "mastered", we remove it from the active words list.
        if word in entry.words:
            entry.words.remove(word)
            self._save()
            return True
        else:
            entry.words.append(word)
            self._save()
            return False

    def get_entry(self, entry_id: str) -> Optional[dict]:
        """Get a single entry by ID."""
        entry = self.data.entries.get(entry_id)
        if not entry:
            return None
        return self._entry_to_dict(entry)

    def get_by_scene(self, scene_id: str, include_mastered: bool = True) -> List[dict]:
        """Get all entries for a scene, grouped by sentence."""
        result = []
        for entry in self.data.entries.values():
            if entry.scene_id != scene_id:
                continue
            if not include_mastered and entry.mastered:
                continue
            result.append(self._entry_to_dict(entry))
        # Sort: newest first, mastered at bottom
        result.sort(key=lambda e: (e["mastered"], e["timestamp"]), reverse=False)
        return result

    def get_all_scenes_summary(self) -> List[dict]:
        """Get a summary per scene: count of entries and words."""
        scene_stats: Dict[str, dict] = {}
        for entry in self.data.entries.values():
            sid = entry.scene_id
            if sid not in scene_stats:
                scene_stats[sid] = {
                    "sceneId": sid,
                    "totalEntries": 0,
                    "masteredEntries": 0,
                    "activeWords": [],
                    "entries": [],
                }
            stats = scene_stats[sid]
            stats["totalEntries"] += 1
            if entry.mastered:
                stats["masteredEntries"] += 1
            for w in entry.words:
                if w not in stats["activeWords"]:
                    stats["activeWords"].append(w)
            stats["entries"].append(self._entry_to_dict(entry))

        return list(scene_stats.values())

    def get_total_word_count(self) -> int:
        """Return total distinct words collected."""
        return self.data.total_words_collected

    def delete_entry(self, entry_id: str) -> bool:
        """Remove an entry from the notebook."""
        if entry_id not in self.data.entries:
            return False
        del self.data.entries[entry_id]
        self._recalc_counts()
        self._save()
        return True

    # ---- internal ----

    def _recalc_counts(self) -> None:
        """Recalculate total distinct words."""
        all_words = set()
        scenes = set()
        for entry in self.data.entries.values():
            for w in entry.words:
                all_words.add(w.strip().lower())
            scenes.add(entry.scene_id)
        self.data.total_words_collected = len(all_words)

    @staticmethod
    def _translate(sentence: str, words: List[str]) -> str:
        """Fallback: return a note that translation needs AI. In production,
        this would be handled by an LLM call via the orchestrator."""
        parts = []
        if words:
            parts.append(f"重点词: {', '.join(words)}")
        if parts:
            return "；".join(parts)
        return ""

    def _entry_to_dict(self, entry: MistakeEntry) -> dict:
        return {
            "entryId": entry.entry_id,
            "sceneId": entry.scene_id,
            "fullSentence": entry.full_sentence,
            "words": entry.words,
            "translation": entry.translation,
            "mastered": entry.mastered,
            "timestamp": entry.timestamp,
            "masteredAt": entry.mastered_at,
        }

    def _load(self) -> MistakeBookData:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                entries = {}
                for eid, e_raw in raw.get("entries", {}).items():
                    entries[eid] = MistakeEntry(
                        entry_id=e_raw["entry_id"],
                        scene_id=e_raw["scene_id"],
                        full_sentence=e_raw["full_sentence"],
                        words=e_raw["words"],
                        translation=e_raw.get("translation", ""),
                        mastered=e_raw.get("mastered", False),
                        timestamp=e_raw.get("timestamp", ""),
                        mastered_at=e_raw.get("mastered_at"),
                    )
                return MistakeBookData(
                    entries=entries,
                    total_words_collected=raw.get("total_words_collected", 0),
                    scenes_covered=raw.get("scenes_covered", []),
                )
            except (json.JSONDecodeError, KeyError, TypeError):
                return MistakeBookData()
        return MistakeBookData()

    def _save(self) -> None:
        os.makedirs(self.base_path, exist_ok=True)
        payload = {
            "entries": {
                eid: self._entry_to_dict(e) for eid, e in self.data.entries.items()
            },
            "total_words_collected": self.data.total_words_collected,
            "scenes_covered": self.data.scenes_covered,
        }
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
