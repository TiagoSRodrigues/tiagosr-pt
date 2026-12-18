"""Cognito pre sign-up trigger.

* New sign-ups are refused while the admin has sign-ups paused.
* A Google sign-in whose verified e-mail matches an existing, verified e-mail and password
  account is linked to that account, so the person keeps one identity (one Cognito sub).
  Nothing is linked on an unverified e-mail: that would let anyone claim an account.

Cognito quirk: right after linking, Cognito may still report an error for that first
Google sign-in; signing in again works. That happens once per person.
"""

from __future__ import annotations

import logging
from typing import Any

from ..core import cognito
from ..core.settings import load_settings

logger = logging.getLogger()
logger.setLevel(logging.INFO)

EXTERNAL = "PreSignUp_ExternalProvider"


def _is_true(value: Any) -> bool:
    return str(value).lower() == "true"


def _existing_native_user(pool_id: str, email: str) -> str | None:
    users = (
        cognito.client()
        .list_users(UserPoolId=pool_id, Filter=f'email = "{email}"', Limit=10)
        .get("Users", [])
    )
    for user in users:
        attributes = {a["Name"]: a["Value"] for a in user.get("Attributes", [])}
        is_native = user.get("UserStatus") != "EXTERNAL_PROVIDER"
        if is_native and _is_true(attributes.get("email_verified")):
            return user["Username"]
    return None


def handler(event: dict[str, Any], context: object) -> dict[str, Any]:
    pool_id = event["userPoolId"]
    attributes = event["request"].get("userAttributes", {})
    email = attributes.get("email", "").lower()

    if event["triggerSource"] == EXTERNAL and email and _is_true(attributes.get("email_verified")):
        provider, _, provider_user_id = event["userName"].partition("_")
        target = _existing_native_user(pool_id, email)
        if target:
            cognito.client().admin_link_provider_for_user(
                UserPoolId=pool_id,
                DestinationUser={"ProviderName": "Cognito", "ProviderAttributeValue": target},
                SourceUser={
                    "ProviderName": provider,
                    "ProviderAttributeName": "Cognito_Subject",
                    "ProviderAttributeValue": provider_user_id,
                },
            )
            logger.info("Linked %s sign-in to an existing account", provider)
            return event

    if not load_settings().signups_open:
        raise PermissionError("Sign-ups are closed at the moment.")

    if event["triggerSource"] == EXTERNAL:
        # Google already verified the address.
        event["response"]["autoVerifyEmail"] = _is_true(attributes.get("email_verified"))
    return event
