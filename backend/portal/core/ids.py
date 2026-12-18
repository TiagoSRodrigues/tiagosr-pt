"""Ids that sort by creation time, so newest-first paging needs no index."""

from __future__ import annotations

import secrets
import time


def new_id() -> str:
    """26 lowercase hex-ish characters: 12 for the millisecond, 14 random."""
    return f"{int(time.time() * 1000):012x}{secrets.token_hex(7)}"


def is_id(value: str) -> bool:
    return len(value) == 26 and all(c in "0123456789abcdef" for c in value)
