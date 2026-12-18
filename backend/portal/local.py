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
from .apps.files.router import router as files_router
from .apps.me.router import router as me_router
from .apps.movies.router import router as movies_router
from .apps.notes.router import router as notes_router
from .apps.restaurants.router import router as restaurants_router
from .core.app import create_app
from .core.config import get_config
from .core.errors import NotFound
from .local_seed import SEED_USERS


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

app = create_app(
    [
        me_router,
        admin_router,
        files_router,
        movies_router,
        restaurants_router,
        notes_router,
        local_router,
    ],
    title="tiagosr.pt API (local)",
)
