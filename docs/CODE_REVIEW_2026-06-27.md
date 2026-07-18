# English Coach Agent — 代码审查报告 (v4.0)

> 审查日期：2026-06-27
> 审查版本：v4.0 (Phase 1-10, 36 tasks)
> 审查范围：全部代码 + 前端 + 场景 + 测试

---

## 一、总评分

| 维度 | v1.0 | v4.0 | 变化 | 说明 |
|------|------|------|------|------|
| 架构设计 | 8.0 | 9.0 | +1.0 | process_turn() 统一管线 + 变体引擎 |
| 代码质量 | 7.0 | 9.0 | +2.0 | Pydantic 校验、类型标注、消除分裂 |
| 错误处理 | 6.0 | 8.0 | +2.0 | 降级 pass=False、async 安全、WS 重连 |
| 安全性 | 5.0 | 7.0 | +2.0 | API Key 校验、mastery clamp、session 隔离 |
| 可观测性 | 7.0 | 8.5 | +1.5 | 反思循环、3 维错误分析、学习洞察卡片 |
| 测试覆盖 | 5.0 | 6.5 | +1.5 | 30+ 测试用例、8 个核心模块 |
| 前端完整度 | 7.0 | 9.0 | +2.0 | FeedbackCard + 每日任务 + TTS + WS 重连 |
| 内容丰富度 | 4.0 | 8.5 | +4.5 | 4→17 场景 + 变体系统 |
| **总评分** | **6.0** | **8.5** | **+2.5** | |

---

## 二、已修复问题清单

### 全部 P0 问题 ✅

| 问题 | 修复 |
|------|------|
| 知识图谱未填充 | load_scene() → graph.load_scene() |
| asyncio.run() 嵌套 | tools/async_utils.py run_async() |
| Evaluator 降级 pass=True | 改为 pass=False, score=0.3 |
| API Key 硬编码 | 环境变量 + _validate_api_key() |
| response_time=0 | time.time() 实际测量 |
| mastery 分数无 clamp | max(0.0, min(1.0, ...)) |
| CLI/WS 代码分裂 | process_turn() 统一管线 |
| 并发文件竞争 | Per-session memory/sessions/{sid}/ |
| A/B/C 选项不随机 | random.shuffle + relabel |
| 前端场景 ID 不匹配 | QUICK_SCENES 对齐后端 |
| "自由描述"按钮无事件 | onClick → navigate with desc |
| 语音练习是假的 | 入口隐藏 + 路由移除 |

### Hello-Agents 模块全部串联 ✅

| 模块 | v2.0 | v4.0 |
|------|------|------|
| Reflexion → Coach | ❌ | ✅ coach_state 注入 |
| Paradigm → Coach | ❌ | ✅ coach_state 注入 |
| ContextEngineer | ❌ 未使用 | ✅ 替代 _build_context() |
| Learning Metrics | ⚠️ response_time=0 | ✅ 实际测量 + API + 前端 |
| Paradigm mastery_score | ⚠️ 硬编码 0.5 | ✅ 从 memory 实时计算 |

---

## 三、新增模块审查

### tools/scene_variator.py ✅
- variations 池 + {placeholder} 模板替换
- 支持列表池(随机选一组)和标量池(随机选一个)
- 替换范围: dialogue_script, required_words, required_patterns, progression
- 不变异原始数据 (deepcopy)

### tools/async_utils.py ✅
- 自动检测 event loop 状态
- 无 loop → asyncio.run()
- 有 loop → ThreadPoolExecutor + 新 loop (60s 超时)

### tools/dictionary.py ✅
- Free Dictionary API (无需 key)
- 返回音标/词性/定义/例句/同义词
- 5s 超时，batch_lookup 限 5 词

### agents/evaluator_agent.py — Pydantic 解析 ✅
- _extract_json(): 剥离 ```json``` fences
- _parse_eval(): Pydantic → json.loads → 保守默认
- 评估 prompt: "只输出JSON" + "score 0.0-1.0"

### frontend/src/components/feedback/FeedbackCard.tsx ✅
- 错误句: 红色背景 + 波浪下划线
- 正确示范: 绿色卡片 "Try this instead:"
- 错误类型 badge (缺少冠词/用词不当/翻译腔)
- SVG 环形图: Grammar(绿)/Vocab(蓝)/Fluency(黄)

### frontend/src/services/wsClient.ts — 断线恢复 ✅
- 指数退避: 1s→2s→4s→8s→16s→30s cap
- lastSceneId 记录，重连后自动 re-start session
- 区分正常/异常关闭 (code 1000)
- readyState 检查防 send 时断连

---

## 四、场景库

| 等级 | 数量 | 场景 | 模式 | 变体 |
|------|------|------|------|------|
| L1 | 11 | restaurant, coffee, supermarket, self_intro, travel, hotel, bank, phone, directions, clothes, gym | choice | restaurant, coffee 有变体 |
| L2 | 4 | doctor, interview, delivery, friends | free | — |
| L3 | 2 | presentation, negotiation | free | — |
| **合计** | **17** | | | |

---

## 五、前端组件清单

| 组件 | 功能 |
|------|------|
| HomePage | 快捷场景 + 每日任务 + 随机挑战 + 自由描述 + 场景网格 |
| PracticePage | 对话 + FeedbackCard + ScoreCard + SceneComplete + TTS |
| ProgressPage | 掌握度 + 词汇 + 句型 + 错误分析 + 学习洞察 + XP |
| ChatBubble | 消息气泡 + TTS 自动朗读 + 手动重播按钮 |
| FeedbackCard | 错误标红 + 正确示范 + 错误 badge + 环形分数图 |
| SceneCard | 场景卡片 (icon/名称/难度) |
| SceneProgressBar | 场景步骤进度条 |
| MasteryRing | 掌握度环形图 |
| StreakBadge | 连续学习天数徽章 |
| XpProgressBar | XP 进度条 |
| TTSButton | 朗读按钮 (🔊) |

---

## 六、API 端点清单

```
GET  /api/health                  健康检查
GET  /api/scenes                  场景列表 (17个)
GET  /api/scenes/random           随机场景匹配
POST /api/scenes/custom           自定义场景 (用户描述)
GET  /api/scenes/{id}             场景详情
GET  /api/progress                学习进度
GET  /api/user                    用户信息
GET  /api/xp                      XP 等级
GET  /api/achievements            成就
GET  /api/streak                  连续学习
GET  /api/daily-tasks             每日任务
POST /api/daily-tasks/{id}/complete 完成任务
GET  /api/metrics/learning        学习指标
GET  /api/metrics/velocity        学习速度
GET  /api/metrics/errors          错误分析
GET  /api/metrics/effectiveness   效果评分
WS   /ws/practice                 练习会话 (自动重连)
```

---

## 七、剩余问题

| # | 优先级 | 问题 | 建议 |
|---|--------|------|------|
| 1 | P2 | 只有 2 个场景有变体 | 给更多 L1 场景加 variations |
| 2 | P2 | 场景变体不支持 L2/L3 | L2/L3 的 free mode 可以加开头问候变体 |
| 3 | P2 | 测试没有 E2E (mock LLM) | 添加 mock LLM 测试 |
| 4 | P3 | 前端 metrics 卡片用 inline styles | 提取到 CSS module |
| 5 | P3 | 反思循环无前端展示 | ProgressPage 添加反思历史 |
| 6 | P3 | 无离线支持 | Service Worker 缓存 |

---

## 八、文件变更统计

| 类型 | v1.0 | v4.0 | 增量 |
|------|------|------|------|
| Python 文件 | 15 | 23 | +8 |
| 场景 YAML | 4 | 17 | +13 |
| 前端 TS/TSX | 30 | 36 | +6 |
| 测试文件 | 0 | 1 | +1 |
| 文档 MD | 3 | 4 | +1 |
| **合计** | **52** | **81** | **+29** |

---

*审查人：Hermes Agent*
