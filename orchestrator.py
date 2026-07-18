import asyncio
import os
import time
import uuid
import yaml
from dataclasses import dataclass
from enum import Enum

from adaptive.engine import AdaptiveEngine, AdaptiveDecision
from adaptive.session_summary import SessionSummaryGenerator
from models.schema import EvaluationResult
from adaptive.streak import StreakManager
from adaptive.xp import XPManager, XPAction
from adaptive.achievements import AchievementManager
from adaptive.mistake_book import MistakeBookManager
from adaptive.reflexion import ReflexionMemory
from adaptive.learning_metrics import LearningMetrics
from tools.translation_detector import TranslationDetector
from tools.file_lock import safe_append_text
from tools.validation import validate_scene_id, ValidationError


class State(Enum):
    LOAD_SCENE = "load_scene"
    IDLE = "idle"


@dataclass
class TurnResult:
    """Result of processing a single user turn — used by both CLI and WS paths."""
    coach_reply: str
    eval_result: EvaluationResult
    adaptive_decision: AdaptiveDecision
    translation_result: dict
    eval_response_time: float
    reflexion_context: str
    paradigm_instructions: str
    scene_just_completed: bool = False


class Orchestrator:
    MAX_TURNS = 20  # Absolute maximum turns per session

    def __init__(self, coach, evaluator, memory):
        # NOT used on the live turn pipeline — `evaluate_and_respond_stream`
        # calls `agents.combined_turn_agent.CombinedTurnAgent` instead (see
        # its module docstring). Kept as constructor params only so existing
        # callers (api/ws_handler.py PracticeSession, app.py, tests) don't
        # need to change; do not wire these back into the hot path without
        # re-checking the latency impact.
        self.coach = coach
        self.evaluator = evaluator
        self.memory = memory
        self.context = {}
        self.current_state = State.LOAD_SCENE
        self.dialogue_history = []
        self.learning_summary = ""       # 旧对话压缩摘要
        self.turn_count = 0              # Current turn count
        self.adaptive_engine = AdaptiveEngine()
        self.translation_detector = TranslationDetector()
        self.summary_generator = SessionSummaryGenerator()
        self.streak_manager = StreakManager(base_path=memory.base_path)
        self.xp_manager = XPManager(base_path=memory.base_path)
        self.achievement_manager = AchievementManager(base_path=memory.base_path)
        self.mistake_book = MistakeBookManager(base_path=memory.base_path)

        # Hello-Agents optimizations
        self.reflexion = ReflexionMemory(base_path=memory.base_path)
        self.metrics = LearningMetrics(base_path=memory.base_path)
        self._last_adaptive_recommendations = []

        # Session tracking for summary
        self.session_id = str(uuid.uuid4())[:8]
        self.session_start_time = time.time()
        self.session_mastery_snapshot: dict = {}
        self.session_events: list = []
        self.last_summary: dict | None = None
        self.completed_scenes: set = set()  # track unique scenes completed
        self.session_rounds: int = 0        # rounds in current session
        self._combined_agent = None         # lazy — single-call LLM for L2+

    def load_scene(self, scene_id: str):
        scene_id = validate_scene_id(scene_id)
        path = os.path.join(os.path.dirname(__file__), "scenes", f"{scene_id}.yaml")
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Scene '{scene_id}' not found")
        with open(path, 'r', encoding='utf-8') as f:
            scene_data = yaml.safe_load(f)

        # Apply scene variations for replay freshness
        from tools.scene_variator import variate_scene
        scene_data = variate_scene(scene_data)
        self._variated_scene = scene_data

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

        # Populate knowledge graph from scene definition
        from models.schema import SceneDefinition
        scene_def = SceneDefinition(
            scene_id=scene_data["scene_id"],
            name=scene_data["name"],
            level=scene_data["level"],
            goal=scene_data["goal"],
            difficulty=scene_data.get("difficulty", "basic"),
            required_patterns=scene_data["required_patterns"],
            required_words=scene_data["required_words"],
            dialogue_script=scene_data.get("dialogue_script", []),
            success_condition=scene_data.get("success_condition", {}),
            progression=scene_data.get("progression", []),
            mode=scene_data.get("mode", "choice"),
        )
        self.adaptive_engine.graph.load_scene(scene_def)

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
        self.turn_count = 0

        # Start learning metrics for this session (used by both CLI and WS)
        self.metrics.start_session(self.session_id)

        from tools.choice_fastpath import initial_coach_greeting
        return initial_coach_greeting(scene_data)

    def run(self, user_input: str) -> str:
        """CLI entry point — sync facade over the async turn pipeline.

        The pipeline (`evaluate_and_respond`) is natively async so the WS
        handler can `await` it directly without a thread hop. The CLI has
        no running event loop, so bridging with `asyncio.run()` here is
        free (this is exactly what happened implicitly before via
        `tools.async_utils.run_async`).
        """
        return asyncio.run(self._run_async(user_input))

    async def _run_async(self, user_input: str) -> str:
        if self.current_state == State.LOAD_SCENE:
            self.turn_count = 0
            return self.load_scene("restaurant_l1")

        if not user_input.strip():
            return "Please say something or choose A/B/C."

        # Delegate to shared pipeline (turn limits enforced inside process_turn)
        result = await self.process_turn(user_input)

        # Grant turn-level rewards (XP, achievements) in CLI path as well
        self.process_turn_rewards(result.eval_result, user_input)

        # CLI-specific: build scene completion summary
        if result.scene_just_completed:
            completion_rewards = self.process_scene_complete_rewards()
            duration = int(time.time() - self.session_start_time)
            mastery_after = {
                f"{cat}:{key}": score
                for cat, items in self.memory.mastery.items()
                for key, score in items.items()
            }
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

            result_parts = ["Great job! ✨\n"]
            if summary.new_words_learned:
                result_parts.append(f"📝 今天学会的词汇：{', '.join(summary.new_words_learned)}")
            if summary.patterns_practiced:
                result_parts.append(f"💬 练习的句型：{', '.join(summary.patterns_practiced)}")
            if summary.shareable_sentence:
                result_parts.append(f"⭐ 今天学会的句子：{summary.shareable_sentence}")
            result_parts.append(
                f"📈 场景完成 +{completion_rewards['xp_granted']['amount']} XP "
                f"(Total: {completion_rewards['xp_granted']['total_xp']})"
            )
            result_parts.append(f"🔥 连续学习：{streak_days} 天")
            if new_milestones:
                result_parts.append(f"🏅 达成里程碑：{new_milestones[-1]} 天连续学习！")
            result_parts.append(f"\n{summary.encouragement_zh}")
            result_parts.append("\n输入 /scene [场景名] 继续练习。")
            return "\n".join(result_parts)

        return result.coach_reply

    def _check_turn_limits(self) -> str | None:
        """Increment turn count and return a limit message if exceeded."""
        self.turn_count += 1

        max_rounds = self.context.get("success_condition", {}).get("maxRounds", 6)
        if self.turn_count > max_rounds and not self.context.get("scene_complete"):
            self.context["scene_complete"] = True
            return (
                "Great job! You've practiced enough for this round. ✨\n"
                "Type /scene [name] to continue."
            )

        if self.turn_count >= self.MAX_TURNS:
            self.current_state = State.LOAD_SCENE
            return (
                "Session limit reached. Let's take a break! 🌟\n"
                "Type /scene [name] to start a new session."
            )
        return None

    async def evaluate_and_respond(self, user_input: str) -> TurnResult:
        """Fast path: evaluate + coach reply only (no persistence). For WS low latency.

        Non-streaming convenience wrapper around `evaluate_and_respond_stream`
        — consumes it fully and returns only the final result. Used by the
        CLI and anywhere that doesn't need incremental delivery.
        """
        result = None
        async for _kind, payload in self.evaluate_and_respond_stream(user_input):
            result = payload
        return result

    async def evaluate_and_respond_stream(self, user_input: str):
        """Streaming variant of `evaluate_and_respond` — the source of truth.

        Yields:
          ("eval", TurnResult) — once, as soon as the evaluation is known.
              For turn-limit / fast-path / cache hits this happens
              immediately with `coach_reply` already fully populated. For
              the LLM fallback path this happens once the model's JSON
              evaluation header is parsed, with `coach_reply` still empty
              — the text follows as "delta" chunks.
          ("delta", str) — zero or more coach_reply text chunks. Only
              emitted on the LLM fallback path (never for fast-path/cache
              hits, since those already have the full text upfront).
          ("done", TurnResult) — once, always last, with `coach_reply`
              fully assembled either way.
        """
        limit_msg = self._check_turn_limits()
        if limit_msg:
            from models.schema import EvaluationResult
            dummy_eval = EvaluationResult(
                pass_=True,
                mistakes=[],
                translationese=False,
                improvement_point="",
                grammar_score=0.0,
                vocab_score=0.0,
                fluency_score=0.0,
                mastery_updates={},
                current_step=self.context.get("current_step", ""),
                scene_complete=self.context.get("scene_complete", False),
            )
            result = TurnResult(
                coach_reply=limit_msg,
                eval_result=dummy_eval,
                adaptive_decision=AdaptiveDecision(),
                translation_result={},
                eval_response_time=0.0,
                reflexion_context="",
                paradigm_instructions="",
                scene_just_completed=self.context.get("scene_complete", False),
            )
            yield ("eval", result)
            yield ("done", result)
            return

        self.dialogue_history.append(f"User: {user_input}")
        translation_result = self.translation_detector.detect(user_input)

        scene_data = getattr(self, "_variated_scene", None)
        from tools.choice_fastpath import normalize_text, try_choice_fast_turn, try_similarity_fast_turn
        from tools import response_cache

        fast = None
        if scene_data:
            fast = try_choice_fast_turn(scene_data, self.context, user_input)
            if fast is None:
                fast = try_similarity_fast_turn(scene_data, self.context, user_input)

        scene_id = self.context.get("scene_id", "")
        current_step = self.context.get("current_step", "")
        norm_input = normalize_text(user_input)

        cached = None
        if not fast:
            cached = response_cache.get(scene_id, current_step, norm_input)

        if fast or cached:
            eval_result, coach_reply = fast or cached
            eval_response_time = 0.01 if fast else 0.0
            self._apply_eval_to_context(eval_result)
            result = self._build_turn_result(
                eval_result, coach_reply, translation_result, eval_response_time
            )
            yield ("eval", result)
            yield ("done", result)
            return

        # LLM fallback — stream the coach_reply text as it arrives.
        state = {
            **self.context,
            "dialogue_history": "\n".join(self.dialogue_history[-6:]),
        }
        from agents.combined_turn_agent import CombinedTurnAgent
        if self._combined_agent is None:
            self._combined_agent = CombinedTurnAgent()

        t0 = time.time()
        eval_result = None
        reply_parts: list[str] = []
        async for kind, payload in self._combined_agent.areply_stream(user_input, state):
            if kind == "eval":
                eval_result = payload
                # Apply to context exactly once, as soon as we know it — the
                # "done" event below reuses this same applied state and must
                # NOT re-apply (consecutive_fail etc. would double-count).
                self._apply_eval_to_context(eval_result)
                partial = self._build_turn_result(
                    eval_result, "", translation_result, round(time.time() - t0, 3)
                )
                yield ("eval", partial)
            else:
                reply_parts.append(payload)
                yield ("delta", payload)

        coach_reply = "".join(reply_parts).strip() or "Let's keep practicing!"
        eval_response_time = round(time.time() - t0, 3)
        response_cache.put(scene_id, current_step, norm_input, eval_result, coach_reply)

        final_result = self._build_turn_result(
            eval_result, coach_reply, translation_result, eval_response_time
        )
        yield ("done", final_result)

    def _build_turn_result(
        self,
        eval_result: EvaluationResult,
        coach_reply: str,
        translation_result: dict,
        eval_response_time: float,
    ) -> TurnResult:
        """Build a TurnResult from already-applied context state.

        Does NOT call `_apply_eval_to_context` — callers must have applied
        `eval_result` to `self.context` exactly once before calling this,
        since that mutation (e.g. `consecutive_fail` increment) is not
        idempotent and this helper may be called more than once per turn
        (once for the early "eval" event, again for the final "done" event).
        """
        scene_just_completed = bool(self.context.get("scene_complete"))
        if scene_just_completed:
            self.current_state = State.LOAD_SCENE

        return TurnResult(
            coach_reply=coach_reply,
            eval_result=eval_result,
            adaptive_decision=AdaptiveDecision(),
            translation_result=translation_result,
            eval_response_time=eval_response_time,
            reflexion_context="",
            paradigm_instructions="",
            scene_just_completed=scene_just_completed,
        )

    def _apply_eval_to_context(self, eval_result: EvaluationResult) -> None:
        self.context["current_step"] = eval_result.current_step
        self.context["improvement_point"] = eval_result.improvement_point
        self.context["scene_complete"] = eval_result.scene_complete
        if eval_result.pass_:
            self.context["consecutive_fail"] = 0
        else:
            self.context["consecutive_fail"] += 1

    def complete_turn_bookkeeping(self, user_input: str, result: TurnResult) -> TurnResult:
        """Persistence + adaptive updates — run after user already saw the reply."""
        eval_result = result.eval_result
        translation_result = result.translation_result

        if translation_result.get("has_translation_tone"):
            pattern = translation_result.get("pattern") or "translationese"
            self.adaptive_engine.translationese_errors[pattern] = (
                self.adaptive_engine.translationese_errors.get(pattern, 0) + 1
            )
            self.reflexion.record_failure(
                error_type="translationese",
                error_pattern=pattern,
                context=self.context.get("scene_id", ""),
                correction="Avoid direct translation from Chinese",
                user_id="default",
            )

        error_type = None
        if not eval_result.pass_ and eval_result.mistakes:
            error_type = eval_result.mistakes[0]
        self.metrics.record_round(
            correct=eval_result.pass_,
            error_type=error_type,
            response_time=result.eval_response_time,
        )

        if not eval_result.pass_ and eval_result.improvement_point:
            self.reflexion.record_failure(
                error_type="grammar",
                error_pattern=user_input,
                context=self.context.get("scene_id", ""),
                correction=eval_result.improvement_point,
                user_id="default",
            )

        mastery_flat = {
            f"{cat}:{key}": score
            for cat, items in self.memory.mastery.items()
            for key, score in items.items()
        }
        adaptive_decision = self.adaptive_engine.adapt(eval_result, mastery_flat)
        self._last_adaptive_recommendations = adaptive_decision.recommendations

        state = {**self.context, "dialogue_history": "\n".join(self.dialogue_history[-6:])}
        self.memory.reply(user_input, eval_result=eval_result, state=state)

        self.session_events.append({
            "words": [w for w in state.get("required_words", []) if w in user_input.lower()],
            "pattern": state.get("required_patterns", [None])[0],
            "pass": eval_result.pass_,
        })
        self.adaptive_engine.save_state(self.memory)

        if result.scene_just_completed:
            scene_id = self.context.get("scene_id", "")
            self.completed_scenes.add(scene_id)
            self.metrics.end_session()
            self._generate_reflection(scene_id)

        result.adaptive_decision = adaptive_decision
        return result

    async def process_turn(self, user_input: str) -> TurnResult:
        """Full turn pipeline — used by CLI."""
        result = await self.evaluate_and_respond(user_input)
        return self.complete_turn_bookkeeping(user_input, result)

    def _generate_reflection(self, scene_id: str) -> None:
        """Generate session reflection after scene completion (episodic memory).

        Analyzes session_events to extract:
        - Error patterns (which mistakes repeated)
        - Strengths (which patterns/words were mastered)
        - Focus areas for next session

        Stores the reflection as a structured record in memory/reflections.jsonl.
        """
        if not self.session_events:
            return

        pass_count = sum(1 for e in self.session_events if e.get("pass", True))
        fail_count = len(self.session_events) - pass_count
        total = len(self.session_events)
        accuracy = round(pass_count / total, 2) if total > 0 else 0

        # Collect words and patterns practiced
        words_practiced = set()
        patterns_practiced = set()
        for event in self.session_events:
            for w in event.get("words", []):
                words_practiced.add(w)
            p = event.get("pattern")
            if p:
                patterns_practiced.add(p)

        # Identify weak areas from reflexion memories
        weak_areas = []
        recent_failures = self.reflexion.get_relevant_memories(context=scene_id, limit=3)
        for f in recent_failures:
            weak_areas.append(f.error_pattern)

        # Build reflection summary
        reflection = {
            "scene_id": scene_id,
            "timestamp": time.time(),
            "session_id": self.session_id,
            "accuracy": accuracy,
            "total_rounds": total,
            "pass_count": pass_count,
            "fail_count": fail_count,
            "words_practiced": sorted(words_practiced),
            "patterns_practiced": sorted(patterns_practiced),
            "weak_areas": weak_areas[:5],
            "recommendation": self._build_recommendation(
                accuracy, weak_areas, words_practiced, patterns_practiced
            ),
        }

        # Store reflection
        import json, os
        path = os.path.join(self.memory.base_path, "reflections.jsonl")
        safe_append_text(path, json.dumps(reflection, ensure_ascii=False) + "\n")

    def _build_recommendation(
        self, accuracy: float, weak_areas: list,
        words: set, patterns: set
    ) -> str:
        """Build a natural-language recommendation from session analysis."""
        parts = []

        if accuracy >= 0.8:
            parts.append("Great performance! ")
        elif accuracy >= 0.5:
            parts.append("Good progress. ")
        else:
            parts.append("Keep practicing — it gets easier! ")

        if weak_areas:
            parts.append(f"Focus on: {', '.join(weak_areas[:3])}. ")

        if accuracy < 0.6 and patterns:
            parts.append(f"Review pattern: {list(patterns)[0]}.")

        return "".join(parts).strip()

    def _update_learning_summary(self):
        """从 session_events 提取已练习内容和常见错误，压缩为摘要

        只有对话超过 8 轮时才触发，且只在有新增内容时更新。

        NOTE: currently unreachable — its only caller (`_build_context`,
        which fed a `ContextEngineer`-assembled prompt) was removed as dead
        code since nothing in the live turn pipeline used it. Kept here
        (rather than deleted) since `self.learning_summary` + this method
        are a self-contained, potentially reusable building block — but
        don't assume it runs today without wiring it back into a caller.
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
            "all_scene_count": 17,
            "last_eval_scores": {
                "grammar": grammar,
                "vocab": vocab,
                "fluency": fluency,
            },
        }
        new_achievements = self.achievement_manager.check_all(ach_context)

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
            "all_scene_count": 17,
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
            "sentence": entry.full_sentence,
            "key_words": entry.words,
            "scene_id": entry.scene_id,
            "scene_name": self.context.get("name", entry.scene_id),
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
