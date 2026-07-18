"""Tiny in-process LRU cache for repeated LLM turn results.

Many learners converge on the same well-formed answer for a given
scene+step (e.g. "I'd like a pizza, please."), so caching the LLM
fallback result by ``(scene_id, step, normalized_input)`` lets repeat
inputs skip the network call entirely — zero latency, zero cost.

Deliberately simple (single-process `OrderedDict`, no TTL/eviction
policy beyond size) since this only needs to help within one running
server process; it is not meant to be a durable/shared cache.
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Optional, Tuple

from models.schema import EvaluationResult

_MAX_ENTRIES = 500

_cache: "OrderedDict[str, Tuple[EvaluationResult, str]]" = OrderedDict()


def _key(scene_id: str, step: str, normalized_input: str) -> str:
    return f"{scene_id}\x1f{step}\x1f{normalized_input}"


def get(scene_id: str, step: str, normalized_input: str) -> Optional[Tuple[EvaluationResult, str]]:
    key = _key(scene_id, step, normalized_input)
    entry = _cache.get(key)
    if entry is None:
        return None
    _cache.move_to_end(key)
    return entry


def put(
    scene_id: str,
    step: str,
    normalized_input: str,
    eval_result: EvaluationResult,
    coach_reply: str,
) -> None:
    key = _key(scene_id, step, normalized_input)
    _cache[key] = (eval_result, coach_reply)
    _cache.move_to_end(key)
    while len(_cache) > _MAX_ENTRIES:
        _cache.popitem(last=False)


def clear() -> None:
    _cache.clear()


def size() -> int:
    return len(_cache)
