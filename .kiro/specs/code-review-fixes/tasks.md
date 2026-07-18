# Implementation Plan: Code Review Fixes

## Overview

Refactor the English Coach Agent to address 19 code review issues through six phases: shared configuration foundation, core module extraction, agent async refactoring, integration wiring, frontend alignment, and property-based testing. Each phase builds incrementally on the previous, ensuring no orphaned code.

## Tasks

- [ ] 1. Foundation — Shared Configuration and Infrastructure
  - [ ] 1.1 Create `config.py` shared configuration module
    - Create `config.py` at project root with `_require_env()` helper that raises `ConfigError` when `XIAOMI_API_KEY` is empty/unset
    - Define constants: `XIAOMI_API_KEY`, `XIAOMI_BASE_URL`, `MODEL_NAME`, `MAX_CONTEXT_TOKENS`, `RESERVED_OUTPUT_TOKENS`, `EFFECTIVE_CONTEXT_BUDGET`, `ABSOLUTE_MAX_ROUNDS`, `DEFAULT_CONTEXT_TURNS`, `WS_MAX_MESSAGE_SIZE`
    - _Requirements: 10.1, 10.2, 10.3_

  - [ ] 1.2 Add `async_with_retry` decorator to `tools/retry.py`
    - Add a new `async_with_retry(max_retries=3, base_delay=1.0)` async decorator alongside the existing sync `with_retry`
    - Uses `await asyncio.sleep(delay)` for backoff between retries
    - Preserves the existing sync decorator unchanged
    - _Requirements: 1.1, 1.2_

  - [ ] 1.3 Update `models/schema.py` — add `evaluation_fallback` field
    - Add `evaluation_fallback: bool = False` field to `EvaluationResult` dataclass
    - _Requirements: 9.3_

  - [ ] 1.4 Create `core/__init__.py` package file
    - Create `core/__init__.py` with exports for `SessionManager`, `TurnProcessor`, `RewardManager`
    - _Requirements: 3.1, 3.2, 3.3_

- [ ] 2. Core Modules — SessionManager, TurnProcessor, RewardManager
  - [ ] 2.1 Create `core/session_manager.py`
    - Implement `SessionState` dataclass with fields: `scene_id`, `scene_data`, `round_count`, `consecutive_fail`, `scene_complete`, `scene_completed_processed`, `current_step`, `context`
    - Implement `SessionManager` class with `load_scene()` that reads/caches YAML and calls `KnowledgeGraph.load_scene()`, `increment_round()`, `record_pass()`, `record_fail()`, `check_completion()` (checks evaluator signal, scene max_rounds, and absolute 20-round limit), `mark_scene_completed()` (idempotent), `get_cached_scene_data()`, `get_scene_definition()`
    - `load_scene()` resets `round_count=0`, `consecutive_fail=0`, `scene_complete=False`, `scene_completed_processed=False` while preserving `completed_scenes` set
    - _Requirements: 3.2, 4.1, 4.2, 4.3, 4.4, 4.5, 7.1, 7.2, 7.3, 12.1, 12.2, 12.3, 18.1, 19.1, 19.2, 19.3, 19.4_

  - [ ] 2.2 Create `core/reward_manager.py`
    - Implement `RewardManager` class wrapping `XPManager`, `StreakManager`, `AchievementManager`, `MistakeBookManager`
    - Implement `grant_turn_rewards()` with per-turn idempotency guard (`_turn_xp_granted` flag)
    - Implement `grant_scene_complete_rewards()` that returns `None` if scene already processed (idempotent)
    - Implement `reset_turn_guard()` and `checkin_streak()`
    - _Requirements: 3.3, 14.4, 18.2_

  - [ ] 2.3 Create `core/turn_processor.py`
    - Implement `TurnResult` dataclass with fields: `eval_result`, `coach_reply`, `adaptive_decision`, `turn_rewards`, `scene_complete`, `scene_complete_rewards`, `force_completed`, `context_truncated`, `choices`
    - Implement `TurnProcessor` class with async `process_turn(user_input)` method executing: append history → build context (token budget) → evaluator → increment round/check completion → adaptive engine → memory persist → turn rewards → scene complete rewards or coach reply
    - Implement `_build_context()` with token counting via tiktoken, truncating oldest dialogue first then summary to fit `EFFECTIVE_CONTEXT_BUDGET`
    - Implement `_count_tokens()`, `_truncate_to_budget()`, `reset()`
    - _Requirements: 2.1, 2.4, 2.5, 2.6, 7.4, 8.1, 8.2, 8.3, 8.4, 14.1_

  - [ ]* 2.4 Write property test for SessionManager scene load state reset
    - **Property 8: Scene load resets per-scene state and preserves cross-scene state**
    - **Validates: Requirements 19.1, 19.2, 19.3, 19.4, 18.3**

  - [ ]* 2.5 Write property test for RewardManager scene completion idempotency
    - **Property 7: Scene completion is idempotent (no double XP)**
    - **Validates: Requirements 18.1, 18.2**

  - [ ]* 2.6 Write property test for round limit scene completion
    - **Property 9: Round limit triggers scene completion**
    - **Validates: Requirements 7.2, 7.3**

- [ ] 3. Checkpoint — Ensure core modules compile and pass unit tests
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 4. Agent Refactoring — Async and Data Integrity
  - [ ] 4.1 Refactor `agents/coach_agent.py` to native async
    - Create `prompts/coach_system.md` with the static coach system prompt (no `{placeholder}` tokens)
    - Replace `asyncio.run()` with direct `await` in `reply()` method (change signature to `async def reply()`)
    - Import config from `config.py` instead of hardcoding API key/URL
    - Use `@async_with_retry` decorator
    - Implement `_build_user_message()` that injects dynamic context (level, goal, step, patterns, words, improvement) into the user message
    - Load system prompt via `_load_static_prompt()` from `prompts/coach_system.md`
    - _Requirements: 1.1, 6.1, 6.2, 6.3, 10.3_

  - [ ] 4.2 Refactor `agents/evaluator_agent.py` to native async with conservative fallback
    - Change `reply()` signature to `async def reply()` with direct `await`
    - Import config from `config.py` instead of hardcoding API key/URL
    - Use `@async_with_retry` decorator
    - Change fallback default: `pass_=False` (was `True`), scores `0.5` (was `0.8`), set `evaluation_fallback=True`, empty `mastery_updates`
    - _Requirements: 1.2, 9.1, 9.2, 9.3, 9.4, 10.3_

  - [ ] 4.3 Refactor `agents/memory_agent.py` — file locking and mastery clamping
    - Add `import portalocker` dependency
    - Modify `_save_json()` to acquire `portalocker.LOCK_EX` before writing, release after
    - Modify `_load_json()` to acquire `portalocker.LOCK_SH` before reading, release after
    - Modify `update_mastery()` to clamp scores with `max(0.0, min(1.0, old + delta))` before persisting
    - _Requirements: 5.2, 5.3, 5.4, 13.1, 13.2_

  - [ ] 4.4 Add mastery clamping to `adaptive/engine.py`
    - Verify that `AdaptiveEngine.adapt()` step 1 already clamps with `max(0.0, min(1.0, ...))` — it does, confirm no changes needed or add if missing
    - _Requirements: 13.3_

  - [ ]* 4.5 Write property test for mastery score clamping
    - **Property 4: Mastery scores are clamped to [0.0, 1.0]**
    - **Validates: Requirements 13.1, 13.2, 13.3**

  - [ ]* 4.6 Write property test for evaluator conservative fallback
    - **Property 5: Evaluator conservative fallback on invalid JSON**
    - **Validates: Requirements 9.1, 9.2, 9.3, 9.4**

  - [ ]* 4.7 Write property test for coach prompt no placeholders
    - **Property 10: Coach system prompt contains no dynamic placeholders**
    - **Validates: Requirements 6.1, 6.3**

  - [ ]* 4.8 Write property test for dynamic context in user message
    - **Property 11: Dynamic context appears in user message**
    - **Validates: Requirements 6.2**

- [ ] 5. Checkpoint — Ensure async agents and data integrity tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 6. Integration — Orchestrator, CLI, and WS Handler
  - [ ] 6.1 Rewrite `orchestrator.py` as thin coordinator (≤150 LOC)
    - Remove all inline business logic (turn processing, reward granting, session management)
    - Delegate to `SessionManager`, `TurnProcessor`, `RewardManager`
    - `load_scene()` delegates to `SessionManager.load_scene()` and calls `TurnProcessor.reset()`
    - `run()` becomes `async def run()` delegating to `TurnProcessor.process_turn()`
    - Keep helper methods like `add_to_notebook`, `mark_word_mastered`, `get_xp_summary` as thin pass-throughs to `RewardManager`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

  - [ ] 6.2 Rewrite `app.py` as async CLI with single `asyncio.run()`
    - Replace `def main()` with `async def main()`
    - Use `asyncio.to_thread(input, "You: ")` for non-blocking user input
    - Call `await orchestrator.run(user_input)` and format `TurnResult` to terminal text
    - Entry point: `asyncio.run(main())`
    - Initialize MemoryAgent with per-user path `memory/cli_user/`
    - _Requirements: 1.3, 2.2, 5.1_

  - [ ] 6.3 Refactor `api/ws_handler.py` — direct await, message size limit, session restore
    - Remove all `asyncio.to_thread()` wrappers — directly `await` agent and TurnProcessor calls
    - Add message size check: `if len(raw.encode("utf-8")) > WS_MAX_MESSAGE_SIZE: close(1009)`
    - Add `restore_session` message type handler with session lookup and `SESSION_EXPIRED` error response
    - Initialize MemoryAgent with per-user path `memory/{user_id}/`
    - Format `TurnResult` into aligned WS messages using `_send_turn_result()` helper
    - Align `xp_granted` fields: `xp`, `newTotal`, `levelUp`, `newLevel`, `encouragementCn`
    - Align `turn_score` fields: `score`, `grammarScore`, `vocabScore`, `fluencyScore`, `encouragementCn`, `encouragementEn`
    - Update choice building to use `SessionManager.get_cached_scene_data()` instead of re-reading YAML
    - _Requirements: 1.4, 2.3, 5.1, 11.2, 11.3, 15.1, 15.2, 15.3, 15.4, 16.1, 16.2, 17.1, 17.2_

  - [ ] 6.4 Update `api/server.py` — add `ws_max_size` to uvicorn launch
    - Add `ws_max_size=WS_MAX_MESSAGE_SIZE` parameter to `uvicorn.run()` call
    - Import `WS_MAX_MESSAGE_SIZE` from `config`
    - _Requirements: 17.3_

  - [ ]* 6.5 Write property test for TurnProcessor structured result
    - **Property 1: TurnProcessor returns complete structured result**
    - **Validates: Requirements 2.1**

  - [ ]* 6.6 Write property test for context token budget
    - **Property 2: Context window respects token budget**
    - **Validates: Requirements 8.2, 8.3**

  - [ ]* 6.7 Write property test for session round single increment
    - **Property 6: Session round counter increments exactly once per turn**
    - **Validates: Requirements 14.1, 14.2, 14.3**

- [ ] 7. Checkpoint — Ensure integration tests pass end-to-end
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 8. Frontend Alignment
  - [ ] 8.1 Update `frontend/src/services/wsClient.ts` — session restore on reconnect
    - Add `private lastSessionId: string | null = null` field
    - On `onopen`: if `lastSessionId` is set, send `{ type: 'restore_session', sessionId: lastSessionId }`
    - On `onmessage`: track `sessionId` from `session_started` and `session_restored` messages
    - On `onclose`: emit `connection_lost` to handler for store to reset `isProcessing`
    - On `disconnect()`: clear `lastSessionId`
    - _Requirements: 11.1, 11.4_

  - [ ] 8.2 Update `frontend/src/stores/usePracticeStore.ts` — field alignment and disconnect handling
    - Verify `xp_granted` handler reads `msg.xp`, `msg.newTotal`, `msg.levelUp`, `msg.newLevel`, `msg.encouragementCn` — already matches, confirm
    - Verify `turn_score` handler reads `msg.score`, `msg.grammarScore`, `msg.vocabScore`, `msg.fluencyScore`, `msg.encouragementCn`, `msg.encouragementEn` — already matches, confirm
    - Add `connection_lost` case to `_handleWsMessage` that sets `{ isProcessing: false, connectionStatus: 'disconnected' }`
    - _Requirements: 11.4, 16.3, 16.4_

  - [ ]* 8.3 Write property test for WS message field alignment
    - **Property 12: WS message fields match frontend expectations**
    - **Validates: Requirements 16.1, 16.2**

- [ ] 9. Checkpoint — Ensure frontend builds without errors
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 10. Additional Property-Based Tests
  - [ ]* 10.1 Write property test for KnowledgeGraph scene loading
    - **Property 3: Knowledge graph scene loading creates correct node set**
    - **Validates: Requirements 4.2, 4.3, 4.4, 4.5**

  - [ ]* 10.2 Write property test for choice building uses current scene
    - **Property 13: Choice building uses current scene data**
    - **Validates: Requirements 15.1, 15.2, 15.3**

  - [ ]* 10.3 Write property test for scene cache reflects latest load
    - **Property 14: Scene cache reflects most recently loaded scene**
    - **Validates: Requirements 12.1, 12.3**

  - [ ]* 10.4 Write property test for concurrent file write integrity
    - **Property 15: Concurrent file writes produce valid JSON**
    - **Validates: Requirements 5.2, 5.3, 5.4**

- [ ] 11. Final Checkpoint — Full test suite passes
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate the 15 correctness properties defined in the design document
- The `portalocker` package must be added as a dependency (`pip install portalocker`)
- The `tiktoken` package must be added as a dependency (`pip install tiktoken`)
- All Python code uses native async/await — no `asyncio.run()` inside agent methods
- The programming language is Python (backend) and TypeScript (frontend)

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3", "1.4"] },
    { "id": 1, "tasks": ["2.1", "2.2"] },
    { "id": 2, "tasks": ["2.3", "2.4", "2.5", "2.6"] },
    { "id": 3, "tasks": ["4.1", "4.2", "4.3", "4.4"] },
    { "id": 4, "tasks": ["4.5", "4.6", "4.7", "4.8"] },
    { "id": 5, "tasks": ["6.1"] },
    { "id": 6, "tasks": ["6.2", "6.3", "6.4"] },
    { "id": 7, "tasks": ["6.5", "6.6", "6.7"] },
    { "id": 8, "tasks": ["8.1", "8.2"] },
    { "id": 9, "tasks": ["8.3", "10.1", "10.2", "10.3", "10.4"] }
  ]
}
```
