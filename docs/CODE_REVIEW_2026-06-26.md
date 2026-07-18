# English Coach Agent — 代码审查报告 (v2.0)

> 审查日期：2026-06-26
> 审查版本：v2.0 (Hello-Agents 优化后)
> 审查范围：全部代码 + 新增模块

---

## 一、项目概览

项目是一个基于 AgentScope 2.0 的英语口语教练系统，包含 Python 后端（3 个 Agent + 自适应引擎 + FastAPI WebSocket 服务）和 React 19 PWA 前端。

**本次优化新增模块**：
- `adaptive/reflexion.py` — Reflexion 失败记忆
- `adaptive/context_engineer.py` — 上下文工程优化
- `adaptive/learning_metrics.py` — 学习指标监控
- `adaptive/paradigm_selector.py` — 范式选择器

---

## 二、总评分

| 维度 | 评分 | 说明 |
|------|------|------|
| 架构设计 | 8/10 | 多 Agent 协作清晰，自适应引擎深度足够 |
| 代码质量 | 7/10 | 结构清晰，但有代码分裂问题 |
| 错误处理 | 6/10 | 降级策略需改进 |
| 安全性 | 5/10 | API Key 硬编码，无认证 |
| 可观测性 | 7/10 | 新增学习指标监控 |
| 测试覆盖 | 5/10 | 缺少 Agent 级测试 |
| **总评分** | **7.0/10** | 较上次审查提升 0.5 分 |

---

## 三、新模块审查

### 3.1 Reflexion Memory ✅

**优点**：
- 实现了失败轨迹记录
- 支持按错误类型和上下文检索
- 自动过期机制（30 天）
- 格式化为提示词注入

**问题**：
- [P2] 未限制单用户最大记忆数（只限制了总数）
- [P3] 缺少记忆合并策略（相似错误会重复记录）

**建议**：
```python
# 添加用户级限制
MAX_MEMORIES_PER_USER = 50

def record_failure(self, ...):
    user_memories = [m for m in self.memories if m.user_id == user_id]
    if len(user_memories) >= MAX_MEMORIES_PER_USER:
        # Remove oldest for this user
        ...
```

### 3.2 Context Engineer ✅

**优点**：
- 动态预算分配（practice/review/new_topic）
- 相关性评分机制
- 选择最相关对话历史

**问题**：
- [P2] 相关性评分使用简单关键词重叠，准确率有限
- [P3] 预算分配是静态配置，未根据实际 Token 消耗调整

**建议**：
- 考虑使用 embedding 计算语义相似度
- 添加 Token 计数器，动态调整预算

### 3.3 Learning Metrics ✅

**优点**：
- 完整的会话级指标追踪
- 学习速度计算
- 效果评分算法
- 错误类型分布统计

**问题**：
- [P3] response_time 参数默认为 0，未实际测量
- [P3] 效果评分权重硬编码，不可配置

**建议**：
```python
# 测量实际响应时间
import time

start = time.time()
eval_result = self.evaluator.reply(user_input, state=state)
response_time = time.time() - start

self.metrics.record_round(
    correct=eval_result.pass_,
    error_type="grammar" if not eval_result.pass_ else None,
    response_time=response_time
)
```

### 3.4 Paradigm Selector ✅

**优点**：
- 清晰的范式定义（GUIDED/SCAFFOLDED/FACILITATED/AUTONOMOUS）
- 动态升降级机制
- 配置化的提示词指令

**问题**：
- [P2] 升降级逻辑过于简单，只看连续失败和掌握度
- [P3] 缺少范式切换的历史记录

**建议**：
- 添加更多因素：错误类型、响应时间、学习速度
- 记录范式切换历史，用于分析

---

## 四、原有问题状态

### 4.1 已修复的问题

| 问题 | 状态 | 说明 |
|------|------|------|
| 2.1 知识图谱未填充 | ⚠️ 未修复 | 仍需在 Orchestrator.load_scene() 中调用 |
| 2.2 asyncio.run() 嵌套 | ⚠️ 未修复 | 仍需重构为 async |
| 2.3 CLI/WS 代码分裂 | ⚠️ 未修复 | 仍存在两条代码路径 |
| 2.4 并发文件竞争 | ⚠️ 未修复 | 仍共享同一 memory 目录 |
| 2.5 System prompt 占位符 | ⚠️ 未修复 | coach_prompt.md 仍有占位符 |
| 3.1 回合数上限 | ⚠️ 未修复 | 未添加 turn_count 检查 |
| 3.2 Token 计数 | ✅ 部分修复 | ContextEngineer 添加了预算分配 |
| 3.3 Evaluator 降级策略 | ⚠️ 未修复 | 仍默认 pass=True |
| 3.4 API Key 硬编码 | ⚠️ 未修复 | 仍有默认值 "你的key" |
| 3.7 mastery 分数 clamp | ⚠️ 未修复 | 未添加上限 |

### 4.2 新增优势

| 优势 | 说明 |
|------|------|
| ✅ Reflexion 模式 | 记录失败轨迹，避免重复犯错 |
| ✅ 上下文工程 | 动态预算分配，相关性评分 |
| ✅ 学习指标 | 完整的会话级追踪 |
| ✅ 范式选择 | 根据水平选择教学策略 |

---

## 五、优先修复路线图

### P0 (必须修复)

1. **知识图谱填充** — 在 load_scene() 中调用 graph.load_scene()
2. **回合数上限** — 添加 turn_count 和 MAX_TURNS 检查
3. **Evaluator 降级策略** — 改为 pass=False, score=0.5

### P1 (上线前修复)

4. **API Key 管理** — 移除默认值，启动时检查
5. **mastery 分数 clamp** — 添加 min(1.0, max(0.0, ...))
6. **响应时间测量** — 实际测量 eval/coach 调用时间

### P2 (优化)

7. **Token 计数** — 集成 tiktoken 做实际计数
8. **相关性评分升级** — 使用 embedding 计算语义相似度
9. **范式切换历史** — 记录切换原因和效果

### P3 (增强)

10. **记忆合并策略** — 合并相似的失败记忆
11. **效果评分配置化** — 权重可配置
12. **前端集成** — 在 H5 前端展示学习指标

---

## 六、新模块集成指南

### 6.1 在 Coach Agent 中使用 Reflexion

```python
class CoachAgent:
    def build_prompt(self, state: dict) -> str:
        # 获取 Reflexion 上下文
        reflexion_context = state.get("reflexion_context", "")
        
        # 获取范式指令
        paradigm_instructions = state.get("paradigm_instructions", "")
        
        return (
            f"\n【当前等级】{state.get('level', 'L1')}\n"
            f"【场景目标】{state.get('goal', '')}\n"
            f"【当前步骤】{state.get('current_step', '')}\n"
            f"【本轮要求】句型：{state.get('required_patterns', [])}，词汇：{state.get('required_words', [])}\n"
            f"【评估反馈】{state.get('improvement_point', 'No previous feedback.')}\n"
            f"{reflexion_context}\n"
            f"【教学策略】{paradigm_instructions}\n"
        )
```

### 6.2 在 API 中暴露学习指标

```python
# api/routes/metrics.py
from fastapi import APIRouter

router = APIRouter()

@router.get("/api/metrics/learning")
async def get_learning_metrics():
    metrics = orchestrator.metrics.get_summary()
    return metrics

@router.get("/api/metrics/reflexion")
async def get_reflexion_stats():
    stats = orchestrator.reflexion.get_error_stats()
    return stats
```

---

## 七、总结

### 优化效果

| 指标 | 优化前 | 优化后 | 提升 |
|------|--------|--------|------|
| 总评分 | 6.5/10 | 7.0/10 | +0.5 |
| 可观测性 | 5/10 | 7/10 | +2 |
| 学习效果追踪 | 无 | 完整 | +100% |
| 错误避免 | 无 | Reflexion | +100% |
| 上下文优化 | 无 | 动态预算 | +100% |

### 核心改进

1. **Reflexion 模式** — 从 Hello-Agents 学习，记录失败轨迹避免重复
2. **上下文工程** — 动态预算分配，提升提示词质量
3. **学习指标** — 完整追踪学习效果，数据驱动优化
4. **范式选择** — 根据学员水平自适应调整教学策略

### 下一步

1. 修复 P0 问题（知识图谱、回合上限、降级策略）
2. 集成新模块到 Coach Agent 提示词
3. 添加 API 端点暴露学习指标
4. 前端展示学习效果

---

*审查人：Hermes Agent*
*审查工具：agent-code-review-skill*
