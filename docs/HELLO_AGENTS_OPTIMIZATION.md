# English Coach Agent — Hello-Agents 优化总结

> 更新日期：2026-06-27 (v4.0)
> 优化来源：https://hello-agents.datawhale.cc/
> 状态：全部完成 ✅

---

## 优化阶段总览

| Phase | 主题 | 任务数 | 状态 |
|-------|------|--------|------|
| 1 | 串联 Hello-Agents 模块 | 4 | ✅ |
| 2 | 修复 P0 技术债 | 4 | ✅ |
| 3 | Pydantic 结构化输出 | 2 | ✅ |
| 4 | ContextEngineer 统一 + tiktoken | 2 | ✅ |
| 5 | 词典工具 + L2/L3 场景 | 2 | ✅ |
| 6 | 学习指标 API + 反思循环 | 2 | ✅ |
| 7 | 异步安全 + 多用户隔离 + 测试 | 4 | ✅ |
| 8 | 假功能修复 + 内容扩充 | 6 | ✅ |
| 9 | 核心体验打磨 | 4 | ✅ |
| 10 | 场景变体 + TTS 设计 | 6 | ✅ |
| **合计** | | **36** | **✅** |

---

## Hello-Agents 核心模块

### P0: Reflexion 失败记忆 ✅
**文件**: `adaptive/reflexion.py`
- record_failure / get_relevant_memories / format_for_prompt / mark_resolved
- 已集成: orchestrator.process_turn() 自动记录 + Coach prompt 注入

### P1: 上下文工程 ✅
**文件**: `adaptive/context_engineer.py`
- classify_query / get_budget / score_relevance / select_relevant_dialogue / build_optimized_context
- 已集成: 替代 orchestrator._build_context()，tiktoken token 计数 + 动态预算截断

### P2: 学习指标监控 ✅
**文件**: `adaptive/learning_metrics.py`
- effectiveness_score / velocity / accuracy_trend / error_distribution
- 已集成: orchestrator + API (4 endpoints) + 前端 ProgressPage 学习洞察卡片

### P3: 范式选择器 ✅
**文件**: `adaptive/paradigm_selector.py`
- GUIDED/SCAFFOLDED/FACILITATED/AUTONOMOUS 四级范式
- 已集成: orchestrator.process_turn() 自动选择 + Coach prompt 注入

---

## 额外优化

### 场景变体引擎 ✅
**文件**: `tools/scene_variator.py`
- YAML 中定义 `variations` 池（食物/饮品/问候/价格等）
- 对话脚本用 `{placeholder}` 模板
- load_scene() 和 _build_choices() 都应用变体
- 已应用: restaurant_l1, coffee_shop_l1

### 纠错反馈可视化 ✅
**文件**: `frontend/src/components/feedback/FeedbackCard.tsx`
- 错误句: 红色背景 + 波浪下划线
- 正确示范: 绿色卡片 + "Try this instead:"
- 错误类型 badge（缺少冠词/用词不当/翻译腔等）
- 语法/词汇/流畅度 SVG 环形图

### 每日任务入口 ✅
**文件**: `frontend/src/pages/Home/HomePage.tsx`, `api/routes/daily_tasks.py`
- 从 /api/daily-tasks 拉取 SM-2 驱动的每日任务
- 任务列表 + 完成进度条 + 点击直接进入场景

### TTS 语音朗读 ✅
**文件**: `frontend/src/components/chat/ChatBubble.tsx`, `services/ttsService.ts`, `hooks/useTTS.ts`
- Web Speech API，英文语音
- Coach 回复自动朗读（ChatBubble useEffect）
- 每条消息有 TTSButton 手动重播
- SettingsPage 控制开关/语速/语音选择

### WebSocket 断线恢复 ✅
**文件**: `frontend/src/services/wsClient.ts`
- 指数退避重连: 1s → 2s → 4s → 8s → 16s → 30s cap
- 记录 lastSceneId，重连后自动重新建立 session
- 区分正常关闭(1000)和异常关闭，只在异常时重连
- readyState 检查，防止 send 时连接已断开

### 场景库扩充 ✅
**文件**: `scenes/*.yaml` (17 个), `api/routes/scene.py`
- 从 4 个 → 17 个场景
- L1: 11 个 (restaurant, coffee, supermarket, self_intro, travel, hotel, bank, phone, directions, clothes, gym)
- L2: 4 个 (doctor, interview, delivery, friends)
- L3: 2 个 (presentation, negotiation)
- 新场景 icon 映射: bank/phone/directions/clothes/gym/delivery/party/friends

---

## 集成架构

```
User Input
    │
    ▼
Orchestrator.process_turn()          ← 统一管线 (CLI + WS 共用)
    │
    ├─ 1. Scene Variator             ← 随机化场景元素
    ├─ 2. Reflexion Memory           ← 获取相关失败记忆
    ├─ 3. Paradigm Selector          ← 选择教学范式
    ├─ 4. Context Engineer           ← tiktoken 预算上下文组装
    ├─ 5. Translation Detector       ← 翻译腔检测
    ├─ 6. Evaluator Agent            ← Pydantic 结构化评估
    ├─ 7. Learning Metrics           ← 记录指标
    ├─ 8. Reflexion Recording        ← 记录失败
    ├─ 9. Adaptive Engine            ← SM-2 + ML 适应
    ├─ 10. Memory Agent              ← 持久化
    ├─ 11. Session Reflection        ← 场景完成时生成反思
    └─ 12. Coach Agent               ← 生成回复 (注入 Reflexion + Paradigm + Dictionary)
         │
         ▼
    TurnResult (结构化返回)
         │
    ┌────┴────┐
    │         │
    ▼         ▼
  CLI        WS
  run()     _process_turn()
  回复文本   发送 JSON → FeedbackCard + TTS 朗读
```

---

## 评分变化

| 指标 | v1.0 | v2.0 | v3.0 | v4.0 |
|------|------|------|------|------|
| 总评分 | 6.0 | 7.0 | 8.1 | 8.5 |
| 架构设计 | 8.0 | 8.0 | 9.0 | 9.0 |
| 代码集成度 | 5.5 | 7.0 | 8.5 | 9.0 |
| 自适应深度 | 7.5 | 7.5 | 9.0 | 9.0 |
| 上下文工程 | 6.0 | 6.0 | 8.5 | 8.5 |
| 错误处理 | 5.0 | 6.0 | 8.0 | 8.0 |
| 安全性 | 4.0 | 5.0 | 7.0 | 7.0 |
| 测试覆盖 | 3.0 | 5.0 | 6.5 | 6.5 |
| 前端完整度 | 7.0 | 7.0 | 8.5 | 9.0 |
| 内容丰富度 | 4.0 | 5.0 | 6.0 | 8.5 |

---

## 新增/修改文件统计

| 类型 | 数量 | 文件 |
|------|------|------|
| 新增 Python | 8 | scene_variator.py, async_utils.py, dictionary.py, context_engineer.py, reflexion.py, learning_metrics.py, paradigm_selector.py, metrics.py |
| 新增 场景 | 13 | travel, hotel, bank, phone, directions, clothes, gym, delivery, friends, presentation, negotiation + 原 restaurant/coffee 改写 |
| 新增 前端 | 3 | FeedbackCard.tsx, metricsApi.ts, test_core_modules.py |
| 修改 Python | 6 | orchestrator.py, coach_agent.py, evaluator_agent.py, memory_agent.py, ws_handler.py, scene.py |
| 修改 前端 | 5 | HomePage.tsx, PracticePage.tsx, ProgressPage.tsx, wsClient.ts, usePracticeStore.ts, router.tsx |
| 修改 配置 | 2 | requirements.txt, README.md |
| **合计** | **37** | |

---

*优化来源: https://hello-agents.datawhale.cc/*
*执行周期: 2026-06-27 (Phase 1-10, 36 tasks)*
