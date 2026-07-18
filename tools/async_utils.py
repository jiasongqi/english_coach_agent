"""Async utilities — safely run async code from sync context.

Handles the asyncio.run() nesting problem: when called from inside
an existing event loop (e.g., FastAPI/WS handler), we cannot use
asyncio.run(). Instead, we run the coroutine in a dedicated thread
with its own event loop.
"""

import asyncio
import functools
from concurrent.futures import ThreadPoolExecutor

# Dedicated executor for running async code from sync context
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="async-sync")


def run_async(coro):
    """Run an async coroutine from sync context, safely handling nested loops.

    - If no event loop is running: uses asyncio.run()
    - If an event loop IS running: runs in a dedicated thread with its own loop
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None:
        # No loop running — safe to use asyncio.run()
        return asyncio.run(coro)
    else:
        # Loop already running (FastAPI/WS) — run in a separate thread.
        # 30s (not the old 120s) — the LLM client itself now has an
        # explicit per-request timeout (tools.llm_config.get_llm_request_timeout),
        # so this is just a generous outer safety net, not the primary guard.
        future = _executor.submit(asyncio.run, coro)
        return future.result(timeout=30)
