# 🍔 English Coach Agent

> AI-powered English speaking coach for beginners, built with AgentScope 2.0

[English](#english) | [中文](#中文)

---

## English

### Overview

An AI-powered English speaking coach that helps beginners practice everyday conversations through interactive role-play scenarios. The system uses a multi-agent architecture with separate agents for coaching, evaluation, and memory management.

### Features

- **Multi-Agent Architecture**: Coach, Evaluator, and Memory agents working together
- **Scene-Based Learning**: Practice real-world scenarios (restaurant ordering, supermarket shopping, etc.)
- **Adaptive Difficulty**: Automatic level adjustment (L1-L4) based on performance
- **Progress Tracking**: Mastery tracking, error analysis, and learning event logging
- **Choice Mode**: L1 learners get A/B/C options; L2+ allows free input

### Project Structure

```
english_coach_agent/
├── app.py                          # Entry point
├── orchestrator.py                 # State machine orchestrator
├── requirements.txt                # Dependencies
├── memory_schema.json              # Memory schema template
├── orchestrator_config.yaml        # Configuration
├── models/
│   └── schema.py                   # Data classes (EvaluationResult, LearningEvent, SceneDefinition)
├── agents/
│   ├── __init__.py
│   ├── coach_agent.py              # Coaching agent (LLM-powered)
│   ├── evaluator_agent.py          # Evaluation agent (LLM-powered)
│   ├── memory_agent.py             # Memory management agent
│   └── model_client.py             # Model client utilities
├── scenes/
│   └── restaurant_l1.yaml          # Scene definition with progression
├── prompts/
│   ├── coach_prompt.md             # Coach agent system prompt
│   └── evaluator_prompt.md         # Evaluator agent system prompt
├── memory/                         # Runtime generated
│   ├── profile.json
│   ├── mastery.json
│   ├── mistake.json
│   └── learning_event.jsonl
└── tools/
    └── translation_detector.py     # Translation tone detection
```

### Quick Start

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up API key**
   
   Edit `agents/coach_agent.py` and `agents/evaluator_agent.py`:
   ```python
   XIAOMI_API_KEY = "your-api-key-here"
   XIAOMI_BASE_URL = "https://your-api-endpoint/v1"
   ```

3. **Run**
   ```bash
   python app.py
   ```

### Usage

- **Start**: The coach Tina will greet you with options
- **Choose**: Type A, B, or C to select an answer
- **Free input**: At L2+ level, type your own English response
- **Commands**:
  - `/scene [scene_name]` - Switch scene
  - `/level [L1/L2/L3/L4]` - Change level
  - `/status` - View progress
  - `quit` or `exit` - Exit

### AgentScope 2.0

This project uses [AgentScope 2.0](https://docs.agentscope.io/zh/v2) for agent orchestration.

- `Agent` class with `system_prompt` and `model`
- `OpenAIChatModel` with `OpenAICredential`
- `UserMsg` for message passing
- Async `reply()` method

---

## 中文

### 概述

一款 AI 驱动的英语口语教练，专为零基础成年人设计，通过互动角色扮演场景帮助练习日常对话。系统采用多 Agent 架构，分别负责教学、评估和记忆管理。

### 功能特性

- **多 Agent 架构**：教练、评估官、记忆管理三个 Agent 协同工作
- **场景化学习**：练习真实场景（餐厅点餐、超市购物等）
- **自适应难度**：根据表现自动调整等级（L1-L4）
- **进度追踪**：掌握度追踪、错误分析、学习事件日志
- **选择模式**：L1 学员获得 A/B/C 选项；L2+ 允许自由输入

### 项目结构

```
english_coach_agent/
├── app.py                          # 入口文件
├── orchestrator.py                 # 状态机编排器
├── requirements.txt                # 依赖
├── memory_schema.json              # 记忆 Schema 模板
├── orchestrator_config.yaml        # 配置文件
├── models/
│   └── schema.py                   # 数据类（EvaluationResult, LearningEvent, SceneDefinition）
├── agents/
│   ├── __init__.py
│   ├── coach_agent.py              # 教练 Agent（LLM 驱动）
│   ├── evaluator_agent.py          # 评估 Agent（LLM 驱动）
│   ├── memory_agent.py             # 记忆管理 Agent
│   └── model_client.py             # 模型客户端工具
├── scenes/
│   └── restaurant_l1.yaml          # 场景定义（含进度）
├── prompts/
│   ├── coach_prompt.md             # 教练 System Prompt
│   └── evaluator_prompt.md         # 评估官 System Prompt
├── memory/                         # 运行时生成
│   ├── profile.json
│   ├── mastery.json
│   ├── mistake.json
│   └── learning_event.jsonl
└── tools/
    └── translation_detector.py     # 翻译腔检测
```

### 快速开始

1. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

2. **配置 API Key**
   
   编辑 `agents/coach_agent.py` 和 `agents/evaluator_agent.py`：
   ```python
   XIAOMI_API_KEY = "你的 API Key"
   XIAOMI_BASE_URL = "https://你的 API 地址/v1"
   ```

3. **运行**
   ```bash
   python app.py
   ```

### 使用方法

- **开始**：教练 Tina 会打招呼并给出选项
- **选择**：输入 A、B 或 C 选择答案
- **自由输入**：L2+ 等级可输入自己的英文回答
- **命令**：
  - `/scene [场景名]` - 切换场景
  - `/level [L1/L2/L3/L4]` - 调整等级
  - `/status` - 查看进度
  - `quit` 或 `exit` - 退出

### AgentScope 2.0

本项目使用 [AgentScope 2.0](https://docs.agentscope.io/zh/v2) 进行 Agent 编排。

- `Agent` 类，需传入 `system_prompt` 和 `model`
- `OpenAIChatModel` 配合 `OpenAICredential` 使用
- `UserMsg` 用于消息传递
- 异步 `reply()` 方法

---

## License

MIT
