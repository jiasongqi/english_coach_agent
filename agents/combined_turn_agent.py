"""Single LLM call for evaluation + coach reply — now natively async and
streamed so callers can start showing `coach_reply` text before the whole
completion has arrived.

Wire format from the model: one line of compact JSON (the evaluation
fields), a newline, then the plain-text coach reply. This lets us parse the
evaluation as soon as the first line closes and stream everything after
that straight to the client.
"""

import asyncio
import json
import logging
import re
import time
from typing import AsyncIterator, Tuple

from agentscope.credential import OpenAICredential
from agentscope.message import SystemMsg, UserMsg
from agentscope.model import OpenAIChatModel
from models.schema import EvalOutput, EvaluationResult, TurnCombinedOutput

from tools.llm_config import (
    get_llm_api_key,
    get_llm_base_url,
    get_llm_model,
    get_llm_request_timeout,
    get_llm_turn_timeout,
    validate_llm_config,
)
from tools.retry import with_retry_async

logger = logging.getLogger(__name__)

COMBINED_SYSTEM_PROMPT = """You are an English coach AND evaluator for beginners.
Analyze the learner's answer and respond in EXACTLY two parts, in this order, \
separated by a single newline character:

Part 1 — one line of compact JSON (no markdown fences) with the evaluation:
{"pass": true/false, "mistakes": ["tag"], "translationese": false, "improvement_point": "short English tip if failed, else empty string", "grammar_score": 0.0-1.0, "vocab_score": 0.0-1.0, "fluency_score": 0.0-1.0, "current_step": "step id", "scene_complete": false, "mastery_updates": {"patterns": {}, "vocabulary": {}}}

Part 2 — the coach's next line as plain natural spoken English (1-3 sentences, \
friendly). NOT JSON, NOT wrapped in quotes or markdown.

Rules:
- Part 1 MUST be valid JSON on a single line with no trailing text on that line.
- Part 2 MUST start on the next line.
- Do not output anything besides these two parts."""


def create_model(temperature: float = 0.3) -> OpenAIChatModel:
    validate_llm_config()
    return OpenAIChatModel(
        credential=OpenAICredential(
            api_key=get_llm_api_key(),
            base_url=get_llm_base_url(),
        ),
        model=get_llm_model(),
        parameters=OpenAIChatModel.Parameters(temperature=temperature),
        stream=True,
        # Retries are owned by tools.retry.with_retry_async at the call
        # site — disable the model's own retry loop to avoid stacking
        # delays (agentscope default is 3 retries x 1s on top of ours).
        max_retries=0,
        client_kwargs={"timeout": get_llm_request_timeout()},
    )


def _extract_json(raw: str) -> str:
    text = raw.strip()
    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    return text


def _build_prompt(state: dict, content: str) -> str:
    return (
        f"Level: {state.get('level', 'L1')}\n"
        f"Goal: {state.get('goal', '')}\n"
        f"Current step: {state.get('current_step', '')}\n"
        f"Target patterns: {state.get('required_patterns', [])}\n"
        f"Target words: {state.get('required_words', [])}\n"
        f"Learner said: {content}\n"
    )


def _to_eval_result(output: EvalOutput, state: dict) -> EvaluationResult:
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


def _fallback_eval_result(state: dict) -> EvaluationResult:
    return _to_eval_result(
        EvalOutput(
            pass_=False,
            mistakes=["parse_error"],
            improvement_point="Please try again.",
            current_step=state.get("current_step", ""),
        ),
        state,
    )


def _parse_eval_header(head: str, state: dict) -> EvaluationResult | None:
    """Parse the first line of the response as the evaluation JSON header."""
    try:
        return _to_eval_result(EvalOutput.model_validate_json(_extract_json(head)), state)
    except Exception:
        try:
            return _to_eval_result(EvalOutput.model_validate(json.loads(_extract_json(head))), state)
        except Exception:
            return None


def _parse_legacy_combined(raw: str, state: dict) -> Tuple[EvaluationResult, str]:
    """Back-compat: model ignored the two-part format and returned one JSON
    blob with `coach_reply` inside (the old wire format). Also used as the
    last-resort fallback when nothing parses."""
    try:
        output = TurnCombinedOutput.model_validate_json(_extract_json(raw))
    except Exception:
        try:
            output = TurnCombinedOutput.model_validate(json.loads(_extract_json(raw)))
        except Exception as e:
            logger.warning("Combined turn parse failed: %s | raw=%s", e, raw[:200])
            return _fallback_eval_result(state), "Let's try that once more — take your time!"
    return _to_eval_result(output, state), output.coach_reply


class CombinedTurnAgent:
    """Stateless per-turn coach+evaluator, called directly against the
    model (no `Agent` wrapper needed — each turn is a fresh, self-contained
    prompt built from `state`, there's no cross-turn agent memory to keep)."""

    def __init__(self, name: str = "TurnAgent"):
        self.name = name
        self._model = None

    @property
    def model(self) -> OpenAIChatModel:
        if self._model is None:
            self._model = create_model(temperature=0.3)
        return self._model

    async def areply_stream(
        self, content: str, state: dict
    ) -> AsyncIterator[Tuple[str, object]]:
        """Yields ("eval", EvaluationResult) exactly once, as soon as the
        JSON header line is complete, followed by ("delta", text) chunks
        for the coach reply as they stream in from the model."""
        messages = [
            SystemMsg(name="system", content=COMBINED_SYSTEM_PROMPT),
            UserMsg(name="user", content=_build_prompt(state, content)),
        ]
        stream = await self.model(messages=messages)
        stream_iter = stream.__aiter__()

        buffer = ""
        header_done = False
        full_text_parts: list[str] = []

        # httpx's `timeout` only bounds each individual read, not the total
        # duration of a streamed response (a provider that keeps dribbling
        # tokens can run well past it) — enforce a hard wall-clock deadline
        # for the whole turn here instead. See tools/bench_llm.py to check
        # what real latency looks like before tuning LLM_TURN_TIMEOUT_SECONDS.
        deadline = time.monotonic() + get_llm_turn_timeout()

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    f"LLM turn exceeded {get_llm_turn_timeout():.0f}s wall-clock deadline"
                )
            try:
                chunk = await asyncio.wait_for(stream_iter.__anext__(), timeout=remaining)
            except StopAsyncIteration:
                break

            for block in chunk.content:
                text = getattr(block, "text", None)
                if not text:
                    continue
                full_text_parts.append(text)
                if header_done:
                    yield ("delta", text)
                    continue
                buffer += text
                if "\n" in buffer:
                    head, _, rest = buffer.partition("\n")
                    eval_result = _parse_eval_header(head, state)
                    if eval_result is not None:
                        header_done = True
                        yield ("eval", eval_result)
                        if rest:
                            yield ("delta", rest)
                    # else: keep buffering — the model may still be
                    # mid-JSON and just happened to emit a newline inside it.

        if not header_done:
            raw = "".join(full_text_parts)
            eval_result, coach_reply = _parse_legacy_combined(raw, state)
            yield ("eval", eval_result)
            if coach_reply:
                yield ("delta", coach_reply)

    @with_retry_async(max_retries=2, base_delay=0.5)
    async def areply(self, content: str, state: dict) -> tuple[EvaluationResult, str]:
        """Non-streaming convenience wrapper — consumes the stream fully
        and returns the aggregated result (used by the CLI and any caller
        that doesn't need incremental delivery)."""
        eval_result: EvaluationResult | None = None
        reply_parts: list[str] = []
        async for kind, payload in self.areply_stream(content, state):
            if kind == "eval":
                eval_result = payload
            else:
                reply_parts.append(payload)

        coach_reply = "".join(reply_parts).strip() or "Let's keep practicing!"
        if eval_result is None:
            eval_result = _fallback_eval_result(state)
        return eval_result, coach_reply
