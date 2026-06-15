# Requirements Document

## Introduction

The Adaptive Learning Engine is a deterministic strategy layer (`adaptive/` directory) for the English Oral Coach platform. It personalizes the learning experience by dynamically adjusting difficulty, scheduling spaced repetition reviews using an SM-2 algorithm variant, and recommending targeted practice through a lightweight knowledge graph. The engine operates as a pure Python module called directly by the Orchestrator, executing the adaptive loop: Observe → Evaluate → Adapt → Practice → Re-evaluate.

## Glossary

- **Adaptive_Engine**: The deterministic strategy module (`adaptive/`) responsible for difficulty adjustment, spaced repetition scheduling, and practice recommendations.
- **Orchestrator**: The central pipeline controller (`orchestrator.py`) that sequences agents and calls the Adaptive_Engine.
- **LearningPolicy**: A Python dataclass containing configurable thresholds and SM-2 parameters (promotion_threshold, demotion_threshold, initial_easiness, minimum_interval) with default values, supporting runtime override.
- **Mastery_Score**: A numeric value between 0.0 and 1.0 representing the learner's proficiency for a specific knowledge item (vocabulary, pattern, or scene).
- **Promotion_Threshold**: The Mastery_Score value (default 0.8) at or above which a learner advances to the next difficulty level for a knowledge item.
- **Demotion_Threshold**: The Mastery_Score value (default 0.3) at or below which a learner is moved back to a lower difficulty level for a knowledge item.
- **SM2_Scheduler**: The spaced repetition component implementing a SuperMemo-2 algorithm variant with easiness factor adjustment based on evaluation quality.
- **Easiness_Factor**: A per-item multiplier (minimum 1.3) used by SM2_Scheduler to compute the next review interval.
- **Knowledge_Graph**: A lightweight in-memory graph structure representing associations between vocabulary, patterns, and scenes.
- **Recommendation_Engine**: The component that uses Knowledge_Graph associations and error-threshold rules to suggest targeted practice items.
- **TranslationDetector**: An existing tool (`tools/translation_detector.py`) that identifies Chinese-to-English translation patterns in learner output.
- **Memory_Agent**: The existing agent (`agents/memory_agent.py`) responsible for persisting mastery data, learning events, and error patterns.
- **EvaluationResult**: The existing dataclass (`models/schema.py`) containing scores, mistakes, and mastery updates produced by the Evaluator.

## Requirements

### Requirement 1: Learning Policy Configuration

**User Story:** As a developer, I want adaptive strategy parameters defined as a Python dataclass with sensible defaults, so that I can tune the system without modifying core logic.

#### Acceptance Criteria

1. THE LearningPolicy SHALL define promotion_threshold (default 0.8), demotion_threshold (default 0.3), initial_easiness (default 2.5), minimum_interval (default 1 day), and maximum_interval (default 60 days) as typed fields with default values.
2. WHEN a runtime override dictionary is provided, THE Adaptive_Engine SHALL merge the override values into LearningPolicy, replacing only the specified fields.
3. THE LearningPolicy SHALL validate that promotion_threshold is greater than demotion_threshold.
4. IF an invalid configuration value is provided, THEN THE Adaptive_Engine SHALL raise a ValueError with a message identifying the invalid field and constraint.

### Requirement 2: Mastery Level Promotion and Demotion

**User Story:** As a learner, I want the system to automatically advance me when I demonstrate proficiency and provide extra support when I struggle, so that practice stays appropriately challenging.

#### Acceptance Criteria

1. WHEN a knowledge item Mastery_Score reaches or exceeds the Promotion_Threshold, THE Adaptive_Engine SHALL promote the item to the next difficulty level.
2. WHEN a knowledge item Mastery_Score drops to or below the Demotion_Threshold, THE Adaptive_Engine SHALL demote the item to the previous difficulty level.
3. WHILE a knowledge item is at the lowest difficulty level and Mastery_Score drops to or below Demotion_Threshold, THE Adaptive_Engine SHALL flag the item for focused remediation without further demotion.
4. WHILE a knowledge item is at the highest difficulty level and Mastery_Score reaches or exceeds Promotion_Threshold, THE Adaptive_Engine SHALL mark the item as mastered without further promotion.
5. WHEN a promotion or demotion occurs, THE Adaptive_Engine SHALL return a DifficultyChange event containing the item identifier, previous level, new level, and triggering Mastery_Score.

### Requirement 3: SM-2 Spaced Repetition Scheduling

**User Story:** As a learner, I want the system to schedule review sessions at optimal intervals, so that I retain learned material efficiently over time.

#### Acceptance Criteria

1. WHEN a learner completes a practice item, THE SM2_Scheduler SHALL compute the next review date using the SM-2 formula: interval = previous_interval * Easiness_Factor.
2. WHEN the evaluation quality score is below 3 (on a 0–5 scale), THE SM2_Scheduler SHALL reset the interval to 1 day and retain the current Easiness_Factor.
3. WHEN the evaluation quality score is 3 or above, THE SM2_Scheduler SHALL update the Easiness_Factor using the formula: EF' = EF + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)).
4. THE SM2_Scheduler SHALL enforce that Easiness_Factor does not drop below 1.3.
5. THE SM2_Scheduler SHALL enforce that the computed interval does not exceed LearningPolicy maximum_interval.
6. THE SM2_Scheduler SHALL enforce that the computed interval is at least LearningPolicy minimum_interval.
7. WHEN a review item is due (current date is at or past the scheduled review date), THE SM2_Scheduler SHALL include the item in the list of pending reviews returned to the Orchestrator.

### Requirement 4: Knowledge Graph Construction and Maintenance

**User Story:** As a developer, I want vocabulary, patterns, and scenes linked in a graph structure, so that the recommendation engine can identify related practice items.

#### Acceptance Criteria

1. THE Knowledge_Graph SHALL represent three node types: vocabulary, pattern, and scene.
2. THE Knowledge_Graph SHALL represent edges as bidirectional associations between vocabulary and pattern, pattern and scene, and vocabulary and scene.
3. WHEN a scene definition YAML file is loaded, THE Knowledge_Graph SHALL extract required_words as vocabulary nodes and required_patterns as pattern nodes, creating edges to the scene node.
4. WHEN a new edge is added between two nodes that already exist, THE Knowledge_Graph SHALL update the edge weight without creating duplicate edges.
5. THE Knowledge_Graph SHALL provide a traversal method that returns all nodes within a specified hop distance from a given source node.

### Requirement 5: Rule-Based Recommendation Engine

**User Story:** As a learner, I want the system to recommend targeted practice when I repeatedly struggle with specific items, so that I address weaknesses efficiently.

#### Acceptance Criteria

1. WHEN a vocabulary item error count exceeds 3 within the current session, THE Recommendation_Engine SHALL generate a focused drill recommendation for that vocabulary item.
2. WHEN a pattern error count exceeds 2 within the current session, THE Recommendation_Engine SHALL generate a targeted pattern practice recommendation.
3. WHEN a recommendation is generated for a knowledge item, THE Recommendation_Engine SHALL use Knowledge_Graph traversal to include related items (within 1 hop) in the recommendation context.
4. THE Recommendation_Engine SHALL rank recommendations by error frequency in descending order.
5. THE Recommendation_Engine SHALL return a maximum of 3 recommendations per adaptive cycle.
6. WHILE the learner Mastery_Score for all items in the current scene exceeds Promotion_Threshold, THE Recommendation_Engine SHALL recommend the next scene in the progression sequence.

### Requirement 6: TranslationDetector Integration

**User Story:** As a learner, I want the system to detect Chinese-English translation patterns in my responses and adapt practice accordingly, so that I develop native-like expression habits.

#### Acceptance Criteria

1. WHEN learner input is received, THE Adaptive_Engine SHALL invoke TranslationDetector.detect() on the input text before evaluation scoring.
2. WHEN TranslationDetector returns has_translation_tone as true, THE Adaptive_Engine SHALL record the detected pattern as a translationese error type in the error tracking data.
3. WHEN translationese errors for the same pattern exceed 2 occurrences, THE Recommendation_Engine SHALL generate a recommendation targeting the natural English alternative for that pattern.
4. THE Adaptive_Engine SHALL pass TranslationDetector results to the EvaluationResult as part of the evaluation pipeline context.

### Requirement 7: Adaptive Loop Orchestration

**User Story:** As a developer, I want the adaptive loop integrated into the existing Orchestrator pipeline, so that adaptive decisions happen transparently each turn.

#### Acceptance Criteria

1. WHEN the Orchestrator processes a learner turn, THE Orchestrator SHALL call Adaptive_Engine.adapt() after the Evaluator step and before the Coach step.
2. THE Adaptive_Engine.adapt() method SHALL accept an EvaluationResult and current mastery state as input parameters.
3. THE Adaptive_Engine.adapt() method SHALL return an AdaptiveDecision containing: difficulty_changes (list), pending_reviews (list), recommendations (list), and updated_mastery (dict).
4. WHEN AdaptiveDecision contains pending_reviews, THE Orchestrator SHALL prioritize review items over new scene progression in the next practice turn.
5. WHEN AdaptiveDecision contains recommendations, THE Orchestrator SHALL pass the recommendation list to the Coach agent for integration into the next response.
6. THE Adaptive_Engine SHALL complete the adapt() call within 50 milliseconds for typical workloads (up to 500 tracked items).

### Requirement 8: Data Persistence and State Recovery

**User Story:** As a learner, I want my adaptive state preserved between sessions, so that the system remembers my review schedule and progress.

#### Acceptance Criteria

1. WHEN the Adaptive_Engine computes updated review schedules, THE Adaptive_Engine SHALL persist schedule data through Memory_Agent using the existing JSON file storage mechanism.
2. WHEN a new session starts, THE Adaptive_Engine SHALL load the persisted review schedule and mastery data from Memory_Agent storage.
3. IF the persisted data file is missing or corrupted, THEN THE Adaptive_Engine SHALL initialize with default state values and log a warning message.
4. THE Adaptive_Engine SHALL store Knowledge_Graph data in a JSON-serializable format compatible with Memory_Agent file storage.
