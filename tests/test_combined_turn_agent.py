"""Tests for CombinedTurnAgent's streaming header/text split (no network)."""

import asyncio

from agentscope.message import TextBlock
from agentscope.model import ChatResponse

from agents.combined_turn_agent import CombinedTurnAgent

HEADER = (
    '{"pass": true, "mistakes": [], "translationese": false, '
    '"improvement_point": "", "grammar_score": 0.8, "vocab_score": 0.8, '
    '"fluency_score": 0.8, "current_step": "step2", "scene_complete": false, '
    '"mastery_updates": {}}'
)


class _FakeStream:
    def __init__(self, chunks):
        self._chunks = chunks

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for c in self._chunks:
            yield c


class _FakeModel:
    def __init__(self, chunks):
        self._chunks = chunks

    async def __call__(self, messages=None, **kwargs):
        return _FakeStream(self._chunks)


def _chunk(text: str) -> ChatResponse:
    return ChatResponse(content=[TextBlock(text=text)], is_last=False)


def _agent_with_chunks(chunks) -> CombinedTurnAgent:
    agent = CombinedTurnAgent()
    agent._model = _FakeModel(chunks)
    return agent


async def _collect_stream(agent, content, state):
    events = []
    async for kind, payload in agent.areply_stream(content, state):
        events.append((kind, payload))
    return events


def test_areply_stream_splits_header_and_text_across_chunks():
    chunks = [
        _chunk(HEADER[:20]),
        _chunk(HEADER[20:] + "\n"),
        _chunk("Great job! "),
        _chunk("Let's continue."),
    ]
    agent = _agent_with_chunks(chunks)

    events = asyncio.run(_collect_stream(agent, "hello", {"current_step": "step1"}))

    kinds = [k for k, _ in events]
    assert kinds[0] == "eval"
    assert all(k == "delta" for k in kinds[1:])

    eval_result = events[0][1]
    assert eval_result.pass_ is True
    assert eval_result.current_step == "step2"

    text = "".join(p for k, p in events if k == "delta")
    assert text == "Great job! Let's continue."


def test_areply_consumes_stream_and_returns_full_reply():
    chunks = [_chunk(HEADER + "\n"), _chunk("Nice work!")]
    agent = _agent_with_chunks(chunks)

    eval_result, coach_reply = asyncio.run(agent.areply("hello", {"current_step": "step1"}))

    assert eval_result.pass_ is True
    assert coach_reply == "Nice work!"


def test_areply_stream_falls_back_when_no_header_newline():
    """Model ignores the two-part format and returns the old single-JSON blob."""
    legacy = (
        '{"pass": false, "mistakes": ["grammar"], "translationese": false, '
        '"improvement_point": "try again", "grammar_score": 0.3, "vocab_score": 0.3, '
        '"fluency_score": 0.3, "current_step": "step1", "scene_complete": false, '
        '"mastery_updates": {}, "coach_reply": "Try again please."}'
    )
    agent = _agent_with_chunks([_chunk(legacy)])

    events = asyncio.run(_collect_stream(agent, "hello", {"current_step": "step1"}))

    assert events[0][0] == "eval"
    assert events[0][1].pass_ is False
    assert events[0][1].improvement_point == "try again"
    delta_text = "".join(p for k, p in events if k == "delta")
    assert delta_text == "Try again please."


def test_areply_stream_enforces_wall_clock_deadline(monkeypatch):
    import agents.combined_turn_agent as combined_turn_agent

    monkeypatch.setattr(combined_turn_agent, "get_llm_turn_timeout", lambda: 0.05)

    class _SlowStream:
        def __aiter__(self):
            return self._gen()

        async def _gen(self):
            yield _chunk(HEADER[:10])
            await asyncio.sleep(1)
            yield _chunk(HEADER[10:] + "\n")

    class _SlowModel:
        async def __call__(self, messages=None, **kwargs):
            return _SlowStream()

    agent = CombinedTurnAgent()
    agent._model = _SlowModel()

    try:
        asyncio.run(_collect_stream(agent, "hello", {"current_step": "step1"}))
        raised = False
    except TimeoutError:
        raised = True
    assert raised
