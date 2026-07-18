"""Centralized application configuration with startup validation."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from typing import List

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# Load .env before any module reads LLM credentials from os.environ
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
except ImportError:
    pass


def _env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


# `tools.llm_config` is the single source of truth for LLM env var names +
# defaults (it's what agents/*.py actually call). `Settings.xiaomi_*` below
# delegate to it instead of re-declaring their own defaults, so the two
# modules can't drift apart (this used to duplicate the base URL/model
# defaults independently, risking them silently disagreeing over time).
from tools.llm_config import (  # noqa: E402
    get_llm_api_key,
    get_llm_base_url,
    get_llm_model,
    skip_api_key_check as _skip_api_key_check,
)


@dataclass
class Settings:
    """Runtime settings loaded from environment variables."""

    env: str = field(default_factory=lambda: os.environ.get("ENV", "development"))
    project_root: str = PROJECT_ROOT
    memory_root: str = field(
        default_factory=lambda: os.environ.get(
            "MEMORY_ROOT", os.path.join(PROJECT_ROOT, "memory")
        )
    )

    # LLM — delegates to tools.llm_config (single source of truth)
    xiaomi_api_key: str = field(default_factory=get_llm_api_key)
    xiaomi_base_url: str = field(default_factory=get_llm_base_url)
    xiaomi_model: str = field(default_factory=get_llm_model)
    skip_api_key_check: bool = field(default_factory=_skip_api_key_check)

    # Auth
    auth_required: bool = field(default_factory=lambda: _env_bool("AUTH_REQUIRED", False))
    jwt_secret: str = field(default_factory=lambda: os.environ.get("JWT_SECRET", ""))
    jwt_expire_hours: int = field(default_factory=lambda: _env_int("JWT_EXPIRE_HOURS", 168))
    registration_key: str = field(
        default_factory=lambda: os.environ.get("REGISTRATION_KEY", "")
    )
    default_user_id: str = field(
        default_factory=lambda: os.environ.get("DEFAULT_USER_ID", "default")
    )

    # CORS
    allowed_origins: List[str] = field(default_factory=list)

    # Rate limiting
    rate_limit_enabled: bool = field(
        default_factory=lambda: _env_bool("RATE_LIMIT_ENABLED", True)
    )
    rate_limit_requests: int = field(
        default_factory=lambda: _env_int("RATE_LIMIT_REQUESTS", 60)
    )
    rate_limit_window_sec: int = field(
        default_factory=lambda: _env_int("RATE_LIMIT_WINDOW_SEC", 60)
    )
    ws_rate_limit_messages: int = field(
        default_factory=lambda: _env_int("WS_RATE_LIMIT_MESSAGES", 30)
    )

    # Observability
    log_json: bool = field(default_factory=lambda: _env_bool("LOG_JSON", False))
    jsonl_max_bytes: int = field(
        default_factory=lambda: _env_int("JSONL_MAX_BYTES", 50 * 1024 * 1024)
    )

    # Server
    docs_enabled: bool = field(default_factory=lambda: _env_bool("DOCS_ENABLED", True))

    @property
    def is_production(self) -> bool:
        return self.env.lower() in ("production", "prod")

    def __post_init__(self) -> None:
        origins_env = os.environ.get("ALLOWED_ORIGINS", "")
        if origins_env:
            self.allowed_origins = [
                o.strip() for o in origins_env.split(",") if o.strip()
            ]
        elif not self.is_production:
            self.allowed_origins = [
                "http://localhost:5173",
                "http://localhost:4173",
                "http://localhost:3000",
                "http://127.0.0.1:5173",
                "http://127.0.0.1:4173",
                "http://127.0.0.1:3000",
            ]
        else:
            self.allowed_origins = []


def load_settings() -> Settings:
    return Settings()


def validate_settings(settings: Settings) -> None:
    """Fail fast on invalid production configuration."""
    errors: list[str] = []

    if settings.is_production:
        if not settings.allowed_origins:
            errors.append("ALLOWED_ORIGINS must be set in production")
        if settings.auth_required and not settings.jwt_secret:
            errors.append("JWT_SECRET is required when AUTH_REQUIRED=true in production")
        if settings.skip_api_key_check:
            errors.append("SKIP_API_KEY_CHECK must not be enabled in production")
        if not settings.docs_enabled is False and settings.is_production:
            pass  # docs_enabled is opt-in disable

    if settings.auth_required and not settings.jwt_secret:
        errors.append("JWT_SECRET is required when AUTH_REQUIRED=true")

    if not settings.skip_api_key_check and not settings.xiaomi_api_key:
        if settings.is_production:
            errors.append("XIAOMI_API_KEY is required in production")

    if errors:
        for err in errors:
            print(f"CONFIG ERROR: {err}", file=sys.stderr)
        raise SystemExit(1)


settings = load_settings()
