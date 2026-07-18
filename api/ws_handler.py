"""WebSocket handler for /ws/practice — bridges frontend to Orchestrator."""

import asyncio
import json
import logging
import os
import uuid
from typing import Dict, Optional

from fastapi import WebSocket, WebSocketDisconnect

from agents.memory_agent import MemoryAgent
from orchestrator import Orchestrator
from adaptive.scene_matcher import SceneMatcher, MatchMode
from api.auth import decode_access_token, extract_bearer_token
from api.errors import GENERIC_INTERNAL_MESSAGE, GENERIC_RATE_LIMIT_MESSAGE
from api.metrics_registry import metrics
from api.rate_limit import llm_limiter, ws_limiter
from api.user_context import resolve_user_memory_path
from config import settings
from tools.validation import (
    ValidationError,
    validate_description,
    validate_scene_id,
    validate_user_input,
)

logger = logging.getLogger(__name__)


class PracticeSession:
    """Wraps an Orchestrator instance for a single WebSocket connection."""

    def __init__(self, session_id: str, user_id: str):
        memory_path = resolve_user_memory_path(user_id)
        os.makedirs(memory_path, exist_ok=True)

        self.session_id = session_id
        self.user_id = user_id
        # Coach/Evaluator agents are unused on the live turn path (CombinedTurnAgent
        # is created lazily only for L2+ LLM fallback). Skip constructing them so
        # scene start stays cheap for L1 choice mode.
        self.memory = MemoryAgent("Memory", base_path=memory_path)
        self.orchestrator = Orchestrator(None, None, self.memory)
        self.scene_loaded = False
        self.scene_matcher = SceneMatcher(base_path=self.memory.base_path)


class PracticeWsManager:
    """Manages active WebSocket practice sessions."""

    def __init__(self):
        self.sessions: Dict[str, PracticeSession] = {}

    def create_session(self, user_id: str) -> str:
        sid = str(uuid.uuid4())
        self.sessions[sid] = PracticeSession(session_id=sid, user_id=user_id)
        metrics.inc("ws_sessions_created")
        return sid

    def get_session(self, session_id: str) -> Optional[PracticeSession]:
        return self.sessions.get(session_id)

    def remove_session(self, session_id: str):
        if session_id in self.sessions:
            self.sessions.pop(session_id, None)
            metrics.inc("ws_sessions_removed")

    @property
    def active_count(self) -> int:
        return len(self.sessions)


manager = PracticeWsManager()


def _resolve_ws_user_id(ws: WebSocket) -> str:
    """Extract user id from WS query token or dev-mode default."""
    token = ws.query_params.get("token")
    if token:
        return decode_access_token(token).user_id

    if settings.auth_required:
        raise PermissionError("Authentication required")

    return settings.default_user_id


def _rate_limit_key(ws: WebSocket, user_id: str) -> str:
    client = ws.client
    host = client.host if client else "unknown"
    return f"ws:{user_id}:{host}"


async def handle_practice_ws(ws: WebSocket):
    """Main WebSocket handler for practice sessions."""
    user_id: str
    try:
        user_id = _resolve_ws_user_id(ws)
    except Exception:
        await ws.close(code=4001, reason="Authentication required")
        return

    await ws.accept()
    session_id: Optional[str] = None
    rate_key = _rate_limit_key(ws, user_id)
    metrics.inc("ws_connections_total")
    metrics.set_gauge("ws_active_sessions", manager.active_count)

    try:
        while True:
            if not ws_limiter.is_allowed(rate_key):
                await ws.send_json({
                    "type": "error",
                    "code": "RATE_LIMITED",
                    "message": GENERIC_RATE_LIMIT_MESSAGE,
                })
                continue

            raw = await ws.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type")

            if msg_type == "start":
                session_id = manager.create_session(user_id)
                session = manager.get_session(session_id)
                scene_id = msg.get("sceneId", "restaurant_l1")

                try:
                    scene_id = validate_scene_id(scene_id)
                except ValidationError as e:
                    await ws.send_json({
                        "type": "error",
                        "code": "INVALID_SCENE_ID",
                        "message": str(e),
                    })
                    continue

                try:
                    init_reply = session.orchestrator.load_scene(scene_id)
                except (FileNotFoundError, ValidationError) as e:
                    logger.warning("Failed to load scene %s: %s", scene_id, e)
                    await ws.send_json({
                        "type": "error",
                        "code": "SCENE_NOT_FOUND",
                        "message": f"Scene '{scene_id}' not found.",
                    })
                    continue

                session.scene_loaded = True
                mode = session.orchestrator.context.get("mode", "choice")
                hints = _scene_hints(session.orchestrator)

                choices = _build_choices(session, init_reply)
                # Single message — faster first paint (choices + greeting together)
                await ws.send_json({
                    "type": "session_ready",
                    "sessionId": session_id,
                    "mode": mode,
                    "goal": hints["goal"],
                    "vocabHints": hints["vocabHints"],
                    "patternHints": hints["patternHints"],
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

                if not llm_limiter.is_allowed(rate_key):
                    await ws.send_json({
                        "type": "error",
                        "code": "RATE_LIMITED",
                        "message": GENERIC_RATE_LIMIT_MESSAGE,
                    })
                    continue

                user_text = msg.get("text", "")
                if msg_type == "user_choice":
                    user_text = msg.get("text", msg.get("choice", ""))

                try:
                    user_text = validate_user_input(user_text)
                except ValidationError as e:
                    await ws.send_json({
                        "type": "error",
                        "code": "INPUT_TOO_LONG",
                        "message": str(e),
                    })
                    continue

                metrics.inc("ws_turns_total")
                await _process_turn(ws, session, user_text)

            elif msg_type == "scene_random":
                if not session_id:
                    session_id = manager.create_session(user_id)
                session = manager.get_session(session_id)
                result = session.scene_matcher.match(MatchMode.RANDOM)
                await ws.send_json({
                    "type": "scene_matched",
                    "mode": "random",
                    "sceneId": result.scene_id,
                    "sceneName": result.name,
                    "icon": result.icon,
                    "difficulty": result.difficulty,
                    "estimatedMinutes": result.estimated_minutes,
                    "matchReason": result.match_reason,
                    "theme": result.theme,
                    "sessionId": session_id,
                })

            elif msg_type == "scene_custom":
                if not session_id:
                    session_id = manager.create_session(user_id)
                session = manager.get_session(session_id)
                user_desc = msg.get("description", "")
                try:
                    user_desc = validate_description(user_desc)
                except ValidationError as e:
                    await ws.send_json({
                        "type": "error",
                        "code": "MISSING_DESC",
                        "message": str(e),
                    })
                    continue
                result = session.scene_matcher.custom_match(user_desc)
                await ws.send_json({
                    "type": "scene_matched",
                    "mode": "custom",
                    "userDescription": user_desc,
                    "sceneId": result.scene_id,
                    "sceneName": result.name,
                    "icon": result.icon,
                    "difficulty": result.difficulty,
                    "estimatedMinutes": result.estimated_minutes,
                    "matchReason": result.match_reason,
                    "theme": result.theme,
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
                    "sentence": result["sentence"],
                    "keyWords": result["key_words"],
                    "sceneId": result["scene_id"],
                    "sceneName": result["scene_name"],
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
                    try:
                        scene_id = validate_scene_id(scene_id)
                    except ValidationError as e:
                        await ws.send_json({
                            "type": "error",
                            "code": "INVALID_SCENE_ID",
                            "message": str(e),
                        })
                        continue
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
        logger.info("WebSocket client disconnected (user=%s)", user_id)
    except Exception as e:
        logger.exception("WebSocket error (user=%s)", user_id)
        metrics.inc("ws_errors_total")
        try:
            await ws.send_json({
                "type": "error",
                "code": "INTERNAL",
                "message": GENERIC_INTERNAL_MESSAGE,
            })
        except Exception:
            pass
    finally:
        if session_id:
            manager.remove_session(session_id)
        metrics.set_gauge("ws_active_sessions", manager.active_count)


def _build_encouragement(pass_: bool, overall: int) -> tuple[str, str]:
    """Return (cn, en) encouragement based on result."""
    if pass_:
        if overall >= 90:
            return "太棒了！发音和表达都很地道！", "Excellent! Your expression sounds very natural."
        if overall >= 70:
            return "不错，继续保持！", "Good job, keep it up!"
        return "答对了，还可以更自然哦。", "Correct! Let's make it even more natural."
    if overall >= 50:
        return "接近了，再看看改进点。", "Close! Check the improvement tip."
    return "别灰心，多练几次就会了。", "Don't give up — practice makes perfect."


async def _process_turn(ws: WebSocket, session: PracticeSession, user_text: str):
    """Process one user turn — send eval + coach reply first, bookkeeping after."""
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

    await ws.send_json({"type": "processing"})
    logger.info("Processing turn for user=%s scene=%s", session.user_id, context.get("scene_id"))

    result = None
    streamed_any = False
    try:
        async for kind, payload in orch.evaluate_and_respond_stream(user_text):
            if kind == "eval":
                result = payload
                eval_result = result.eval_result
                translation_result = result.translation_result
                # Fast feedback first — user sees pass/fail before the coach
                # reply text (which may still be streaming in) or persistence/XP.
                await ws.send_json({
                    "type": "evaluation",
                    "pass": eval_result.pass_,
                    "mistakes": eval_result.mistakes,
                    "grammarScore": eval_result.grammar_score,
                    "vocabScore": eval_result.vocab_score,
                    "fluencyScore": eval_result.fluency_score,
                    "improvementPoint": eval_result.improvement_point or None,
                    "translationTone": translation_result.get("has_translation_tone", False),
                    "translationDetail": {
                        "category": translation_result.get("category", ""),
                        "pattern": translation_result.get("pattern", ""),
                        "suggestion": translation_result.get("suggestion", ""),
                        "confidence": translation_result.get("confidence", 0),
                    } if translation_result.get("has_translation_tone", False) else None,
                    "masteryUpdates": eval_result.mastery_updates,
                })
            elif kind == "delta":
                # Only the LLM fallback path emits deltas; fast-path/cache
                # hits go straight from "eval" to "done" with no deltas.
                if result is not None and not result.scene_just_completed:
                    streamed_any = True
                    await ws.send_json({"type": "coach_reply_delta", "textChunk": payload})
            elif kind == "done":
                result = payload
    except Exception as e:
        logger.exception("Turn processing failed for user=%s", session.user_id)
        await ws.send_json({
            "type": "error",
            "code": "LLM_ERROR",
            "message": (
                "AI service error. Check XIAOMI_API_KEY / XIAOMI_MODEL in .env. "
                f"Detail: {type(e).__name__}"
            ),
        })
        return

    eval_result = result.eval_result

    if not result.scene_just_completed:
        choices = _build_choices(session, result.coach_reply)
        metadata = {
            "currentStep": context.get("current_step", ""),
            "sceneComplete": False,
            "improvementPoint": eval_result.improvement_point or None,
            "consecutiveFail": context.get("consecutive_fail", 0),
        }
        if streamed_any:
            # Text was already delivered as coach_reply_delta chunks — just
            # signal completion + send choices/metadata.
            await ws.send_json({
                "type": "coach_reply_done",
                "choices": choices,
                "metadata": metadata,
            })
        else:
            # Fast-path/cache hit — full text was never streamed, send it
            # in one shot exactly like before (frontend already knows this
            # message type).
            await ws.send_json({
                "type": "coach_reply",
                "text": result.coach_reply,
                "choices": choices,
                "metadata": metadata,
            })

    try:
        result = await asyncio.to_thread(orch.complete_turn_bookkeeping, user_text, result)
    except Exception:
        logger.exception("Turn bookkeeping failed for user=%s", session.user_id)

    rewards = orch.process_turn_rewards(eval_result, user_text)
    score = rewards["score"]
    enc_cn, enc_en = _build_encouragement(eval_result.pass_, score["overall"])

    await ws.send_json({
        "type": "xp_granted",
        "xp": rewards["xp_granted"]["amount"],
        "newTotal": rewards["xp_granted"]["total_xp"],
        "levelUp": False,
        "newLevel": rewards["xp_granted"]["current_level"],
        "score": score["overall"],
        "encouragementCn": enc_cn,
        "encouragementEn": enc_en,
        "grammarScore": score["grammar"] / 100.0,
        "vocabScore": score["vocab"] / 100.0,
        "fluencyScore": score["fluency"] / 100.0,
    })

    await ws.send_json({
        "type": "turn_score",
        "score": score["overall"],
        "encouragementCn": enc_cn,
        "encouragementEn": enc_en,
        "grammarScore": score["grammar"] / 100.0,
        "vocabScore": score["vocab"] / 100.0,
        "fluencyScore": score["fluency"] / 100.0,
    })

    if rewards["new_achievements"]:
        await ws.send_json({
            "type": "achievement_unlocked",
            "achievements": rewards["new_achievements"],
        })

    if result.scene_just_completed:
        completion_rewards = orch.process_scene_complete_rewards()
        comp_xp = completion_rewards["xp_granted"]
        comp_enc_cn, comp_enc_en = _build_encouragement(True, 100)

        await ws.send_json({
            "type": "xp_granted",
            "xp": comp_xp["amount"],
            "newTotal": comp_xp["total_xp"],
            "levelUp": False,
            "newLevel": comp_xp["current_level"],
            "score": score["overall"],
            "encouragementCn": comp_enc_cn,
            "encouragementEn": comp_enc_en,
            "grammarScore": score["grammar"] / 100.0,
            "vocabScore": score["vocab"] / 100.0,
            "fluencyScore": score["fluency"] / 100.0,
        })

        if completion_rewards["new_achievements"]:
            await ws.send_json({
                "type": "achievement_unlocked",
                "achievements": completion_rewards["new_achievements"],
            })

        level_info = orch.xp_manager.get_level_info()
        completion_text = [
            "Great job! \u2728",
            "",
            f"\U0001f4ca Scene complete! +{comp_xp['amount']} XP",
            f"\U0001f31f Lv.{level_info['current_level']} | Total: {comp_xp['total_xp']} XP",
            "",
            "Tap back to choose another scene.",
        ]
        await ws.send_json({
            "type": "scene_completed",
            "text": "\n".join(completion_text),
            "xpGranted": comp_xp,
            "metadata": {
                "currentStep": context.get("current_step", ""),
                "sceneComplete": True,
                "improvementPoint": None,
                "consecutiveFail": 0,
            },
        })
        return


def _scene_hints(orch) -> dict:
    """Resolved vocabulary / pattern hints for the active session."""
    words = [
        w for w in orch.context.get("required_words", [])
        if isinstance(w, str) and w and not w.startswith("{")
    ]
    patterns = [
        p for p in orch.context.get("required_patterns", [])
        if isinstance(p, str) and p
    ]
    return {
        "vocabHints": words,
        "patternHints": patterns,
        "goal": orch.context.get("goal", ""),
    }


def _build_choices(session: PracticeSession, coach_text: str) -> Optional[list]:
    """Build A/B/C choices for choice mode based on current progression step."""
    orch = session.orchestrator
    if orch.context.get("mode") != "choice":
        return None

    scene_data = getattr(orch, "_variated_scene", None)
    if not scene_data:
        return None

    from tools.choice_fastpath import build_choices
    return build_choices(scene_data, orch.context.get("current_step", ""))
