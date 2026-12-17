"""Shared test helpers (imported as a top-level module; this folder is on sys.path)."""

from __future__ import annotations

from typing import Any

SECRET = "test-secret-at-least-32-bytes-long!!"


def token_for(role: str) -> str:
    from portal.local import local_token

    return local_token(role, secret=SECRET)


def auth(role: str | None) -> dict[str, Any]:
    return {"Authorization": f"Bearer {token_for(role)}"} if role else {}
