# English Coach Agent — 功能渐进式路线图

> 从 MVP 到完整产品的渐进式功能演进

---

## Phase 1: MVP 核心 (v1.0) ✅

**目标**：能跑通基本对话

| 模块 | 功能 | 状态 |
|------|------|------|
| `app.py` | CLI 交互循环 | ✅ |
| `agents/coach_agent.py` | LLM 教练回复 | ✅ |
| `agents/evaluator_agent.py` | LLM 评估回答 | ✅ |
| `agents/memory_agent.py` | JSON 持久化记忆 | ✅ |
| `models/schema.py` | EvaluationResult / LearningEvent 数据类 | ✅ |
| `scenes/` | restaurant_l1 场景 YAML | ✅ |
| `prompts/` | coach / evaluator prompt 模板 | ✅ |

---

## Phase 2: 自适应引擎 (v2.0) ✅

**目标**：学习过程能根据表现自动调整

| 模块 | 功能 | 状态 |
|------|------|------|
| `adaptive/policy.py` | LearningPolicy 可配置阈值 | ✅ |
| `adaptive/engine.py` | AdaptiveEngine 统一 adapt() 入口 | ✅ |
| `adaptive/scheduler.py` | SM-2 间隔复习调度 | ✅ |
| `adaptive/ef_adjuster.py` | 线性回归 ML 调节 easiness factor | ✅ |
| `adaptive/knowledge_graph.py` | vocab ↔ pattern ↔ scene 知识图谱 | ✅ |
| `adaptive/recommender.py` | 规则推荐引擎（错误阈值 + 图谱关联） | ✅ |
| `tools/translation_detector.py` | 翻译腔检测 | ✅ |
| `orchestrator.py` | 状态机编排（TranslationDetector → Evaluator → Adapt → Coach） | ✅ |

**自适应闭环**：
```
Observe → Evaluate → Adapt → Practice → Re-evaluate
```

---

## Phase 3: API + 前端 (v2.1) ✅

**目标**：从 CLI 扩展到 Web 端

| 模块 | 功能 | 状态 |
|------|------|------|
| `api/server.py` | FastAPI 入口 + CORS + 路由注册 | ✅ |
| `api/ws_handler.py` | WebSocket /ws/practice 实时对话 | ✅ |
| `api/routes/scene.py` | GET /api/scenes, GET /api/scenes/{id} | ✅ |
| `api/routes/progress.py` | GET /api/progress 掌握度统计 | ✅ |
| `api/routes/user.py` | GET /api/user, GET /api/user/memory | ✅ |
| `frontend/` | React + TypeScript + Vite PWA | ✅ |
| `scenes/` | +3 新场景（coffee_shop, supermarket, self_introduction） | ✅ |

---

## Phase 4: 学习动力系统 (v2.1.1) ✅

**目标**：增强用户粘性和学习节奏

| 模块 | 功能 | 状态 |
|------|------|------|
| `adaptive/session_summary.py` | 场景完成时自动生成中文总结（零 LLM 消耗） | ✅ |
| `adaptive/streak.py` | 连续学习天数追踪 + 里程碑成就 | ✅ |
| `adaptive/daily_tasks.py` | SM-2 + 知识图谱驱动的每日微任务 | ✅ |
| `api/routes/streak.py` | GET /api/streak, POST /api/streak/checkin | ✅ |
| `api/routes/daily_tasks.py` | GET /api/daily-tasks, POST complete | ✅ |

---

## Phase 5: 多用户 + 语音 (v3.0) 🔲

**目标**：支持多用户和语音交互

| 模块 | 功能 | 状态 |
|------|------|------|
| 用户系统 | 注册/登录，多用户数据隔离 | 🔲 |
| 语音输入 | Whisper ASR 语音转文字 | 🔲 |
| 语音输出 | TTS 回复朗读（已有 TTSButton 组件） | 🔲 |
| L3/L4 场景 | 自由对话场景（无选项模式） | 🔲 |
| 场景编辑器 | 可视化创建/编辑场景 YAML | 🔲 |

---

## Phase 6: 智能增强 (v4.0) 🔲

**目标**：更智能的个性化学习

| 模块 | 功能 | 状态 |
|------|------|------|
| 发音评估 | 语音发音评分（音素级） | 🔲 |
| 语法图谱 | 扩展知识图谱覆盖语法点 | 🔲 |
| 学习路径推荐 | 基于掌握度自动推荐下一个场景 | 🔲 |
| 错误模式分析 | ML 聚类分析常见错误模式 | 🔲 |
| 对话记忆 | 跨会话的长期对话记忆 | 🔲 |

---

## 版本对照

| 版本 | 日期 | 核心变化 |
|------|------|----------|
| v1.0 | 2026-06-12 | MVP：CLI + 基本对话 + JSON 记忆 |
| v2.0 | 2026-06-13 | 自适应引擎：SM-2 + ML + 知识图谱 + 推荐 |
| v2.1 | 2026-06-15 | API + H5 前端 + 4 个场景 + WebSocket |
| v2.1.1 | 2026-06-16 | 会话总结 + Streak + 每日任务 + Bug 修复 |
| v3.0 | — | 多用户 + 语音 + L3/L4 场景 |
| v4.0 | — | 发音评估 + 语法图谱 + 智能路径 |

---

## 技术债 & 已知问题

| 问题 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| API Key 硬编码 | P1 | ✅ 已修复 | 改用 `os.environ.get("XIAOMI_API_KEY")` 环境变量，保留默认值 fallback |
| asyncio.run() 嵌套 | P2 | ✅ 无问题 | ws_handler 已用 `asyncio.to_thread()` 规避，CLI 模式下 `asyncio.run()` 是正确用法 |
| bare except | P2 | ✅ 已修复 | → `except (json.JSONDecodeError, ValueError, KeyError):` |
| 相对路径依赖 CWD | P2 | ✅ 已修复 | coach/orchestrator 改用 `os.path.dirname(__file__)` 绝对路径 |
| MemoryAgent 默认 base_path | P3 | ✅ 已修复 | MemoryAgent/StreakManager/DailyTaskGenerator 默认改用 `__file__` 相对绝对路径 |
