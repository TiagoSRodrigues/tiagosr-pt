"""Cognito triggers against a mocked user pool."""

from __future__ import annotations

from typing import Any

import boto3
import pytest
from portal.core import settings as settings_mod
from portal.core import users


@pytest.fixture
def pool(aws: None, monkeypatch: pytest.MonkeyPatch) -> str:
    cognito = boto3.client("cognito-idp", region_name="eu-south-2")
    pool_id = cognito.create_user_pool(PoolName="p")["UserPool"]["Id"]
    for group in ("admin", "user", "guest"):
        cognito.create_group(UserPoolId=pool_id, GroupName=group)
    return pool_id


def _groups(pool_id: str, username: str) -> list[str]:
    cognito = boto3.client("cognito-idp", region_name="eu-south-2")
    groups = cognito.admin_list_groups_for_user(UserPoolId=pool_id, Username=username)["Groups"]
    return [g["GroupName"] for g in groups]


def _post_confirmation_event(pool_id: str, username: str, sub: str) -> dict[str, Any]:
    return {
        "triggerSource": "PostConfirmation_ConfirmSignUp",
        "userPoolId": pool_id,
        "userName": username,
        "request": {"userAttributes": {"sub": sub, "email": "ana@example.com", "name": "Ana"}},
        "response": {},
    }


def test_new_user_gets_default_role_and_profile(pool: str) -> None:
    from portal.triggers.post_confirmation import handler

    cognito = boto3.client("cognito-idp", region_name="eu-south-2")
    user = cognito.admin_create_user(UserPoolId=pool, Username="ana@example.com")["User"]
    sub = next(a["Value"] for a in user["Attributes"] if a["Name"] == "sub")
    handler(_post_confirmation_event(pool, "ana@example.com", sub), None)
    assert _groups(pool, "ana@example.com") == ["guest"]
    profile = users.get_user(sub)
    assert (profile.role, profile.display_name, profile.providers) == ("guest", "Ana", ["Cognito"])


def test_default_role_follows_admin_settings(pool: str) -> None:
    from portal.triggers.post_confirmation import handler

    settings_mod.save_settings(settings_mod.GlobalSettings(defaultRole="user"))
    cognito = boto3.client("cognito-idp", region_name="eu-south-2")
    cognito.admin_create_user(UserPoolId=pool, Username="Google_123")
    handler(_post_confirmation_event(pool, "Google_123", "sub-1"), None)
    assert _groups(pool, "Google_123") == ["user"]
    assert users.get_user("sub-1").providers == ["Google"]


def test_password_reset_confirmation_changes_nothing(pool: str) -> None:
    from portal.triggers.post_confirmation import handler

    event = _post_confirmation_event(pool, "x", "sub-2")
    event["triggerSource"] = "PostConfirmation_ConfirmForgotPassword"
    handler(event, None)
    with pytest.raises(Exception, match="No such user"):
        users.get_user("sub-2")


def _pre_signup_event(pool_id: str, source: str, username: str, verified: str) -> dict[str, Any]:
    return {
        "triggerSource": source,
        "userPoolId": pool_id,
        "userName": username,
        "request": {"userAttributes": {"email": "Ana@Example.com", "email_verified": verified}},
        "response": {"autoConfirmUser": False, "autoVerifyEmail": False},
    }


def _native_user(pool_id: str, verified: str) -> None:
    cognito = boto3.client("cognito-idp", region_name="eu-south-2")
    cognito.admin_create_user(
        UserPoolId=pool_id,
        Username="native-ana",
        UserAttributes=[
            {"Name": "email", "Value": "ana@example.com"},
            {"Name": "email_verified", "Value": verified},
        ],
    )


def test_google_links_to_verified_native_account(
    pool: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from portal.core import cognito
    from portal.triggers.pre_signup import handler

    _native_user(pool, "true")
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        cognito.client(), "admin_link_provider_for_user", lambda **kw: calls.append(kw)
    )
    handler(_pre_signup_event(pool, "PreSignUp_ExternalProvider", "Google_42", "true"), None)
    (call,) = calls
    assert call["DestinationUser"]["ProviderAttributeValue"] == "native-ana"
    assert call["SourceUser"] == {
        "ProviderName": "Google",
        "ProviderAttributeName": "Cognito_Subject",
        "ProviderAttributeValue": "42",
    }


@pytest.mark.parametrize(("native", "google"), [("false", "true"), ("true", "false")])
def test_no_link_without_verified_emails(
    pool: str, monkeypatch: pytest.MonkeyPatch, native: str, google: str
) -> None:
    from portal.core import cognito
    from portal.triggers.pre_signup import handler

    _native_user(pool, native)
    calls: list[Any] = []
    monkeypatch.setattr(
        cognito.client(), "admin_link_provider_for_user", lambda **kw: calls.append(kw)
    )
    handler(_pre_signup_event(pool, "PreSignUp_ExternalProvider", "Google_42", google), None)
    assert calls == []


def test_signups_can_be_paused(pool: str) -> None:
    from portal.triggers.pre_signup import handler

    settings_mod.save_settings(settings_mod.GlobalSettings(signupsOpen=False))
    with pytest.raises(PermissionError):
        handler(_pre_signup_event(pool, "PreSignUp_SignUp", "x", "false"), None)
