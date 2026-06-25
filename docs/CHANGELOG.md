# Changelog

All notable changes to this project will be documented in this file.

## [2.1.1] - 2026-06-16

### Fixed
- `evaluator_agent.py` — bare `except:` → `except (json.JSONDecodeError, ValueError, KeyError):`
- `coach_agent.py` — relative path `open('prompts/coach_prompt.md')` → `os.path.join(os.path.dirname(...))` based path
- `orchestrator.py` — relative path `f"scenes/{scene_id}.yaml"` → `os.path.join(os.path.dirname(__file__), ...)` based path, added missing `import os`
- `coach_agent.py` / `evaluator_agent.py` — API Key 改用 `os.environ.get("XIAOMI_API_KEY")` 环境变量
- `memory_agent.py` / `streak.py` / `daily_tasks.py` — 默认 base_path 改用 `__file__` 相对绝对路径，不再依赖 CWD

### Documentation
- wiki.md — fixed outdated LearningPolicy fields (promotion_threshold/demotion_threshold)
- wiki.md — fixed outdated AdaptiveEngine API (now single `adapt()` method returning AdaptiveDecision)
- wiki.md — added Section 13 (Session Summary), Section 14 (Streak), Section 15 (Daily Tasks)
- wiki.md — updated REST API table with /api/streak and /api/daily-tasks routes
- wiki.md — updated memory file structure with adaptive_schedule.json, knowledge_graph.json, streak.json, daily_tasks.json
- wiki.md — updated appendix C with new module descriptions

## [2.1.0] - 2026-06-15

### Added

#### API Server (api/)
- `server.py` — FastAPI entry point with CORS, REST + WebSocket routing
- `ws_handler.py` — WebSocket handler for /ws/practice, bridges frontend ↔ Orchestrator
- `routes/scene.py` — GET /api/scenes, GET /api/scenes/{id} (auto-scans scenes/ directory)
- `routes/progress.py` — GET /api/progress (mastery, error distribution, vocabulary stats)
- `routes/user.py` — GET /api/user, GET /api/user/memory

#### New Scenes
- `self_introduction_l1.yaml` — Self introduction (name, job, hobby)
- `supermarket_shopping_l1.yaml` — Supermarket shopping (find items, check prices)
- `coffee_shop_l1.yaml` — Coffee shop ordering (order coffee, ask price)

#### CLI Enhancements
- `/scenes` command — list all available scenes
- `/help` command — show available commands
- `/status` — now shows mastery bars, error profile, and event count
- `/level` — now shows current level when called without arguments

### Changed
- `app.py` — refactored with slash command dispatcher, added scene listing
- `requirements.txt` — added fastapi>=0.110.0, uvicorn[standard]>=0.29.0

### Documentation
- wiki.md — added Section 10 (API Server), Section 11 (Frontend), Section 12 (Scene System)
- README.md / README_zh.md — updated project structure, features, quick start (CLI + Web mode)
- Updated appendix B (command list) and appendix C (file description)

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
