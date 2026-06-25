# English Coach Agent — 生产级代码审查报告

## 一、项目概览

项目是一个基于 AgentScope 2.0 的英语口语教练系统，包含 Python 后端（3 个 Agent + 自适应引擎 + FastAPI WebSocket 服务）和 React 19 PWA 前端。整体架构设计合理，自适应学习层（SM-2 间隔重复 + ML 调节 + 知识图谱 + 推荐引擎）的设计深度超出 MVP 水平。

但经过逐文件审查，发现了 **5 个严重缺陷**、**7 个中等风险** 和 **6 个改进建议**。以下按优先级排列。

---

## 二、严重缺陷（必须修复）

### 2.1 知识图谱从未被填充 — 整个自适应系统形同虚设

`KnowledgeGraph.load_scene()` 方法写得很好，但**从未被任何地方调用**。这意味着：

- `KnowledgeGraph` 始终为空，所有 node/edge 操作都是空操作
- `AdaptiveEngine.adapt()` 的 Step 3（难度升降级）遍历 `self.graph.nodes`，但图谱为空，所以**难度升降级永远不会触发**
- `RecommendationEngine.generate_recommendations()` 的 `get_neighbors()` 调用始终返回空集，**推荐系统的关联分析完全失效**
- 场景晋升（Rule 4）中 `current_scene_items` 为空列表，`all()` 对空列表返回 True，导致**场景晋升推荐会在没有错误时就盲目触发**

**修复方案：** 在 `Orchestrator.load_scene()` 中加载场景后，调用 `self.adaptive_engine.graph.load_scene(scene_definition)` 将场景的词汇和句型注入图谱。需要先将 YAML 数据映射为 `SceneDefinition` 对象。

### 2.2 `asyncio.run()` 嵌套调用 — 定时炸弹

`CoachAgent.reply()` 和 `EvaluatorAgent.reply()` 内部都使用了 `asyncio.run(self.agent.reply(msg))`，这会创建新的事件循环。当前的运行方式：

- **CLI 模式**（`app.py`）：主线程没有事件循环，`asyncio.run()` 可以正常工作
- **WebSocket 模式**（`ws_handler.py`）：通过 `asyncio.to_thread()` 把同步方法扔到线程池执行，线程中没有事件循环，所以也能工作

但这种设计极其脆弱：任何人如果直接在 async 函数中调用 `orchestrator.run()` 或 `coach.reply()`，会立刻触发 `RuntimeError: This event loop is already running`。而且 `asyncio.to_thread()` 的每次调用都创建线程，高并发下线程池会耗尽。

**修复方案：** 将 Agent 的 `reply()` 改为 async 方法，直接使用 `await self.agent.reply(msg)`。CLI 入口用 `asyncio.run(main())` 包一层。`ws_handler.py` 中直接 `await` 即可，无需 `to_thread()`。

### 2.3 CLI 和 WebSocket 两条代码路径严重分裂

`Orchestrator.run()` 和 `ws_handler._process_turn()` 实现的是**同一套业务逻辑**（评估 → 自适应 → 记忆 → 教练），但代码完全独立，且存在以下差异：

| 维度 | CLI (`orchestrator.run`) | WS (`_process_turn`) |
|------|--------------------------|----------------------|
| 上下文窗口 | 最近 8 轮 + 摘要 | 最近 6 轮，无摘要 |
| 场景完成处理 | 生成会话摘要、打卡签到、显示鼓励 | 只发一句 "Great job!"，无签到 |
| 自适应持久化 | 每轮保存 | 每轮保存（一致） |
| Streak 管理 | 场景完成时自动 checkin | 完全没有 |

这意味着 WebSocket 用户（前端用户）的体验比 CLI 差很多：没有会话摘要、没有连续打卡、场景完成时没有鼓励语。

**修复方案：** 将 `Orchestrator.run()` 重构为纯逻辑层（不返回字符串，而是返回结构化数据），让 CLI 和 WS 都调用同一个方法，各自负责格式化输出。

### 2.4 并发会话的文件系统竞争条件

所有 WebSocket 会话共享同一个 `MemoryAgent` 默认路径（`./memory/`）。当两个用户同时练习时：

- `mastery.json`：两个会话同时读-改-写，会导致一方的更新丢失
- `learning_event.jsonl`：并发追加写入在大多数文件系统上不会丢数据，但没有保证
- `adaptive_schedule.json`：两个会话各自的 `AdaptiveEngine` 各自保存状态，后写入的覆盖先写入的

这在单人开发阶段没问题，但一旦部署为多用户服务，数据完整性就会崩溃。

**修复方案：** 为每个会话创建独立的 memory 目录（如 `memory/{user_id}/`），或引入数据库（SQLite 足够 MVP 使用）。短期方案：在 `PracticeSession` 中传入 `base_path` 参数。

### 2.5 Coach 的 system prompt 包含未替换的占位符

`coach_prompt.md` 中写有 `{level}`、`{goal}`、`{current_step}` 等占位符，但 `CoachAgent` 的构造方式是把整个文件内容直接当作 `system_prompt` 传给 AgentScope。`build_prompt()` 方法构建的是用户消息（UserMsg），不是 system prompt。

结果：LLM 收到的 system prompt 中包含了字面量 `{level}`、`{goal}` 等文本，而非实际值。虽然 LLM 可能从 UserMsg 中获取到这些信息，但 system prompt 中的占位符会造成混淆，降低指令遵循质量。

**修复方案：** 将 `coach_prompt.md` 改为纯角色定义（不含占位符），动态信息只通过 `build_prompt()` 注入 UserMsg。或者每次调用时动态渲染 system prompt（但要注意 AgentScope 是否支持运行时修改 system prompt）。

---

## 三、中等风险（上线前应修复）

### 3.1 没有回合数上限 — 潜在的无限对话

场景 YAML 中定义了 `max_rounds: 6`，但 `Orchestrator.run()` 和 `ws_handler._process_turn()` 都没有检查当前回合数是否超限。如果 Evaluator 因为 LLM 幻觉始终不返回 `scene_complete: true`，对话会永远进行下去。

**建议：** 在 `Orchestrator` 中加入 `turn_count` 计数器和 `max_turns` 配置，超过后强制结束场景并返回友好的提示。

### 3.2 Token 溢出 — 缺乏实际的 Token 计数

当前的三层上下文策略（永久场景信息 + 最近 8 轮 + 旧对话摘要）是一个好的开始，但没有真正的 Token 计数。风险点：

- `coach_prompt.md` 系统提示 + `build_prompt()` 构建的用户消息 + AgentScope 内部维护的消息历史，总 Token 数完全不可控
- 如果 AgentScope 的 Agent 内部会追加历史消息，那加上你传入的 `dialogue_history`，会出现**双重历史**——Token 消耗倍增
- Evaluator 的 prompt 也传入了 `dialogue_history`，但评估是逐轮进行的，历史积累可能导致评估标准漂移

**建议：** 引入 `tiktoken` 做实际的 Token 计数，在 `_build_context()` 中按 Token 预算截断。对于 mimo-v2.5-pro（假设 8K-32K 上下文），建议预留 2K 给输出，剩余分给 system prompt（固定）+ 动态上下文。

### 3.3 Evaluator JSON 解析失败的降级策略过于宽松

```python
except (json.JSONDecodeError, ValueError, KeyError):
    data = {
        "pass": True, "mistakes": [], ...
        "grammar_score": 0.8, "vocab_score": 0.8, "fluency_score": 0.8,
    }
```

当 LLM 输出非 JSON 时（在高负载或模型降级时概率不低），系统会直接给 pass + 高分。这意味着：

- 学生可以通过发送乱码来快速"通关"
- mastery 分数会被虚假的高分污染，自适应系统无法正常工作

**建议：** 降级时 `pass` 应为 `False`，分数应为中性值（0.5），并标记一个 `evaluation_fallback: true` 标志，让下游知道这不是真实评估。

### 3.4 API Key 硬编码在源码中

```python
XIAOMI_API_KEY = os.environ.get("XIAOMI_API_KEY", "你的key")
```

如果这个 key 是真实 key（即使已经轮换），提交到 Git 历史中就永远存在了。而且 `evaluator_agent.py` 和 `coach_agent.py` 各自独立读取环境变量，存在两份相同的配置。

**建议：** 默认值改为空字符串，启动时检查是否为空并报错退出。统一到一个 `config.py` 中管理。

### 3.5 前端 WebSocket 断线重连不恢复会话

`wsClient.ts` 的重连逻辑只重建 WebSocket 连接，不重新发送 `start` 消息。如果用户在练习中途网络断开：

- WebSocket 重连成功，但 `session_id` 为 null
- 用户发送 `user_input` 会收到 `NO_SESSION` 错误
- 前端 `usePracticeStore` 没有检测到这种情况，用户看到的是卡住的界面

**建议：** 在重连成功后（`onopen`），如果有活跃的 session，自动发送 `start` 消息重新创建会话。或者在后端实现 session 恢复机制。

### 3.6 `_build_choices()` 每轮都重新读取 YAML 文件

`ws_handler._build_choices()` 在每个用户回合中都会读取并解析场景 YAML 文件来获取正确答案。这是纯粹的 I/O 浪费。

**建议：** 在 `PracticeSession` 创建时缓存场景数据，或从 `Orchestrator.context` 中获取已加载的场景信息。

### 3.7 mastery 分数没有上界

`MemoryAgent.update_mastery()` 中：
```python
self.mastery[category][key] = round(self.mastery[category].get(key, 0.5) + delta, 2)
```

没有 `min(1.0, ...)` 约束。如果 LLM 持续返回正向的 `mastery_updates`，分数会无限增长（1.1, 1.2, 1.3...），破坏自适应引擎的阈值判断（promotion_threshold=0.8 会被轻松超过）。

注意 `AdaptiveEngine.adapt()` 中有 `max(0.0, min(1.0, ...))` 约束，但 `MemoryAgent.update_mastery()` 是独立执行的，不受这个约束。

**建议：** 在 `MemoryAgent.update_mastery()` 中加入 clamp 逻辑。

---

## 四、多智能体协作模式的审查与建议

你提到的几个多智能体协作问题，我结合项目现状逐一分析：

### 4.1 当前项目的协作模式

项目采用的是**中心化的编排者模式**（Orchestrator），流水线式调用：

```
TranslationDetector → EvaluatorAgent → AdaptiveEngine → MemoryAgent → CoachAgent
```

这是一个正确的选择。对于英语教练这种**线性对话场景**，不需要民主讨论或反思循环。但当前的实现缺少编排者模式的关键要素：

**任务完成标准缺失：** 场景完成完全依赖 Evaluator LLM 的 `scene_complete` 字段，没有确定性的规则校验。应该结合规则（步骤是否全部完成、必需句型是否都练习过）和 LLM 判断，双保险。

**没有失败轨迹记录：** 你提到的 Reflexion 模式（记录失败轨迹避免重蹈覆辙）在项目中没有实现。`learning_event.jsonl` 只记录了每轮结果，但没有"为什么失败"的结构化分析。Evaluator 的 `mistakes` 和 `improvement_point` 是一个好的开始，但没有被持久化为可供 Coach 参考的"失败模式库"。

### 4.2 关于 Token 管控

当前项目的 Token 消耗结构大致如下（估算）：

| 组件 | 估算 Token 消耗/轮 |
|------|---------------------|
| Coach system prompt (coach_prompt.md) | ~400 tokens（含未替换占位符） |
| Coach user message (build_prompt + dialogue_history) | ~500-1500 tokens（随对话增长） |
| Evaluator system prompt | ~350 tokens |
| Evaluator user message | ~400-1200 tokens（随对话增长） |
| **每轮总计** | **~1650-3450 tokens** |

对于 6 轮对话场景，总计约 10K-20K tokens。这在 mimo-v2.5-pro 的上下文窗口内，但有两个隐患：

1. **AgentScope 内部是否维护消息历史？** 如果 Agent 对象会记住之前的对话，那实际 Token 消耗会远超你的预期，因为每轮都传入了 `dialogue_history`，Agent 自身也可能追加历史。
2. **随着自适应系统注入更多上下文**（pending_reviews, recommendations），每轮的 Token 消耗会逐步增长。

**具体建议：**

```python
# 建议在 _build_context() 中加入 tiktoken 计数
import tiktoken

def _build_context(self, user_input: str, max_tokens: int = 2000) -> str:
    enc = tiktoken.encoding_for_model("gpt-4")  # 近似
    # ... 构建各层 ...
    total = enc.encode(full_context)
    if len(total) > max_tokens:
        # 优先裁剪 Layer 3（摘要），再裁剪 Layer 2（最近对话）
        ...
```

### 4.3 关于无限循环防范

当前项目中可能导致无限循环的场景：

1. **Evaluator 永远不返回 scene_complete=true：** 对话会无限进行。虽然 YAML 中有 `max_rounds: 6`，但代码中没有强制执行。
2. **重试装饰器的循环：** `@with_retry(max_retries=3)` 最多重试 3 次然后 raise，不会无限循环。但如果 API 返回 200 但内容是垃圾，不会触发重试，会直接进入解析流程。
3. **WebSocket 重连循环：** 前端的重连逻辑有 30 秒上限，这是正确的。但如果后端总是立刻断开连接（如 session 创建失败），前端会持续重连。

**建议的状态机增强：**

```python
class Orchestrator:
    MAX_TURNS = 20  # 绝对上限
    
    def run(self, user_input: str) -> str:
        self.turn_count += 1
        
        # 软限制：场景 max_rounds
        max_rounds = self.context.get("success_condition", {}).get("maxRounds", 6)
        if self.turn_count >= max_rounds:
            self.context["scene_complete"] = True
            return self._force_complete()
        
        # 硬限制：绝对上限
        if self.turn_count >= self.MAX_TURNS:
            return "Session limit reached. Let's wrap up!"
        
        # ... 正常流程 ...
```

### 4.4 关于通信冗余

当前项目的 Agent 通信是同步的流水线，不存在 Agent 之间互相"讨论"的冗余问题。但有一个隐含的冗余：

**Evaluator 和 Coach 收到了高度重叠的信息：** 两者都收到了场景目标、当前步骤、必需句型/词汇、对话历史。这意味着每轮都有大量重复的 Token 被发送给两个不同的 LLM 调用。

**优化思路：** 对于 Coach，可以只传入 Evaluator 的输出（评估结果 + 改进建议），而不是重新传入完整的场景上下文。Coach 的 system prompt 已经定义了角色，user message 只需包含"Evaluator 说学生这次 XX 做得不好，建议 YY"即可。

---

## 五、其他值得注意的问题

### 5.1 前端 SpeechPracticePage 完全是空壳

`SpeechPracticePage` 没有连接后端，使用硬编码的 10 条教练回复循环展示。对用户来说，这是一个"假的"功能。如果上线，用户很快就会发现教练的回复是重复的。

### 5.2 没有任何身份认证

`AuthState` 类型声明了但从未使用。所有 API 和 WebSocket 端点完全开放。配合 `allow_origins=["*"]` 的 CORS 设置，任何人都可以访问。对于 MVP 开发阶段可以接受，但部署前必须加入认证。

### 5.3 learning_event.jsonl 无界增长

JSONL 文件只追加不清理。长期使用后会变成一个巨大的文件，影响磁盘 I/O 和备份。建议实现按日期归档或大小轮转。

### 5.4 前端 usePracticeStore 的 isProcessing 在 WS 断线时不会重置

如果 WebSocket 在等待教练回复时断开连接，`isProcessing` 会停留在 `true`，输入区域被永久禁用。需要在 `connectionStatus` 变为 `disconnected` 时重置 `isProcessing`。

### 5.5 测试覆盖缺口

`tests/` 目录有 8 个测试文件，覆盖了自适应引擎的各个模块，但：

- **没有任何 Agent 级别的测试**（Coach、Evaluator 的行为测试）
- **没有 WebSocket 集成测试**
- **没有 Orchestrator 端到端测试**
- **没有前端测试**

---

## 六、修复优先级路线图

| 优先级 | 问题 | 工作量 | 影响面 |
|--------|------|--------|--------|
| P0 | 知识图谱未填充（2.1） | 1-2 小时 | 自适应系统全部失效 |
| P0 | CLI/WS 代码分裂（2.3） | 半天 | 功能不一致 |
| P0 | asyncio.run() 嵌套（2.2） | 2-3 小时 | 运行时崩溃风险 |
| P1 | 回合数上限（3.1） | 30 分钟 | 无限循环风险 |
| P1 | Evaluator 降级策略（3.3） | 30 分钟 | 数据污染 |
| P1 | mastery 分数 clamp（3.7） | 10 分钟 | 数据正确性 |
| P1 | WS 断线恢复（3.5） | 1-2 小时 | 用户体验 |
| P2 | Token 计数（3.2） | 2-3 小时 | 长对话稳定性 |
| P2 | API Key 管理（3.4） | 30 分钟 | 安全 |
| P2 | 并发文件竞争（2.4） | 半天 | 多用户部署 |
| P2 | system prompt 占位符（2.5） | 1 小时 | 教学质量 |
| P3 | SpeechPracticePage 空壳（5.1） | 1-2 天 | 功能完整性 |
| P3 | 认证系统（5.2） | 1-2 天 | 安全 |

---

## 七、总结

项目的自适应学习引擎设计得很深入（SM-2 + ML 混合调度、知识图谱、规则推荐），前端 PWA 的体验也做得不错。但当前的核心矛盾是：**精心设计的自适应系统因为知识图谱未填充而基本处于"空转"状态**，加上 CLI 和 WebSocket 两条代码路径的分裂，导致实际运行时很多精巧的设计并没有真正发挥作用。

建议先把 P0 的三个问题修掉（知识图谱填充、统一代码路径、修复 asyncio），这样整个系统的"骨架"就打通了。然后再逐步加固 Token 管控、回合限制、并发安全等生产级防护。
