import asyncio
import os

from agentscope.agent import Agent
from agentscope.credential import OpenAICredential
from agentscope.message import UserMsg
from agentscope.model import OpenAIChatModel

from tools.retry import with_retry


# Xiaomi API config — prefer environment variables
XIAOMI_API_KEY = os.environ.get("XIAOMI_API_KEY", "你的key")
XIAOMI_BASE_URL = os.environ.get("XIAOMI_BASE_URL", "https://token-plan-cn.xiaomimimo.com/v1")


def create_model(temperature=0.3):
    return OpenAIChatModel(
        credential=OpenAICredential(api_key=XIAOMI_API_KEY, base_url=XIAOMI_BASE_URL),
        model="mimo-v2.5-pro",
        parameters=OpenAIChatModel.Parameters(temperature=temperature),
    )


class CoachAgent:
    def __init__(self, name: str):
        self.name = name
        self.prompt_template = self._load_prompt()
        self.agent = Agent(
            name=name,
            system_prompt=self.prompt_template,
            model=create_model(temperature=0.3),
        )

    def _load_prompt(self):
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'prompts', 'coach_prompt.md')
        with open(prompt_path, 'r', encoding='utf-8') as f:
            return f.read()

    def build_prompt(self, state: dict) -> str:
        return (
            f"\n【当前等级】{state.get('level', 'L1')}\n"
            f"【场景目标】{state.get('goal', '')}\n"
            f"【当前步骤】{state.get('current_step', '')}\n"
            f"【本轮要求】句型：{state.get('required_patterns', [])}，词汇：{state.get('required_words', [])}\n"
            f"【评估反馈】{state.get('improvement_point', 'No previous feedback.')}\n"
        )

    @with_retry(max_retries=3, base_delay=1.0)
    def reply(self, content: str, state: dict = None) -> str:
        if state is None:
            state = {}
        prompt = self.build_prompt(state) + f"\nUser input: {content}"
        msg = UserMsg(name="user", content=prompt)
        reply_msg = asyncio.run(self.agent.reply(msg))
        text = str(reply_msg.content) if not isinstance(reply_msg.content, str) else reply_msg.content
        if 'score' in text.lower():
            text = text.replace('score', 'progress')
        return text
