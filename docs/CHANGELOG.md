# Changelog

All notable changes to this project will be documented in this file.

## [2.0.0] - 2026-06-13

### Added
- AgentScope 2.0 integration
- Multi-agent architecture (Coach, Evaluator, Memory)
- Scene-based learning system
- Adaptive difficulty (L1-L4)
- Progress tracking (mastery, errors, events)
- YAML scene definitions
- Markdown prompt templates
- Translation tone detector
- Bilingual README (EN/CN)
- Project wiki documentation

#### Adaptive Engine (adaptive/)
- `policy.py` — LearningPolicy dataclass, configurable thresholds + validation
- `ef_adjuster.py` — Lightweight ML layer (linear regression), personalized SM-2 easiness factor
- `scheduler.py` — SM2Scheduler, SM-2 + ML hybrid spaced repetition scheduling
- `knowledge_graph.py` — Lightweight knowledge graph (vocab ↔ pattern ↔ scene)
- `recommender.py` — Rule-based recommendation engine (error threshold + graph association)
- `engine.py` — AdaptiveEngine facade, 5-step adaptive loop + persistence

#### Adaptive Loop
- Observe → Evaluate → Adapt → Practice → Re-evaluate
- SM-2 spaced repetition with ML adjustment
- Knowledge graph-driven recommendations

### Changed
- Migrated from AgentScope 1.x to 2.0 API
- Replaced SequentialPipeline with manual orchestration
- Updated model configuration (OpenAIChatModel with Parameters)
- Restructured project layout

### Removed
- Legacy main.py
- Legacy coach_agent_prompt.py
- Legacy correction_agent.py
- Legacy tool_stub.py

## [1.0.0] - 2026-06-12

### Added
- Initial MVP
- Basic conversation loop
- Simple scoring system
- JSON memory storage
