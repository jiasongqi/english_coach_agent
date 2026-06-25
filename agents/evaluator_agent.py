import asyncio
import json
import os

from agentscope.agent import Agent
from agentscope.credential import OpenAICredential
from agentscope.message import UserMsg
from agentscope.model import OpenAIChatModel
from models.schema import EvaluationResult

from tools.retry import with_retry


# Xiaomi API config — prefer environment variables
XIAOMI_API_KEY = os.environ.get("XIAOMI_API_KEY", "你的key")
XIAOMI_BASE_URL = os.environ.get("XIAOMI_BASE_URL", "https://token-plan-cn.xiaomimimo.com/v1")

EVALUATOR_SYSTEM_PROMPT = """你是一位严格的英语评估官，只负责分析学习者的回答，不进行任何教学或鼓励。
你必须输出一个JSON格式的评估结果，不要多输出任何文字。
输出JSON结构：
{
  "pass": true/false,
  "mistakes": ["标签"],
  "translationese": true/false,
  "improvement_point": "一句具体的改进建议（英文）",
  "grammar_score": 0.0-1.0,
  "vocab_score": 0.0-1.0,
  "fluency_score": 0.0-1.0,
  "current_step": "当前步骤id",
  "scene_complete": true/false,
  "mastery_updates": {"patterns": {}, "vocabulary": {}}
}
注意：improvement_point 必须用英文给出。如果回答为空或全中文，pass=false。"""


class EvaluatorAgent:
    def __init__(self, name: str):
        self.name = name
        self.agent = Agent(
            name=name,
            system_prompt=EVALUATOR_SYSTEM_PROMPT,
            model=OpenAIChatModel(
                credential=OpenAICredential(api_key=XIAOMI_API_KEY, base_url=XIAOMI_BASE_URL),
                model="mimo-v2.5-pro",
                parameters=OpenAIChatModel.Parameters(temperature=0.1),
            ),
        )

    @with_retry(max_retries=3, base_delay=1.0)
    def reply(self, content: str, state: dict = None) -> EvaluationResult:
        if state is None:
            state = {}
        prompt = (
            f"当前等级：{state.get('level', 'L1')}\n"
            f"场景目标：{state.get('goal', '')}\n"
            f"当前步骤：{state.get('current_step', '')}\n"
            f"目标句型：{state.get('required_patterns', [])}\n"
            f"目标词汇：{state.get('required_words', [])}\n"
            f"学生回答：{content}\n"
            f"对话历史：{state.get('dialogue_history', '')}\n"
        )
        msg = UserMsg(name="user", content=prompt)
        reply_msg = asyncio.run(self.agent.reply(msg))
        raw = str(reply_msg.content) if not isinstance(reply_msg.content, str) else reply_msg.content

        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, ValueError, KeyError):
            data = {
                "pass": True, "mistakes": [], "translationese": False,
                "improvement_point": "Good try!", "grammar_score": 0.8,
                "vocab_score": 0.8, "fluency_score": 0.8,
                "current_step": state.get('current_step', ''),
                "scene_complete": False, "mastery_updates": {}
            }

        return EvaluationResult(
            pass_=data.get('pass', True),
            mistakes=data.get('mistakes', []),
            translationese=data.get('translationese', False),
            improvement_point=data.get('improvement_point', 'Good try!'),
            grammar_score=data.get('grammar_score', 0.8),
            vocab_score=data.get('vocab_score', 0.8),
            fluency_score=data.get('fluency_score', 0.8),
            current_step=data.get('current_step', state.get('current_step', '')),
            scene_complete=data.get('scene_complete', False),
            mastery_updates=data.get('mastery_updates', {})
        )
