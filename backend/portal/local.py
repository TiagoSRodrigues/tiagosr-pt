"""Local development server: every app router on one uvicorn, plus a mock sign-in.

    make api      # uvicorn on http://localhost:8000, docs at /docs

POST /local/login {"as": "admin" | "user" | "guest"} returns a token for a seeded user
with the claims Cognito would issue. Refuses to start unless STAGE=local.
"""

from __future__ import annotations

import time

import jwt
from fastapi import APIRouter
from pydantic import BaseModel

from .apps.admin.router import router as admin_router
from .apps.me.router import router as me_router
from .core.app import create_app
from .core.config import get_config
from .core.errors import NotFound

SEED_USERS = {
    "admin": ("00000000-0000-4000-8000-000000000001", "Tiago (admin)"),
    "user": ("00000000-0000-4000-8000-000000000002", "Ana (user)"),
    "guest": ("00000000-0000-4000-8000-000000000003", "Guest"),
}


def local_token(role: str, *, secret: str, ttl: int = 3600) -> str:
    user_id, _ = SEED_USERS[role]
    now = int(time.time())
    claims = {
        "sub": user_id,
        "username": user_id,
        "cognito:groups": [role],
        "token_use": "access",
        "iat": now,
        "exp": now + ttl,
    }
    return jwt.encode(claims, secret, algorithm="HS256")


class Login(BaseModel):
    as_: str

    model_config = {"populate_by_name": True, "alias_generator": lambda f: f.rstrip("_")}


local_router = APIRouter(prefix="/local", tags=["local"])


@local_router.post("/login")
def login(body: Login) -> dict[str, str]:
    if body.as_ not in SEED_USERS:
        raise NotFound("Pick admin, user or guest.")
    secret = get_config().local_jwt_secret
    if secret is None:
        raise RuntimeError("LOCAL_JWT_SECRET is not set.")
    return {"accessToken": local_token(body.as_, secret=secret), "tokenType": "Bearer"}


if not get_config().is_local:
    raise RuntimeError("portal.local is for STAGE=local only")

app = create_app([me_router, admin_router, local_router], title="tiagosr.pt API (local)")
