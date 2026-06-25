# 微目标 + 即时成就感系统 - 任务拆解

## Phase 1: 后端核心模块（基础能力）

### Task 1.1: StreakManager 模块
- [ ] 创建 `adaptive/streak.py`
- [ ] 实现 `StreakData` dataclass
- [ ] 实现 `StreakManager.checkin()` 逻辑（streak 累加/重置/里程碑判定）
- [ ] 实现 `StreakManager.load()` / `save()` JSON 持久化
- [ ] 单元测试：连续打卡、断卡重置、里程碑触发

### Task 1.2: DailyTaskGenerator 模块
- [ ] 创建 `adaptive/daily_tasks.py`
- [ ] 实现 `DailyTask` dataclass
- [ ] 实现任务生成逻辑：
  - 优先级 1：SM-2 到期复习 → review 任务
  - 优先级 2：mastery < 0.3 的薄弱项 → learn_new 任务
  - 优先级 3：补充 challenge 任务
- [ ] 冷启动处理：新用户无数据时生成默认入门任务
- [ ] 任务缓存：同一天重复请求返回相同任务（幂等）
- [ ] 实现 `complete_task()` 标记完成 + 触发 streak checkin
- [ ] 单元测试

### Task 1.3: SessionSummaryGenerator 模块
- [ ] 创建 `adaptive/session_summary.py`
- [ ] 实现 `SessionSummary` dataclass
- [ ] 实现 mastery diff 对比（session 前后快照）
- [ ] 实现中文鼓励语生成（模板库，不依赖 LLM）
- [ ] 实现 "今天学会的句子" 提取逻辑
- [ ] 集成到 Orchestrator：session 开始时快照 mastery，结束时生成总结
- [ ] 单元测试

---

## Phase 2: API 路由

### Task 2.1: Daily Tasks API
- [ ] 创建 `api/routes/daily_tasks.py`
- [ ] `GET /api/daily-tasks` — 返回今日任务列表
- [ ] `POST /api/daily-tasks/{task_id}/complete` — 标记完成
- [ ] 注册到 FastAPI app

### Task 2.2: Streak API
- [ ] 创建 `api/routes/streak.py`
- [ ] `GET /api/streak` — 返回 streak 数据
- [ ] `POST /api/streak/checkin` — 手动打卡（备用）
- [ ] 注册到 FastAPI app

### Task 2.3: Session Summary API
- [ ] `GET /api/session-summary/{session_id}` — 返回 session 总结
- [ ] 或通过 WebSocket 在 session 结束时推送 summary

---

## Phase 3: 前端组件

### Task 3.1: DailyTaskList 首页改造
- [ ] 创建 `components/tasks/DailyTaskCard.tsx`
- [ ] 创建 `components/tasks/DailyTaskCard.module.css`
- [ ] 改造 Home 页面：首屏展示今日任务
- [ ] "一键开始"按钮直接进入对应场景练习
- [ ] 任务完成状态实时更新（打勾动画）

### Task 3.2: StreakBanner 组件
- [ ] 创建 `components/progress/StreakBanner.tsx`
- [ ] 连续天数数字 + 火焰图标
- [ ] 里程碑弹窗动画（confetti effect）
- [ ] 集成到 Home 页顶部

### Task 3.3: SessionSummaryModal 组件
- [ ] 创建 `components/feedback/SessionSummaryModal.tsx`
- [ ] 展示：新学词汇、句型、进步对比、鼓励语
- [ ] "今天学会的句子"卡片样式（适合截图分享）
- [ ] 练习结束后自动弹出

### Task 3.4: 前端 Store 扩展
- [ ] 创建 `stores/useDailyTaskStore.ts`
- [ ] 创建 `stores/useStreakStore.ts`
- [ ] 对接 API 端点
- [ ] 本地缓存今日任务（离线可见）

---

## Phase 4: 集成与打磨

### Task 4.1: Orchestrator 集成
- [ ] Session 开始时快照当前 mastery
- [ ] Session 结束时：生成 summary → streak checkin → 推送前端
- [ ] WebSocket 新增 `session_summary` 消息类型

### Task 4.2: 冷启动体验
- [ ] 新用户首次进入：展示欢迎 + 默认第一个任务"自我介绍"
- [ ] 无 streak 数据时优雅展示"开始你的第一天"

### Task 4.3: 测试与验收
- [ ] 端到端测试：打开 → 看到任务 → 完成 → 看到总结 → streak +1
- [ ] 边界测试：跨天、时区、断网恢复
- [ ] 性能验证：任务生成 < 500ms
