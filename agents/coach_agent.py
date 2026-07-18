"""DEPRECATED — not wired into the live turn pipeline.

`orchestrator.evaluate_and_respond` uses `agents.combined_turn_agent.CombinedTurnAgent`
(single-call, streaming) for the LLM fallback path. This class is kept only
as a reference / potential rollback path — do not reintroduce it into the
hot path without re-checking the latency impact (it would restore the old
two-sequential-LLM-calls design that this codebase moved away from).
"""

import os

from agentscope.agent import Agent
from agentscope.credential import OpenAICredential
from agentscope.message import UserMsg
from agentscope.model import OpenAIChatModel

from tools.retry import with_retry
from tools.dictionary import batch_lookup
from tools.async_utils import run_async
from tools.llm_config import (
    get_llm_api_key,
    get_llm_base_url,
    get_llm_model,
    get_llm_request_timeout,
    validate_llm_config,
)


def create_model(temperature=0.3):
    validate_llm_config()
    return OpenAIChatModel(
        credential=OpenAICredential(
            api_key=get_llm_api_key(),
            base_url=get_llm_base_url(),
        ),
        model=get_llm_model(),
        parameters=OpenAIChatModel.Parameters(temperature=temperature),
        max_retries=0,
        client_kwargs={"timeout": get_llm_request_timeout()},
    )


class CoachAgent:
    def __init__(self, name: str):
        self.name = name
        self.prompt_template = self._load_prompt()
        self._temperature = 0.3
        self._agent = None

    @property
    def agent(self) -> Agent:
        """Lazy-create the underlying Agent so tests can instantiate without a key."""
        if self._agent is None:
            self._agent = Agent(
                name=self.name,
                system_prompt=self.prompt_template,
                model=create_model(temperature=self._temperature),
            )
        return self._agent

    def _load_prompt(self):
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'prompts', 'coach_prompt.md')
        with open(prompt_path, 'r', encoding='utf-8') as f:
            return f.read()

    def build_prompt(self, state: dict) -> str:
        parts = [
            f"\n【当前等级】{state.get('level', 'L1')}\n",
            f"【场景目标】{state.get('goal', '')}\n",
            f"【当前步骤】{state.get('current_step', '')}\n",
            f"【本轮要求】句型：{state.get('required_patterns', [])}，词汇：{state.get('required_words', [])}\n",
            f"【评估反馈】{state.get('improvement_point', 'No previous feedback.')}\n",
        ]
        # Inject Reflexion failure memories (if available)
        reflexion = state.get("reflexion_context", "")
        if reflexion:
            parts.append(f"{reflexion}\n")
        # Inject paradigm coaching instructions (if available)
        paradigm = state.get("paradigm_instructions", "")
        if paradigm:
            parts.append(f"【教学策略】{paradigm}\n")
        # Inject dictionary info for required words (tool use)
        required_words = state.get("required_words", [])
        if required_words:
            dict_info = batch_lookup(required_words)
            if dict_info:
                parts.append(f"【词汇参考】\n{dict_info}\n")
        return "".join(parts)

    @with_retry(max_retries=3, base_delay=1.0)
    def reply(self, content: str, state: dict = None) -> str:
        if state is None:
            state = {}
        prompt = self.build_prompt(state) + f"\nUser input: {content}"
        msg = UserMsg(name="user", content=prompt)
        reply_msg = run_async(self.agent.reply(msg))
        text = str(reply_msg.content) if not isinstance(reply_msg.content, str) else reply_msg.content
        if 'score' in text.lower():
            text = text.replace('score', 'progress')
        return text
