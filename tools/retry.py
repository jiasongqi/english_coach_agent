"""指数退避重试装饰器 — 用于 LLM 调用容错"""

import asyncio
import time
import logging
from functools import wraps

logger = logging.getLogger(__name__)


def with_retry(max_retries=3, base_delay=1.0):
    """指数退避重试装饰器（同步版本，重试间隔用 time.sleep 阻塞）

    Args:
        max_retries: 最大重试次数（含首次，默认 3）
        base_delay: 基础等待秒数，实际延迟 = base_delay * 2^attempt
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        logger.warning(
                            "LLM call '%s' failed (attempt %d/%d), retrying in %.1fs: %s",
                            func.__name__, attempt + 1, max_retries, delay, e,
                        )
                        time.sleep(delay)
            logger.error("LLM call '%s' exhausted all %d retries: %s", func.__name__, max_retries, last_error)
            raise last_error

        return wrapper
    return decorator


def with_retry_async(max_retries=2, base_delay=0.5):
    """指数退避重试装饰器（异步版本，重试间隔用 asyncio.sleep，不阻塞事件循环）

    Args:
        max_retries: 最大重试次数（含首次，默认 2）
        base_delay: 基础等待秒数，实际延迟 = base_delay * 2^attempt
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        logger.warning(
                            "LLM call '%s' failed (attempt %d/%d), retrying in %.1fs: %s",
                            func.__name__, attempt + 1, max_retries, delay, e,
                        )
                        await asyncio.sleep(delay)
            logger.error("LLM call '%s' exhausted all %d retries: %s", func.__name__, max_retries, last_error)
            raise last_error

        return wrapper
    return decorator
