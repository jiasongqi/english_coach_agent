# 🍔 English Coach Agent

> AI 驱动的英语口语教练，专为零基础成年人设计

[English](README.md) | [中文](#中文)

---

## 概述

一款 AI 驱动的英语口语教练，专为零基础成年人设计，通过互动角色扮演场景帮助练习日常对话。系统采用多 Agent 架构，分别负责教学、评估和记忆管理，并配备自适应学习引擎（SM-2 间隔复习 + 知识图谱）。

## 功能特性

- **多 Agent 架构**：教练、评估官、记忆管理三个 Agent 协同工作
- **自适应学习引擎**：SM-2 + ML 混合间隔复习，知识图谱驱动推荐
- **场景化学习**：练习真实场景（餐厅点餐、咖啡店、超市购物、自我介绍）
- **自适应难度**：根据表现自动调整等级（L1-L4）
- **进度追踪**：掌握度追踪、错误分析、学习事件日志
- **选择模式**：L1 学员获得 A/B/C 选项；L2+ 允许自由输入
- **H5 前端**：React + TypeScript PWA，对话式 UI、场景卡片、进度仪表盘
- **API 服务**：FastAPI + WebSocket 实时前后端通信
- **双入口**：CLI 快速测试，H5 Web 应用面向终端用户

## 自适应闭环

```
Observe → Evaluate → Adapt → Practice → Re-evaluate
```

1. **Observe**：接收评估结果
2. **Evaluate**：更新 mastery 掌握度
3. **Adapt**：升降级决策 + SM-2 调度 + ML 调节
4. **Practice**：知识图谱驱动推荐下一练习
5. **Re-evaluate**：进入下一轮

## 项目结构

```
english_coach_agent/
├── app.py                          # CLI 入口文件
├── orchestrator.py                 # 状态机编排器
├── requirements.txt                # 依赖
├── memory_schema.json              # 记忆 Schema 模板
├── orchestrator_config.yaml        # 配置文件
├── models/
│   └── schema.py                   # 数据类
├── agents/
│   ├── __init__.py
│   ├── coach_agent.py              # 教练 Agent（LLM 驱动）
│   ├── evaluator_agent.py          # 评估 Agent（LLM 驱动）
│   └── memory_agent.py             # 记忆管理 Agent
├── adaptive/                       # 自适应学习引擎
│   ├── engine.py                   # AdaptiveEngine 门面
│   ├── scheduler.py                # SM-2 + ML 混合调度器
│   ├── knowledge_graph.py          # 知识图谱（vocab ↔ pattern ↔ scene）
│   ├── recommender.py              # 规则推荐引擎
│   ├── policy.py                   # LearningPolicy 配置
│   └── ef_adjuster.py              # ML 调节器
├── api/                            # FastAPI 后端
│   ├── server.py                   # API 服务入口
│   ├── ws_handler.py               # WebSocket /ws/practice
│   └── routes/
│       ├── scene.py                # GET /api/scenes
│       ├── progress.py             # GET /api/progress
│       └── user.py                 # GET /api/user
├── scenes/
│   ├── restaurant_l1.yaml          # 餐厅点餐
│   ├── self_introduction_l1.yaml   # 自我介绍
│   ├── supermarket_shopping_l1.yaml # 超市购物
│   └── coffee_shop_l1.yaml         # 咖啡店点单
├── prompts/
│   ├── coach_prompt.md             # 教练 System Prompt
│   └── evaluator_prompt.md         # 评估官 System Prompt
├── memory/                         # 运行时生成
│   ├── profile.json
│   ├── mastery.json
│   ├── mistake.json
│   └── learning_event.jsonl
├── tools/
│   └── translation_detector.py     # 翻译腔检测
└── frontend/                       # React H5 前端
    └── src/
        ├── pages/                  # 首页、练习、进度、设置
        ├── components/             # 对话、场景、反馈、进度组件
        ├── stores/                 # Zustand 状态管理
        ├── services/               # API、WebSocket、TTS 客户端
        └── types/                  # TypeScript 类型定义
```

## 快速开始

### 方式一：CLI 模式

#### 1. 安装依赖

```bash
pip install -r requirements.txt
```

#### 2. 配置 API Key

编辑 `agents/coach_agent.py` 和 `agents/evaluator_agent.py`：

```python
XIAOMI_API_KEY = "你的 API Key"
XIAOMI_BASE_URL = "https://你的 API 地址/v1"
```

#### 3. 运行

```bash
python app.py
```

### 方式二：Web 模式（H5 前端 + API 服务）

#### 1. 启动 API 服务

```bash
python -m api.server              # 默认 :8000
```

#### 2. 启动前端开发服务器

```bash
cd frontend
npm install
VITE_USE_MOCK=false VITE_WS_URL=ws://localhost:8000 npm run dev
```

#### 3. 打开浏览器

访问 http://localhost:5173

## 使用方法

- **开始**：教练 Tina 会打招呼并给出选项
- **选择**：输入 A、B 或 C 选择答案
- **自由输入**：L2+ 等级可输入自己的英文回答
- **命令**：
  - `/scene [场景名]` - 切换场景
  - `/level [L1/L2/L3/L4]` - 调整等级
  - `/status` - 查看进度
  - `quit` 或 `exit` - 退出

## 场景示例

### 餐厅点餐 (restaurant_l1)

```
Tina: Hello! Can I help you? 🍔
A. I'd like a pizza, please.
B. I want pizza.
C. I'd like a hamburger.

You: A

Tina: Great job! Anything to drink? ✨
```

## 等级系统

| 等级 | 描述 | 句子长度 | 模式 |
|------|------|----------|------|
| L1 | 零基础 | ≤5 词 | 选择题 |
| L2 | 入门 | ≤8 词 | 自由输入 |
| L3 | 进阶 | 不限 | 自由输入 |
| L4 | 高级 | 不限 | 自由输入 |

## 自适应引擎模块

| 模块 | 功能 |
|------|------|
| `engine.py` | AdaptiveEngine 门面，5 步闭环 |
| `scheduler.py` | SM-2 + ML 混合间隔复习调度 |
| `knowledge_graph.py` | 知识图谱（vocab ↔ pattern ↔ scene） |
| `recommender.py` | 规则推荐引擎 |
| `policy.py` | LearningPolicy 配置化阈值 |
| `ef_adjuster.py` | 线性回归 ML 调节 easiness factor |

## AgentScope 2.0

本项目使用 [AgentScope 2.0](https://docs.agentscope.io/zh/v2) 进行 Agent 编排。

## License

MIT
