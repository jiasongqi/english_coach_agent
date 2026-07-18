import json
import logging
import os
import re

from agentscope.agent import Agent
from agentscope.credential import OpenAICredential
from agentscope.message import UserMsg
from agentscope.model import OpenAIChatModel
from models.schema import EvaluationResult, EvalOutput

from tools.retry import with_retry
from tools.async_utils import run_async
from tools.llm_config import (
    get_llm_api_key,
    get_llm_base_url,
    get_llm_model,
    get_llm_request_timeout,
    validate_llm_config,
)

logger = logging.getLogger(__name__)

# DEPRECATED — not wired into the live turn pipeline. See coach_agent.py
# module docstring for details; kept only as a reference / rollback path.


def create_model(temperature=0.1):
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
注意：
- improvement_point 必须用英文给出
- 如果回答为空或全中文，pass=false
- 所有 score 字段必须是 0.0 到 1.0 之间的浮点数
- 只输出JSON，不要输出任何其他文字或 markdown 标记"""


# Conservative fallback when parsing completely fails
_FALLBACK_OUTPUT = EvalOutput(
    pass_=False,
    mistakes=["parse_error"],
    translationese=False,
    improvement_point="Please try again — I couldn't understand that clearly.",
    grammar_score=0.3,
    vocab_score=0.3,
    fluency_score=0.3,
    current_step="",
    scene_complete=False,
    mastery_updates={},
)


def _extract_json(raw: str) -> str:
    """Extract JSON from LLM output, stripping markdown code fences if present."""
    text = raw.strip()
    # Strip ```json ... ``` or ``` ... ``` fences
    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    return text


def _parse_eval(raw: str, current_step: str = "") -> EvalOutput:
    """Parse LLM output into EvalOutput via Pydantic validation."""
    json_str = _extract_json(raw)
    try:
        return EvalOutput.model_validate_json(json_str)
    except Exception:
        pass
    # Fallback: try json.loads then validate
    try:
        data = json.loads(json_str)
        return EvalOutput.model_validate(data)
    except Exception as e:
        logger.warning("Evaluator output validation failed: %s | raw=%s", e, raw[:200])
        return _FALLBACK_OUTPUT.model_copy(update={"current_step": current_step})


class EvaluatorAgent:
    def __init__(self, name: str):
        self.name = name
        self._temperature = 0.1
        self._agent = None

    @property
    def agent(self) -> Agent:
        """Lazy-create the underlying Agent so tests can instantiate without a key."""
        if self._agent is None:
            self._agent = Agent(
                name=self.name,
                system_prompt=EVALUATOR_SYSTEM_PROMPT,
                model=create_model(temperature=self._temperature),
            )
        return self._agent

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
        reply_msg = run_async(self.agent.reply(msg))
        raw = str(reply_msg.content) if not isinstance(reply_msg.content, str) else reply_msg.content

        output = _parse_eval(raw, current_step=state.get("current_step", ""))

        return EvaluationResult(
            pass_=output.pass_,
            mistakes=output.mistakes,
            translationese=output.translationese,
            improvement_point=output.improvement_point,
            grammar_score=output.grammar_score,
            vocab_score=output.vocab_score,
            fluency_score=output.fluency_score,
            current_step=output.current_step or state.get("current_step", ""),
            scene_complete=output.scene_complete,
            mastery_updates=output.mastery_updates,
        )
