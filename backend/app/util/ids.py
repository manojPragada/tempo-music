"""ID and time helpers. IDs are lexicographically sortable ULIDs (text)."""

from __future__ import annotations

import time

from ulid import ULID


def new_id() -> str:
    return str(ULID())


def now_ms() -> int:
    """Current time in integer Unix milliseconds (UTC)."""
    return int(time.time() * 1000)
