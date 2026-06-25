# SpeakUp 前后端集成改造计划

> 基于前端 V5 原型设计的 6 大核心功能，逐项列出后端需要改动的内容。
>
> **状态**: 阶段 1 ✅ 完成 | 阶段 2 ✅ 完成 | 阶段 3 (API) ✅ 完成 | 阶段 4 (前端对接) ⏳ 待做

---

## 总览：6 大新功能 → 后端改动清单

| 前端功能 | 新增模块 | 新增 API | 修改现有文件 | 状态 |
|---------|---------|---------|------------|------|
| 🎰 随机场景匹配 | `adaptive/scene_matcher.py` | `GET /api/scenes/random` (WS) | `api/routes/scene.py`, `api/ws_handler.py` | ✅ |
| ⭐ 评分鼓励 + XP | `adaptive/xp.py` | `GET /api/xp` | `orchestrator.py`, `api/ws_handler.py` | ✅ |
| 🏆 成就徽章 | `adaptive/achievements.py` | `GET /api/achievements` | `orchestrator.py`, `api/ws_handler.py` | ✅ |
| 📖 按场景错题本 | `adaptive/mistake_book.py` | `GET /api/mistakes`, `GET /api/mistakes/{scene_id}` | `api/ws_handler.py` | ✅ |
| 🌐 翻译追踪 | `tools/translation_detector.py` | 合并到 evaluation 消息 | `api/ws_handler.py` | ✅ |
| 🖼 沉浸场景背景 | 无（YAML 扩展） | 扩展 `GET /api/scenes/{id}` | `scenes/*.yaml`, `api/routes/scene.py` |

---

## 一、🎰 随机场景匹配

### 前端期望

- 首页"随机挑战"按钮 → 老虎机动画 → 随机锁定一个场景
- 也可以输入自定义场景描述（"在纽约打 Uber"）

### 后端改动

#### 1.1 新增 `adaptive/scene_matcher.py`

```python
# 核心逻辑：
# - 读取 scenes/ 下所有 YAML
# - 支持三种匹配模式：
#   1) pure_random — 完全随机
#   2) weakness_based — 基于用户薄弱项推荐（查 mastery.json 最低分项）
#   3) custom_free — 用户自定义描述（返回自由对话模式）
# - 返回 scene_id + scene 基本信息
```

**方法签名：**
- `random_scene() -> dict` — 纯随机
- `recommend_scene(user_mastery: dict) -> dict` — 基于薄弱项推荐
- `match_custom(description: str) -> dict` — 自由场景（生成临时场景配置）

#### 1.2 修改 `api/routes/scene.py`

新增端点：
```python
@router.get("/api/scenes/random")
def get_random_scene(mode: str = "random"):
    """mode: random | recommend"""
    # 调用 scene_matcher.random_scene() 或 .recommend_scene()
    # 返回 SceneDefinition
```

新增端点：
```python
@router.post("/api/scenes/custom")
def create_custom_scene(body: CustomSceneRequest):
    """用户自定义场景"""
    # 接收 {"description": "在纽约打 Uber 跟司机聊天"}
    # 返回临时场景配置 + scene_id
```

#### 1.3 修改前端

- `frontend/src/services/sceneApi.ts` — 新增 `getRandomScene()`, `createCustomScene()`
- `frontend/src/pages/Home/HomePage.tsx` — 随机按钮调用新 API

---

## 二、⭐ 评分鼓励 + XP 系统

### 前端期望

- 每轮对话后弹出大号评分卡（60-100 分 + 鼓励语 + +XP）
- 用户有一个总 XP、等级、进度条

### 后端改动

#### 2.1 新增 `adaptive/xp.py`

```python
# XP 计算规则：
XP_RULES = {
    "step_pass": 10,           # 通过一个步骤
    "consecutive_3_pass": 5,   # 连续 3 轮通过（bonus）
    "scene_complete": 50,      # 完成一个场景
    "daily_task": 20,          # 完成每日任务
    "correct_mistake": 15,     # 纠正一个错题
    "daily_checkin": 5,        # 每日签到
}

# 等级门槛：
LEVELS = [
    (0, "新手"), (100, "Lv.2"), (300, "Lv.3"), (600, "Lv.4"),
    (1000, "Lv.5"), (1500, "Lv.6"), (2100, "Lv.7"), (2800, "Lv.8"),
    (3600, "Lv.9"), (4500, "Lv.10"), ...
]
```

**方法：**
- `grant_xp(action: str) -> XpDelta` — 给 XP，返回变化量
- `get_xp_data() -> XpData` — 获取当前 XP/等级/进度
- `get_level(threshold=None) -> LevelInfo` — 计算等级信息

**持久化：** `memory/xp.json`
```json
{
  "total_xp": 1250,
  "level": 5,
  "today_xp": 85,
  "history": [
    {"date": "2026-06-25", "action": "step_pass", "xp": 10, "scene": "restaurant_l1"}
  ]
}
```

**评分-鼓励语映射：**
```python
ENCOURAGEMENT = {
    (60, 65): ("已经开口说了！这是最难的一步 🌱", "You spoke up! That is the hardest part."),
    (66, 75): ("表达很自然！继续保持这个节奏 💪", "Great expression! Keep this rhythm going."),
    (76, 85): ("用词很棒！听起来很地道 🔥", "Great word choice! Sounds very natural."),
    (86, 95): ("非常流利！接近母语水平 👏", "Very fluent! Almost native-level."),
    (96, 100): ("惊艳！听起来像母语者 👑", "Amazing! You sound like a native speaker."),
}
```

#### 2.2 修改 `models/schema.py`

新增数据类：
```python
@dataclass
class XpDelta:
    xp_gained: int
    new_total: int
    level_up: bool
    new_level: Optional[int]
    encouragement_cn: str
    encouragement_en: str

@dataclass
class XpData:
    total_xp: int
    level: int
    level_title: str
    progress_pct: float      # 当前等级进度百分比
    today_xp: int
    xp_to_next_level: int
```

#### 2.3 修改 `orchestrator.py`

在 `run()` 方法中，关键事件点调用 XP：
```python
# 场景完成时
xp_delta = self.xp_manager.grant_xp("scene_complete")

# WebSocket handler 的 _process_turn 中
xp_delta = xp_manager.grant_xp("step_pass")
if context["consecutive_fail"] == 0:
    xp_delta += xp_manager.grant_xp("consecutive_3_pass")
```

#### 2.4 修改 `api/ws_handler.py`

`_process_turn()` 中，在 `evaluation` 消息后新增 `xp_granted` 消息：

```python
# 计算 XP
xp_delta = orch.xp_manager.grant_xp("step_pass")

# 计算评分（0-100）
score = int(
    (eval_result.grammar_score + eval_result.vocab_score + eval_result.fluency_score)
    / 3 * 100
)
score = max(60, min(100, score))  # 保证最低 60 分

# 获取鼓励语
encouragement = ENCOURAGEMENT_MAP.get(score)

await ws.send_json({
    "type": "xp_granted",
    "xp": xp_delta.xp_gained,
    "newTotal": xp_delta.new_total,
    "levelUp": xp_delta.level_up,
    "newLevel": xp_delta.new_level,
    "score": score,
    "encouragementCn": encouragement[0],
    "encouragementEn": encouragement[1],
    "grammarScore": eval_result.grammar_score,
    "vocabScore": eval_result.vocab_score,
    "fluencyScore": eval_result.fluency_score,
})
```

#### 2.5 新增 `api/routes/xp.py`

```python
@router.get("/api/xp")
def get_xp():
    return XpData(...)
```

#### 2.6 注册路由到 `api/server.py`

```python
from api.routes.xp import router as xp_router
app.include_router(xp_router)
```

#### 2.7 修改前端

- `frontend/src/types/api.ts` — 新增 `WsXpGranted` 类型
- `frontend/src/stores/usePracticeStore.ts` — 处理 `xp_granted` 消息
- `frontend/src/types/user.ts` — 新增 `XpData` 接口
- 对话页新增评分卡组件 `ScoreCard.tsx`

---

## 三、🏆 成就系统

### 前端期望

- 成就徽章列表（已解锁 + 未解锁）
- 解锁时弹出庆祝动画

### 后端改动

#### 3.1 新增 `adaptive/achievements.py`

成就定义：
```python
ACHIEVEMENTS = [
    {
        "id": "first_scene",
        "name_cn": "初次见面",
        "name_en": "First Steps",
        "desc_cn": "完成第一个场景",
        "icon": "🎯",
        "check": lambda ctx: ctx.completed_scenes >= 1,
    },
    {
        "id": "three_day_streak",
        "name_cn": "三日坚持",
        "name_en": "3-Day Streak",
        "desc_cn": "连续学习 3 天",
        "icon": "🔥",
        "check": lambda ctx: ctx.streak_days >= 3,
    },
    {
        "id": "seven_day_streak",
        "name_cn": "一周之星",
        "name_en": "Weekly Star",
        "desc_cn": "连续学习 7 天",
        "icon": "⭐",
        "check": lambda ctx: ctx.streak_days >= 7,
    },
    {
        "id": "vocab_hunter",
        "name_cn": "词汇猎人",
        "name_en": "Vocab Hunter",
        "desc_cn": "掌握 50 个词汇",
        "icon": "📚",
        "check": lambda ctx: ctx.mastered_vocab >= 50,
    },
    {
        "id": "pattern_master",
        "name_cn": "句型大师",
        "name_en": "Pattern Master",
        "desc_cn": "掌握 10 个句型",
        "icon": "💬",
        "check": lambda ctx: ctx.mastered_patterns >= 10,
    },
    {
        "id": "mistake_corrector",
        "name_cn": "纠错先锋",
        "name_en": "Mistake Fixer",
        "desc_cn": "纠正 5 个错题",
        "icon": "🔧",
        "check": lambda ctx: ctx.corrected_mistakes >= 5,
    },
    {
        "id": "all_scenes",
        "name_cn": "全场景通关",
        "name_en": "World Explorer",
        "desc_cn": "完成所有场景",
        "icon": "🌍",
        "check": lambda ctx: ctx.completed_scenes >= TOTAL_SCENES,
    },
    {
        "id": "xp_1000",
        "name_cn": "千分达成",
        "name_en": "XP 1000",
        "desc_cn": "累计获得 1000 XP",
        "icon": "💎",
        "check": lambda ctx: ctx.total_xp >= 1000,
    },
]
```

**方法：**
- `check_achievements(context: dict) -> List[Achievement]` — 检查所有未达成成就
- `get_all_achievements() -> List[AchievementStatus]` — 返回全部成就 + 达成状态

**持久化：** `memory/achievements.json`
```json
{
  "unlocked": ["first_scene", "three_day_streak"],
  "unlocked_at": {
    "first_scene": "2026-06-25T10:30:00",
    "three_day_streak": "2026-06-27T09:00:00"
  }
}
```

#### 3.2 修改 `orchestrator.py` / `api/ws_handler.py`

场景完成/每次关键事件后调用：
```python
new_achievements = orch.achievement_manager.check_achievements({
    "completed_scenes": ..., "streak_days": ...,
    "mastered_vocab": ..., "total_xp": ...,
})
if new_achievements:
    # 发 WebSocket 消息通知前端庆祝
    await ws.send_json({
        "type": "achievement_unlocked",
        "achievements": [{"id": a.id, "nameCn": a.name_cn, "icon": a.icon} for a in new_achievements]
    })
```

#### 3.3 新增 `api/routes/achievements.py` + 注册路由

---

## 四、📖 按场景错题本

### 前端期望

- 按场景分组显示错题
- 每条错题包含：原始句子 + 重点词/不会的词 + 是否已掌握
- 点击"已掌握"标记纠正
- 一键跳回对话复习

### 后端改动

#### 4.1 新增 `adaptive/mistake_book.py`

数据模型：
```python
@dataclass
class MistakeEntry:
    id: str                     # 唯一 ID
    scene_id: str               # 场景
    scene_name: str             # 场景名
    step: str                   # 步骤
    user_input: str             # 用户原始输入（完整句子）
    correction: str             # 标准/正确表达
    key_words: List[str]        # 重点单词（用户不认识的）
    grammar_notes: str          # 语法错误说明
    error_tags: List[str]       # 错误类型标签
    corrected: bool             # 是否已纠正
    created_at: str             # 创建时间
    corrected_at: Optional[str] # 纠正时间
```

**方法：**
- `add_mistake(user_input, eval_result, scene_context) -> str` — 添加一条错题
- `get_by_scene(scene_id: str) -> dict` — 按场景获取错题
- `get_all_summary() -> dict` — 所有场景的错题统计
- `mark_corrected(mistake_id: str)` — 标记已纠正
- `get_review_list(limit: int = 10) -> List[MistakeEntry]` — 获取待复习列表

**持久化：** `memory/mistake_book.json`
```json
{
  "mistakes": [
    {
      "id": "m_abc123",
      "scene_id": "restaurant_l1",
      "scene_name": "Fast Food Ordering",
      "step": "order_food",
      "user_input": "I want pizza",
      "correction": "I'd like a pizza, please.",
      "key_words": ["pizza", "I'd like"],
      "grammar_notes": "Use 'I'd like' instead of 'I want' for polite ordering",
      "error_tags": ["wrong_pattern", "missing_polite_form"],
      "corrected": false,
      "created_at": "2026-06-25T10:30:00",
      "corrected_at": null
    }
  ],
  "scene_summary": {
    "restaurant_l1": {"total": 3, "corrected": 0},
    "coffee_shop_l1": {"total": 1, "corrected": 1}
  }
}
```

#### 4.2 修改 `agents/memory_agent.py`

在 `update_mistake()` 中接入错题本：
```python
def update_mistake(self, user_input, eval_result, state):
    # 原有逻辑：更新全局错误计数
    super().update_mistake(...)
    
    # 新增：写入错题本
    if eval_result.mistakes or not eval_result.pass_:
        self.mistake_book.add_mistake(
            user_input=user_input,
            eval_result=eval_result,
            scene_context=state,
        )
```

#### 4.3 新增 `api/routes/mistakes.py`

```python
@router.get("/api/mistakes")
def get_all_mistakes():
    """返回所有场景的错题统计 + 列表"""

@router.get("/api/mistakes/{scene_id}")
def get_scene_mistakes(scene_id: str):
    """返回某个场景的错题列表"""

@router.post("/api/mistakes/{mistake_id}/correct")
def mark_corrected(mistake_id: str):
    """标记某个错题已纠正（触发 +15 XP）"""
```

#### 4.4 修改前端

- 新增 `frontend/src/pages/Mistakes/MistakesPage.tsx`
- 新增路由 `/mistakes`
- 新增 `frontend/src/services/mistakeApi.ts`

---

## 五、🌐 翻译追踪增强

### 前端期望

- 对话中金色虚线的词可点击翻译
- 加入单词本
- 翻译腔提示

### 后端改动

#### 5.1 修改 `tools/translation_detector.py`

扩展规则库（从 3 条 → 20+ 条）：

```python
TRANSLATION_PATTERNS = {
    # 语法模式
    "i_very_like": (r"i\s+very\s+like", "I really like"),
    "yesterday_go": (r"i\s+go\s+to.*yesterday", "I went to ... yesterday"),
    "want_eat": (r"i\s+want\s+eat", "I would like to eat"),
    
    # 新增
    "how_to_say": (r"how\s+to\s+say", "How do you say"),
    "i_think_not": (r"i\s+think\s+not", "I don't think so"),
    "very_much_thank": (r"very\s+much\s+thank", "Thank you very much"),
    "i_have_eaten": (r"i\s+have\s+eat", "I have eaten / I ate"),
    "people_is": (r"people\s+is", "people are"),
    "many_money": (r"many\s+money", "a lot of money"),
    "according_to_me": (r"according\s+to\s+me", "in my opinion"),
    "no_why": (r"no\s+why", "no reason / just because"),
    "give_you": (r"give\s+you\s+color\s+see", "teach you a lesson"),
    # ... 更多
}
```

增强 `detect()` 返回值：
```python
def detect(self, user_input: str) -> dict:
    return {
        "has_translation_tone": bool,
        "pattern": str,            # 匹配到的模式名
        "original": str,           # 用户原文片段
        "suggestion": str,         # 自然表达建议
        "key_words": List[str],    # 可翻译的重点词汇
        "detail": str,             # 问题说明（中文）
    }
```

#### 5.2 修改 `api/ws_handler.py`

在 `_process_turn()` 中，evaluation 消息增加翻译详情：

```python
await ws.send_json({
    "type": "evaluation",
    # ... 现有字段
    "translationIssues": translation_result if translation_result["has_translation_tone"] else None,
})
```

#### 5.3 修改前端

- `frontend/src/components/chat/ChatBubble.tsx` — 金色虚线下划线 + 点击弹出翻译卡片
- 翻译卡片 → "加入单词本"按钮 → `POST /api/vocab/add`

---

## 六、🖼 沉浸场景背景

### 前端期望

- 对话背景根据场景动态变化（咖啡闲聊=咖啡店色、开会=会议室色）
- 场景介绍页有 CSS 插图 + 氛围音（可选）

### 后端改动

#### 6.1 扩展场景 YAML

在每个 `scenes/*.yaml` 中新增字段：

```yaml
scene_id: "work_meeting"
name: "Work Meeting"
# ... 现有字段 ...

# 新增：视觉主题
theme:
  background_gradient: "linear-gradient(135deg, #1a1a2e, #16213e)"
  accent_color: "#4a9eff"
  text_color: "#e0e8f0"
  particle_color: "#4a9eff"

# 新增：沉浸元素
immersion:
  scene_description_zh: "你在一个现代化的会议室里，同事们正在讨论本周的项目进度..."
  scene_description_en: "You're in a modern meeting room, discussing this week's project progress..."
  background_image: "/assets/scenes/meeting_room_bg.png"  # 可选
  ambient_sound: "/assets/sounds/office_ambient.mp3"       # 可选
  pain_points: ["会议恐惧", "不敢发言", "听不懂问题"]
  difficulty_level: 3
  estimated_minutes: 15
```

#### 6.2 修改 `api/routes/scene.py`

`GET /api/scenes/{scene_id}` 返回时包含 `theme` 和 `immersion` 字段。

#### 6.3 修改 `models/schema.py`

```python
@dataclass
class SceneDefinition:
    # ... 现有字段
    theme: Optional[dict] = None       # 视觉主题
    immersion: Optional[dict] = None   # 沉浸元素
```

#### 6.4 修改前端

- `frontend/src/pages/Practice/PracticePage.tsx` — 根据 `scene.theme.background_gradient` 设置对话背景
- `frontend/src/components/scene/SceneIntroModal.tsx` — 对话前展示沉浸介绍页

---

## 七、WebSocket 消息协议扩展

当前协议只有 5 种服务端消息。改造后新增 3 种：

| 消息类型 | 触发时机 | 关键字段 |
|---------|---------|---------|
| `xp_granted` | 每轮对话后 | xp, newTotal, score(60-100), encouragementCn/En, levelUp, newLevel |
| `achievement_unlocked` | 达成新成就时 | achievements[{id, nameCn, icon}] |
| `coach_reply`（增强） | 教练回复 | metadata 新增 xpGained, score, newWords |

**消息时序（一回合）：**
```
用户发言 → evaluation → xp_granted → (achievement_unlocked?) → coach_reply
```

#### 修改 `frontend/src/types/api.ts`

```typescript
// 新增消息类型
export interface WsXpGranted {
  type: 'xp_granted';
  xp: number;
  newTotal: number;
  levelUp: boolean;
  newLevel: number | null;
  score: number;
  encouragementCn: string;
  encouragementEn: string;
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
}

export interface WsAchievementUnlocked {
  type: 'achievement_unlocked';
  achievements: Array<{ id: string; nameCn: string; icon: string }>;
}

// 扩展
export type WsServerMessage =
  | WsSessionStarted
  | WsCoachReply
  | WsEvaluation
  | WsXpGranted              // 新增
  | WsAchievementUnlocked    // 新增
  | WsError
  | WsSessionEnded;
```

---

## 八、完整文件改动清单

### 新增文件（13 个）

| 文件 | 用途 |
|------|------|
| `adaptive/xp.py` | XP 计算引擎 |
| `adaptive/achievements.py` | 成就系统 |
| `adaptive/scene_matcher.py` | 随机/推荐场景匹配 |
| `adaptive/mistake_book.py` | 按场景错题本 |
| `adaptive/translation_tracker.py` | 翻译追踪增强 |
| `api/routes/xp.py` | XP API |
| `api/routes/achievements.py` | 成就 API |
| `api/routes/mistakes.py` | 错题本 API |
| `models/gamification_schema.py` | XP/成就/错题数据类 |
| `frontend/src/pages/Mistakes/MistakesPage.tsx` | 错题本页面 |
| `frontend/src/pages/Achievements/AchievementsPage.tsx` | 成就页面 |
| `frontend/src/components/feedback/ScoreCard.tsx` | 评分卡组件 |
| `frontend/src/components/feedback/XpToast.tsx` | XP 弹出提示 |

### 修改文件（18 个）

| 文件 | 改动内容 |
|------|---------|
| `orchestrator.py` | 集成 xp/achievement/mistake_book 模块 |
| `api/ws_handler.py` | 新增 xp_granted/achievement_unlocked 消息，扩展翻译信息 |
| `api/server.py` | 注册 xp/achievements/mistakes 路由 |
| `api/routes/scene.py` | 新增 random/custom 端点，扩展字段 |
| `models/schema.py` | 新增 XpDelta/XpData/MistakeEntry/SceneDefinition 扩展 |
| `agents/memory_agent.py` | 接入错题本写入 |
| `agents/evaluator_agent.py` | 评估输出增加翻译腔详情 |
| `tools/translation_detector.py` | 规则库 3→20+ 条 |
| `adaptive/engine.py` | 集成新模块 |
| `adaptive/session_summary.py` | 总结增加 XP/成就信息 |
| `scenes/*.yaml` (4 个) | 新增 theme/immersion 字段 |
| `frontend/src/types/api.ts` | 新增 WsXpGranted/WsAchievementUnlocked 类型 |
| `frontend/src/types/user.ts` | 新增 XpData/Achievement/MistakeEntry 类型 |
| `frontend/src/stores/usePracticeStore.ts` | 处理新 WebSocket 消息 |
| `frontend/src/pages/Home/HomePage.tsx` | 随机场景入口 |
| `frontend/src/pages/Practice/PracticePage.tsx` | 场景背景/评分卡/XP 显示 |
| `frontend/src/router.tsx` | 新增 /mistakes /achievements 路由 |
| `prompts/coach_prompt.md` | XP/成就信息占位符 |
| `prompts/evaluator_prompt.md` | 翻译腔详细分析要求 |

---

## 九、实施顺序建议

按依赖关系分 4 个阶段：

### 阶段 1：数据层（先跑通数据流）

1. 新增 `models/gamification_schema.py` — 所有新数据类
2. 新增 `adaptive/xp.py` — XP 引擎
3. 新增 `adaptive/achievements.py` — 成就引擎
4. 新增 `adaptive/mistake_book.py` — 错题本
5. 新增 `adaptive/translation_tracker.py` — 翻译追踪
6. 新增 `adaptive/scene_matcher.py` — 场景匹配

### 阶段 2：后端集成（接入编排器）

7. 修改 `orchestrator.py` — 集成所有新模块
8. 修改 `agents/memory_agent.py` — 错题本写入
9. 修改 `agents/evaluator_agent.py` — 增强评估
10. 修改 `tools/translation_detector.py` — 扩展规则库
11. 修改 `adaptive/engine.py` / `adaptive/session_summary.py`
12. 修改 `prompts/coach_prompt.md` / `prompts/evaluator_prompt.md`

### 阶段 3：API 层（暴露接口）

13. 新增 `api/routes/xp.py`
14. 新增 `api/routes/achievements.py`
15. 新增 `api/routes/mistakes.py`
16. 修改 `api/routes/scene.py`
17. 修改 `api/server.py` — 注册路由
18. 修改 `api/ws_handler.py` — WebSocket 消息扩展

### 阶段 4：前端对接（UI 落地）

19. 修改 `frontend/src/types/api.ts`
20. 修改 `frontend/src/types/user.ts`
21. 修改 `frontend/src/stores/usePracticeStore.ts`
22. 新增评分卡/XP提示/错题页面/成就页面组件
23. 修改 HomePage/PracticePage/路由

---

## 十、关键风险 & 注意事项

| 风险 | 说明 | 对策 |
|------|------|------|
| JSON 并发写入 | 多 WebSocket 连接同时写 memory/*.json | 短期加文件锁，中期迁移 SQLite |
| API 不匹配 | 前端调 `/api/user/profile`，后端只有 `/api/user` | 统一定义 |
| 硬编码场景 | 新场景（工作开会、面试等）需要写新 YAML | 先用自由模式（custom）跑通，再逐步固化场景 |
| LLM 调用成本 | 每次对话都调用 LLM 评估+教练 | 缓存常用回复，choice 模式可本地判断 |
| 前端类型同步 | 后端改了 schema 前端要同步更新 | 使用 `frontend/src/types/` 统一维护 |
