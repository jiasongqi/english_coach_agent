"""JSONL log rotation to prevent unbounded disk growth."""

from __future__ import annotations

import os
import time

from config import settings


def maybe_rotate_jsonl(path: str) -> None:
    """Rotate *path* if it exceeds JSONL_MAX_BYTES."""
    if not os.path.exists(path):
        return
    try:
        size = os.path.getsize(path)
    except OSError:
        return
    if size < settings.jsonl_max_bytes:
        return
    ts = time.strftime("%Y%m%d_%H%M%S")
    rotated = f"{path}.{ts}"
    try:
        os.replace(path, rotated)
    except OSError:
        pass
