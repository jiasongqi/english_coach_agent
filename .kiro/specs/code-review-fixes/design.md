# Design Document: Code Review Fixes

## Overview

This design addresses 19 code review issues through a three-phase refactoring of the English Coach Agent system. The architecture is restructured around four key principles: native async, single turn-processing pipeline, component decomposition, and data integrity enforcement.

## Architecture

### High-Level Component Diagram

```
┌────────────────────────────────────────────────────────────┐
│                      Entry Points                          │
│   ┌──────────┐                    ┌─────────────────┐      │
│   │  CLI App │                    │   WS_Handler    │      │
│   │ (app.py) │                    │ (ws_handler.py) │      │
│   └────┬─────┘                    └───────┬─────────┘      │
│        │                                  │                │
│        └──────────────┬───────────────────┘                │
│                       ▼                                    │
│              ┌─────────────────┐                           │
│              │   Orchestrator  │  (≤150 LOC coordinator)   │
│              └───┬────┬────┬──┘                            │
│                  │    │    │                                │
│     ┌────────────┘    │    └────────────┐                  │
│     ▼                 ▼                 ▼                  │
│ ┌──────────┐  ┌──────────────┐  ┌──────────────┐          │
│ │  Session │  │    Turn      │  │   Reward     │          │
│ │  Manager │  │  Processor   │  │   Manager    │          │
│ └──────────┘  └──────────────┘  └──────────────┘          │
│                       │                                    │
│        ┌──────┬───────┼───────┬──────────┐                 │
│        ▼      ▼       ▼       ▼          ▼                 │
│   ┌───────┐┌─────┐┌──────┐┌──────┐┌──────────┐           │
│   │Coach  ││Eval ││Memory││Adapt ││Config    │           │
│   │Agent  ││Agent││Agent ││Engine││ (shared) │           │
│   └───────┘└─────┘└──────┘└──────┘└──────────┘           │
└────────────────────────────────────────────────────────────┘
```

### Key Architectural Decisions

1. **All agent reply() methods are `async def`** — eliminates `asyncio.run()` inside agents and `asyncio.to_thread()` in the WS handler.
2. **TurnProcessor is the single pipeline** — both CLI and WS call the same method; no duplicated business logic.
3. **SessionManager owns scene lifecycle** — scene loading, caching, round counting, completion detection, and state resets.
4. **RewardManager owns XP/achievements** — single responsibility for reward granting with idempotency guards.
5. **Shared `config.py`** — single source of truth for API keys, model names, and token budgets.
6. **Per-user directories with file locking** — MemoryAgent writes are serialized via `portalocker`.
7. **Coach prompt is static** — dynamic context injected in the user message only.


## File Change Summary

### New Files

| File | Purpose |
|------|---------|
| `config.py` | Shared API key, model name, token budget constants |
| `core/turn_processor.py` | Unified turn pipeline (evaluate → adapt → memory → coach) |
| `core/session_manager.py` | Scene lifecycle, caching, round tracking, completion |
| `core/reward_manager.py` | XP granting, achievement checks, idempotency guards |
| `core/__init__.py` | Package init |
| `prompts/coach_system.md` | Static coach system prompt (no placeholders) |

### Modified Files

| File | Changes |
|------|---------|
| `orchestrator.py` | Reduced to ≤150 LOC thin coordinator delegating to core modules |
| `agents/coach_agent.py` | `reply()` → `async def reply()`, static system prompt, dynamic user msg |
| `agents/evaluator_agent.py` | `reply()` → `async def reply()`, conservative fallback (pass\_=False, scores=0.5) |
| `agents/memory_agent.py` | Add file locking via portalocker, mastery score clamping |
| `app.py` | `async def main()` with `asyncio.run()`, calls TurnProcessor |
| `api/ws_handler.py` | Direct await (no to\_thread), message size limit, session restore, aligned field names |
| `api/server.py` | WebSocket max\_size config |
| `adaptive/engine.py` | Mastery clamping in adapt() |
| `adaptive/knowledge_graph.py` | No changes (already correct) |
| `tools/retry.py` | Async-compatible retry decorator |
| `frontend/src/services/wsClient.ts` | Session restore on reconnect |
| `frontend/src/stores/usePracticeStore.ts` | Aligned field names, isProcessing reset on disconnect |


## Components and Interfaces

### config.py (New)

```python
"""Shared configuration — single source of truth for API keys and model params."""

import os


class ConfigError(Exception):
    """Raised when required configuration is missing."""
    pass


def _require_env(key: str) -> str:
    value = os.environ.get(key, "").strip()
    if not value:
        raise ConfigError(
            f"Required environment variable '{key}' is not set. "
            f"Please set it before starting the application."
        )
    return value


# API Configuration
XIAOMI_API_KEY: str = _require_env("XIAOMI_API_KEY")
XIAOMI_BASE_URL: str = os.environ.get(
    "XIAOMI_BASE_URL", "https://token-plan-cn.xiaomimimo.com/v1"
)
MODEL_NAME: str = os.environ.get("XIAOMI_MODEL_NAME", "mimo-v2.5-pro")

# Token Budget
MAX_CONTEXT_TOKENS: int = int(os.environ.get("MAX_CONTEXT_TOKENS", "6000"))
RESERVED_OUTPUT_TOKENS: int = 2000
EFFECTIVE_CONTEXT_BUDGET: int = MAX_CONTEXT_TOKENS - RESERVED_OUTPUT_TOKENS

# Session Limits
ABSOLUTE_MAX_ROUNDS: int = 20
DEFAULT_CONTEXT_TURNS: int = 8

# WebSocket
WS_MAX_MESSAGE_SIZE: int = 64 * 1024  # 64 KB
```


### core/session_manager.py (New)

```python
"""SessionManager — scene lifecycle, caching, round tracking, completion detection."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

import yaml

from adaptive.knowledge_graph import KnowledgeGraph
from models.schema import SceneDefinition


@dataclass
class SessionState:
    """Mutable per-scene session state."""
    scene_id: str = ""
    scene_data: Optional[Dict] = None  # Cached parsed YAML
    round_count: int = 0
    consecutive_fail: int = 0
    scene_complete: bool = False
    scene_completed_processed: bool = False
    current_step: str = ""
    context: Dict = field(default_factory=dict)


class SessionManager:
    """Manages scene lifecycle, round counting, and completion detection."""

    def __init__(self, scenes_dir: str, knowledge_graph: KnowledgeGraph):
        self.scenes_dir = scenes_dir
        self.knowledge_graph = knowledge_graph
        self.state = SessionState()
        # Cross-scene state (preserved across scene transitions)
        self.completed_scenes: Set[str] = set()

    def load_scene(self, scene_id: str) -> Dict:
        """Load and cache scene YAML, reset per-scene state, populate knowledge graph.

        Returns:
            The full context dict for the loaded scene.

        Raises:
            FileNotFoundError: if scene YAML does not exist.
        """
        ...

    def increment_round(self) -> None:
        """Increment round counter by exactly 1."""
        ...

    def record_pass(self) -> None:
        """Reset consecutive_fail counter on pass."""
        ...

    def record_fail(self) -> None:
        """Increment consecutive_fail counter."""
        ...

    def check_completion(self, evaluator_scene_complete: bool) -> bool:
        """Determine if scene is complete based on evaluator signal or round limits.

        Returns True if:
        - evaluator says scene_complete=True, OR
        - round_count >= scene max_rounds, OR
        - round_count >= ABSOLUTE_MAX_ROUNDS (20)
        """
        ...

    def mark_scene_completed(self) -> bool:
        """Mark scene as completed. Returns False if already processed (idempotent).

        Sets scene_completed_processed=True. Returns True only on first call
        per scene completion.
        """
        ...

    def get_cached_scene_data(self) -> Optional[Dict]:
        """Return cached scene YAML data for choice building."""
        ...

    def get_scene_definition(self) -> Optional[SceneDefinition]:
        """Build SceneDefinition from cached data."""
        ...
```


### core/turn_processor.py (New)

```python
"""TurnProcessor — unified turn pipeline shared by CLI and WS."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import tiktoken

from agents.coach_agent import CoachAgent
from agents.evaluator_agent import EvaluatorAgent
from agents.memory_agent import MemoryAgent
from adaptive.engine import AdaptiveEngine, AdaptiveDecision
from config import EFFECTIVE_CONTEXT_BUDGET, DEFAULT_CONTEXT_TURNS, RESERVED_OUTPUT_TOKENS
from core.session_manager import SessionManager
from core.reward_manager import RewardManager
from models.schema import EvaluationResult

logger = logging.getLogger(__name__)


@dataclass
class TurnResult:
    """Structured result of a single turn processing."""
    eval_result: EvaluationResult
    coach_reply: str
    adaptive_decision: AdaptiveDecision
    turn_rewards: Dict
    scene_complete: bool = False
    scene_complete_rewards: Optional[Dict] = None
    force_completed: bool = False
    context_truncated: bool = False


class TurnProcessor:
    """Executes the evaluate → adapt → memory → coach pipeline for one turn."""

    def __init__(
        self,
        coach: CoachAgent,
        evaluator: EvaluatorAgent,
        memory: MemoryAgent,
        adaptive_engine: AdaptiveEngine,
        session_manager: SessionManager,
        reward_manager: RewardManager,
    ):
        self.coach = coach
        self.evaluator = evaluator
        self.memory = memory
        self.adaptive_engine = adaptive_engine
        self.session_manager = session_manager
        self.reward_manager = reward_manager
        self.dialogue_history: List[str] = []
        self.learning_summary: str = ""
        self._tokenizer = tiktoken.encoding_for_model("gpt-4")

    async def process_turn(self, user_input: str) -> TurnResult:
        """Process a single user turn through the full pipeline.

        Steps:
        1. Append to dialogue history
        2. Build context (with token budget enforcement)
        3. Run evaluator (async)
        4. Increment round, check completion
        5. Run adaptive engine
        6. Persist to memory
        7. Grant turn rewards
        8. If scene complete: grant completion rewards, generate summary
        9. Otherwise: run coach (async)

        Returns:
            TurnResult with all intermediate data for the caller to format.
        """
        ...

    def _build_context(self) -> tuple[str, bool]:
        """Build context string with token budget enforcement.

        Returns:
            (context_string, was_truncated)
        """
        ...

    def _count_tokens(self, text: str) -> int:
        """Count tokens using tiktoken."""
        ...

    def _truncate_to_budget(self, parts: List[str], budget: int) -> tuple[str, bool]:
        """Truncate oldest dialogue entries first, then summary, to fit budget."""
        ...

    def reset(self) -> None:
        """Reset dialogue history and summary for new scene."""
        ...
```


### core/reward_manager.py (New)

```python
"""RewardManager — XP granting, achievement checks, idempotency guards."""

from __future__ import annotations

from typing import Dict, List, Optional, Set

from adaptive.achievements import AchievementManager
from adaptive.streak import StreakManager
from adaptive.xp import XPManager, XPAction
from adaptive.mistake_book import MistakeBookManager
from models.schema import EvaluationResult


class RewardManager:
    """Single responsibility for all reward/gamification logic."""

    def __init__(
        self,
        xp_manager: XPManager,
        streak_manager: StreakManager,
        achievement_manager: AchievementManager,
        mistake_book: MistakeBookManager,
    ):
        self.xp_manager = xp_manager
        self.streak_manager = streak_manager
        self.achievement_manager = achievement_manager
        self.mistake_book = mistake_book
        self._turn_xp_granted: bool = False  # per-turn idempotency

    def grant_turn_rewards(
        self,
        eval_result: EvaluationResult,
        session_rounds: int,
        completed_scenes: Set[str],
        mastery_state: Dict[str, float],
    ) -> Dict:
        """Grant XP and check achievements for a single turn.

        Ensures XP is granted exactly once per turn via _turn_xp_granted flag.

        Returns:
            Dict with xp_granted, score, new_achievements fields.
        """
        ...

    def grant_scene_complete_rewards(
        self,
        scene_id: str,
        session_rounds: int,
        completed_scenes: Set[str],
    ) -> Optional[Dict]:
        """Grant scene completion XP. Returns None if already processed.

        Idempotent: will not double-grant for same scene within a session.
        """
        ...

    def reset_turn_guard(self) -> None:
        """Reset per-turn idempotency flag. Called at start of each turn."""
        self._turn_xp_granted = False

    def checkin_streak(self) -> List[int]:
        """Perform daily streak checkin. Returns new milestones."""
        return self.streak_manager.checkin()
```


### agents/coach_agent.py (Modified)

```python
"""CoachAgent — async reply, static system prompt, dynamic user message."""

import os
from agentscope.agent import Agent
from agentscope.credential import OpenAICredential
from agentscope.message import UserMsg
from agentscope.model import OpenAIChatModel
from config import XIAOMI_API_KEY, XIAOMI_BASE_URL, MODEL_NAME
from tools.retry import async_with_retry


class CoachAgent:
    def __init__(self, name: str):
        self.name = name
        # Static system prompt — no {placeholders}
        self.agent = Agent(
            name=name,
            system_prompt=self._load_static_prompt(),
            model=OpenAIChatModel(
                credential=OpenAICredential(
                    api_key=XIAOMI_API_KEY, base_url=XIAOMI_BASE_URL
                ),
                model=MODEL_NAME,
                parameters=OpenAIChatModel.Parameters(temperature=0.3),
            ),
        )

    def _load_static_prompt(self) -> str:
        """Load the static system prompt (no dynamic placeholders)."""
        path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "prompts", "coach_system.md"
        )
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def _build_user_message(self, content: str, state: dict) -> str:
        """Inject all dynamic context into the user message."""
        return (
            f"【当前等级】{state.get('level', 'L1')}\n"
            f"【场景目标】{state.get('goal', '')}\n"
            f"【当前步骤】{state.get('current_step', '')}\n"
            f"【目标句型】{state.get('required_patterns', [])}\n"
            f"【目标词汇】{state.get('required_words', [])}\n"
            f"【评估反馈】{state.get('improvement_point', 'No feedback.')}\n"
            f"\nUser input: {content}"
        )

    @async_with_retry(max_retries=3, base_delay=1.0)
    async def reply(self, content: str, state: dict = None) -> str:
        """Async reply — directly awaits the agent reply call."""
        if state is None:
            state = {}
        msg = UserMsg(name="user", content=self._build_user_message(content, state))
        reply_msg = await self.agent.reply(msg)
        text = str(reply_msg.content) if not isinstance(reply_msg.content, str) else reply_msg.content
        return text
```


### agents/evaluator_agent.py (Modified)

```python
"""EvaluatorAgent — async reply with conservative fallback."""

import json
import os
from agentscope.agent import Agent
from agentscope.credential import OpenAICredential
from agentscope.message import UserMsg
from agentscope.model import OpenAIChatModel
from config import XIAOMI_API_KEY, XIAOMI_BASE_URL, MODEL_NAME
from models.schema import EvaluationResult
from tools.retry import async_with_retry

EVALUATOR_SYSTEM_PROMPT = """..."""  # unchanged


class EvaluatorAgent:
    def __init__(self, name: str):
        self.name = name
        self.agent = Agent(
            name=name,
            system_prompt=EVALUATOR_SYSTEM_PROMPT,
            model=OpenAIChatModel(
                credential=OpenAICredential(
                    api_key=XIAOMI_API_KEY, base_url=XIAOMI_BASE_URL
                ),
                model=MODEL_NAME,
                parameters=OpenAIChatModel.Parameters(temperature=0.1),
            ),
        )

    @async_with_retry(max_retries=3, base_delay=1.0)
    async def reply(self, content: str, state: dict = None) -> EvaluationResult:
        """Async reply with conservative fallback on parse failure."""
        if state is None:
            state = {}
        prompt = self._build_prompt(content, state)
        msg = UserMsg(name="user", content=prompt)
        reply_msg = await self.agent.reply(msg)
        raw = str(reply_msg.content) if not isinstance(reply_msg.content, str) else reply_msg.content

        try:
            data = json.loads(raw)
            return EvaluationResult(
                pass_=data.get("pass", False),
                mistakes=data.get("mistakes", []),
                translationese=data.get("translationese", False),
                improvement_point=data.get("improvement_point", ""),
                grammar_score=data.get("grammar_score", 0.5),
                vocab_score=data.get("vocab_score", 0.5),
                fluency_score=data.get("fluency_score", 0.5),
                current_step=data.get("current_step", state.get("current_step", "")),
                scene_complete=data.get("scene_complete", False),
                mastery_updates=data.get("mastery_updates", {}),
                evaluation_fallback=False,
            )
        except (json.JSONDecodeError, ValueError, KeyError):
            # Conservative fallback — prevents mastery pollution
            return EvaluationResult(
                pass_=False,
                mistakes=[],
                translationese=False,
                improvement_point="",
                grammar_score=0.5,
                vocab_score=0.5,
                fluency_score=0.5,
                current_step=state.get("current_step", ""),
                scene_complete=False,
                mastery_updates={},
                evaluation_fallback=True,
            )

    def _build_prompt(self, content: str, state: dict) -> str:
        """Build evaluator prompt from state."""
        ...
```


### agents/memory_agent.py (Modified)

```python
"""MemoryAgent — file-based persistence with locking and mastery clamping."""

import json
import os
from datetime import datetime
from typing import Optional

import portalocker

from models.schema import LearningEvent


class MemoryAgent:
    def __init__(self, name: str, base_path: str):
        self.name = name
        self.base_path = base_path
        os.makedirs(base_path, exist_ok=True)
        self.profile = self._load_json("profile.json")
        self.mastery = self._load_json("mastery.json")
        self.mistake = self._load_json("mistake.json")

    def _save_json(self, filename: str, data: dict) -> None:
        """Write JSON with exclusive file lock."""
        filepath = os.path.join(self.base_path, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            portalocker.lock(f, portalocker.LOCK_EX)
            try:
                json.dump(data, f, indent=2, ensure_ascii=False)
            finally:
                portalocker.unlock(f)

    def _load_json(self, filename: str) -> dict:
        """Read JSON with shared file lock."""
        filepath = os.path.join(self.base_path, filename)
        if not os.path.exists(filepath):
            return {}
        with open(filepath, "r", encoding="utf-8") as f:
            portalocker.lock(f, portalocker.LOCK_SH)
            try:
                return json.load(f)
            except (json.JSONDecodeError, ValueError):
                return {}
            finally:
                portalocker.unlock(f)

    def update_mastery(self, updates: dict) -> None:
        """Apply mastery deltas with clamping to [0.0, 1.0]."""
        for category, items in updates.items():
            if category not in self.mastery:
                self.mastery[category] = {}
            for key, delta in items.items():
                old = self.mastery[category].get(key, 0.5)
                # Clamp to [0.0, 1.0]
                new_val = max(0.0, min(1.0, old + delta))
                self.mastery[category][key] = round(new_val, 3)
        self._save_json("mastery.json", self.mastery)

    # ... append_learning_event, update_mistake, reply remain similar
```


### tools/retry.py (Modified)

```python
"""Retry decorators — sync and async variants with exponential backoff."""

import asyncio
import time
import logging
from functools import wraps

logger = logging.getLogger(__name__)


def with_retry(max_retries=3, base_delay=1.0):
    """Synchronous exponential backoff retry decorator."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        logger.warning(
                            "%s failed (attempt %d/%d), retrying in %.1fs: %s",
                            func.__name__, attempt + 1, max_retries, delay, e,
                        )
                        time.sleep(delay)
            raise last_error
        return wrapper
    return decorator


def async_with_retry(max_retries=3, base_delay=1.0):
    """Async exponential backoff retry decorator."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        logger.warning(
                            "%s failed (attempt %d/%d), retrying in %.1fs: %s",
                            func.__name__, attempt + 1, max_retries, delay, e,
                        )
                        await asyncio.sleep(delay)
            raise last_error
        return wrapper
    return decorator
```


### api/ws_handler.py (Modified — Key Changes)

```python
"""WS Handler — aligned fields, message size limit, session restore, direct await."""

import json
import logging
from typing import Dict, Optional

from fastapi import WebSocket, WebSocketDisconnect

from config import WS_MAX_MESSAGE_SIZE
from core.session_manager import SessionManager
from core.turn_processor import TurnProcessor, TurnResult
from core.reward_manager import RewardManager
# ... other imports


async def handle_practice_ws(ws: WebSocket):
    """Main WebSocket handler with message size enforcement."""
    await ws.accept()
    session_id: Optional[str] = None

    try:
        while True:
            raw = await ws.receive_text()

            # Enforce message size limit (Requirement 17)
            if len(raw.encode("utf-8")) > WS_MAX_MESSAGE_SIZE:
                await ws.close(code=1009, reason="Message exceeds 64KB limit")
                return

            msg = json.loads(raw)
            msg_type = msg.get("type")

            if msg_type == "start":
                # Initialize with per-user directory (Requirement 5)
                user_id = msg.get("userId", session_id or "default")
                # ... create session with memory path: f"memory/{user_id}/"
                ...

            elif msg_type == "restore_session":
                # Session restoration on reconnect (Requirement 11)
                prev_session_id = msg.get("sessionId")
                session = manager.get_session(prev_session_id)
                if session:
                    session_id = prev_session_id
                    await ws.send_json({"type": "session_restored", ...})
                else:
                    await ws.send_json({
                        "type": "error",
                        "code": "SESSION_EXPIRED",
                        "message": "Session expired. Please start a new session.",
                    })
                ...

            elif msg_type in ("user_input", "user_choice"):
                # Process turn via TurnProcessor (no asyncio.to_thread)
                result: TurnResult = await session.turn_processor.process_turn(user_text)
                await _send_turn_result(ws, result)
    ...


async def _send_turn_result(ws: WebSocket, result: TurnResult) -> None:
    """Format TurnResult into aligned WS messages."""
    rewards = result.turn_rewards

    # xp_granted — aligned field names (Requirement 16.1)
    await ws.send_json({
        "type": "xp_granted",
        "xp": rewards["xp_granted"]["amount"],
        "newTotal": rewards["xp_granted"]["total_xp"],
        "levelUp": rewards["xp_granted"].get("level_up", False),
        "newLevel": rewards["xp_granted"]["current_level"],
        "encouragementCn": rewards.get("encouragement_cn", "继续加油！"),
    })

    # turn_score — aligned field names (Requirement 16.2)
    await ws.send_json({
        "type": "turn_score",
        "score": rewards["score"]["overall"],
        "grammarScore": rewards["score"]["grammar"],
        "vocabScore": rewards["score"]["vocab"],
        "fluencyScore": rewards["score"]["fluency"],
        "encouragementCn": rewards.get("encouragement_cn", ""),
        "encouragementEn": rewards.get("encouragement_en", ""),
    })

    # ... coach_reply or scene_completed
```


### api/server.py (Modified)

```python
# WebSocket route with max_size configuration
@app.websocket("/ws/practice")
async def ws_practice(websocket: WebSocket):
    # FastAPI/Starlette supports max_size via the WebSocket transport config
    # Configure at uvicorn level: --ws-max-size 65536
    await handle_practice_ws(websocket)
```

Uvicorn launch with size limit:
```python
uvicorn.run(app, host=args.host, port=args.port, ws_max_size=WS_MAX_MESSAGE_SIZE)
```

### orchestrator.py (Modified — Thin Coordinator)

```python
"""Orchestrator — thin coordinator (≤150 LOC), delegates to core modules."""

from adaptive.engine import AdaptiveEngine
from agents.coach_agent import CoachAgent
from agents.evaluator_agent import EvaluatorAgent
from agents.memory_agent import MemoryAgent
from core.session_manager import SessionManager
from core.turn_processor import TurnProcessor
from core.reward_manager import RewardManager


class Orchestrator:
    """Coordinates SessionManager, TurnProcessor, and RewardManager."""

    def __init__(self, coach: CoachAgent, evaluator: EvaluatorAgent, memory: MemoryAgent):
        self.adaptive_engine = AdaptiveEngine()
        self.session_manager = SessionManager(
            scenes_dir="scenes/",
            knowledge_graph=self.adaptive_engine.graph,
        )
        self.reward_manager = RewardManager(
            xp_manager=..., streak_manager=...,
            achievement_manager=..., mistake_book=...,
        )
        self.turn_processor = TurnProcessor(
            coach=coach, evaluator=evaluator, memory=memory,
            adaptive_engine=self.adaptive_engine,
            session_manager=self.session_manager,
            reward_manager=self.reward_manager,
        )

    def load_scene(self, scene_id: str) -> str:
        """Delegate scene loading to SessionManager."""
        context = self.session_manager.load_scene(scene_id)
        self.turn_processor.reset()
        return context.get("greeting", "Hello!")

    async def run(self, user_input: str):
        """Delegate turn processing to TurnProcessor."""
        return await self.turn_processor.process_turn(user_input)
```


### app.py (Modified — Async Main)

```python
"""CLI entry point — single asyncio.run() as the sole event loop."""

import asyncio
from orchestrator import Orchestrator
from agents.coach_agent import CoachAgent
from agents.evaluator_agent import EvaluatorAgent
from agents.memory_agent import MemoryAgent


async def main():
    coach = CoachAgent("Coach")
    evaluator = EvaluatorAgent("Evaluator")
    memory = MemoryAgent("Memory", base_path="memory/cli_user/")
    orchestrator = Orchestrator(coach, evaluator, memory)

    init_reply = orchestrator.load_scene("restaurant_l1")
    print(f"Tina: {init_reply}\n")

    while True:
        user_input = await asyncio.to_thread(input, "You: ")
        user_input = user_input.strip()
        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            break

        result = await orchestrator.run(user_input)
        # Format TurnResult to terminal output
        print(f"Tina: {result.coach_reply}\n")


if __name__ == "__main__":
    asyncio.run(main())
```


### frontend/src/services/wsClient.ts (Modified)

```typescript
class WsClientClass {
  private ws: WebSocket | MockWebSocket | null = null;
  private handler: MessageHandler | null = null;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private reconnectDelay = 1000;
  private lastSessionId: string | null = null;  // Track for restore

  connect(handler: MessageHandler): void {
    this.handler = handler;
    this.disconnect();

    if (USE_MOCK) { /* ... unchanged ... */ }
    else {
      const url = `${WS_URL}/ws/practice`;
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.reconnectDelay = 1000;
        // Session restoration on reconnect (Requirement 11)
        if (this.lastSessionId) {
          this.send({
            type: 'restore_session',
            sessionId: this.lastSessionId,
          });
        }
      };

      this.ws.onmessage = (event: MessageEvent) => {
        const msg = JSON.parse(event.data as string) as WsServerMessage;
        // Track session ID for restore
        if (msg.type === 'session_started' || msg.type === 'session_restored') {
          this.lastSessionId = msg.sessionId;
        }
        this.handler?.(msg);
      };

      this.ws.onclose = () => {
        // Notify store of disconnection (Requirement 11.4)
        this.handler?.({ type: 'connection_lost' } as any);
        this.scheduleReconnect();
      };
    }
  }

  disconnect(): void {
    // ... existing logic
    this.lastSessionId = null;  // Clear on intentional disconnect
  }
}
```

### frontend/src/stores/usePracticeStore.ts (Modified)

Key changes:
- `xp_granted` handler uses `msg.xp`, `msg.newTotal`, `msg.levelUp`, `msg.newLevel`, `msg.encouragementCn`
- `turn_score` handler uses `msg.score`, `msg.grammarScore`, `msg.vocabScore`, `msg.fluencyScore`, `msg.encouragementCn`, `msg.encouragementEn`
- New `connection_lost` handler sets `isProcessing: false`

```typescript
// In _handleWsMessage:
case 'connection_lost':
  set({ isProcessing: false, connectionStatus: 'disconnected' });
  break;
```


### Choice Building (Requirement 15 — inside SessionManager or helper)

```python
def build_choices(session_manager: SessionManager) -> Optional[List[Dict]]:
    """Build A/B/C choices using cached scene data and scene-specific vocabulary.

    Reads from SessionManager.get_cached_scene_data() — no disk I/O.
    Uses the current scene's required_words for vocab-error generation.
    Uses the current scene's required_patterns for pattern-error generation.
    Returns None when no matching dialogue entry exists for the current step.
    """
    scene_data = session_manager.get_cached_scene_data()
    if not scene_data:
        return None

    mode = session_manager.state.context.get("mode")
    if mode != "choice":
        return None

    current_step = session_manager.state.current_step
    progression = scene_data.get("progression", [])
    dialogue = scene_data.get("dialogue_script", [])

    # Find step index
    step_idx = 0
    for i, step in enumerate(progression):
        if step.get("id") == current_step:
            step_idx = i
            break

    # Expected answer at odd indices (user turns)
    expected_idx = step_idx * 2 + 1
    if expected_idx >= len(dialogue):
        return None  # No matching entry → free-input mode

    expected = dialogue[expected_idx].get("expected", "")
    if not expected:
        return None

    # Generate pattern-error using scene-specific required_patterns
    required_patterns = scene_data.get("required_patterns", [])
    pattern_error = _make_pattern_error(expected, required_patterns)

    # Generate vocab-error using scene-specific required_words
    required_words = scene_data.get("required_words", [])
    vocab_error = _make_vocab_error(expected, required_words)

    return [
        {"label": "A", "text": expected},
        {"label": "B", "text": pattern_error},
        {"label": "C", "text": vocab_error},
    ]


def _make_pattern_error(expected: str, patterns: List[str]) -> str:
    """Degrade the expected answer by breaking one required pattern."""
    # e.g., "I'd like" → "I want", "Could you" → "Can you"
    ...


def _make_vocab_error(expected: str, scene_words: List[str]) -> str:
    """Replace one scene word with a plausible-but-wrong alternative."""
    # Uses scene_words to pick a word present in expected, swaps with a
    # semantically similar but incorrect alternative from a small lookup table.
    ...
```


## Data Models

### Updated EvaluationResult (models/schema.py)

```python
@dataclass
class EvaluationResult:
    pass_: bool
    mistakes: List[str]
    translationese: bool
    improvement_point: str
    grammar_score: float
    vocab_score: float
    fluency_score: float
    current_step: str
    scene_complete: bool
    mastery_updates: Dict = field(default_factory=dict)
    evaluation_fallback: bool = False  # NEW: True when LLM parse failed
```

### TurnResult (core/turn_processor.py)

```python
@dataclass
class TurnResult:
    eval_result: EvaluationResult
    coach_reply: str
    adaptive_decision: AdaptiveDecision
    turn_rewards: Dict
    scene_complete: bool = False
    scene_complete_rewards: Optional[Dict] = None
    force_completed: bool = False
    context_truncated: bool = False
    choices: Optional[List[Dict]] = None
```

### WebSocket Message Contracts

**`xp_granted`** (backend → frontend):
```json
{
  "type": "xp_granted",
  "xp": 5,
  "newTotal": 145,
  "levelUp": false,
  "newLevel": 2,
  "encouragementCn": "继续加油！"
}
```

**`turn_score`** (backend → frontend):
```json
{
  "type": "turn_score",
  "score": 78,
  "grammarScore": 80,
  "vocabScore": 75,
  "fluencyScore": 80,
  "encouragementCn": "语法不错！",
  "encouragementEn": "Good grammar!"
}
```


## Error Handling

### Startup Errors
- Missing `XIAOMI_API_KEY` → `ConfigError` raised at import time of `config.py`, halting startup with a clear message.

### LLM Parse Failures (Evaluator)
- Invalid JSON → conservative fallback: `pass_=False`, scores=0.5, empty mastery_updates, `evaluation_fallback=True`.
- No mastery pollution from broken LLM responses.

### File I/O Errors (MemoryAgent)
- File lock acquisition timeout → retry up to 3 times with exponential backoff.
- Corrupted JSON on load → return empty dict, log warning.

### WebSocket Errors
- Message > 64KB → close connection with code 1009 (message too big).
- Session expired on restore → send `SESSION_EXPIRED` error, prompt new session.
- Unexpected disconnect → frontend resets `isProcessing`, schedules reconnect with exponential backoff.

### Round Limit Reached
- Scene max_rounds or absolute 20 → force scene completion with friendly message, still grant XP and generate summary.

### Token Budget Exceeded
- Truncate oldest dialogue first, then learning summary.
- Log warning when truncation occurs.
- Always reserve 2000 tokens for model output.


## Testing Strategy

### Unit Tests (Example-Based)
- Verify async signatures: `asyncio.iscoroutinefunction(CoachAgent.reply)` and `EvaluatorAgent.reply`
- Verify `ConfigError` raised when `XIAOMI_API_KEY` is unset
- Verify single `asyncio.run()` in `app.py` via AST inspection
- Verify session restore sends correct WS message
- Verify `isProcessing` resets on disconnect
- Verify 64KB message closes WS connection with code 1009

### Integration Tests
- CLI → TurnProcessor → mock agents pipeline produces valid output
- WS_Handler → TurnProcessor → mock agents pipeline sends aligned messages
- Session restore flow: connect → disconnect → reconnect → state restored
- Per-user directory isolation: two sessions write independently

### Property-Based Tests
- Properties 1–15 below, each run with minimum 100 iterations
- Generators produce random SceneDefinitions, mastery states, dialogue histories, user inputs, and invalid JSON strings

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: TurnProcessor returns complete structured result

*For any* valid user input string and session state with a loaded scene, calling `TurnProcessor.process_turn()` shall return a `TurnResult` containing a non-null `eval_result`, `coach_reply`, `adaptive_decision`, and `turn_rewards` dict with keys `xp_granted` and `score`.

**Validates: Requirements 2.1**

### Property 2: Context window respects token budget

*For any* dialogue history of arbitrary length, the assembled context string produced by `TurnProcessor._build_context()` shall have a token count less than or equal to `EFFECTIVE_CONTEXT_BUDGET` (MAX_CONTEXT_TOKENS - 2000).

**Validates: Requirements 8.2, 8.3**

### Property 3: Knowledge graph scene loading creates correct node set

*For any* `SceneDefinition` with N required_words and M required_patterns, calling `KnowledgeGraph.load_scene()` shall result in the graph containing exactly 1 scene node, N vocabulary nodes, and M pattern nodes, with edges from the scene node to each vocabulary and pattern node.

**Validates: Requirements 4.2, 4.3, 4.4, 4.5**

### Property 4: Mastery scores are clamped to [0.0, 1.0]

*For any* initial mastery score in [0.0, 1.0] and any delta value (positive or negative, any magnitude), the resulting mastery score after `MemoryAgent.update_mastery()` or `AdaptiveEngine.adapt()` shall be within the range [0.0, 1.0] inclusive.

**Validates: Requirements 13.1, 13.2, 13.3**

### Property 5: Evaluator conservative fallback on invalid JSON

*For any* string that is not valid JSON returned by the LLM, the `EvaluatorAgent` shall produce an `EvaluationResult` with `pass_=False`, `grammar_score=0.5`, `vocab_score=0.5`, `fluency_score=0.5`, `evaluation_fallback=True`, and `mastery_updates={}`.

**Validates: Requirements 9.1, 9.2, 9.3, 9.4**

### Property 6: Session round counter increments exactly once per turn

*For any* single call to `TurnProcessor.process_turn()`, the `SessionManager.state.round_count` shall increase by exactly 1, regardless of the calling interface (CLI or WS).

**Validates: Requirements 14.1, 14.2, 14.3**


### Property 7: Scene completion is idempotent (no double XP)

*For any* scene that has been marked as `scene_completed_processed=True`, calling `RewardManager.grant_scene_complete_rewards()` again shall return None and not grant additional XP.

**Validates: Requirements 18.1, 18.2**

### Property 8: Scene load resets per-scene state and preserves cross-scene state

*For any* call to `SessionManager.load_scene()`, the resulting state shall have `round_count=0`, `consecutive_fail=0`, `scene_complete=False`, and `scene_completed_processed=False`, while `completed_scenes`, XP totals, and streak data remain unchanged from their pre-call values.

**Validates: Requirements 19.1, 19.2, 19.3, 19.4, 18.3**

### Property 9: Round limit triggers scene completion

*For any* session where `round_count` reaches the scene-defined `max_rounds` value or the absolute maximum of 20, `SessionManager.check_completion()` shall return True.

**Validates: Requirements 7.2, 7.3**

### Property 10: Coach system prompt contains no dynamic placeholders

*For any* instance of `CoachAgent`, the system prompt loaded from `prompts/coach_system.md` shall contain zero occurrences of the pattern `{variable_name}` (curly-brace-enclosed identifiers).

**Validates: Requirements 6.1, 6.3**

### Property 11: Dynamic context appears in user message

*For any* state dict containing non-empty values for level, goal, current_step, required_patterns, required_words, and improvement_point, the string returned by `CoachAgent._build_user_message()` shall contain all six values as substrings.

**Validates: Requirements 6.2**

### Property 12: WS message fields match frontend expectations

*For any* `xp_granted` message emitted by the WS_Handler, the JSON object shall contain exactly the keys `type`, `xp`, `newTotal`, `levelUp`, `newLevel`, `encouragementCn`. *For any* `turn_score` message, the JSON object shall contain exactly the keys `type`, `score`, `grammarScore`, `vocabScore`, `fluencyScore`, `encouragementCn`, `encouragementEn`.

**Validates: Requirements 16.1, 16.2**

### Property 13: Choice building uses current scene data

*For any* scene with a `dialogue_script` and valid current step, the correct choice (label "A") text shall equal the `expected` field at the corresponding dialogue script index for that scene, and the vocab-error choice shall substitute a word from the current scene's `required_words` list.

**Validates: Requirements 15.1, 15.2, 15.3**

### Property 14: Scene cache reflects most recently loaded scene

*For any* sequence of `load_scene(scene_id_1)` then `load_scene(scene_id_2)` calls, `SessionManager.get_cached_scene_data()` shall return data whose `scene_id` field equals `scene_id_2`.

**Validates: Requirements 12.1, 12.3**

### Property 15: Concurrent file writes produce valid JSON

*For any* two mastery update operations applied concurrently to the same user's mastery file via MemoryAgent, the resulting file shall contain well-formed JSON with both updates reflected (serialized via file locking).

**Validates: Requirements 5.2, 5.3, 5.4**

