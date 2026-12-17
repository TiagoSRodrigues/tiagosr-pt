"""Opaque page cursors for DynamoDB queries.

A cursor is the query's LastEvaluatedKey, base64url-encoded. It is checked against the
partition being read, so a cursor from one list cannot be used to read another.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from .errors import Problem

MAX_LIMIT = 100


class BadCursor(Problem):
    def __init__(self) -> None:
        super().__init__(400, "That page cursor is not valid here. Start from the first page.")


def encode(key: dict[str, Any] | None) -> str | None:
    if not key:
        return None
    raw = json.dumps(key, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode(cursor: str | None, *, pk: str) -> dict[str, Any] | None:
    if not cursor:
        return None
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        key = json.loads(base64.urlsafe_b64decode(padded))
    except (binascii.Error, ValueError, UnicodeDecodeError) as error:
        raise BadCursor() from error
    valid = (
        isinstance(key, dict)
        and set(key) == {"pk", "sk"}
        and key["pk"] == pk
        and isinstance(key["sk"], str)
    )
    if not valid:
        raise BadCursor()
    return dict(key)
