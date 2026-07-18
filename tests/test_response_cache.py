"""Tests for the in-process LLM turn-result cache."""

import pytest

from models.schema import EvaluationResult
from tools import response_cache


@pytest.fixture(autouse=True)
def _clear_cache():
    response_cache.clear()
    yield
    response_cache.clear()


def _eval(pass_=True):
    return EvaluationResult(
        pass_=pass_,
        mistakes=[],
        translationese=False,
        improvement_point="",
        grammar_score=0.8,
        vocab_score=0.8,
        fluency_score=0.8,
        current_step="step1",
        scene_complete=False,
    )


def test_cache_miss_returns_none():
    assert response_cache.get("scene_a", "step1", "hello") is None


def test_cache_put_then_get_hits():
    eval_result = _eval()
    response_cache.put("scene_a", "step1", "hello there", eval_result, "Nice!")
    hit = response_cache.get("scene_a", "step1", "hello there")
    assert hit is not None
    cached_eval, cached_reply = hit
    assert cached_eval.pass_ is True
    assert cached_reply == "Nice!"


def test_cache_key_is_scoped_by_scene_and_step():
    response_cache.put("scene_a", "step1", "hello", _eval(), "A reply")
    assert response_cache.get("scene_b", "step1", "hello") is None
    assert response_cache.get("scene_a", "step2", "hello") is None


def test_cache_evicts_oldest_when_over_capacity(monkeypatch):
    monkeypatch.setattr(response_cache, "_MAX_ENTRIES", 3)
    for i in range(5):
        response_cache.put("scene_a", "step1", f"input_{i}", _eval(), f"reply_{i}")
    assert response_cache.size() == 3
    # Oldest entries (input_0, input_1) should have been evicted.
    assert response_cache.get("scene_a", "step1", "input_0") is None
    assert response_cache.get("scene_a", "step1", "input_4") is not None
