"""Cognito group membership: the source of truth for roles (the users table mirrors it)."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

import boto3

from .auth import Role
from .config import get_config

if TYPE_CHECKING:
    from mypy_boto3_cognito_idp import CognitoIdentityProviderClient

ASSIGNABLE = (Role.USER, Role.GUEST)


@lru_cache(maxsize=1)
def client() -> CognitoIdentityProviderClient:
    return boto3.client("cognito-idp", region_name=get_config().region)


def set_role(user_pool_id: str, username: str, role: Role) -> None:
    """Move a user to ``role`` (user or guest). Admin is never granted here."""
    if role not in ASSIGNABLE:
        raise ValueError("only user and guest can be assigned")
    cognito = client()
    cognito.admin_add_user_to_group(UserPoolId=user_pool_id, Username=username, GroupName=role)
    for other in ASSIGNABLE:
        if other != role:
            cognito.admin_remove_user_from_group(
                UserPoolId=user_pool_id, Username=username, GroupName=other
            )


def username_for(user_pool_id: str, user_id: str) -> str:
    """Cognito username of the user whose sub is ``user_id``."""
    found = (
        client()
        .list_users(UserPoolId=user_pool_id, Filter=f'sub = "{user_id}"', Limit=1)
        .get("Users", [])
    )
    if not found:
        raise LookupError(user_id)
    return found[0]["Username"]
