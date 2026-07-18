"""Per-user memory path resolution."""

from __future__ import annotations

import os

from config import settings
from tools.validation import validate_user_id


def resolve_user_memory_path(user_id: str) -> str:
    """Return the memory directory for a given user.

    Layout: ``memory/users/{user_id}/``

    Backward compat: if user is ``default`` and legacy flat ``memory/`` exists
    (with profile.json) but ``memory/users/default/`` does not, use legacy path.
    """
    user_id = validate_user_id(user_id)
    users_dir = os.path.join(settings.memory_root, "users", user_id)
    legacy_dir = settings.memory_root

    if user_id == "default":
        legacy_profile = os.path.join(legacy_dir, "profile.json")
        users_profile = os.path.join(users_dir, "profile.json")
        if os.path.exists(legacy_profile) and not os.path.exists(users_profile):
            return legacy_dir

    os.makedirs(users_dir, exist_ok=True)
    return users_dir
