"""Cross-process safe file writes for JSON/JSONL persistence.

Uses filelock for cross-process safety and atomic replace for readers.
"""

from __future__ import annotations

import json
import os
from typing import Any

from filelock import FileLock


def _lock_path(path: str) -> str:
    return os.path.abspath(path) + ".lock"


def safe_write_json(path: str, data: Any, indent: int = 2) -> None:
    """Atomically write JSON data to *path* under a per-file lock.

    Writes to a temporary file first and then replaces the target so readers
    never see a partially-written file.
    """
    abs_path = os.path.abspath(path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with FileLock(_lock_path(abs_path), timeout=30):
        tmp_path = abs_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
        os.replace(tmp_path, abs_path)


def safe_append_text(path: str, text: str) -> None:
    """Append *text* to *path* under a per-file lock."""
    abs_path = os.path.abspath(path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with FileLock(_lock_path(abs_path), timeout=30):
        with open(abs_path, "a", encoding="utf-8") as f:
            f.write(text)
