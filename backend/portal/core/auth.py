"""Who is calling, and what their role allows.

In AWS, API Gateway's JWT authorizer has already verified the Cognito access token; its
claims arrive in the Lambda event and are read from there. Nothing reaches the app
without a valid token.

Locally there is no Cognito: `portal.local` issues HS256 tokens with the same claims for
seeded users, and they are verified here with LOCAL_JWT_SECRET. That code path is refused
outside STAGE=local.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Any

from fastapi import Depends, Request

from .config import get_config
from .errors import Forbidden, Problem


class Role(StrEnum):
    ADMIN = "admin"
    USER = "user"
    GUEST = "guest"


# Strongest first: a user in several groups gets the strongest role.
ROLE_ORDER = (Role.ADMIN, Role.USER, Role.GUEST)


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: Role
    username: str

    @property
    def can_write(self) -> bool:
        return self.role in (Role.ADMIN, Role.USER)


class Unauthorized(Problem):
    def __init__(self, detail: str = "Sign in first."):
        super().__init__(401, detail)


def role_from_groups(groups: list[str] | str | None) -> Role | None:
    if isinstance(groups, str):
        # API Gateway passes list claims as "[admin user]".
        groups = groups.strip("[]").split()
    names = set(groups or [])
    return next((role for role in ROLE_ORDER if role.value in names), None)


def principal_from_claims(claims: dict[str, Any]) -> Principal:
    user_id = claims.get("sub")
    if not user_id:
        raise Unauthorized()
    role = role_from_groups(claims.get("cognito:groups"))
    if role is None:
        raise Forbidden("Your account has no role yet. Ask the administrator.")
    return Principal(user_id=user_id, role=role, username=claims.get("username", user_id))


def _local_claims(request: Request) -> dict[str, Any]:
    import jwt  # Local development dependency only.

    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Unauthorized()
    secret = get_config().local_jwt_secret
    if secret is None:  # get_config() guarantees it locally.
        raise Unauthorized()
    try:
        claims: dict[str, Any] = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.PyJWTError as error:
        raise Unauthorized("Your session is not valid. Sign in again.") from error
    return claims


def current_principal(request: Request) -> Principal:
    config = get_config()
    if config.is_local:
        return principal_from_claims(_local_claims(request))
    event = request.scope.get("aws.event") or {}
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims")
    if not claims:
        # Only reachable if a route were exposed without the authorizer.
        raise Unauthorized()
    return principal_from_claims(claims)


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]


def require(*roles: Role) -> Any:
    """Dependency: the caller must have one of ``roles``."""

    def check(principal: CurrentPrincipal) -> Principal:
        if principal.role not in roles:
            raise Forbidden()
        return principal

    return Depends(check)


def writer(principal: CurrentPrincipal) -> Principal:
    """Guests are read-only everywhere."""
    if not principal.can_write:
        raise Forbidden("Guests can look around but not change anything.")
    return principal


Writer = Annotated[Principal, Depends(writer)]
