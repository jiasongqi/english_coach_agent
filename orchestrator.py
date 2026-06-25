import os
import time
import uuid
import yaml
from enum import Enum

from adaptive.engine import AdaptiveEngine
from adaptive.session_summary import SessionSummaryGenerator
from adaptive.streak import StreakManager
from adaptive.xp import XPManager, XPAction
from adaptive.achievements import AchievementManager
from adaptive.mistake_book import MistakeBookManager
from tools.translation_detector import TranslationDetector


class State(Enum):
    LOAD_SCENE = "load_scene"
    IDLE = "idle"


class Orchestrator:
    def __init__(self, coach, evaluator, memory):
        self.coach = coach
        self.evaluator = evaluator
        self.memory = memory
        self.context = {}
        self.current_state = State.LOAD_SCENE
        self.dialogue_history = []
        self.learning_summary = ""       # 旧对话压缩摘要
        self.adaptive_engine = AdaptiveEngine()
        self.translation_detector = TranslationDetector()
        self.summary_generator = SessionSummaryGenerator()
        self.streak_manager = StreakManager(base_path=memory.base_path)
        self.xp_manager = XPManager(base_path=memory.base_path)
        self.achievement_manager = AchievementManager(base_path=memory.base_path)
        self.mistake_book = MistakeBookManager(base_path=memory.base_path)

        # Session tracking for summary
        self.session_id = str(uuid.uuid4())[:8]
        self.session_start_time = time.time()
        self.session_mastery_snapshot: dict = {}
        self.session_events: list = []
        self.last_summary: dict | None = None
        self.completed_scenes: set = set()  # track unique scenes completed
        self.session_rounds: int = 0        # rounds in current session

    def load_scene(self, scene_id: str):
        path = os.path.join(os.path.dirname(__file__), "scenes", f"{scene_id}.yaml")
        with open(path, 'r', encoding='utf-8') as f:
            scene_data = yaml.safe_load(f)
        self.context.update({
            "scene_id": scene_data["scene_id"],
            "name": scene_data["name"],
            "level": scene_data["level"],
            "goal": scene_data["goal"],
            "required_patterns": scene_data["required_patterns"],
            "required_words": scene_data["required_words"],
            "progression": scene_data.get("progression", []),
            "success_condition": scene_data.get("success_condition", {}),
            "mode": scene_data.get("mode", "choice"),
            "current_step": scene_data.get("progression", [{}])[0].get("id", ""),
            "scene_complete": False,
            "improvement_point": "No previous feedback.",
            "consecutive_fail": 0
        })
        self.dialogue_history = []
        self.learning_summary = ""          # 重置旧对话摘要
        self._last_summary_event_count = 0  # 重置摘要计数器
        self.current_state = State.IDLE

        # Snapshot mastery at session start for summary comparison
        self.session_id = str(uuid.uuid4())[:8]
        self.session_start_time = time.time()
        self.session_mastery_snapshot = {
            f"{cat}:{key}": score
            for cat, items in self.memory.mastery.items()
            for key, score in items.items()
        }
        self.session_events = []
        self.last_summary = None

        return "Hello! Can I help you? 🍔\nA. I'd like a pizza, please.\nB. I want pizza.\nC. I'd like a hamburger."

    def run(self, user_input: str) -> str:
        if self.current_state == State.LOAD_SCENE:
            return self.load_scene("restaurant_l1")

        if not user_input.strip():
            return "Please say something or choose A/B/C."

        self.dialogue_history.append(f"User: {user_input}")
        history_str = self._build_context(user_input)

        state = {
            **self.context,
            "dialogue_history": history_str
        }

        # TranslationDetector — detect translationese before evaluation
        translation_result = self.translation_detector.detect(user_input)
        if translation_result["has_translation_tone"]:
            pattern = translation_result["pattern"]
            self.adaptive_engine.translationese_errors[pattern] = (
                self.adaptive_engine.translationese_errors.get(pattern, 0) + 1
            )

        # Evaluator
        eval_result = self.evaluator.reply(user_input, state=state)

        # ---- Grant XP and check achievements (new) ----
        self.session_rounds += 1
        self.xp_manager.grant(XPAction.MESSAGE, context=self.context.get("scene_id", ""))

        self.context["current_step"] = eval_result.current_step
        self.context["improvement_point"] = eval_result.improvement_point
        self.context["scene_complete"] = eval_result.scene_complete
        if eval_result.pass_:
            self.context["consecutive_fail"] = 0
        else:
            self.context["consecutive_fail"] += 1

        # Build mastery_state from memory.mastery (flatten nested dict)
        mastery_state = {
            f"{cat}:{key}": score
            for cat, items in self.memory.mastery.items()
            for key, score in items.items()
        }

        # Adaptive Engine — adapt after evaluator, before coach
        adaptive_decision = self.adaptive_engine.adapt(eval_result, mastery_state)

        # Memory
        self.memory.reply(user_input, eval_result=eval_result, state=state)

        # Track learning event for session summary
        self.session_events.append({
            "words": [w for w in state.get("required_words", []) if w in user_input.lower()],
            "pattern": state.get("required_patterns", [None])[0],
            "pass": eval_result.pass_,
        })

        # Persist adaptive state
        self.adaptive_engine.save_state(self.memory)

        if self.context["scene_complete"]:
            self.current_state = State.LOAD_SCENE

            # Grant scene completion XP
            scene_id = self.context.get("scene_id", "")
            self.completed_scenes.add(scene_id)
            self.xp_manager.grant(XPAction.SCENE_COMPLETE, context=scene_id)

            # Generate session summary
            duration = int(time.time() - self.session_start_time)
            mastery_after = {
                f"{cat}:{key}": score
                for cat, items in self.memory.mastery.items()
                for key, score in items.items()
            }

            # Streak checkin on scene completion
            new_milestones = self.streak_manager.checkin()
            streak_days = self.streak_manager.data.current_streak

            summary = self.summary_generator.generate(
                session_id=self.session_id,
                duration_seconds=duration,
                mastery_before=self.session_mastery_snapshot,
                mastery_after=mastery_after,
                learning_events=self.session_events,
                streak_days=streak_days,
                new_milestones=new_milestones,
            )
            self.last_summary = self.summary_generator.to_dict(summary)

            # Build completion message
            result_parts = ["Great job! ✨\n"]
            if summary.new_words_learned:
                result_parts.append(f"📝 今天学会的词汇：{', '.join(summary.new_words_learned)}")
            if summary.patterns_practiced:
                result_parts.append(f"💬 练习的句型：{', '.join(summary.patterns_practiced)}")
            if summary.shareable_sentence:
                result_parts.append(f"⭐ 今天学会的句子：{summary.shareable_sentence}")
            result_parts.append(f"🔥 连续学习：{streak_days} 天")
            if new_milestones:
                result_parts.append(f"🏅 达成里程碑：{new_milestones[-1]} 天连续学习！")
            result_parts.append(f"\n{summary.encouragement_zh}")
            result_parts.append("\n输入 /scene [场景名] 继续练习。")

            return "\n".join(result_parts)

        # Coach — build coach_state with adaptive decision data
        coach_state = {
            **self.context,
            "dialogue_history": history_str,
            "pending_reviews": adaptive_decision.pending_reviews,
            "recommendations": adaptive_decision.recommendations,
        }
        if adaptive_decision.pending_reviews:
            coach_state["priority"] = "review"

        return self.coach.reply(user_input, state=coach_state)

    def _build_context(self, user_input: str) -> str:
        """构建三层上下文

        Layer 1 (Think):  场景/等级/目标/步骤 — 永久保留，绝不丢失
        Layer 2 (完整):   最近 8 轮对话 — 保持连贯
        Layer 3 (摘要):   超过 8 轮的旧对话压缩 — 节省空间，保留学习进度
        """
        self._update_learning_summary()

        parts = []

        # Layer 1: Think — 核心上下文，像"身份证"一样永远不压
        parts.append(
            f"[场景] {self.context.get('name', '')} | "
            f"[等级] {self.context.get('level', 'L1')} | "
            f"[目标] {self.context.get('goal', '')} | "
            f"[步骤] {self.context.get('current_step', '')} | "
            f"[要求句型] {self.context.get('required_patterns', [])} | "
            f"[要求词汇] {self.context.get('required_words', [])}"
        )

        # Layer 2: Observation-完整 — 最近 8 轮
        recent = self.dialogue_history[-8:]
        parts.append("[最近对话]\n" + "\n".join(recent))

        # Layer 3: Observation-摘要 — 旧对话不丢，但压缩成一句话
        if len(self.dialogue_history) > 8 and self.learning_summary:
            parts.append(f"[学习进度摘要]\n{self.learning_summary}")

        return "\n\n".join(parts)

    def _update_learning_summary(self):
        """从 session_events 提取已练习内容和常见错误，压缩为摘要

        只有对话超过 8 轮时才触发，且只在有新增内容时更新。
        """
        if len(self.dialogue_history) <= 8 or not self.session_events:
            return

        # 防止每次调用都重复计算
        if not hasattr(self, '_last_summary_event_count'):
            self._last_summary_event_count = 0

        if len(self.session_events) <= self._last_summary_event_count:
            return

        self._last_summary_event_count = len(self.session_events)

        patterns_tried = set()
        words_tried = set()
        pass_count = 0
        fail_count = 0

        for event in self.session_events:
            if event.get("pattern"):
                patterns_tried.add(event["pattern"])
            for w in event.get("words", []):
                words_tried.add(w)
            if event.get("pass", True):
                pass_count += 1
            else:
                fail_count += 1

        parts = []
        if patterns_tried:
            parts.append(f"已练习句型：{', '.join(sorted(patterns_tried)[:5])}")
        if words_tried:
            parts.append(f"已练习词汇：{', '.join(sorted(words_tried)[:8])}")
        total = pass_count + fail_count
        if total > 0:
            parts.append(f"通过率：{pass_count}/{total}")

        self.learning_summary = "；".join(parts)

    # ---- New: XP / Achievements / MistakeBook integration ----

    def process_turn_rewards(
        self,
        eval_result,
        user_input: str,
    ) -> dict:
        """After each evaluator turn: grant XP, check achievements, detect translations.

        Returns a dict with xp, achievements, and score data for the frontend.
        """
        self.session_rounds += 1

        # 1. Grant XP for sending a message
        xp_record = self.xp_manager.grant(
            XPAction.MESSAGE,
            context=self.context.get("scene_id", ""),
        )

        # 2. Compute overall score (0-100)
        grammar = eval_result.grammar_score
        vocab = eval_result.vocab_score
        fluency = eval_result.fluency_score
        overall_score = round((grammar + vocab + fluency) / 3 * 100)

        # 3. Build achievement context and check
        mastery_state = {
            f"{cat}:{key}": score
            for cat, items in self.memory.mastery.items()
            for key, score in items.items()
        }
        mastered_patterns = sum(
            1 for key, score in mastery_state.items()
            if key.startswith("patterns:") and score >= 0.7
        )

        ach_context = {
            "total_rounds": len(self.dialogue_history),
            "session_rounds": self.session_rounds,
            "streak_days": self.streak_manager.data.current_streak,
            "notebook_word_count": self.mistake_book.get_total_word_count(),
            "mastered_pattern_count": mastered_patterns,
            "completed_scene_count": len(self.completed_scenes),
            "all_scene_count": 8,
            "last_eval_scores": {
                "grammar": grammar,
                "vocab": vocab,
                "fluency": fluency,
            },
        }
        new_achievements = self.achievement_manager.check_all(ach_context)

        # 4. Expanded translation detection
        trans_result = self.translation_detector.detect(user_input)

        return {
            "xp_granted": {
                "amount": xp_record.amount,
                "action": xp_record.action,
                "total_xp": self.xp_manager.data.total_xp,
                "current_level": self.xp_manager.data.current_level,
                "level_progress": self.xp_manager.data.level_progress,
            },
            "score": {
                "overall": overall_score,
                "grammar": round(grammar * 100),
                "vocab": round(vocab * 100),
                "fluency": round(fluency * 100),
            },
            "new_achievements": new_achievements,
            "translation_detection": trans_result,
        }

    def process_scene_complete_rewards(self) -> dict:
        """Grant scene completion XP and track completed scene."""
        scene_id = self.context.get("scene_id", "")
        self.completed_scenes.add(scene_id)

        xp_record = self.xp_manager.grant(
            XPAction.SCENE_COMPLETE,
            context=scene_id,
        )

        new_achievements = self.achievement_manager.check_all({
            "total_rounds": len(self.dialogue_history),
            "session_rounds": self.session_rounds,
            "streak_days": self.streak_manager.data.current_streak,
            "notebook_word_count": self.mistake_book.get_total_word_count(),
            "completed_scene_count": len(self.completed_scenes),
            "all_scene_count": 8,
        })

        return {
            "xp_granted": {
                "amount": xp_record.amount,
                "action": xp_record.action,
                "total_xp": self.xp_manager.data.total_xp,
                "current_level": self.xp_manager.data.current_level,
                "level_progress": self.xp_manager.data.level_progress,
            },
            "new_achievements": new_achievements,
        }

    def add_to_notebook(
        self,
        scene_id: str,
        full_sentence: str,
        words: list,
        translation: str = "",
    ) -> dict:
        """Add words to mistake notebook and grant XP."""
        entry = self.mistake_book.add_entry(
            scene_id, full_sentence, words, translation
        )
        xp_record = self.xp_manager.grant(
            XPAction.NOTEBOOK_ADD,
            context=f"{', '.join(words)}: {full_sentence[:60]}",
        )
        return {
            "entry_id": entry.entry_id,
            "words": entry.words,
            "xp_granted": {
                "amount": xp_record.amount,
                "action": xp_record.action,
            },
        }

    def mark_word_mastered(self, entry_id: str) -> dict | None:
        """Mark a notebook word as mastered and grant XP."""
        entry = self.mistake_book.get_entry(entry_id)
        if not entry:
            return None
        ok = self.mistake_book.mark_mastered(entry_id)
        if ok:
            xp_record = self.xp_manager.grant(
                XPAction.WORD_MASTERED,
                context=f"{', '.join(entry['words'])}",
            )
            return {
                "entry_id": entry_id,
                "xp_granted": {
                    "amount": xp_record.amount,
                    "action": xp_record.action,
                },
            }
        return None

    def get_xp_summary(self) -> dict:
        """Return XP + level summary for home screen."""
        return {
            **self.xp_manager.get_level_info(),
            "today_xp": self.xp_manager.get_today_xp(),
            "recent_history": self.xp_manager.get_recent_history(5),
            "daily_series": self.xp_manager.get_daily_xp_series(7),
        }

    def get_achievement_summary(self) -> dict:
        """Return achievement overview for home screen."""
        return {
            "summary": self.achievement_manager.get_summary(),
            "list": self.achievement_manager.get_all(),
        }

    def get_mistake_book_summary(self) -> list:
        """Return per-scene mistake book summary."""
        return self.mistake_book.get_all_scenes_summary()

    def get_mistakes_by_scene(self, scene_id: str) -> list:
        """Return mistake entries for a specific scene."""
        return self.mistake_book.get_by_scene(scene_id)
