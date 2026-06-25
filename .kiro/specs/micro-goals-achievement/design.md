# 微目标 + 即时成就感系统 - 技术设计

## 架构概览

```
┌─────────────────────────────────────────────────────┐
│                   Frontend (React)                    │
│  ┌─────────┐  ┌──────────┐  ┌───────────────────┐  │
│  │DailyTask│  │SessionEnd│  │  StreakBanner      │  │
│  │  Page   │  │ Summary  │  │  + ProgressRing    │  │
│  └────┬────┘  └────┬─────┘  └────────┬──────────┘  │
└───────┼─────────────┼─────────────────┼─────────────┘
        │             │                 │
        ▼             ▼                 ▼
┌─────────────────────────────────────────────────────┐
│                   API Layer (FastAPI)                 │
│  GET /api/daily-tasks                                │
│  POST /api/daily-tasks/{id}/complete                 │
│  GET /api/session-summary/{session_id}               │
│  GET /api/streak                                     │
│  POST /api/streak/checkin                            │
└───────────────────────┬─────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────┐
│              Daily Task Generator                     │
│  ┌──────────────┐  ┌───────────┐  ┌─────────────┐  │
│  │SM2 Scheduler │  │ Knowledge │  │  Task        │  │
│  │(pending      │  │ Graph     │  │  Templates   │  │
│  │ reviews)     │  │(next item)│  │              │  │
│  └──────────────┘  └───────────┘  └─────────────┘  │
└─────────────────────────────────────────────────────┘
```

## 模块设计

### 1. DailyTaskGenerator（后端新模块）

位置：`adaptive/daily_tasks.py`

```python
@dataclass
class DailyTask:
    task_id: str
    task_type: str         # "review" | "learn_new" | "challenge"
    title_zh: str          # 中文标题，如"复习：点餐句型"
    description_zh: str    # 中文描述
    target_items: list     # 涉及的 vocab/pattern ids
    scene_id: str          # 关联场景
    estimated_minutes: int # 预计耗时
    completed: bool
    completed_at: str | None

class DailyTaskGenerator:
    def generate_daily_tasks(self, user_mastery, pending_reviews, graph) -> list[DailyTask]:
        """
        生成逻辑：
        1. 优先：SM-2 到期的复习项 → review 任务
        2. 其次：knowledge graph 中 mastery < 0.3 的薄弱项 → learn_new 任务
        3. 补充：如果前两类不足，生成 challenge 任务
        
        约束：
        - 最多 3 个任务
        - 总预计时间 ≤ 10 分钟
        - 每个任务 2-5 分钟
        """
```

### 2. SessionSummaryGenerator（后端新模块）

位置：`adaptive/session_summary.py`

```python
@dataclass
class SessionSummary:
    session_id: str
    duration_seconds: int
    new_words_learned: list[str]
    patterns_practiced: list[str]
    improvements: list[dict]    # {"item": "pizza", "before": 0.3, "after": 0.5}
    encouragement_zh: str       # 中文鼓励语
    shareable_sentence: str     # "今天学会的句子"
    streak_updated: bool

class SessionSummaryGenerator:
    def generate(self, session_events, mastery_before, mastery_after) -> SessionSummary:
        """
        对比 session 前后的 mastery，找出进步项。
        从 learning_events 提取本次涉及的新词汇和句型。
        """
```

### 3. StreakManager（后端新模块）

位置：`adaptive/streak.py`

```python
@dataclass
class StreakData:
    current_streak: int
    longest_streak: int
    last_checkin_date: str
    total_days_learned: int
    milestones_achieved: list[int]  # [3, 7, 14, ...]

class StreakManager:
    MILESTONES = [3, 7, 14, 30, 60, 100]
    
    def checkin(self, streak_data: StreakData) -> tuple[StreakData, list[int]]:
        """
        返回更新后的 streak + 本次触发的新里程碑列表。
        规则：
        - 今天已 checkin → 不重复计数
        - 昨天有 checkin → streak +1
        - 超过1天没 checkin → streak 重置为 1
        """
```

### 4. API 路由扩展

位置：`api/routes/daily_tasks.py`

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/daily-tasks` | GET | 获取今日任务列表 |
| `/api/daily-tasks/{task_id}/complete` | POST | 标记任务完成 |
| `/api/session-summary/{session_id}` | GET | 获取 session 总结 |
| `/api/streak` | GET | 获取 streak 数据 |
| `/api/streak/checkin` | POST | 打卡（任务完成时自动调用） |

### 5. 前端新组件

| 组件 | 位置 | 职责 |
|------|------|------|
| `DailyTaskCard` | `components/tasks/` | 单个任务卡片（标题+预计时间+开始按钮） |
| `DailyTaskList` | `pages/Home/` | 今日任务列表（替代当前首页） |
| `SessionSummaryModal` | `components/feedback/` | Session 结束弹窗 |
| `StreakBanner` | `components/progress/` | 连续天数展示 + 里程碑动画 |
| `ShareableCard` | `components/feedback/` | "今天学会的句子"截图卡片 |

### 6. 数据存储

新增文件：`memory/streak.json`
```json
{
  "current_streak": 5,
  "longest_streak": 12,
  "last_checkin_date": "2026-06-15",
  "total_days_learned": 23,
  "milestones_achieved": [3, 7, 14]
}
```

新增文件：`memory/daily_tasks.json`
```json
{
  "date": "2026-06-16",
  "tasks": [
    {
      "task_id": "review_20260616_1",
      "task_type": "review",
      "title_zh": "复习：I'd like ... 句型",
      "target_items": ["patterns:I'd like"],
      "scene_id": "restaurant_l1",
      "estimated_minutes": 3,
      "completed": false
    }
  ]
}
```

### 7. 与现有模块的集成

- `AdaptiveEngine.adapt()` 结束后触发 `SessionSummaryGenerator`
- `Orchestrator` 在 session 结束时调用 streak checkin
- `DailyTaskGenerator` 依赖 `SM2Scheduler.get_pending_reviews()` 和 `KnowledgeGraph`
- 前端 Home 页改为 DailyTaskList 为主入口

## 风险与依赖

- DailyTaskGenerator 依赖 adaptive engine 有足够的数据（新用户冷启动时用默认任务模板）
- SessionSummary 需要在 session 开始时快照 mastery（对比前后）
- Streak 数据需要可靠持久化（当前 JSON 文件方案在多端同步时有风险，MVP 阶段可接受）
