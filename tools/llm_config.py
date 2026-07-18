"""Runtime LLM configuration — always read from os.environ (after dotenv load)."""

from __future__ import annotations

import os


def get_llm_api_key() -> str:
    return os.environ.get("XIAOMI_API_KEY", "")


def get_llm_base_url() -> str:
    return os.environ.get(
        "XIAOMI_BASE_URL",
        "https://token-plan-cn.xiaomimimo.com/v1",
    )


def get_llm_model() -> str:
    return os.environ.get("XIAOMI_MODEL", "mimo-v2.5-pro")


def get_llm_request_timeout() -> float:
    """Per-I/O-operation HTTP timeout (seconds) for the LLM client.

    NOTE: this bounds each individual connect/read on the underlying HTTP
    client (httpx), NOT the total wall-clock duration of a streamed
    response — a slow provider that keeps dribbling tokens can still run
    well past this value in total. Use `get_llm_turn_timeout()` for the
    overall per-turn deadline.
    """
    try:
        return float(os.environ.get("LLM_REQUEST_TIMEOUT_SECONDS", "8"))
    except ValueError:
        return 8.0


def get_llm_turn_timeout() -> float:
    """Total wall-clock deadline (seconds) for one full turn's LLM call.

    Enforced explicitly by the caller (see `agents.combined_turn_agent`)
    since HTTP client timeouts alone don't cap total streamed duration.
    """
    try:
        return float(os.environ.get("LLM_TURN_TIMEOUT_SECONDS", "15"))
    except ValueError:
        return 15.0


def skip_api_key_check() -> bool:
    return os.environ.get("SKIP_API_KEY_CHECK", "").lower() in ("1", "true", "yes")


def validate_llm_config() -> None:
    if skip_api_key_check():
        return
    if not get_llm_api_key():
        raise RuntimeError(
            "XIAOMI_API_KEY is not set. "
            "Add it to .env or export XIAOMI_API_KEY=your-key"
        )
