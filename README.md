# English Coach Agent (Tina)

> **An AgentScope-based multi-agent English coaching system** — role-playing scenes, tool-augmented coaching, adaptive memory, and a real-time H5 client.

[English](#english) | [中文](#中文)

---

## English

### What this project is

This is an **AI Agent** project first, a language-learning product second.

It is built on **[AgentScope](https://github.com/modelscope/agentscope) ≥ 2.0**: agents wrap LLM calls with system prompts, tools, and structured outputs; an **Orchestrator** runs the Observe → Evaluate → Adapt → Practice → Reflect loop; long-term state lives in a **Memory Agent** plus adaptive modules (SM-2, knowledge graph, Reflexion).

Learners talk to **Tina** (React H5/PWA). Engineers run the same agent pipeline via CLI or WebSocket.

### Product screenshots

<p align="center">
  <img src="docs/screenshots/home.png" alt="Tina home — AI scene matching & daily tasks" width="280" />
  &nbsp;
  <img src="docs/screenshots/practice.png" alt="Practice — coach agent + A/B/C choices" width="280" />
</p>

<p align="center">
  <em>Left:</em> Home — AI random scene match, quick scenes, daily tasks ·
  <em>Right:</em> Practice — coach agent opens the scene, L1 A/B/C choices, tap-to-define words
</p>

### Agent architecture

```mermaid
flowchart TB
  subgraph Client
    UI[Tina H5 / CLI]
  end

  subgraph Runtime["Agent runtime"]
    ORCH[Orchestrator<br/>state machine + turn pipeline]
    CTA[CombinedTurnAgent<br/>live LLM path — eval + coach stream]
    COACH[CoachAgent<br/>AgentScope Agent + dictionary tool]
    EVAL[EvaluatorAgent<br/>AgentScope Agent + Pydantic schema]
    MEM[MemoryAgent<br/>mastery / profile / events]
  end

  subgraph Tools["Tools & skills"]
    FP[choice_fastpath / similarity]
    CACHE[response_cache]
    DICT[dictionary EN+ZH]
    TD[translation_detector]
    VAR[scene_variator]
  end

  subgraph Adaptive["Adaptive brain"]
    ENG[AdaptiveEngine SM-2 + KG]
    REF[Reflexion memory]
    PARA[Paradigm selector]
    MET[Learning metrics]
  end

  UI <-->|REST + WS /ws/practice| ORCH
  ORCH --> FP
  ORCH --> CACHE
  ORCH --> CTA
  ORCH --> MEM
  ORCH --> ENG
  CTA -.->|compat / rollback| COACH
  CTA -.-> EVAL
  COACH --> DICT
  ENG --> REF
  ENG --> PARA
  ENG --> MET
  ORCH --> TD
  ORCH --> VAR
```

| Role | Responsibility |
|------|----------------|
| **Orchestrator** | Session state, scene load, turn limits, when to call tools vs LLM, rewards & reflection |
| **CombinedTurnAgent** | **Live path**: one streamed LLM call → JSON evaluation line + coach utterance |
| **CoachAgent** | AgentScope `Agent` + prompt templates + dictionary tool injection (CLI / rollback) |
| **EvaluatorAgent** | AgentScope `Agent` + Pydantic `EvalOutput` (CLI / rollback) |
| **MemoryAgent** | Persist mastery, dialogue events, per-user isolation under `memory/users/{id}/` |
| **Tools** | Fastpath grading, cache, dictionary, translationese detect, scene variation — agents call or Orchestrator gates them |
| **Adaptive stack** | SM-2 scheduler, knowledge graph, Reflexion failures, paradigm instructions injected into prompts |

**Design choice (latency):** most L1 A/B/C turns never hit the LLM — the Orchestrator short-circuits through **tools** (`choice_fastpath`). That is still an agent system: the runtime decides *whether* to reason with the model or execute a skill.

### Agent loop

```
Observe → Evaluate → Adapt → Practice → Re-evaluate → Reflect
```

1. **Observe** — user utterance / choice + scene context  
2. **Evaluate** — fastpath / cache / CombinedTurnAgent structured scores & mistakes  
3. **Adapt** — mastery update, SM-2, Reflexion, paradigm hints for next prompt  
4. **Practice** — next coach line + A/B/C or free prompt  
5. **Reflect** — session reflection JSONL after scene complete  

### Product capabilities (what the agent delivers)

- **17 scenes** — L1×11 choice, L2×4 + L3×2 free input  
- Streaming coach replies over WebSocket; XP, streak, achievements, daily tasks, mistake book  
- Tap-to-define dictionary (EN + ZH + examples) as a first-class tool surface  
- Custom scene text → keyword match onto an existing YAML scene (not open-ended scene generation)  
- JWT multi-tenant memory; Docker Compose deploy  

### Scenes

| ID | Level | Mode | EN | ZH |
|----|-------|------|----|----|
| `restaurant_l1` | L1 | choice | Fast Food Ordering | 餐厅点餐 |
| `coffee_shop_l1` | L1 | choice | Coffee Shop | 咖啡店点单 |
| `supermarket_shopping_l1` | L1 | choice | Supermarket Shopping | 超市购物 |
| `self_introduction_l1` | L1 | choice | Self Introduction | 自我介绍 |
| `travel_l1` | L1 | choice | Airport Check-in | 机场值机 |
| `hotel_checkin_l1` | L1 | choice | Hotel Check-in | 酒店入住 |
| `banking_l1` | L1 | choice | At the Bank | 银行开户 |
| `phone_call_l1` | L1 | choice | Phone Call | 电话沟通 |
| `asking_directions_l1` | L1 | choice | Asking Directions | 问路指路 |
| `shopping_clothes_l1` | L1 | choice | Shopping for Clothes | 买衣服 |
| `at_the_gym_l1` | L1 | choice | At the Gym | 健身房 |
| `doctor_visit_l2` | L2 | free | Visiting the Doctor | 看医生 |
| `job_interview_l2` | L2 | free | Job Interview | 英文面试 |
| `ordering_delivery_l2` | L2 | free | Food Delivery | 点外卖 |
| `making_friends_l2` | L2 | free | Making Friends | 交友闲聊 |
| `presentation_l3` | L3 | free | Presentation | 项目汇报 |
| `negotiation_l3` | L3 | free | Business Negotiation | 商务谈判 |

YAML scene levels are fixed; the adaptive engine schedules **items**, it does not auto-promote scene difficulty L1→L4.

### Repository map

```
orchestrator.py                   # Agent runtime / state machine
agents/
  combined_turn_agent.py          # Live LLM agent (stream)
  coach_agent.py                  # AgentScope Coach + dictionary tool
  evaluator_agent.py              # AgentScope Evaluator + Pydantic
  memory_agent.py                 # Long-term memory
adaptive/                         # SM-2, KG, Reflexion, metrics, XP…
tools/                            # Agent skills (fastpath, dict, cache…)
prompts/                          # System prompts for agents
scenes/*.yaml                     # Scene “world” definitions
api/                              # FastAPI + WS bridge into Orchestrator
frontend/                         # Tina H5/PWA
docs/llm-latency-benchmark.md
```

### Quick start

```bash
cp .env.example .env          # set XIAOMI_API_KEY
pip install -r requirements.txt

python app.py                 # talk to the agent in CLI
python -m api.server          # agent API + WS → :8000

cd frontend && npm install && npm run dev   # Tina → :3000
```

Docker: `docker compose up --build` (API `:8000`, UI `:80`).

### API (bridge into the agent)

```
POST /api/auth/token
GET  /api/scenes[/random|/{id}]  |  POST /api/scenes/custom
GET  /api/dictionary/{word}      # tool surface for tap-to-define
GET  /api/progress|/xp|/streak|/achievements|/daily-tasks|/mistakes|/metrics/*
WS   /ws/practice                # start → session_ready; user_* → evaluation + coach_*
```

### Configuration & latency

LLM via OpenAI-compatible endpoint (`XIAOMI_*`). Timeouts: `LLM_REQUEST_TIMEOUT_SECONDS` (per-read), `LLM_TURN_TIMEOUT_SECONDS` (wall-clock turn). See `.env.example` and [docs/llm-latency-benchmark.md](docs/llm-latency-benchmark.md).

```bash
pytest tests/ -v
python tools/bench_llm.py --runs 3
```

---

## 中文

### 这是什么项目

这首先是一个 **AI Agent 项目**，其次才是英语口语产品。

基于 **[AgentScope](https://github.com/modelscope/agentscope) ≥ 2.0**：用 Agent 封装 LLM（系统提示、工具、结构化输出）；用 **Orchestrator** 跑 Observe → Evaluate → Adapt → Practice → Reflect；用 **Memory Agent** + 自适应模块（SM-2、知识图谱、Reflexion）做长期记忆与策略。

学员端是 **Tina**（React H5/PWA）；开发者可用 CLI / WebSocket 直接打同一套 Agent 管线。

### 产品截图

<p align="center">
  <img src="docs/screenshots/home.png" alt="首页 — AI 场景匹配与每日任务" width="280" />
  &nbsp;
  <img src="docs/screenshots/practice.png" alt="练习页 — 教练 Agent + A/B/C" width="280" />
</p>

<p align="center">
  <em>左：</em>首页 — AI 随机匹配、常用场景、每日任务 ·
  <em>右：</em>练习 — 教练开场、L1 点选、可点词查义
</p>

### Agent 架构

```mermaid
flowchart TB
  subgraph Client
    UI[Tina H5 / CLI]
  end

  subgraph Runtime["Agent 运行时"]
    ORCH[Orchestrator<br/>状态机 + 回合管线]
    CTA[CombinedTurnAgent<br/>线上 LLM 路径 — 评测 + 教练流式]
    COACH[CoachAgent<br/>AgentScope Agent + 词典工具]
    EVAL[EvaluatorAgent<br/>AgentScope Agent + Pydantic]
    MEM[MemoryAgent<br/>掌握度 / 档案 / 事件]
  end

  subgraph Tools["工具与技能"]
    FP[choice_fastpath / similarity]
    CACHE[response_cache]
    DICT[dictionary 英+中]
    TD[translation_detector]
    VAR[scene_variator]
  end

  subgraph Adaptive["自适应大脑"]
    ENG[AdaptiveEngine SM-2 + KG]
    REF[Reflexion 失败记忆]
    PARA[Paradigm 范式选择]
    MET[Learning metrics]
  end

  UI <-->|REST + WS /ws/practice| ORCH
  ORCH --> FP
  ORCH --> CACHE
  ORCH --> CTA
  ORCH --> MEM
  ORCH --> ENG
  CTA -.->|兼容 / 回滚| COACH
  CTA -.-> EVAL
  COACH --> DICT
  ENG --> REF
  ENG --> PARA
  ENG --> MET
  ORCH --> TD
  ORCH --> VAR
```

| 角色 | 职责 |
|------|------|
| **Orchestrator** | 会话状态、场景加载、回合上限；决定何时用工具、何时调 LLM；发奖与反思 |
| **CombinedTurnAgent** | **线上热路径**：一次流式 LLM → 评测 JSON 行 + 教练话术 |
| **CoachAgent** | AgentScope `Agent` + 提示词模板 + 词典工具注入（CLI / 回滚） |
| **EvaluatorAgent** | AgentScope `Agent` + Pydantic `EvalOutput`（CLI / 回滚） |
| **MemoryAgent** | 持久化掌握度、对话事件；多用户隔离 `memory/users/{id}/` |
| **Tools** | 快路径评分、缓存、词典、翻译腔检测、场景变体 — 由 Agent 调用或 Orchestrator 调度 |
| **Adaptive 栈** | SM-2 调度、知识图谱、Reflexion 失败记忆、范式指令注入下一轮 prompt |

**延迟设计：** 多数 L1 的 A/B/C 回合**不调 LLM**——Orchestrator 短路到工具（`choice_fastpath`）。这仍是 Agent 系统：运行时在决策「用模型推理还是执行技能」。

### Agent 闭环

```
观察 → 评测 → 适应 → 练习 → 再评测 → 反思
```

1. **观察** — 用户发言 / 点选 + 场景上下文  
2. **评测** — 快路径 / 缓存 / CombinedTurnAgent 结构化分数与错误  
3. **适应** — 掌握度更新、SM-2、Reflexion、下一轮范式提示  
4. **练习** — 教练下一句 + A/B/C 或自由输入  
5. **反思** — 场景结束后写入 session reflection（JSONL）  

### 产品能力（Agent 交付物）

- **17 个场景** — L1×11 点选，L2×4 + L3×2 自由输入  
- WebSocket 流式教练回复；XP、连续打卡、成就、每日任务、错题本  
- 点词查义词典（英 + 中 + 例句）作为一等工具面  
- 自由描述 → 中英关键词匹配到**已有** YAML 场景（不是开放式生成新剧本）  
- JWT 多租户记忆；Docker Compose 部署  

### 场景一览

| ID | 等级 | 模式 | 英文名 | 中文名 |
|----|------|------|--------|--------|
| `restaurant_l1` | L1 | choice | Fast Food Ordering | 餐厅点餐 |
| `coffee_shop_l1` | L1 | choice | Coffee Shop | 咖啡店点单 |
| `supermarket_shopping_l1` | L1 | choice | Supermarket Shopping | 超市购物 |
| `self_introduction_l1` | L1 | choice | Self Introduction | 自我介绍 |
| `travel_l1` | L1 | choice | Airport Check-in | 机场值机 |
| `hotel_checkin_l1` | L1 | choice | Hotel Check-in | 酒店入住 |
| `banking_l1` | L1 | choice | At the Bank | 银行开户 |
| `phone_call_l1` | L1 | choice | Phone Call | 电话沟通 |
| `asking_directions_l1` | L1 | choice | Asking Directions | 问路指路 |
| `shopping_clothes_l1` | L1 | choice | Shopping for Clothes | 买衣服 |
| `at_the_gym_l1` | L1 | choice | At the Gym | 健身房 |
| `doctor_visit_l2` | L2 | free | Visiting the Doctor | 看医生 |
| `job_interview_l2` | L2 | free | Job Interview | 英文面试 |
| `ordering_delivery_l2` | L2 | free | Food Delivery | 点外卖 |
| `making_friends_l2` | L2 | free | Making Friends | 交友闲聊 |
| `presentation_l3` | L3 | free | Presentation | 项目汇报 |
| `negotiation_l3` | L3 | free | Business Negotiation | 商务谈判 |

场景 YAML 的等级是固定的；自适应引擎调度的是**词条/复习项**，不会自动把场景难度从 L1 升到 L4。

### 仓库结构

```
orchestrator.py                   # Agent 运行时 / 状态机
agents/
  combined_turn_agent.py          # 线上 LLM Agent（流式）
  coach_agent.py                  # AgentScope 教练 + 词典工具
  evaluator_agent.py              # AgentScope 评测 + Pydantic
  memory_agent.py                 # 长期记忆
adaptive/                         # SM-2、KG、Reflexion、指标、XP…
tools/                            # Agent 技能（快路径、词典、缓存…）
prompts/                          # Agent 系统提示词
scenes/*.yaml                     # 场景「世界」定义
api/                              # FastAPI + WS，桥接到 Orchestrator
frontend/                         # Tina H5/PWA
docs/llm-latency-benchmark.md
```

### 快速开始

```bash
cp .env.example .env          # 填写 XIAOMI_API_KEY
pip install -r requirements.txt

python app.py                 # CLI 与 Agent 对话
python -m api.server          # Agent API + WS → :8000

cd frontend && npm install && npm run dev   # Tina → :3000
```

Docker：`docker compose up --build`（API `:8000`，UI `:80`）。

### API（通向 Agent 的桥）

```
POST /api/auth/token
GET  /api/scenes[/random|/{id}]  |  POST /api/scenes/custom
GET  /api/dictionary/{word}      # 点词查义工具面
GET  /api/progress|/xp|/streak|/achievements|/daily-tasks|/mistakes|/metrics/*
WS   /ws/practice                # start → session_ready；user_* → evaluation + coach_*
```

### 配置与延迟

LLM 走 OpenAI 兼容接口（`XIAOMI_*`）。超时：`LLM_REQUEST_TIMEOUT_SECONDS`（单次读）、`LLM_TURN_TIMEOUT_SECONDS`（整轮墙钟）。详见 `.env.example` 与 [docs/llm-latency-benchmark.md](docs/llm-latency-benchmark.md)。

```bash
pytest tests/ -v
python tools/bench_llm.py --runs 3
```

---

## License

MIT
