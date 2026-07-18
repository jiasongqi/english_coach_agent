"""Input validation helpers for API and orchestrator."""

from __future__ import annotations

import re

# scene_id: lowercase letters, digits, underscores only
_SCENE_ID_RE = re.compile(r"^[a-z0-9_]+$")

# user_id: alphanumeric, dash, underscore
_USER_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")

_MAX_SCENE_ID_LEN = 64
_MAX_USER_INPUT_LEN = 500
_MAX_DESCRIPTION_LEN = 500


class ValidationError(ValueError):
    """Raised when user input fails validation."""


def validate_scene_id(scene_id: str) -> str:
    """Validate and return a safe scene_id or raise ValidationError."""
    if not isinstance(scene_id, str):
        raise ValidationError("sceneId must be a string")
    scene_id = scene_id.strip()
    if not scene_id:
        raise ValidationError("sceneId must be non-empty")
    if len(scene_id) > _MAX_SCENE_ID_LEN:
        raise ValidationError(f"sceneId too long (max {_MAX_SCENE_ID_LEN})")
    if not _SCENE_ID_RE.match(scene_id):
        raise ValidationError(
            "sceneId must contain only lowercase letters, digits, and underscores"
        )
    return scene_id


def validate_user_id(user_id: str) -> str:
    """Validate and return a safe user_id or raise ValidationError."""
    if not isinstance(user_id, str):
        raise ValidationError("userId must be a string")
    user_id = user_id.strip()
    if not user_id:
        raise ValidationError("userId must be non-empty")
    if not _USER_ID_RE.match(user_id):
        raise ValidationError(
            "userId must be 1-64 chars: letters, digits, dash, underscore"
        )
    return user_id


def validate_user_input(text: str, *, max_len: int = _MAX_USER_INPUT_LEN) -> str:
    """Validate user practice input length."""
    if not isinstance(text, str):
        raise ValidationError("Input must be a string")
    if len(text) > max_len:
        raise ValidationError(f"Input too long (max {max_len} characters)")
    return text


def validate_description(text: str, *, max_len: int = _MAX_DESCRIPTION_LEN) -> str:
    """Validate custom scene description."""
    if not isinstance(text, str):
        raise ValidationError("description must be a string")
    text = text.strip()
    if not text:
        raise ValidationError("description must be non-empty")
    if len(text) > max_len:
        raise ValidationError(f"description too long (max {max_len} characters)")
    return text
