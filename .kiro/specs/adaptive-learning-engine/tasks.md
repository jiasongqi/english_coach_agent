# Implementation Plan: Adaptive Learning Engine

## Overview

Implement a deterministic adaptive learning engine (`adaptive/` module) that integrates into the existing Orchestrator pipeline between the Evaluator and Coach steps. The engine provides difficulty management, SM-2 spaced repetition scheduling with an ML-adjusted easiness factor, and rule-based practice recommendations via an in-memory knowledge graph. All tasks use Python with pytest + Hypothesis for testing.

## Tasks

- [x] 1. Set up adaptive module structure and data models
  - [x] 1.1 Create `adaptive/` directory with `__init__.py`, `policy.py`, `scheduler.py`, `ef_adjuster.py`, `knowledge_graph.py`, `recommender.py`, and `engine.py`
    - Create the directory structure as specified in the design
    - In `adaptive/__init__.py`, export `AdaptiveEngine`, `LearningPolicy`, `AdaptiveDecision`
    - _Requirements: 1.1_

  - [x] 1.2 Implement `LearningPolicy` dataclass in `adaptive/policy.py`
    - Define typed fields: `promotion_threshold` (0.8), `demotion_threshold` (0.3), `initial_easiness` (2.5), `minimum_interval` (1), `maximum_interval` (60)
    - Implement `__post_init__` validation: promotion > demotion, initial_easiness >= 1.3, minimum_interval >= 1, maximum_interval >= minimum_interval
    - Implement `from_override(cls, overrides: Dict)` class method that merges overrides onto defaults
    - Raise `ValueError` with field name and constraint description for invalid configurations
    - _Requirements: 1.1, 1.2, 1.3, 1.4_

  - [x] 1.3 Write property tests for LearningPolicy
    - **Property 1: Policy override preserves unspecified defaults**
    - **Property 2: Policy validation rejects invalid configurations**
    - **Validates: Requirements 1.2, 1.3, 1.4**

  - [x] 1.4 Implement `ReviewItem`, `ReviewHistory`, `KnowledgeNode`, `KnowledgeEdge`, `DifficultyChange`, `Recommendation`, and `AdaptiveDecision` dataclasses
    - `ReviewItem` and `ReviewHistory` in `adaptive/scheduler.py` with fields as specified in design
    - `KnowledgeNode` and `KnowledgeEdge` in `adaptive/knowledge_graph.py` with `NodeType` enum (VOCABULARY, PATTERN, SCENE)
    - `DifficultyChange`, `Recommendation`, `AdaptiveDecision` in `adaptive/engine.py`
    - _Requirements: 2.5, 3.1, 4.1, 5.3, 7.3_

- [x] 2. Checkpoint - Ensure data model tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 3. Implement SM2Scheduler + EFAdjuster (hybrid SM-2 + ML)
  - [x] 3.1 Implement `EFAdjuster` class in `adaptive/ef_adjuster.py`
    - Constants: MIN_TRAINING_SAMPLES=10, MAX_ADJUSTMENT=0.3
    - `adjust_ef(item_id, base_ef, item_history) -> float`: apply ML adjustment bounded to ±0.3, fallback to base_ef when untrained or insufficient history (< 3 entries)
    - `train(all_history: List[ReviewHistory])`: OLS linear regression on 3 features (avg_quality, interval_ratio, error_momentum)
    - `_extract_features(history) -> List[float]`: compute the 3 features from review history
    - `save_model() -> Dict` and `load_model(cls, data) -> EFAdjuster`: serialization for persistence
    - Uses numpy for linear algebra (no heavy ML framework)
    - _Requirements: 3.3, 3.4, 3.5_

  - [x] 3.2 Implement `SM2Scheduler` class in `adaptive/scheduler.py`
    - Constructor accepts `LearningPolicy` and optional `EFAdjuster`
    - `compute_next_review(item: ReviewItem, quality: int, item_history: List[ReviewHistory] = None) -> ReviewItem`: implement SM-2 formula with EF update, apply ML adjustment via EFAdjuster when available, interval reset for quality < 3, interval clamping to policy bounds
    - `get_pending_reviews(items: List[ReviewItem], as_of: date) -> List[ReviewItem]`: filter items by next_review_date <= as_of
    - Handle repetition_count 0 → interval 1, repetition_count 1 → interval 6, else → round(interval * EF)
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

  - [x] 3.3 Write property tests for SM2Scheduler and EFAdjuster
    - **Property 4: SM-2 interval computation**
    - **Property 5: SM-2 easiness factor update**
    - **Property 6: SM-2 bounds invariant**
    - **Property 7: Pending reviews due-date filtering**
    - **Property 19: ML adjustment bounded invariant (±0.3, EF ≥ 1.3)**
    - **Property 20: ML fallback to pure SM-2 when insufficient data**
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7**

- [x] 4. Implement KnowledgeGraph
  - [x] 4.1 Implement `KnowledgeGraph` class in `adaptive/knowledge_graph.py`
    - Dict-based adjacency list: `nodes: Dict[str, KnowledgeNode]`, `edges: Dict[str, Dict[str, float]]`
    - `add_node(node: KnowledgeNode)`: add or update node, initialize edge dict
    - `add_edge(source_id, target_id, weight)`: bidirectional, update weight if exists (no duplicates)
    - `get_neighbors(node_id, max_hops=1) -> Set[str]`: BFS traversal returning nodes within max_hops (excluding source)
    - `load_scene(scene: SceneDefinition)`: extract required_words as vocab nodes, required_patterns as pattern nodes, create edges to scene node
    - `to_dict() -> Dict` and `from_dict(cls, data: Dict) -> KnowledgeGraph`: JSON serialization round-trip
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 8.4_

  - [x] 4.2 Write property tests for KnowledgeGraph
    - **Property 8: Knowledge graph bidirectionality**
    - **Property 9: Knowledge graph no-duplicate edges**
    - **Property 10: Knowledge graph scene extraction**
    - **Property 11: Knowledge graph traversal correctness**
    - **Property 18: Knowledge graph serialization round-trip**
    - **Validates: Requirements 4.2, 4.3, 4.4, 4.5, 8.4**

- [x] 5. Implement RecommendationEngine
  - [x] 5.1 Implement `RecommendationEngine` class in `adaptive/recommender.py`
    - Constants: VOCAB_ERROR_THRESHOLD=3, PATTERN_ERROR_THRESHOLD=2, TRANSLATIONESE_THRESHOLD=2, MAX_RECOMMENDATIONS=3
    - Constructor: accepts `KnowledgeGraph` and `LearningPolicy`
    - `generate_recommendations(session_errors, translationese_errors, mastery_scores, current_scene_items, next_scene_id) -> List[Recommendation]`
    - Rule 1: vocab items with error_count > 3 → focused drill
    - Rule 2: pattern items with error_count > 2 → pattern practice
    - Rule 3: translationese patterns with count > 2 → natural alternative recommendation
    - Rank by error_count descending, cap at MAX_RECOMMENDATIONS
    - Rule 4: scene promotion when all current items mastered and no error-based recommendations exist
    - Use `graph.get_neighbors(item_id, max_hops=1)` for related_items context
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 6.3_

  - [x] 5.2 Write property tests for RecommendationEngine
    - **Property 12: Error-threshold recommendation generation**
    - **Property 13: Recommendation context includes 1-hop neighbors**
    - **Property 14: Recommendation output shape**
    - **Property 15: Scene promotion recommendation**
    - **Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 6.3**

- [x] 6. Checkpoint - Ensure all component tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 7. Implement AdaptiveEngine facade
  - [x] 7.1 Implement `AdaptiveEngine` class in `adaptive/engine.py`
    - Constructor: accepts optional `LearningPolicy`, creates EFAdjuster, SM2Scheduler (with EFAdjuster), KnowledgeGraph, RecommendationEngine internally
    - Maintains `review_items: List[ReviewItem]`, `review_history: List[ReviewHistory]`, `session_errors: Dict[str, int]`, `translationese_errors: Dict[str, int]`
    - `adapt(eval_result: EvaluationResult, mastery_state: Dict[str, float]) -> AdaptiveDecision`:
      - Step 1: Apply mastery deltas from eval_result.mastery_updates
      - Step 2: Track session errors from eval_result.mistakes
      - Step 3: Check promotion/demotion thresholds against graph nodes (MIN_DIFFICULTY=1, MAX_DIFFICULTY=5)
      - Step 4: Update spaced repetition schedule via SM2Scheduler (passing item_history for ML adjustment), record ReviewHistory events, retrain EFAdjuster every 20 reviews when >= MIN_TRAINING_SAMPLES
      - Step 5: Generate recommendations via RecommendationEngine
    - `_score_to_quality(eval_result) -> int`: map average score to SM-2 quality (0-5)
    - `reset_session_errors()`: clear session counters
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 7.2, 7.3_

  - [x] 7.2 Write property tests for AdaptiveEngine
    - **Property 3: Difficulty adjustment correctness**
    - **Property 16: AdaptiveDecision structure completeness**
    - **Validates: Requirements 2.1, 2.2, 2.5, 7.3**

- [x] 8. Implement persistence integration
  - [x] 8.1 Add adaptive state persistence methods to `AdaptiveEngine`
    - `save_state(memory_agent)`: serialize review_items, review_history, ef_model (via ef_adjuster.save_model()), session_errors, translationese_errors → `adaptive_schedule.json` via `memory_agent._save_json()`; serialize graph via `to_dict()` → `knowledge_graph.json`
    - `load_state(memory_agent)`: load and deserialize from Memory_Agent JSON files; restore EFAdjuster model state; on missing/corrupted file, initialize with defaults and log warning
    - Date serialization: use ISO format strings for `next_review_date`
    - _Requirements: 8.1, 8.2, 8.3, 8.4_

  - [x] 8.2 Write property tests for persistence
    - **Property 17: State persistence round-trip**
    - **Validates: Requirements 8.2**

- [x] 9. Integrate into Orchestrator pipeline
  - [x] 9.1 Modify `orchestrator.py` to wire AdaptiveEngine into the run loop
    - Import `AdaptiveEngine`, `TranslationDetector` (already in `tools/`)
    - Add `self.adaptive_engine` and `self.translation_detector` to `__init__`
    - In `run()`: call `translation_detector.detect(user_input)` before evaluator; track translationese_errors
    - Call `adaptive_engine.adapt(eval_result, mastery_state)` after evaluator, before coach
    - Build `mastery_state` dict from `self.memory.mastery` (existing flat structure)
    - Pass `pending_reviews` and `recommendations` to coach_state
    - Set `coach_state["priority"] = "review"` when pending_reviews exist
    - Persist adaptive state via `adaptive_engine.save_state(self.memory)` after adapt
    - _Requirements: 6.1, 6.2, 6.4, 7.1, 7.2, 7.3, 7.4, 7.5_

  - [x] 9.2 Load scene into KnowledgeGraph in `load_scene()` method
    - After loading scene YAML, create a `SceneDefinition` and call `adaptive_engine.graph.load_scene(scene_def)`
    - Load persisted adaptive state on session start via `adaptive_engine.load_state(self.memory)`
    - _Requirements: 4.3, 8.2_

  - [x] 9.3 Write integration tests for Orchestrator adaptive pipeline
    - Test pipeline ordering: TranslationDetector → Evaluator → adapt() → Coach
    - Test that pending_reviews and recommendations flow through to coach_state
    - Test translationese detection wires into adaptive_engine.translationese_errors
    - Test ML model persists and reloads correctly across sessions
    - _Requirements: 6.1, 7.1, 7.4, 7.5_

- [x] 10. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- All property tests are mandatory (no optional tasks)
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate 20 universal correctness properties defined in the design
- SM-2 + ML hybrid: SM-2 provides the deterministic baseline, EFAdjuster learns a personalized offset (bounded ±0.3) from review history using linear regression — gracefully falls back to pure SM-2 when insufficient data
- The language for implementation is Python (matching existing codebase)
- Testing framework: pytest + hypothesis
- numpy required for EFAdjuster (add to requirements.txt)
- All adaptive logic except EFAdjuster training is deterministic with no LLM dependency

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.4"] },
    { "id": 2, "tasks": ["1.3", "3.1", "3.2"] },
    { "id": 3, "tasks": ["3.3", "4.1"] },
    { "id": 4, "tasks": ["4.2", "5.1"] },
    { "id": 5, "tasks": ["5.2", "7.1"] },
    { "id": 6, "tasks": ["7.2", "8.1"] },
    { "id": 7, "tasks": ["8.2", "9.1", "9.2"] },
    { "id": 8, "tasks": ["9.3"] }
  ]
}
```
