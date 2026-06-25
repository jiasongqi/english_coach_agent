"""WebSocket handler for /ws/practice — bridges frontend to Orchestrator."""

import asyncio
import json
import logging
import uuid
from typing import Dict, Optional

from fastapi import WebSocket, WebSocketDisconnect

from agents.coach_agent import CoachAgent
from agents.evaluator_agent import EvaluatorAgent
from agents.memory_agent import MemoryAgent
from orchestrator import Orchestrator
from adaptive.scene_matcher import SceneMatcher, MatchMode

logger = logging.getLogger(__name__)


class PracticeSession:
    """Wraps an Orchestrator instance for a single WebSocket connection."""

    def __init__(self):
        self.coach = CoachAgent("Coach")
        self.evaluator = EvaluatorAgent("Evaluator")
        self.memory = MemoryAgent("Memory")
        self.orchestrator = Orchestrator(self.coach, self.evaluator, self.memory)
        self.scene_loaded = False
        self.scene_matcher = SceneMatcher(
            base_path=self.memory.base_path,
        )


class PracticeWsManager:
    """Manages active WebSocket practice sessions."""

    def __init__(self):
        self.sessions: Dict[str, PracticeSession] = {}

    def create_session(self) -> str:
        sid = str(uuid.uuid4())[:8]
        self.sessions[sid] = PracticeSession()
        return sid

    def get_session(self, session_id: str) -> Optional[PracticeSession]:
        return self.sessions.get(session_id)

    def remove_session(self, session_id: str):
        self.sessions.pop(session_id, None)


manager = PracticeWsManager()


async def handle_practice_ws(ws: WebSocket):
    """Main WebSocket handler for practice sessions."""
    await ws.accept()
    session_id: Optional[str] = None

    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type")

            if msg_type == "start":
                session_id = manager.create_session()
                session = manager.get_session(session_id)
                scene_id = msg.get("sceneId", "restaurant_l1")

                # Load scene via orchestrator
                try:
                    init_reply = session.orchestrator.load_scene(scene_id)
                except Exception as e:
                    await ws.send_json({
                        "type": "error",
                        "code": "SCENE_NOT_FOUND",
                        "message": f"Scene '{scene_id}' not found: {str(e)}",
                    })
                    continue

                mode = session.orchestrator.context.get("mode", "choice")

                await ws.send_json({
                    "type": "session_started",
                    "sessionId": session_id,
                    "mode": mode,
                    "xp": session.orchestrator.xp_manager.get_level_info(),
                    "achievements": session.orchestrator.achievement_manager.get_summary(),
                })

                # Send initial coach greeting
                choices = _build_choices(session, init_reply)
                await ws.send_json({
                    "type": "coach_reply",
                    "text": init_reply,
                    "choices": choices,
                    "metadata": {
                        "currentStep": session.orchestrator.context.get("current_step", ""),
                        "sceneComplete": False,
                        "improvementPoint": None,
                        "consecutiveFail": 0,
                    },
                })

            elif msg_type in ("user_input", "user_choice"):
                if not session_id:
                    await ws.send_json({
                        "type": "error",
                        "code": "NO_SESSION",
                        "message": "No active session. Send {type:'start'} first.",
                    })
                    continue

                session = manager.get_session(session_id)
                if not session:
                    await ws.send_json({
                        "type": "error",
                        "code": "SESSION_EXPIRED",
                        "message": "Session expired.",
                    })
                    continue

                user_text = msg.get("text", "")
                if msg_type == "user_choice":
                    user_text = msg.get("text", msg.get("choice", ""))

                # Run through orchestrator (evaluator + adaptive + memory + coach)
                # We need to intercept intermediate results for the frontend
                await _process_turn(ws, session, user_text)

            elif msg_type == "scene_random":
                if not session_id:
                    session_id = manager.create_session()
                session = manager.get_session(session_id)
                scene_id = msg.get("sceneId")  # optional hint
                result = session.scene_matcher.match(MatchMode.RANDOM)
                await ws.send_json({
                    "type": "scene_matched",
                    "mode": "random",
                    "scene": {
                        "sceneId": result.scene_id,
                        "name": result.name,
                        "icon": result.icon,
                        "difficulty": result.difficulty,
                        "painLevel": result.pain_level,
                        "matchReason": result.match_reason,
                        "theme": result.theme,
                    },
                    "sessionId": session_id,
                })

            elif msg_type == "scene_custom":
                if not session_id:
                    session_id = manager.create_session()
                session = manager.get_session(session_id)
                user_desc = msg.get("description", "")
                if not user_desc.strip():
                    await ws.send_json({
                        "type": "error",
                        "code": "MISSING_DESC",
                        "message": "Please provide a scenario description.",
                    })
                    continue
                result = session.scene_matcher.custom_match(user_desc)
                await ws.send_json({
                    "type": "scene_matched",
                    "mode": "custom",
                    "userDescription": user_desc,
                    "scene": {
                        "sceneId": result.scene_id,
                        "name": result.name,
                        "icon": result.icon,
                        "difficulty": result.difficulty,
                        "painLevel": result.pain_level,
                        "matchReason": result.match_reason,
                        "theme": result.theme,
                    },
                    "sessionId": session_id,
                })

            elif msg_type == "add_to_notebook":
                if not session_id:
                    await ws.send_json({
                        "type": "error",
                        "code": "NO_SESSION",
                        "message": "No active session.",
                    })
                    continue
                session = manager.get_session(session_id)
                if not session:
                    await ws.send_json({
                        "type": "error",
                        "code": "SESSION_EXPIRED",
                        "message": "Session expired.",
                    })
                    continue
                result = session.orchestrator.add_to_notebook(
                    scene_id=msg.get("sceneId", session.orchestrator.context.get("scene_id", "")),
                    full_sentence=msg.get("fullSentence") or msg.get("sentence") or "",
                    words=msg.get("words") or msg.get("keyWords") or [],
                    translation=msg.get("translation", ""),
                )
                await ws.send_json({
                    "type": "notebook_added",
                    "entryId": result["entry_id"],
                    "words": result["words"],
                    "xpGranted": result["xp_granted"],
                })

            elif msg_type == "mark_word_mastered":
                if not session_id:
                    await ws.send_json({
                        "type": "error",
                        "code": "NO_SESSION",
                        "message": "No active session.",
                    })
                    continue
                session = manager.get_session(session_id)
                if not session:
                    await ws.send_json({
                        "type": "error",
                        "code": "SESSION_EXPIRED",
                        "message": "Session expired.",
                    })
                    continue
                entry_id = msg.get("entryId", "")
                result = session.orchestrator.mark_word_mastered(entry_id)
                if result:
                    await ws.send_json({
                        "type": "word_mastered",
                        "entryId": entry_id,
                        "xpGranted": result["xp_granted"],
                    })
                else:
                    await ws.send_json({
                        "type": "error",
                        "code": "ENTRY_NOT_FOUND",
                        "message": f"Entry '{entry_id}' not found.",
                    })

            elif msg_type == "get_xp":
                if not session_id:
                    await ws.send_json({
                        "type": "error",
                        "code": "NO_SESSION",
                        "message": "No active session.",
                    })
                    continue
                session = manager.get_session(session_id)
                if not session:
                    await ws.send_json({
                        "type": "error",
                        "code": "SESSION_EXPIRED",
                        "message": "Session expired.",
                    })
                    continue
                await ws.send_json({
                    "type": "xp_summary",
                    "data": session.orchestrator.get_xp_summary(),
                })

            elif msg_type == "get_achievements":
                if not session_id:
                    await ws.send_json({
                        "type": "error",
                        "code": "NO_SESSION",
                        "message": "No active session.",
                    })
                    continue
                session = manager.get_session(session_id)
                if not session:
                    await ws.send_json({
                        "type": "error",
                        "code": "SESSION_EXPIRED",
                        "message": "Session expired.",
                    })
                    continue
                await ws.send_json({
                    "type": "achievement_summary",
                    "data": session.orchestrator.get_achievement_summary(),
                })

            elif msg_type == "get_mistakes":
                if not session_id:
                    await ws.send_json({
                        "type": "error",
                        "code": "NO_SESSION",
                        "message": "No active session.",
                    })
                    continue
                session = manager.get_session(session_id)
                if not session:
                    await ws.send_json({
                        "type": "error",
                        "code": "SESSION_EXPIRED",
                        "message": "Session expired.",
                    })
                    continue
                scene_id = msg.get("sceneId")
                if scene_id:
                    data = session.orchestrator.get_mistakes_by_scene(scene_id)
                else:
                    data = session.orchestrator.get_mistake_book_summary()
                await ws.send_json({
                    "type": "mistake_book",
                    "sceneId": scene_id,
                    "data": data,
                })

            elif msg_type == "get_scenes":
                await ws.send_json({
                    "type": "all_scenes",
                    "scenes": SceneMatcher().get_all_scenes(),
                })

            elif msg_type == "end":
                if session_id:
                    manager.remove_session(session_id)
                await ws.send_json({"type": "session_ended", "reason": "user_ended"})
                break

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.exception("WebSocket error")
        try:
            await ws.send_json({
                "type": "error",
                "code": "INTERNAL",
                "message": str(e),
            })
        except Exception:
            pass
    finally:
        if session_id:
            manager.remove_session(session_id)


async def _process_turn(ws: WebSocket, session: PracticeSession, user_text: str):
    """Process one user turn: evaluate → adapt → memory → coach, send messages."""
    orch = session.orchestrator
    context = orch.context

    if not user_text.strip():
        await ws.send_json({
            "type": "coach_reply",
            "text": "Please say something or choose A/B/C.",
            "choices": None,
            "metadata": {
                "currentStep": context.get("current_step", ""),
                "sceneComplete": False,
                "improvementPoint": None,
                "consecutiveFail": context.get("consecutive_fail", 0),
            },
        })
        return

    orch.dialogue_history.append(f"User: {user_text}")
    history_str = "\n".join(orch.dialogue_history[-6:])

    state = {**context, "dialogue_history": history_str}

    # TranslationDetector
    translation_result = orch.translation_detector.detect(user_text)
    if translation_result["has_translation_tone"]:
        pattern = translation_result["pattern"]
        orch.adaptive_engine.translationese_errors[pattern] = (
            orch.adaptive_engine.translationese_errors.get(pattern, 0) + 1
        )

    # Evaluator
    eval_result = await asyncio.to_thread(
        session.evaluator.reply, user_text, state=state
    )

    # Send evaluation to frontend (enhanced with translation details + score)
    await ws.send_json({
        "type": "evaluation",
        "pass": eval_result.pass_,
        "mistakes": eval_result.mistakes,
        "grammarScore": eval_result.grammar_score,
        "vocabScore": eval_result.vocab_score,
        "fluencyScore": eval_result.fluency_score,
        "translationTone": translation_result["has_translation_tone"],
        "translationDetail": {
            "category": translation_result.get("category", ""),
            "pattern": translation_result.get("pattern", ""),
            "suggestion": translation_result.get("suggestion", ""),
            "confidence": translation_result.get("confidence", 0),
        } if translation_result["has_translation_tone"] else None,
        "masteryUpdates": eval_result.mastery_updates,
    })

    # Update context
    context["current_step"] = eval_result.current_step
    context["improvement_point"] = eval_result.improvement_point
    context["scene_complete"] = eval_result.scene_complete
    if eval_result.pass_:
        context["consecutive_fail"] = 0
    else:
        context["consecutive_fail"] = context.get("consecutive_fail", 0) + 1

    # ---- XP + Achievement rewards (new) ----
    rewards = orch.process_turn_rewards(eval_result, user_text)

    # Send XP granted notification
    await ws.send_json({
        "type": "xp_granted",
        "action": rewards["xp_granted"]["action"],
        "amount": rewards["xp_granted"]["amount"],
        "totalXp": rewards["xp_granted"]["total_xp"],
        "currentLevel": rewards["xp_granted"]["current_level"],
        "levelProgress": rewards["xp_granted"]["level_progress"],
    })

    # Send score card
    await ws.send_json({
        "type": "turn_score",
        "overall": rewards["score"]["overall"],
        "grammar": rewards["score"]["grammar"],
        "vocab": rewards["score"]["vocab"],
        "fluency": rewards["score"]["fluency"],
    })

    # Send newly unlocked achievements
    for ach in rewards["new_achievements"]:
        await ws.send_json({
            "type": "achievement_unlocked",
            "achievementId": ach["achievementId"],
            "nameZh": ach["nameZh"],
            "icon": ach["icon"],
            "descriptionZh": ach["descriptionZh"],
        })

    # Adaptive engine
    mastery_state = {
        f"{cat}:{key}": score
        for cat, items in session.memory.mastery.items()
        for key, score in items.items()
    }
    adaptive_decision = await asyncio.to_thread(
        orch.adaptive_engine.adapt, eval_result, mastery_state
    )

    # Memory
    await asyncio.to_thread(
        session.memory.reply, user_text, eval_result=eval_result, state=state
    )

    # Persist adaptive state
    await asyncio.to_thread(
        orch.adaptive_engine.save_state, session.memory
    )

    # Scene complete?
    if context.get("scene_complete"):
        # Grant scene completion rewards
        completion_rewards = orch.process_scene_complete_rewards()

        # Send XP for scene completion
        await ws.send_json({
            "type": "xp_granted",
            "action": completion_rewards["xp_granted"]["action"],
            "amount": completion_rewards["xp_granted"]["amount"],
            "totalXp": completion_rewards["xp_granted"]["total_xp"],
            "currentLevel": completion_rewards["xp_granted"]["current_level"],
            "levelProgress": completion_rewards["xp_granted"]["level_progress"],
        })

        # Send newly unlocked achievements from scene complete
        for ach in completion_rewards["new_achievements"]:
            await ws.send_json({
                "type": "achievement_unlocked",
                "achievementId": ach["achievementId"],
                "nameZh": ach["nameZh"],
                "icon": ach["icon"],
                "descriptionZh": ach["descriptionZh"],
            })

        # Build enhanced completion message with XP info
        level_info = orch.xp_manager.get_level_info()
        completion_text = [
            "Great job! \u2728",
            "",
            f"\U0001f4ca Scene complete! +{completion_rewards['xp_granted']['amount']} XP",
            f"\U0001f31f Lv.{level_info['current_level']} | Total: {completion_rewards['xp_granted']['total_xp']} XP",
            "",
            "Tap back to choose another scene.",
        ]
        await ws.send_json({
            "type": "scene_completed",
            "text": "\n".join(completion_text),
            "xpGranted": completion_rewards["xp_granted"],
            "metadata": {
                "currentStep": context.get("current_step", ""),
                "sceneComplete": True,
                "improvementPoint": None,
                "consecutiveFail": 0,
            },
        })
        return

    # Coach
    coach_state = {
        **context,
        "dialogue_history": history_str,
        "pending_reviews": adaptive_decision.pending_reviews,
        "recommendations": adaptive_decision.recommendations,
    }
    if adaptive_decision.pending_reviews:
        coach_state["priority"] = "review"

    coach_reply = await asyncio.to_thread(
        session.coach.reply, user_text, state=coach_state
    )

    # Build choices for choice mode
    choices = _build_choices(session, coach_reply)

    await ws.send_json({
        "type": "coach_reply",
        "text": coach_reply,
        "choices": choices,
        "metadata": {
            "currentStep": context.get("current_step", ""),
            "sceneComplete": False,
            "improvementPoint": eval_result.improvement_point,
            "consecutiveFail": context.get("consecutive_fail", 0),
        },
    })


def _build_choices(session: PracticeSession, coach_text: str) -> Optional[list]:
    """Build A/B/C choices for choice mode based on current progression step."""
    orch = session.orchestrator
    if orch.context.get("mode") != "choice":
        return None

    scene_id = orch.context.get("scene_id", "")
    current_step = orch.context.get("current_step", "")

    # Load scene YAML to get expected answers
    import yaml, os
    scene_path = os.path.join(
        os.path.dirname(__file__), "..", "scenes", f"{scene_id}.yaml"
    )
    if not os.path.exists(scene_path):
        return None

    with open(scene_path, "r", encoding="utf-8") as f:
        scene_data = yaml.safe_load(f)

    # Find the expected answer for the current step
    progression = scene_data.get("progression", [])
    step_idx = 0
    for i, step in enumerate(progression):
        if step.get("id") == current_step:
            step_idx = i
            break

    dialogue = scene_data.get("dialogue_script", [])
    # Expected answers are at odd indices (1, 3, 5, ...)
    expected_idx = step_idx * 2 + 1
    if expected_idx >= len(dialogue):
        return None

    expected = dialogue[expected_idx].get("expected", "")
    if not expected:
        return None

    # A: correct, B: pattern error, C: vocab error
    pattern_error = expected.replace("I\'d like", "I like").replace("I am", "I")

    wrong_words = {
        "pizza": "rice", "juice": "water", "burger": "noodle",
        "apple": "banana", "milk": "coffee", "price": "money",
        "name": "age", "teacher": "student", "reading": "sleeping",
    }
    vocab_error = expected
    for correct, wrong in wrong_words.items():
        if correct in expected.lower():
            import re
            vocab_error = re.sub(correct, wrong, expected, flags=re.IGNORECASE)
            break

    return [
        {"label": "A", "text": expected},
        {"label": "B", "text": pattern_error},
        {"label": "C", "text": vocab_error},
    ]
