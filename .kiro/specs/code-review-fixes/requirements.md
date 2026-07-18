# Requirements Document

## Introduction

This specification addresses 19 code review issues identified in the English Coach Agent system. The issues span architecture defects (async model, code duplication, god object), data integrity bugs (race conditions, unbounded scores, double-increment), and frontend/UX mismatches (message field mismatch, reconnect failures, missing state resets). Fixes are organized into three phases: architecture refactor, data integrity, and frontend/UX.

## Glossary

- **Orchestrator**: The central coordination module (`orchestrator.py`) that sequences evaluation, adaptive learning, memory persistence, and coaching for each user turn.
- **TurnProcessor**: A new component decomposed from the Orchestrator responsible for executing the evaluate → adapt → memory → coach pipeline for a single user turn.
- **SessionManager**: A new component decomposed from the Orchestrator responsible for scene lifecycle, session state, round counting, and session completion logic.
- **RewardManager**: A new component decomposed from the Orchestrator responsible for XP granting, achievement checking, and scene completion reward processing.
- **CoachAgent**: The LLM-backed agent that generates teaching responses for the learner.
- **EvaluatorAgent**: The LLM-backed agent that evaluates learner responses and produces structured evaluation results.
- **MemoryAgent**: The file-based persistence agent that stores mastery scores, learning events, and mistake records.
- **AdaptiveEngine**: The facade coordinating spaced repetition, knowledge graph, and recommendation logic.
- **KnowledgeGraph**: An in-memory graph storing vocabulary, pattern, and scene nodes with association edges.
- **WS_Handler**: The FastAPI WebSocket handler (`ws_handler.py`) bridging frontend clients to the Orchestrator.
- **CLI_App**: The command-line interface entry point (`app.py`) for direct terminal-based practice sessions.
- **Frontend_Store**: The Zustand state store (`usePracticeStore.ts`) managing practice session state in the React frontend.
- **WsClient**: The frontend WebSocket client service (`wsClient.ts`) managing connection, reconnection, and message dispatch.
- **SceneDefinition**: A dataclass representing a loaded scene's metadata, patterns, vocabulary, and progression steps.
- **EvaluationResult**: A dataclass representing the structured output from the EvaluatorAgent including scores, pass status, and mastery updates.
- **XPManager**: The module tracking experience points, level progression, and daily XP history.

## Requirements

### Requirement 1: Async Architecture Refactor

**User Story:** As a developer, I want the agent reply methods to be natively async, so that the system avoids nested event loop errors and eliminates unnecessary thread pool usage.

#### Acceptance Criteria

1. THE CoachAgent SHALL expose a reply method with an async signature that awaits the underlying AgentScope agent reply call directly.
2. THE EvaluatorAgent SHALL expose a reply method with an async signature that awaits the underlying AgentScope agent reply call directly.
3. THE CLI_App SHALL use a single top-level `asyncio.run(main())` call as the sole event loop entry point.
4. THE WS_Handler SHALL await CoachAgent and EvaluatorAgent reply calls directly without wrapping them in `asyncio.to_thread()`.
5. IF `asyncio.run()` is called inside any Agent reply method, THEN THE system SHALL raise a configuration error at startup indicating improper async usage.

### Requirement 2: Unified Turn Processing Pipeline

**User Story:** As a developer, I want a single turn-processing pipeline shared by CLI and WebSocket code paths, so that business logic is not duplicated and behavior is consistent across interfaces.

#### Acceptance Criteria

1. THE TurnProcessor SHALL implement a single async method that executes the evaluation, adaptive learning, memory persistence, and coaching sequence and returns a structured result object.
2. THE CLI_App SHALL call the TurnProcessor method and format the structured result into terminal text output.
3. THE WS_Handler SHALL call the TurnProcessor method and format the structured result into WebSocket JSON messages.
4. THE TurnProcessor SHALL use the same context window size (most recent 8 turns plus compressed summary) regardless of the calling interface.
5. THE TurnProcessor SHALL include streak checkin logic on scene completion regardless of the calling interface.
6. THE TurnProcessor SHALL generate a session summary on scene completion regardless of the calling interface.

### Requirement 3: Orchestrator Decomposition

**User Story:** As a developer, I want the 450-line Orchestrator god object decomposed into focused components, so that the codebase is maintainable and testable.

#### Acceptance Criteria

1. THE Orchestrator SHALL delegate turn processing logic to the TurnProcessor component.
2. THE Orchestrator SHALL delegate scene loading, session state tracking, and round counting to the SessionManager component.
3. THE Orchestrator SHALL delegate XP granting, achievement checking, and scene completion rewards to the RewardManager component.
4. THE Orchestrator module SHALL contain no more than 150 lines of code after decomposition.
5. WHEN the Orchestrator receives a user turn, THE Orchestrator SHALL coordinate between SessionManager, TurnProcessor, and RewardManager without implementing business logic inline.

### Requirement 4: Knowledge Graph Scene Loading

**User Story:** As a learner, I want the adaptive system to track my vocabulary and pattern mastery per scene, so that difficulty adjustments and recommendations work correctly.

#### Acceptance Criteria

1. WHEN a scene is loaded, THE SessionManager SHALL call `KnowledgeGraph.load_scene()` with a SceneDefinition constructed from the loaded YAML data.
2. WHEN `KnowledgeGraph.load_scene()` is called, THE KnowledgeGraph SHALL create vocabulary nodes for each required word in the scene.
3. WHEN `KnowledgeGraph.load_scene()` is called, THE KnowledgeGraph SHALL create pattern nodes for each required pattern in the scene.
4. WHEN `KnowledgeGraph.load_scene()` is called, THE KnowledgeGraph SHALL create edges linking the scene node to all vocabulary and pattern nodes.
5. THE AdaptiveEngine difficulty promotion and demotion logic SHALL operate on a non-empty node set after a scene is loaded.

### Requirement 5: Per-User File Isolation with Locking

**User Story:** As a system administrator, I want each user's data stored in isolated directories with file locking, so that concurrent sessions do not corrupt each other's data.

#### Acceptance Criteria

1. WHEN a WebSocket session is created, THE WS_Handler SHALL initialize the MemoryAgent with a user-specific directory path following the pattern `memory/{user_id}/`.
2. THE MemoryAgent SHALL acquire a file lock before writing to any JSON or JSONL file in the user directory.
3. THE MemoryAgent SHALL release the file lock after the write operation completes.
4. IF two concurrent sessions attempt to write to the same user directory simultaneously, THEN THE MemoryAgent SHALL serialize the writes using file locking so that no data is lost.
5. THE XPManager, StreakManager, and AchievementManager SHALL each read from and write to the user-specific directory passed during initialization.

### Requirement 6: Coach Prompt Placeholder Resolution

**User Story:** As a learner, I want the coach to receive accurate context about my current level and goals, so that teaching responses are properly tailored.

#### Acceptance Criteria

1. THE CoachAgent system prompt SHALL contain only static role definition text without dynamic placeholders such as `{level}`, `{goal}`, or `{current_step}`.
2. WHEN the CoachAgent builds a user message, THE CoachAgent SHALL inject the current level, goal, step, required patterns, required words, and improvement feedback as structured content in the user message.
3. THE CoachAgent system prompt SHALL NOT contain any unreplaced placeholder tokens when sent to the LLM.

### Requirement 7: Maximum Rounds Enforcement

**User Story:** As a learner, I want practice sessions to end gracefully after a reasonable number of turns, so that I am not stuck in an infinite conversation loop.

#### Acceptance Criteria

1. THE SessionManager SHALL track the number of completed rounds within the current scene.
2. WHEN the round count reaches the scene-defined `max_rounds` value, THE SessionManager SHALL mark the scene as complete regardless of the EvaluatorAgent scene_complete field.
3. WHEN the round count reaches an absolute maximum of 20 rounds, THE SessionManager SHALL force-end the session with a friendly completion message.
4. WHEN a scene is force-completed due to round limits, THE system SHALL still grant scene completion XP and trigger session summary generation.

### Requirement 8: Token Counting and Context Budget

**User Story:** As a developer, I want the system to enforce token budgets on LLM context, so that conversations do not overflow the model's context window.

#### Acceptance Criteria

1. THE TurnProcessor SHALL count tokens in the assembled context using a tokenizer compatible with the target model.
2. WHEN the total context token count exceeds a configurable maximum budget, THE TurnProcessor SHALL truncate the oldest dialogue history entries first, then the learning summary, to fit within budget.
3. THE system SHALL reserve a minimum of 2000 tokens for model output within the total context window.
4. THE TurnProcessor SHALL log a warning when context truncation occurs.

### Requirement 9: Evaluator Fallback Integrity

**User Story:** As a developer, I want evaluation fallback values to be conservative, so that LLM parsing failures do not pollute mastery data with false positives.

#### Acceptance Criteria

1. IF the EvaluatorAgent fails to parse a valid JSON response from the LLM, THEN THE EvaluatorAgent SHALL return an EvaluationResult with `pass_` set to False.
2. IF the EvaluatorAgent falls back to default values, THEN THE EvaluatorAgent SHALL set grammar_score, vocab_score, and fluency_score each to 0.5.
3. IF the EvaluatorAgent falls back to default values, THEN THE EvaluatorAgent SHALL set an `evaluation_fallback` flag to True in the result.
4. IF the EvaluatorAgent falls back to default values, THEN THE EvaluatorAgent SHALL set mastery_updates to an empty dictionary to prevent score pollution.

### Requirement 10: API Key Configuration Safety

**User Story:** As a developer, I want API keys managed through environment variables without hardcoded defaults, so that secrets are not exposed in source control.

#### Acceptance Criteria

1. THE system SHALL read the API key exclusively from the `XIAOMI_API_KEY` environment variable with no hardcoded fallback value.
2. IF the `XIAOMI_API_KEY` environment variable is empty or unset at startup, THEN THE system SHALL raise a configuration error with a descriptive message and exit.
3. THE system SHALL define API configuration (key, base URL, model name) in a single shared configuration module rather than duplicating across agent files.

### Requirement 11: WebSocket Session Restoration on Reconnect

**User Story:** As a learner, I want my practice session to resume after a network interruption, so that I do not lose progress mid-conversation.

#### Acceptance Criteria

1. WHEN the WsClient reconnects after a disconnection, THE WsClient SHALL automatically send a session restoration message if a session was previously active.
2. WHEN the WS_Handler receives a reconnection with a previous session ID, THE WS_Handler SHALL restore the session state and resume from the last known position.
3. IF the previous session has expired on the server, THEN THE WS_Handler SHALL respond with a SESSION_EXPIRED error prompting the frontend to start a new session.
4. WHEN the Frontend_Store detects a disconnection during an active session, THE Frontend_Store SHALL reset the `isProcessing` flag to false to re-enable user input.

### Requirement 12: Scene Data Caching for Choice Building

**User Story:** As a developer, I want scene YAML data cached after initial load, so that the choice-building function does not perform redundant file I/O on every turn.

#### Acceptance Criteria

1. WHEN a scene is loaded, THE SessionManager SHALL cache the parsed scene YAML data in memory for the duration of the session.
2. THE choice-building function SHALL read scene progression and dialogue data from the cached session data rather than re-reading the YAML file from disk.
3. WHEN a new scene is loaded, THE SessionManager SHALL replace the cached data with the new scene's data.

### Requirement 13: Mastery Score Bounds Enforcement

**User Story:** As a developer, I want mastery scores clamped between 0.0 and 1.0, so that the adaptive engine thresholds function correctly.

#### Acceptance Criteria

1. WHEN the MemoryAgent updates a mastery score, THE MemoryAgent SHALL clamp the resulting value to a minimum of 0.0 and a maximum of 1.0.
2. THE MemoryAgent SHALL apply the clamp operation before persisting the mastery score to disk.
3. THE AdaptiveEngine mastery update logic SHALL also clamp scores to the 0.0-1.0 range when applying evaluation deltas.

### Requirement 14: Session Rounds Double-Increment Fix

**User Story:** As a developer, I want session rounds incremented exactly once per user turn, so that XP is granted correctly and statistics are accurate.

#### Acceptance Criteria

1. THE TurnProcessor SHALL increment the session round counter exactly once per user turn execution.
2. THE WS_Handler SHALL NOT independently increment the session round counter outside the TurnProcessor.
3. THE CLI_App SHALL NOT independently increment the session round counter outside the TurnProcessor.
4. WHEN XP is granted for a message action, THE RewardManager SHALL grant XP exactly once per user turn.

### Requirement 15: Differentiated Choice Generation for Non-Restaurant Scenes

**User Story:** As a learner, I want practice choices that are relevant to the current scene, so that choice mode works correctly across all scenes.

#### Acceptance Criteria

1. WHEN generating choices for a scene, THE choice-building function SHALL read the expected answer from the current scene's dialogue script at the correct progression step index.
2. THE choice-building function SHALL generate a vocabulary-error option using words relevant to the current scene rather than a fixed restaurant-only word map.
3. THE choice-building function SHALL generate a pattern-error option based on the specific required patterns of the current scene.
4. IF the current scene does not have a matching dialogue entry for the current step, THEN THE choice-building function SHALL return null to indicate free-input mode.

### Requirement 16: Frontend-Backend Message Field Alignment

**User Story:** As a frontend developer, I want WebSocket message fields to match between backend sends and frontend handlers, so that XP notifications and score cards display correctly.

#### Acceptance Criteria

1. THE WS_Handler `xp_granted` message SHALL include fields `xp` (amount), `newTotal` (total XP), `levelUp` (boolean), `newLevel` (current level number), and `encouragementCn` (encouragement text) matching the Frontend_Store handler expectations.
2. THE WS_Handler `turn_score` message SHALL include fields `score` (overall 0-100), `grammarScore` (0-100), `vocabScore` (0-100), `fluencyScore` (0-100), `encouragementCn`, and `encouragementEn` matching the Frontend_Store handler expectations.
3. THE Frontend_Store SHALL successfully parse and display XP toast notifications using the aligned `xp_granted` message fields.
4. THE Frontend_Store SHALL successfully render the score card using the aligned `turn_score` message fields.

### Requirement 17: WebSocket Message Size Limit

**User Story:** As a system administrator, I want WebSocket messages limited to a safe maximum size, so that the server is protected from memory exhaustion attacks.

#### Acceptance Criteria

1. THE WS_Handler SHALL enforce a maximum incoming message size of 64 KB per WebSocket frame.
2. IF a client sends a message exceeding 64 KB, THEN THE WS_Handler SHALL close the WebSocket connection with a protocol error code and a descriptive close reason.
3. THE WS_Handler SHALL configure the FastAPI WebSocket endpoint with the message size limit at the connection level.

### Requirement 18: Scene Completion State Reset

**User Story:** As a learner, I want scene completion to properly reset session state, so that XP cannot be granted multiple times for the same scene completion.

#### Acceptance Criteria

1. WHEN a scene is marked as complete, THE SessionManager SHALL set a `scene_completed_processed` flag preventing duplicate scene completion reward processing.
2. IF `scene_completed_processed` is already true for the current scene, THEN THE RewardManager SHALL NOT grant scene completion XP again.
3. WHEN a new scene is loaded after completion, THE SessionManager SHALL reset the `scene_completed_processed` flag and the scene_complete context field.

### Requirement 19: Session Rounds Reset on Scene Load

**User Story:** As a learner, I want the round counter reset when I start a new scene, so that round limits apply per-scene rather than accumulating across scenes.

#### Acceptance Criteria

1. WHEN a new scene is loaded via `load_scene()`, THE SessionManager SHALL reset the session round counter to zero.
2. WHEN a new scene is loaded, THE SessionManager SHALL reset the consecutive failure counter to zero.
3. WHEN a new scene is loaded, THE SessionManager SHALL clear the scene_complete flag.
4. THE SessionManager SHALL preserve cross-scene state (total XP, streak data, completed scenes set) across scene transitions.
