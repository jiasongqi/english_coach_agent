import json
import os
from datetime import datetime
from models.schema import LearningEvent
from tools.file_lock import safe_write_json, safe_append_text
from tools.jsonl_rotation import maybe_rotate_jsonl


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_MEMORY_PATH = os.path.join(_PROJECT_ROOT, "memory")


class MemoryAgent:
    def __init__(self, name: str, base_path: str = _DEFAULT_MEMORY_PATH):
        self.name = name
        self.base_path = base_path
        os.makedirs(base_path, exist_ok=True)
        self.profile = self._load_json('profile.json')
        self.mastery = self._load_json('mastery.json')
        self.mistake = self._load_json('mistake.json')

    def _load_json(self, filename):
        path = os.path.join(self.base_path, filename)
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def _save_json(self, filename, data):
        safe_write_json(os.path.join(self.base_path, filename), data, indent=2)

    def append_learning_event(self, event: LearningEvent):
        path = os.path.join(self.base_path, 'learning_event.jsonl')
        maybe_rotate_jsonl(path)
        safe_append_text(path, json.dumps(event.__dict__, ensure_ascii=False) + '\n')

    def update_mastery(self, updates: dict):
        for category, items in updates.items():
            if category not in self.mastery:
                self.mastery[category] = {}
            for key, delta in items.items():
                new_score = self.mastery[category].get(key, 0.5) + delta
                self.mastery[category][key] = round(max(0.0, min(1.0, new_score)), 2)
        self._save_json('mastery.json', self.mastery)

    def update_mistake(self, mistakes: list):
        error_counts = self.mistake.get('error_type_counts', {})
        for m in mistakes:
            error_counts[m] = error_counts.get(m, 0) + 1
        self.mistake['error_type_counts'] = error_counts
        self._save_json('mistake.json', self.mistake)

    def reply(self, content: str, eval_result=None, state: dict = None):
        if eval_result is None:
            return
        if state is None:
            state = {}

        event = LearningEvent(
            timestamp=datetime.now().isoformat(),
            scene=state.get('scene_id', ''),
            step=eval_result.current_step,
            pattern=state.get('required_patterns', [None])[0],
            words=[w for w in state.get('required_words', []) if w in content.lower()],
            pass_=eval_result.pass_,
            mistakes=eval_result.mistakes
        )
        self.append_learning_event(event)

        if eval_result.mastery_updates:
            self.update_mastery(eval_result.mastery_updates)

        if eval_result.mistakes:
            self.update_mistake(eval_result.mistakes)
