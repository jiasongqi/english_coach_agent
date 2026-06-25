# English Coach Agent - Wiki

> 项目功能文档

---

## 目录

- [1. 系统架构](#1-系统架构)
- [2. 自适应闭环](#2-自适应闭环)
- [3. Agent 详解](#3-agent-详解)
- [4. 自适应引擎 (adaptive/)](#4-自适应引擎-adaptive)
- [5. 场景系统](#5-场景系统)
- [6. 记忆系统](#6-记忆系统)
- [7. 知识图谱](#7-知识图谱)
- [8. 等级系统](#8-等级系统)
- [9. 配置说明](#9-配置说明)
- [10. API Server](#10-api-server后端服务)
- [11. 前端 (H5)](#11-前端h5)
- [12. 场景系统](#12-场景系统)
- [13. 会话总结](#13-会话总结)
- [14. 连续学习 (Streak)](#14-连续学习-streak)
- [15. 每日任务](#15-每日任务)

---

## 1. 系统架构

### 1.1 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         app.py (入口)                            │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Orchestrator (编排器)                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   State     │  │   Scene     │  │  Dialogue   │              │
│  │   Machine   │  │   Loader    │  │  History    │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                ┌───────────────┼───────────────┐
                ▼               ▼               ▼
        ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
        │   Coach     │ │  Evaluator  │ │   Memory    │
        │   Agent     │ │   Agent     │ │   Agent     │
        └─────────────┘ └─────────────┘ └─────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AdaptiveEngine (自适应引擎)                    │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  Scheduler  │ │  Recommender│ │  Knowledge  │              │
│  │  (SM-2+ML)  │ │  (规则引擎)  │ │  Graph      │              │
│  └─────────────┘ └─────────────┘ └─────────────┘              │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 数据流

```
用户输入
    │
    ▼
┌─────────────┐
│ Evaluator   │ ── 评估回答质量
│ Agent       │ ── 生成改进建议
└─────────────┘
    │
    ▼
┌─────────────┐
│ Memory      │ ── 记录学习事件
│ Agent       │ ── 更新掌握度
└─────────────┘ ── 更新错误画像
    │
    ▼
┌─────────────────────────────────────────────────────────┐
│                 AdaptiveEngine (自适应闭环)                │
│  Observe → Evaluate → Adapt → Practice → Re-evaluate   │
└─────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────┐
│ Coach       │ ── 生成教学回复
│ Agent       │ ── 提供选项/引导
└─────────────┘
    │
    ▼
用户看到回复
```

---

## 2. 自适应闭环

### 2.1 闭环流程

```
┌─────────────────────────────────────────────────────────┐
│                                                         │
│   ┌───────────┐      ┌───────────┐      ┌───────────┐  │
│   │  Observe  │ ───▶ │  Evaluate │ ───▶ │   Adapt   │  │
│   │ (评估结果) │      │ (mastery) │      │ (升降级)   │  │
│   └───────────┘      └───────────┘      └───────────┘  │
│         ▲                                      │        │
│         │                                      ▼        │
│   ┌───────────┐      ┌───────────┐      ┌───────────┐  │
│   │Re-evaluate│ ◀─── │  Practice │ ◀─── │  SM-2 +   │  │
│   │ (下一轮)  │      │ (推荐引擎)│      │  ML 调度   │  │
│   └───────────┘      └───────────┘      └───────────┘  │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 2.2 各阶段职责

| 阶段 | 职责 | 输入 | 输出 |
|------|------|------|------|
| **Observe** | 接收评估结果 | 用户回答 + Evaluator 输出 | EvaluationResult |
| **Evaluate** | 更新 mastery | EvaluationResult | mastery.json 更新 |
| **Adapt** | 升降级决策 | mastery 数据 | 新等级 + 调度更新 |
| **Practice** | 推荐下一练习 | 知识图谱 + 错误画像 | 推荐场景/句型/词汇 |
| **Re-evaluate** | 进入下一轮 | 推荐结果 | 下一轮用户输入 |

---

## 3. Agent 详解

### 3.1 CoachAgent (教练)

**职责**：生成教学回复，引导用户练习

**输入**：
- 用户回答
- 当前状态（等级、场景、步骤、反馈）

**输出**：
- 教学回复（鼓励 + 引导）
- 选项（L1 模式）

**行为约束**：
- L1：每句 ≤5 词，给出 A/B/C 选项
- L2：每句 ≤8 词，默认自由输入
- 永远先鼓励再建议
- 不提分数或等级

### 3.2 EvaluatorAgent (评估官)

**职责**：评估用户回答质量

**输入**：
- 用户回答
- 当前状态（等级、场景、目标）

**输出**：
- EvaluationResult（通过/错误/建议/分数）

**评估维度**：
- `pass_`：是否通过
- `mistakes`：错误标签列表
- `translationese`：是否有翻译腔
- `improvement_point`：改进建议
- `grammar_score`：语法分数
- `vocab_score`：词汇分数
- `fluency_score`：流利度分数
- `current_step`：当前步骤
- `scene_complete`：场景是否完成
- `mastery_updates`：掌握度增量

### 3.3 MemoryAgent (记忆管理)

**职责**：管理学习记忆和进度

**功能**：
- 记录学习事件（JSONL）
- 更新掌握度（JSON）
- 更新错误画像（JSON）
- 追踪用户画像

---

## 4. 自适应引擎 (adaptive/)

### 4.1 模块结构

```
adaptive/
├── policy.py           # LearningPolicy dataclass，配置化阈值+验证
├── ef_adjuster.py      # 轻量 ML 层（线性回归），个性化 SM-2 easiness factor
├── scheduler.py        # SM2Scheduler，SM-2 + ML 混合间隔复习调度
├── knowledge_graph.py  # 轻量知识图谱（vocab ↔ pattern ↔ scene）
├── recommender.py      # 规则推荐引擎（错误阈值 + 图谱关联）
└── engine.py           # AdaptiveEngine 门面，5 步自适应闭环 + 持久化
```

### 4.2 policy.py — 学习策略

**LearningPolicy dataclass**：配置化阈值 + 验证

```python
@dataclass
class LearningPolicy:
    promotion_threshold: float = 0.8   # 升级阈值
    demotion_threshold: float = 0.3    # 降级阈值
    initial_easiness: float = 2.5      # SM-2 初始 easiness factor
    minimum_interval: int = 1          # 最小复习间隔（天）
    maximum_interval: int = 60         # 最大复习间隔（天）
```

**验证规则**：
- `promotion_threshold` 必须 > `demotion_threshold`
- `initial_easiness` 必须 >= 1.3
- `minimum_interval` 必须 >= 1
- `maximum_interval` 必须 >= `minimum_interval`

### 4.3 ef_adjuster.py — ML 调节器

**轻量 ML 层（线性回归）**：个性化 SM-2 easiness factor

**功能**：
- 根据用户历史表现调整 easiness factor
- 线性回归模型，输入特征：
  - 历史正确率
  - 连续成功/失败次数
  - 学习频率
- 输出：调整后的 easiness factor

**SM-2 公式**：
```
EF = EF + (0.1 - (5-q) * (0.08 + (5-q) * 0.02))
```

**ML 调节**：
```
EF_adjusted = EF * ml_factor
```

### 4.4 scheduler.py — SM-2 调度器

**SM2Scheduler**：SM-2 + ML 混合间隔复习调度

**功能**：
- 基于 SM-2 算法的间隔复习
- 集成 ML 调节器的个性化调整
- 计算下次复习时间

**调度逻辑**：
```
interval = previous_interval * EF_adjusted
next_review = now + interval
```

**输出**：
- 复习队列（按优先级排序）
- 下次复习时间

### 4.5 knowledge_graph.py — 知识图谱

**轻量知识图谱**：vocab ↔ pattern ↔ scene 三元关系

**节点类型**：
- `vocab`：词汇节点
- `pattern`：句型节点
- `scene`：场景节点

**边类型**：
- `vocab → pattern`：词汇属于句型
- `pattern → scene`：句型用于场景
- `vocab → scene`：词汇用于场景

**示例**：
```
pizza ──→ I'd like ... ──→ restaurant_l1
juice ──→ I'd like ... ──→ restaurant_l1
burger ──→ I'd like ... ──→ restaurant_l1
thank ──→ Thank you. ──→ restaurant_l1
```

**用途**：
- 推荐关联内容
- 分析薄弱环节
- 生成学习路径

### 4.6 recommender.py — 推荐引擎

**规则推荐引擎**：错误阈值 + 图谱关联

**推荐策略**：
1. **错误驱动**：优先推荐错误率高的内容
2. **图谱关联**：推荐与当前内容相关的节点
3. **间隔复习**：结合 SM-2 调度推荐待复习内容

**推荐输出**：
- 推荐场景
- 推荐句型
- 推荐词汇

### 4.7 engine.py — 自适应引擎

**AdaptiveEngine 门面**：统一 `adapt()` 方法完成 5 步闭环 + 持久化

**核心方法**：
```python
class AdaptiveEngine:
    def adapt(eval_result, mastery_state) -> AdaptiveDecision
    # 内部 5 步：
    #   1. Apply mastery deltas from evaluation
    #   2. Track session errors
    #   3. Check promotion/demotion thresholds
    #   4. Update spaced repetition schedule (SM-2 + ML)
    #   5. Generate recommendations

    def save_state(memory_agent)   # 持久化到 adaptive_schedule.json + knowledge_graph.json
    def load_state(memory_agent)   # 从 JSON 恢复状态
```

**返回值 AdaptiveDecision**：
```python
@dataclass
class AdaptiveDecision:
    difficulty_changes: List[DifficultyChange]  # 升降级事件
    pending_reviews: List[ReviewItem]           # 待复习项
    recommendations: List[Recommendation]       # 推荐列表
    updated_mastery: Dict[str, float]           # 更新后的掌握度
```

**持久化文件**：
```
memory/
├── adaptive_schedule.json   # review_items, review_history, ef_model, session_errors
└── knowledge_graph.json     # 图谱节点 + 边
```

---

## 5. 场景系统

### 5.1 场景定义结构

```yaml
scene_id: "restaurant_l1"
name: "Fast Food Ordering"
level: "L1"
goal: "Order one food and one drink"
difficulty: "basic"

required_patterns:
  - "I'd like ..."

required_words:
  - "pizza"
  - "juice"
  - "burger"

dialogue_script:
  - role: "coach"
    text: "Hello! Can I help you?"
  - role: "user"
    expected: "I'd like a pizza, please."

progression:
  - id: order_food
    required_words: [pizza, burger]
  - id: order_drink
    required_words: [juice]
  - id: confirm_price
    required_patterns: [thank]

success_condition:
  patterns_matched: 1
  words_matched: 2
  max_rounds: 6

mode: "choice"
```

### 5.2 进度系统

```
progression:
  - id: order_food        # 步骤 1：点餐
    required_words: [pizza, burger]
  - id: order_drink       # 步骤 2：点饮料
    required_words: [juice]
  - id: confirm_price     # 步骤 3：确认价格
    required_patterns: [thank]
```

**步骤推进逻辑**：
1. 评估当前步骤是否完成
2. 完成 → 推进到下一步骤
3. 所有步骤完成 → 场景完成

---

## 6. 记忆系统

### 6.1 文件结构

```
memory/
├── profile.json              # 用户画像
├── mastery.json              # 掌握度
├── mistake.json              # 错误画像
├── learning_event.jsonl      # 学习事件日志
├── adaptive_schedule.json    # SM-2 调度 + EF 模型 + 会话错误
├── knowledge_graph.json      # 知识图谱持久化
├── streak.json               # 连续学习天数 + 里程碑
└── daily_tasks.json          # 每日任务缓存
```

### 6.2 掌握度 (mastery.json)

```json
{
  "patterns": {
    "I'd like": 0.7
  },
  "vocabulary": {
    "pizza": 0.8,
    "juice": 0.6
  }
}
```

**增量规则**：
- 成功：+0.1
- 失败：不增加

### 6.3 错误画像 (mistake.json)

```json
{
  "error_type_counts": {
    "missing_article": 3,
    "wrong_word": 2,
    "translation_tone": 1
  }
}
```

### 6.4 学习事件 (learning_event.jsonl)

```json
{
  "timestamp": "2026-06-13T16:00:00",
  "scene": "restaurant_l1",
  "step": "order_food",
  "pattern": "I'd like ...",
  "words": ["pizza"],
  "pass_": true,
  "mistakes": []
}
```

---

## 7. 知识图谱

### 7.1 图谱结构

```
┌─────────────────────────────────────────────────────────┐
│                    Knowledge Graph                       │
│                                                         │
│  ┌─────────┐      ┌─────────┐      ┌─────────┐         │
│  │  vocab  │ ───▶ │ pattern │ ───▶ │  scene  │         │
│  └─────────┘      └─────────┘      └─────────┘         │
│       │                │                │               │
│       ▼                ▼                ▼               │
│  ┌─────────┐      ┌─────────┐      ┌─────────┐         │
│  │ pizza   │      │ I'd like│      │restaurant│         │
│  │ juice   │      │ ...     │      │  _l1     │         │
│  │ burger  │      │         │      │         │         │
│  └─────────┘      └─────────┘      └─────────┘         │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 7.2 节点属性

**vocab 节点**：
```python
{
    "id": "pizza",
    "type": "vocab",
    "mastery": 0.8,
    "last_review": "2026-06-13",
    "next_review": "2026-06-15"
}
```

**pattern 节点**：
```python
{
    "id": "I'd like ...",
    "type": "pattern",
    "mastery": 0.7,
    "last_review": "2026-06-13",
    "next_review": "2026-06-14"
}
```

**scene 节点**：
```python
{
    "id": "restaurant_l1",
    "type": "scene",
    "difficulty": "basic",
    "completion_rate": 0.6
}
```

### 7.3 图谱查询

```python
# 查询词汇关联的句型
graph.get_patterns_for_vocab("pizza")  # → ["I'd like ..."]

# 查询句型关联的场景
graph.get_scenes_for_pattern("I'd like ...")  # → ["restaurant_l1"]

# 查询薄弱环节
graph.get_weak_nodes(threshold=0.5)  # → ["juice", "burger"]
```

---

## 8. 等级系统

### 8.1 等级定义

| 等级 | 描述 | 句子长度 | 模式 |
|------|------|----------|------|
| L1 | 零基础 | ≤5 词 | 选择题 |
| L2 | 入门 | ≤8 词 | 自由输入 |
| L3 | 进阶 | 不限 | 自由输入 |
| L4 | 高级 | 不限 | 自由输入 |

### 8.2 升降级规则

**升级条件**：
- 连续 3 次回答通过（accuracy ≥ 0.8）
- 当前等级 < L4

**降级条件**：
- 连续 2 次回答失败（accuracy < 0.5）
- 当前等级 > L1

### 8.3 手动调整

```
/level L2    # 切换到 L2
/level L1    # 切换到 L1
```

---

## 9. 配置说明

### 9.1 API 配置

编辑 `agents/coach_agent.py` 和 `agents/evaluator_agent.py`：

```python
XIAOMI_API_KEY = "your-api-key"
XIAOMI_BASE_URL = "https://your-endpoint/v1"
```

### 9.2 模型配置

```python
OpenAIChatModel(
    credential=OpenAICredential(api_key=XIAOMI_API_KEY, base_url=XIAOMI_BASE_URL),
    model="mimo-v2.5-pro",
    parameters=OpenAIChatModel.Parameters(temperature=0.3),
)
```

### 9.3 自适应策略配置

```python
policy = LearningPolicy(
    upgrade_threshold=0.8,
    downgrade_threshold=0.5,
    consecutive_success=3,
    consecutive_fail=2,
    sm2_initial_ef=2.5,
    error_threshold=0.3,
)
```

### 9.4 场景配置

在 `scenes/` 目录下创建 YAML 文件。

### 9.5 Prompt 配置

编辑 `prompts/coach_prompt.md` 和 `prompts/evaluator_prompt.md` 自定义 Agent 行为。

### 9.6 API Server 配置

```bash
# 默认启动（端口 8000）
python -m api.server

# 自定义端口
python -m api.server --port 3000

# 自定义绑定地址
python -m api.server --host 127.0.0.1 --port 3000
```

前端连接配置（`frontend/.env`）：

```env
VITE_USE_MOCK=false
VITE_WS_URL=ws://localhost:8000
```

---

## 10. API Server（后端服务）

### 10.1 架构

```
api/
├── server.py           # FastAPI 入口，CORS，路由注册
├── ws_handler.py       # WebSocket /ws/practice 处理器
└── routes/
    ├── scene.py        # GET /api/scenes, GET /api/scenes/{id}
    ├── progress.py     # GET /api/progress
    └── user.py         # GET /api/user, GET /api/user/memory
```

### 10.2 REST API

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/api/scenes` | 场景列表（自动扫描 scenes/ 目录） |
| GET | `/api/scenes/{id}` | 场景详情（camelCase 格式） |
| GET | `/api/progress` | 学习进度统计（mastery/errors/vocab） |
| GET | `/api/user` | 用户基本信息 |
| GET | `/api/user/memory` | 用户记忆（词汇/语法/错误分类） |
| GET | `/api/streak` | 连续学习数据 |
| POST | `/api/streak/checkin` | 手动打卡 |
| GET | `/api/daily-tasks` | 每日微任务 |
| POST | `/api/daily-tasks/{task_id}/complete` | 完成任务 + 自动打卡 |
| GET | `/api/health` | 健康检查 |

### 10.3 WebSocket 协议

端点：`/ws/practice`

**Client → Server 消息：**

```typescript
{ type: 'start', sceneId: string }         // 开始会话
{ type: 'user_input', text: string }        // 自由输入
{ type: 'user_choice', choice: 'A'|'B'|'C', text: string }  // 选择题
{ type: 'end' }                             // 结束会话
```

**Server → Client 消息：**

```typescript
{ type: 'session_started', sessionId, mode }       // 会话创建
{ type: 'evaluation', pass, mistakes, scores, ... } // 评估结果
{ type: 'coach_reply', text, choices, metadata }    // 教练回复
{ type: 'error', code, message }                    // 错误
{ type: 'session_ended', reason }                   // 会话结束
```

### 10.4 数据流

```
前端 wsClient
    │
    ▼ WebSocket
api/ws_handler.py
    │
    ├─ EvaluatorAgent.reply()  →  evaluation 消息
    ├─ AdaptiveEngine.adapt()  →  自适应决策
    ├─ MemoryAgent.reply()     →  持久化
    └─ CoachAgent.reply()      →  coach_reply 消息
```

---

## 11. 前端（H5）

### 11.1 技术栈

- React + TypeScript + Vite
- Zustand 状态管理
- CSS Modules 样式隔离
- PWA 支持（Service Worker）

### 11.2 目录结构

```
frontend/src/
├── pages/
│   ├── Home/           # 首页：场景选择
│   ├── Practice/       # 练习页：对话交互
│   ├── Progress/       # 进度页：学习数据
│   └── Settings/       # 设置页
├── components/
│   ├── chat/           # ChatBubble, ChatWindow
│   ├── scene/          # SceneCard, SceneProgressBar
│   ├── feedback/       # ImprovementTip, SceneCompleteCard
│   ├── progress/       # MasteryRing, VocabList, StreakBadge
│   └── shared/         # TTSButton, LoadingSpinner
├── stores/             # Zustand stores
├── services/           # API client, WebSocket client, TTS
├── hooks/              # useAutoScroll, useTTS
├── types/              # TypeScript 类型（与后端对齐）
└── mocks/              # MSW mock（开发用）
```

### 11.3 开发模式

```bash
cd frontend
npm install
npm run dev         # Vite dev server :5173（默认 mock 模式）

# 连接真实后端
VITE_USE_MOCK=false VITE_WS_URL=ws://localhost:8000 npm run dev
```

### 11.4 构建部署

```bash
npm run build       # 输出到 frontend/dist/
# dist/ 可直接部署到 Vercel / Cloudflare Pages / Nginx
```

---

## 12. 场景系统

### 12.1 当前场景列表

| 场景 ID | 名称 | 等级 | 目标 |
|---------|------|------|------|
| restaurant_l1 | Fast Food Ordering | L1 | 点餐 + 饮料 + 确认价格 |
| self_introduction_l1 | Self Introduction | L1 | 自我介绍（姓名/职业/爱好） |
| supermarket_shopping_l1 | Supermarket Shopping | L1 | 找商品 + 问价格 |
| coffee_shop_l1 | Coffee Shop | L1 | 点咖啡 + 问价格 |

### 12.2 场景定义结构

```yaml
scene_id: "coffee_shop_l1"
name: "Coffee Shop"
level: "L1"
goal: "Order a coffee and ask for the price"
difficulty: "basic"
required_patterns: ["I'd like ...", "How much ..."]
required_words: ["coffee", "price"]
mode: "choice"
dialogue_script: [...]
progression: [...]
success_condition: { patterns_matched: 2, words_matched: 2, max_rounds: 6 }
```

### 12.3 添加新场景

1. 在 `scenes/` 目录创建 YAML 文件
2. 定义 `dialogue_script`（Coach 对话脚本）
3. 定义 `progression`（步骤推进条件）
4. CLI 和 API 自动发现，无需修改代码

---

## 13. 会话总结

### 13.1 概述

SessionSummaryGenerator 在场景完成时自动生成中文学习总结，无需 LLM 调用。

### 13.2 数据结构

```python
@dataclass
class SessionSummary:
    session_id: str                    # 会话 ID
    duration_seconds: int              # 练习时长
    new_words_learned: List[str]       # 本次学会的词汇
    patterns_practiced: List[str]      # 练习的句型
    improvements: List[Improvement]    # 掌握度提升项
    encouragement_zh: str              # 中文鼓励语
    shareable_sentence: Optional[str]  # "今天学会的句子"
    streak_days: int                   # 连续学习天数
    new_milestones: List[int]          # 新达成的里程碑
```

### 13.3 生成逻辑

1. 对比会话前后的 mastery snapshot，找出提升项
2. 从 learning_events 提取新词汇和练习句型
3. 模板拼接生成可分享句子（如 "I'd like a pizza, please."）
4. 根据连续天数选择鼓励语（通用 / 里程碑专属）

### 13.4 鼓励语模板

| 连续天数 | 鼓励语 |
|----------|--------|
| 3 天 | 连续3天学习，你开始养成好习惯了！🌱 |
| 7 天 | 一周不间断！你太棒了！🏅 |
| 14 天 | 两周坚持，你的毅力令人佩服！💎 |
| 30 天 | 一个月！你已经是英语学习达人了！🏆 |

---

## 14. 连续学习 (Streak)

### 14.1 概述

StreakManager 追踪用户每日学习连续性，支持里程碑成就系统。

### 14.2 打卡规则

- 同一天重复打卡 → 无操作
- 连续打卡 → streak +1
- 中断 1 天以上 → streak 重置为 1

### 14.3 里程碑

```python
MILESTONES = [3, 7, 14, 30, 60, 100, 200, 365]
```

### 14.4 持久化

存储于 `memory/streak.json`：

```json
{
  "current_streak": 7,
  "longest_streak": 14,
  "last_checkin_date": "2026-06-16",
  "total_days_learned": 30,
  "milestones_achieved": [3, 7, 14]
}
```

### 14.5 触发方式

- **自动**：完成每日任务时自动打卡（`POST /api/daily-tasks/{id}/complete`）
- **手动**：`POST /api/streak/checkin`
- **CLI**：场景完成时自动调用 `streak_manager.checkin()`

---

## 15. 每日任务

### 15.1 概述

DailyTaskGenerator 基于 SM-2 调度 + 知识图谱自动生成每日微任务，帮助用户保持学习节奏。

### 15.2 任务类型

| 类型 | 来源 | 说明 |
|------|------|------|
| `review` | SM-2 pending reviews | 到期复习项 |
| `learn_new` | mastery < 0.3 的薄弱项 | 新学内容 |
| `challenge` | mastery 0.5-0.8 的进阶项 | 巩固挑战 |

### 15.3 约束

- 最多 3 个任务/天
- 总时长 ≤ 10 分钟
- 同一天幂等（重复请求返回缓存结果）

### 15.4 冷启动

新用户无数据时使用默认任务：

```python
_COLD_START_TASKS = [
    DailyTask(title_zh="学习：自我介绍", scene_id="self_introduction_l1"),
    DailyTask(title_zh="学习：餐厅点餐", scene_id="restaurant_l1"),
]
```

### 15.5 API

```
GET  /api/daily-tasks                  → 获取今日任务
POST /api/daily-tasks/{task_id}/complete → 完成任务 + 自动打卡
```

---

## 附录

### A. 错误标签

| 标签 | 描述 |
|------|------|
| `missing_article` | 缺少冠词 |
| `wrong_word` | 错误词汇 |
| `chinese_input` | 输入中文 |
| `translation_tone` | 翻译腔 |
| `incomplete` | 不完整 |

### B. 命令列表

| 命令 | 描述 |
|------|------|
| `/scene [name]` | 切换场景（无参数则列出可用场景） |
| `/scenes` | 列出所有可用场景 |
| `/level [L1-L4]` | 调整等级（无参数则显示当前等级） |
| `/status` | 查看学习进度（mastery bars + 错误画像） |
| `/help` | 显示帮助信息 |
| `quit` / `exit` | 退出 |

### C. 文件说明

| 文件 | 描述 |
|------|------|
| `app.py` | CLI 入口文件 |
| `orchestrator.py` | 状态机编排器 |
| `models/schema.py` | 数据类定义 |
| `agents/coach_agent.py` | 教练 Agent |
| `agents/evaluator_agent.py` | 评估 Agent |
| `agents/memory_agent.py` | 记忆 Agent |
| `adaptive/engine.py` | 自适应引擎 |
| `adaptive/scheduler.py` | SM-2 调度器 |
| `adaptive/knowledge_graph.py` | 知识图谱 |
| `adaptive/recommender.py` | 推荐引擎 |
| `adaptive/policy.py` | 学习策略 |
| `adaptive/ef_adjuster.py` | ML 调节器 |
| `scenes/*.yaml` | 场景定义 |
| `prompts/*.md` | Prompt 模板 |
| `api/server.py` | FastAPI 服务入口 |
| `api/ws_handler.py` | WebSocket 会话处理器 |
| `api/routes/scene.py` | 场景 API |
| `api/routes/progress.py` | 进度 API |
| `api/routes/user.py` | 用户 API |
| `api/routes/streak.py` | 连续学习 API |
| `api/routes/daily_tasks.py` | 每日任务 API |
| `adaptive/session_summary.py` | 会话总结生成器 |
| `adaptive/streak.py` | 连续学习管理器 |
| `adaptive/daily_tasks.py` | 每日任务生成器 |
| `frontend/` | React H5 前端 |

### D. SM-2 算法

**间隔计算**：
```
n=1: interval = 1
n=2: interval = 6
n>2: interval = previous_interval * EF
```

**Easiness Factor 更新**：
```
EF = EF + (0.1 - (5-q) * (0.08 + (5-q) * 0.02))
EF = max(1.3, EF)
```

其中 q 是回答质量（0-5）。

### E. ML 调节

**特征**：
- 历史正确率
- 连续成功/失败次数
- 学习频率

**输出**：
- ml_factor：调节因子

**调节公式**：
```
EF_adjusted = EF * ml_factor
```
