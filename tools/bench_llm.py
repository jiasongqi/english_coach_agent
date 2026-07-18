"""Benchmark real LLM turn latency (TTFB + total) for the configured provider/model.

Exercises the exact same code path as the live turn pipeline
(`CombinedTurnAgent.areply_stream`), so the numbers reflect production
prompts and the two-part (JSON header + streamed text) wire format —
not a synthetic "hello world" call.

Usage:
    python tools/bench_llm.py                       # current .env config
    python tools/bench_llm.py --model deepseek-v4-flash --runs 5
    python tools/bench_llm.py --base-url https://... --model some-model

Prints per-call TTFB (time to first streamed chunk) and total turn time,
plus p50/min/max across all sample turns. Use this before and after any
model/provider change to make latency decisions on real data instead of
guesses.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: F401,E402  side effect: loads .env before reading env vars below
from agents.combined_turn_agent import CombinedTurnAgent  # noqa: E402

SAMPLE_TURNS = [
    {
        "content": "I'd like a pizza, please.",
        "state": {
            "level": "L1",
            "goal": "Order one food and one drink, and confirm the price",
            "current_step": "order_food",
            "required_patterns": ["I'd like ..."],
            "required_words": ["pizza", "juice", "price"],
        },
    },
    {
        "content": (
            "I have experience in teaching, I worked at a language school "
            "for three years."
        ),
        "state": {
            "level": "L2",
            "goal": "Introduce yourself professionally and answer common interview questions",
            "current_step": "self_introduction",
            "required_patterns": ["I have experience in ..."],
            "required_words": ["experience", "skills"],
        },
    },
]


async def _bench_once(agent: CombinedTurnAgent, turn: dict) -> dict:
    t0 = time.perf_counter()
    ttfb = None
    chunk_count = 0
    async for _kind, _payload in agent.areply_stream(turn["content"], turn["state"]):
        if ttfb is None:
            ttfb = time.perf_counter() - t0
        chunk_count += 1
    total = time.perf_counter() - t0
    return {"ttfb": ttfb if ttfb is not None else total, "total": total, "chunks": chunk_count}


async def run_bench(model_override: str | None, base_url_override: str | None, runs: int) -> None:
    if model_override:
        os.environ["XIAOMI_MODEL"] = model_override
    if base_url_override:
        os.environ["XIAOMI_BASE_URL"] = base_url_override

    print(f"Model:    {os.environ.get('XIAOMI_MODEL', '<default>')}")
    print(f"Base URL: {os.environ.get('XIAOMI_BASE_URL', '<default>')}")
    print(f"Timeout:  {os.environ.get('LLM_REQUEST_TIMEOUT_SECONDS', '8')}s")
    print(f"Runs:     {runs} x {len(SAMPLE_TURNS)} sample turns\n")

    agent = CombinedTurnAgent()
    results = []
    for i in range(runs):
        for j, turn in enumerate(SAMPLE_TURNS):
            try:
                r = await _bench_once(agent, turn)
            except Exception as e:
                print(f"  run {i + 1} turn {j + 1}: ERROR — {type(e).__name__}: {e}")
                continue
            results.append(r)
            print(
                f"  run {i + 1} turn {j + 1}: "
                f"ttfb={r['ttfb'] * 1000:6.0f}ms  "
                f"total={r['total'] * 1000:6.0f}ms  "
                f"chunks={r['chunks']}"
            )

    if not results:
        print("\nNo successful calls — check XIAOMI_API_KEY / XIAOMI_BASE_URL / network.")
        return

    ttfbs = [r["ttfb"] for r in results]
    totals = [r["total"] for r in results]
    print("\n--- Summary ---")
    print(
        f"TTFB   p50={statistics.median(ttfbs) * 1000:.0f}ms  "
        f"min={min(ttfbs) * 1000:.0f}ms  max={max(ttfbs) * 1000:.0f}ms"
    )
    print(
        f"Total  p50={statistics.median(totals) * 1000:.0f}ms  "
        f"min={min(totals) * 1000:.0f}ms  max={max(totals) * 1000:.0f}ms"
    )
    print(
        "\nDecision guide: if TTFB p50 is already well under ~1s, streaming "
        "the coach_reply to the client (see docs on the streaming turn "
        "protocol) is enough to feel instant even though Total is higher. "
        "If TTFB itself is consistently >1-2s regardless of prompt size, "
        "the bottleneck is the provider/model, not this codebase's call "
        "chain — that's a signal to try a faster model/provider."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=None, help="Override XIAOMI_MODEL for this run")
    parser.add_argument("--base-url", default=None, help="Override XIAOMI_BASE_URL for this run")
    parser.add_argument("--runs", type=int, default=3, help="Repetitions per sample turn")
    args = parser.parse_args()
    asyncio.run(run_bench(args.model, args.base_url, args.runs))


if __name__ == "__main__":
    main()
