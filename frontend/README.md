# English Coach Tina — H5 Frontend

AI 英语口语教练的移动端 H5 前端，基于 React + TypeScript + Vite 构建。支持 Mock 模式独立开发，无需后端即可运行完整练习流程。

## 快速开始

```bash
cd frontend
npm install
```

### 启动开发服务器

**Mock 模式**（推荐日常开发，无需后端）：

```bash
npm run dev:mock
```

**连接真实后端**：

```bash
# 先确保后端 API 服务已启动在 localhost:8000
npm run dev
```

启动后访问 `http://localhost:3000`。

### 生产构建

```bash
npm run build        # TypeScript 检查 + Vite 构建
npm run preview      # 预览构建产物
```

## 项目结构

```
src/
├── types/          # TypeScript 类型定义（与后端 schema 对齐）
├── pages/          # 4 个页面组件
│   ├── Home/       #   场景选择 + 连续学习天数
│   ├── Practice/   #   对话练习主界面（核心）
│   ├── Progress/   #   学习数据看板
│   └── Settings/   #   TTS 开关、语速、等级显示
├── components/     # 可复用组件
│   ├── layout/     #   AppShell 布局 + BottomNav 底部导航
│   ├── chat/       #   ChatWindow、ChatBubble、TypingIndicator
│   ├── input/      #   ChoicePanel (A/B/C)、TextInput、InputArea
│   ├── scene/      #   SceneCard、SceneProgressBar
│   ├── progress/   #   StreakBadge、MasteryRing、VocabList
│   ├── feedback/   #   SceneCompleteCard、ImprovementTip
│   └── shared/     #   TTSButton、LoadingSpinner
├── stores/         # Zustand 状态管理
│   ├── useUserStore.ts      # 用户画像、等级
│   ├── useSceneStore.ts     # 场景列表
│   ├── usePracticeStore.ts  # 对话会话（WebSocket 通信）
│   └── useSettingsStore.ts  # TTS 设置（持久化）
├── services/       # API 和网络层
│   ├── apiClient.ts    # fetch 封装
│   ├── sceneApi.ts     # 场景 REST 接口
│   ├── userApi.ts      # 用户接口
│   ├── wsClient.ts     # WebSocket 管理器（自动 Mock 切换）
│   └── ttsService.ts   # 浏览器语音合成
├── mocks/          # Mock 层
│   ├── data/           # 场景/用户/进度 mock 数据
│   ├── handlers/       # MSW REST 拦截处理器
│   ├── mockWsServer.ts # Mock WebSocket（模拟后端对话 pipeline）
│   └── browser.ts      # MSW setupWorker
├── hooks/          # 自定义 Hooks (useTTS, useAutoScroll)
├── styles/         # 全局样式 + CSS Variables 设计令牌
└── utils/          # 常量、格式化工具
```

## 环境变量

在 `.env` 或 `.env.development` 中配置：

| 变量 | 说明 | 默认值 |
|---|---|---|
| `VITE_API_BASE_URL` | 后端 API 地址 | `http://localhost:8000` |
| `VITE_WS_URL` | 后端 WebSocket 地址 | `ws://localhost:8000` |
| `VITE_USE_MOCK` | 是否启用 Mock 模式 | `true` (development) |

## Mock 模式说明

Mock 模式通过 MSW 拦截 REST 请求，通过自定义 `MockWebSocket` 模拟 WebSocket 对话。无需启动后端 Python 服务即可体验完整练习流程：

1. 首页展示 3 个场景卡片（Fast Food Ordering / Self Introduction / Supermarket Shopping）
2. 点击场景进入练习页，Coach Tina 发送带 A/B/C 选项的开场白
3. 选 A（正确答案）→ 收到正面反馈 + 步骤推进 + 下一轮对话
4. 选 B/C（错误选项）→ 收到鼓励重试 + 提示
5. 完成全部步骤 → 弹出场景完成庆祝卡片
6. Coach 消息自动播放 TTS 语音朗读

## WebSocket 协议

前端通过 WebSocket 与后端实时通信。后端需要实现以下协议：

**客户端 → 服务端**：

```typescript
{ type: "start", sceneId: string }           // 开始练习
{ type: "user_input", text: string }         // 自由文本输入
{ type: "user_choice", choice: "A"|"B"|"C", text: string }  // 选择题
{ type: "end" }                              // 结束练习
```

**服务端 → 客户端**：

```typescript
{ type: "session_started", sessionId: string, mode: "choice"|"free" }
{ type: "coach_reply", text: string, choices: ChoiceOption[]|null,
  metadata: { currentStep, sceneComplete, improvementPoint, consecutiveFail } }
{ type: "evaluation", pass: boolean, mistakes: MistakeTag[],
  grammarScore, vocabScore, fluencyScore, masteryUpdates }
{ type: "error", code: string, message: string }
{ type: "session_ended", reason: string }
```

完整类型定义见 `src/types/api.ts`。

## 后端对接

当后端 FastAPI/Flask HTTP 服务就绪后：

1. 确保后端监听 `localhost:8000`（或修改 `VITE_API_BASE_URL`）
2. 实现 REST 端点：`GET /api/scenes`、`GET /api/scenes/:id`、`GET /api/user/profile`、`GET /api/progress`
3. 实现 WebSocket 端点：`/ws/practice`，遵循上述协议
4. 将 `VITE_USE_MOCK` 设为 `false` 或清空
5. `npm run dev` 启动连接真实后端

## 技术栈

- **React 19** + **TypeScript 6** + **Vite 8**
- **react-router-dom 7** — 路由
- **Zustand 5** — 轻量状态管理
- **MSW 2** — API Mock（REST 拦截）
- **CSS Modules** — 组件级样式隔离
- **vite-plugin-pwa** — PWA 支持（离线缓存、安装提示）
