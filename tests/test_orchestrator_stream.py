"""Tests for Orchestrator.evaluate_and_respond_stream — event sequence and
the "apply eval to context exactly once per turn" invariant (regression
guard: a duplicate `_apply_eval_to_context` call would double-count
`consecutive_fail`)."""

import asyncio
import tempfile

import pytest

from agents.memory_agent import MemoryAgent
from models.schema import EvaluationResult
from orchestrator import Orchestrator
from tools import response_cache


@pytest.fixture(autouse=True)
def _clear_response_cache():
    response_cache.clear()
    yield
    response_cache.clear()


def _make_orchestrator() -> Orchestrator:
    tmp_dir = tempfile.mkdtemp()
    memory = MemoryAgent("Memory", base_path=tmp_dir)
    orch = Orchestrator(coach=None, evaluator=None, memory=memory)
    orch.load_scene("job_interview_l2")  # L2 free-mode scene — no L1 choice fast-path
    return orch


class _FakeCombinedAgent:
    """Stands in for agents.combined_turn_agent.CombinedTurnAgent."""

    def __init__(self, eval_result: EvaluationResult, reply_chunks: list[str]):
        self._eval_result = eval_result
        self._reply_chunks = reply_chunks

    async def areply_stream(self, content: str, state: dict):
        yield ("eval", self._eval_result)
        for chunk in self._reply_chunks:
            yield ("delta", chunk)


def _fail_eval(current_step: str) -> EvaluationResult:
    return EvaluationResult(
        pass_=False,
        mistakes=["grammar"],
        translationese=False,
        improvement_point="try again",
        grammar_score=0.3,
        vocab_score=0.3,
        fluency_score=0.3,
        current_step=current_step,
        scene_complete=False,
    )


async def _drain(orch, user_input):
    events = []
    async for kind, payload in orch.evaluate_and_respond_stream(user_input):
        events.append((kind, payload))
    return events


def test_stream_yields_eval_then_deltas_then_done_for_llm_path():
    orch = _make_orchestrator()
    step = orch.context["current_step"]
    orch._combined_agent = _FakeCombinedAgent(_fail_eval(step), ["Hello ", "there!"])

    # An off-topic answer that neither fast-path nor similarity matcher can
    # confidently grade, forcing the LLM fallback branch.
    events = asyncio.run(_drain(orch, "I like pizza and video games."))

    kinds = [k for k, _ in events]
    assert kinds[0] == "eval"
    assert kinds[-1] == "done"
    assert all(k in ("eval", "delta", "done") for k in kinds)

    done_result = events[-1][1]
    assert done_result.coach_reply == "Hello there!"


def test_consecutive_fail_increments_exactly_once_per_turn():
    """Regression guard: eval must be applied to context exactly once, even
    though the LLM streaming path yields an "eval" event AND a "done" event
    for the same evaluation."""
    orch = _make_orchestrator()
    step = orch.context["current_step"]
    assert orch.context["consecutive_fail"] == 0

    orch._combined_agent = _FakeCombinedAgent(_fail_eval(step), ["Try again."])
    asyncio.run(_drain(orch, "I like pizza and video games."))

    assert orch.context["consecutive_fail"] == 1


def test_evaluate_and_respond_wrapper_returns_final_result_only():
    orch = _make_orchestrator()
    step = orch.context["current_step"]
    orch._combined_agent = _FakeCombinedAgent(_fail_eval(step), ["Try ", "again."])

    result = asyncio.run(orch.evaluate_and_respond("I like pizza and video games."))

    assert result.coach_reply == "Try again."
    assert result.eval_result.pass_ is False
    # Only applied once (not double-incremented via the wrapper's extra loop).
    assert orch.context["consecutive_fail"] == 1
