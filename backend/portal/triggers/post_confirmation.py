"""Cognito post confirmation trigger: gives a new person the default role and a profile.

The default role comes from the admin settings (guest unless changed). Admin is never a
default; it is granted by hand only.
"""

from __future__ import annotations

import logging
from typing import Any

from ..core import cognito, users
from ..core.auth import Role
from ..core.settings import load_settings

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def display_name(attributes: dict[str, str]) -> str:
    name = attributes.get("name") or attributes.get("given_name")
    if not name:
        name = attributes.get("email", "").split("@")[0] or "New user"
    return name[:80]


def handler(event: dict[str, Any], context: object) -> dict[str, Any]:
    if event["triggerSource"] != "PostConfirmation_ConfirmSignUp":
        return event  # Password resets also fire this trigger.

    pool_id = event["userPoolId"]
    attributes: dict[str, str] = event["request"]["userAttributes"]
    role = Role(load_settings().default_role)
    cognito.client().admin_add_user_to_group(
        UserPoolId=pool_id, Username=event["userName"], GroupName=role
    )
    provider = event["userName"].split("_")[0] if "_" in event["userName"] else "Cognito"
    created = users.create_user(
        users.UserProfile(
            user_id=attributes["sub"],
            email=attributes.get("email", ""),
            display_name=display_name(attributes),
            role=role.value,
            providers=[provider],
            created_at=users.now(),
        )
    )
    logger.info("New user joined as %s (profile created: %s)", role, created)
    return event
