"""Data, Auth and Api stacks: the security and cost properties the plan relies on."""

from __future__ import annotations

from typing import Any

import pytest
from aws_cdk.assertions import Template
from tiagosr_infra.naming import resource_name

from tests.conftest import CONTEXT, make_app

ACCOUNT = CONTEXT["account"]


def _only(template: Template, type_: str) -> dict[str, Any]:
    resources = template.find_resources(type_)
    assert len(resources) == 1, f"expected one {type_}, found {len(resources)}"
    return dict(next(iter(resources.values())))


def _statements(template: Template, role_name: str) -> list[dict[str, Any]]:
    roles = {
        logical_id
        for logical_id, r in template.find_resources("AWS::IAM::Role").items()
        if r["Properties"]["RoleName"] == role_name
    }
    assert roles, role_name
    statements: list[dict[str, Any]] = []
    for policy in template.find_resources("AWS::IAM::Policy").values():
        if {r["Ref"] for r in policy["Properties"]["Roles"]} & roles:
            statements += policy["Properties"]["PolicyDocument"]["Statement"]
    return statements


def _actions(statements: list[dict[str, Any]]) -> set[str]:
    actions: set[str] = set()
    for statement in statements:
        value = statement["Action"]
        actions |= {value} if isinstance(value, str) else set(value)
    return actions


# Data


def test_tables_are_on_demand_recoverable_and_retained(templates: dict[str, Template]) -> None:
    tables = templates["Data"].find_resources("AWS::DynamoDB::GlobalTable")
    assert len(tables) == 6
    for table in tables.values():
        assert table["DeletionPolicy"] == "Retain"
        props = table["Properties"]
        assert props["BillingMode"] == "PAY_PER_REQUEST"
        replica = props["Replicas"][0]
        assert replica["PointInTimeRecoverySpecification"]["PointInTimeRecoveryEnabled"]
        assert replica["DeletionProtectionEnabled"] is True
        assert "SSESpecification" not in props or not props["SSESpecification"].get(
            "KMSMasterKeyId"
        )


def test_files_bucket_is_private_versioned_and_dashboard_only(
    templates: dict[str, Template],
) -> None:
    bucket = _only(templates["Data"], "AWS::S3::Bucket")
    assert bucket["DeletionPolicy"] == "Retain"
    props = bucket["Properties"]
    assert props["BucketName"] == resource_name(ACCOUNT, "eu-south-2", "storage", "files")
    assert props["VersioningConfiguration"]["Status"] == "Enabled"
    assert all(props["PublicAccessBlockConfiguration"].values())
    origins = [
        o for rule in props["CorsConfiguration"]["CorsRules"] for o in rule["AllowedOrigins"]
    ]
    assert origins == ["https://app.tiagosr.pt"]


# Auth


def test_user_pool_sign_in_options(templates: dict[str, Template]) -> None:
    pool = _only(templates["Auth"], "AWS::Cognito::UserPool")
    assert pool["DeletionPolicy"] == "Retain"
    props = pool["Properties"]
    assert props["UserPoolTier"] == "ESSENTIALS"
    assert props["WebAuthnRelyingPartyID"] == "auth.tiagosr.pt"
    assert set(props["Policies"]["SignInPolicy"]["AllowedFirstAuthFactors"]) == {
        "PASSWORD",
        "WEB_AUTHN",
    }
    assert props["Policies"]["PasswordPolicy"]["MinimumLength"] >= 12
    assert set(props["LambdaConfig"]) == {"PreSignUp", "PostConfirmation"}
    assert props["DeletionProtection"] == "ACTIVE"


def test_groups_are_the_three_roles(templates: dict[str, Template]) -> None:
    groups = templates["Auth"].find_resources("AWS::Cognito::UserPoolGroup").values()
    assert {g["Properties"]["GroupName"] for g in groups} == {"admin", "user", "guest"}


def test_dashboard_client_is_public_pkce_code_flow(templates: dict[str, Template]) -> None:
    props = _only(templates["Auth"], "AWS::Cognito::UserPoolClient")["Properties"]
    assert props.get("GenerateSecret") is not True
    assert props["AllowedOAuthFlows"] == ["code"]
    assert props["PreventUserExistenceErrors"] == "ENABLED"
    assert props["EnableTokenRevocation"] is True
    assert all(
        url.startswith(("https://app.tiagosr.pt/", "http://localhost:"))
        for url in props["CallbackURLs"] + props["LogoutURLs"]
    )
    assert props["SupportedIdentityProviders"] == ["COGNITO"]


def test_google_is_added_only_when_asked() -> None:
    from app import build

    stacks = {s.node.id: s for s in build(make_app(googleIdp="true"))}
    props = _only(Template.from_stack(stacks["Auth"]), "AWS::Cognito::UserPoolClient")
    assert props["Properties"]["SupportedIdentityProviders"] == ["COGNITO", "Google"]


def test_managed_login_v2_on_custom_domain(templates: dict[str, Template]) -> None:
    domain = _only(templates["Auth"], "AWS::Cognito::UserPoolDomain")["Properties"]
    assert domain["Domain"] == "auth.tiagosr.pt"
    assert domain["ManagedLoginVersion"] == 2
    _only(templates["Auth"], "AWS::Cognito::ManagedLoginBranding")


def test_triggers_have_only_what_they_need(templates: dict[str, Template]) -> None:
    auth = templates["Auth"]
    pre = _statements(auth, resource_name(ACCOUNT, "eu-south-2", "iam", "fn-auth-pre-signup"))
    post = _statements(
        auth, resource_name(ACCOUNT, "eu-south-2", "iam", "fn-auth-post-confirmation")
    )
    logs = {"logs:CreateLogStream", "logs:PutLogEvents"}
    assert _actions(pre) - logs == {
        "dynamodb:GetItem",
        "cognito-idp:ListUsers",
        "cognito-idp:AdminLinkProviderForUser",
    }
    assert _actions(post) - logs == {
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "cognito-idp:AdminAddUserToGroup",
    }


# Api


def test_api_name_matches_the_kill_switch(templates: dict[str, Template]) -> None:
    api = _only(templates["Api"], "AWS::ApiGatewayV2::Api")["Properties"]
    kill_switch_env = [
        f["Properties"]["Environment"]["Variables"]
        for f in templates["Ops"].find_resources("AWS::Lambda::Function").values()
        if "API_NAME" in f["Properties"].get("Environment", {}).get("Variables", {})
    ]
    assert kill_switch_env
    assert kill_switch_env[0]["API_NAME"] == api["Name"]
    assert api["DisableExecuteApiEndpoint"] is True
    assert api["CorsConfiguration"]["AllowOrigins"] == ["https://app.tiagosr.pt"]


def test_every_route_needs_a_cognito_token(templates: dict[str, Template]) -> None:
    api = templates["Api"]
    routes = api.find_resources("AWS::ApiGatewayV2::Route")
    assert {r["Properties"]["RouteKey"] for r in routes.values()} == {
        "ANY /v1/me",
        "ANY /v1/me/{proxy+}",
        "ANY /v1/admin",
        "ANY /v1/admin/{proxy+}",
        "ANY /v1/files",
        "ANY /v1/files/{proxy+}",
        "ANY /v1/movies",
        "ANY /v1/movies/{proxy+}",
        "ANY /v1/restaurants",
        "ANY /v1/restaurants/{proxy+}",
        "ANY /v1/notes",
        "ANY /v1/notes/{proxy+}",
    }
    for route in routes.values():
        assert route["Properties"]["AuthorizationType"] == "JWT"
    authorizer = _only(api, "AWS::ApiGatewayV2::Authorizer")["Properties"]
    assert authorizer["AuthorizerType"] == "JWT"
    assert authorizer["IdentitySource"] == ["$request.header.Authorization"]


def test_stage_is_throttled_and_logged(templates: dict[str, Template]) -> None:
    stage = _only(templates["Api"], "AWS::ApiGatewayV2::Stage")["Properties"]
    assert stage["StageName"] == "$default"
    assert stage["DefaultRouteSettings"] == {
        "ThrottlingRateLimit": 20,
        "ThrottlingBurstLimit": 40,
    }
    assert "DestinationArn" in stage["AccessLogSettings"]


def test_api_domain_uses_a_regional_certificate(templates: dict[str, Template]) -> None:
    api = templates["Api"]
    cert = _only(api, "AWS::CertificateManager::Certificate")["Properties"]
    assert cert["DomainName"] == "api.tiagosr.pt"
    domain = _only(api, "AWS::ApiGatewayV2::DomainName")["Properties"]
    assert domain["DomainName"] == "api.tiagosr.pt"
    assert domain["DomainNameConfigurations"][0]["SecurityPolicy"] == "TLS_1_2"


def test_only_the_admin_function_can_change_roles(templates: dict[str, Template]) -> None:
    api = templates["Api"]
    me = _actions(_statements(api, resource_name(ACCOUNT, "eu-south-2", "iam", "fn-api-me")))
    admin_statements = _statements(api, resource_name(ACCOUNT, "eu-south-2", "iam", "fn-api-admin"))
    assert not any(a.startswith("cognito-idp:") for a in me)
    assert "dynamodb:PutItem" not in me  # profiles are created by the sign-up trigger
    cognito = [s for s in admin_statements if "cognito-idp:" in str(s["Action"])]
    assert cognito
    for statement in cognito:  # scoped to the one user pool, never a wildcard
        assert "UserPool" in str(statement["Resource"])
        assert "*" not in str(statement["Resource"])


def test_app_tables_expire_counters(templates: dict[str, Template]) -> None:
    tables = templates["Data"].find_resources("AWS::DynamoDB::GlobalTable").values()
    files = [t for t in tables if t["Properties"]["TableName"].endswith("_db_files")]
    assert len(files) == 1
    props = files[0]["Properties"]
    assert [k["AttributeName"] for k in props["KeySchema"]] == ["pk", "sk"]
    assert props["TimeToLiveSpecification"] == {"AttributeName": "expiresAt", "Enabled": True}


def test_files_function_reaches_only_user_folders(templates: dict[str, Template]) -> None:
    api = templates["Api"]
    statements = _statements(api, resource_name(ACCOUNT, "eu-south-2", "iam", "fn-api-files"))
    s3 = [s for s in statements if "s3:" in str(s["Action"])]
    assert _actions(s3) == {"s3:PutObject", "s3:GetObject"}
    assert all("/users/*" in str(s["Resource"]) for s in s3)
    assert not any(
        "s3:" in str(s["Action"])
        for s in _statements(api, resource_name(ACCOUNT, "eu-south-2", "iam", "fn-api-me"))
    )


@pytest.mark.parametrize(
    ("app", "param", "variable", "other"),
    [
        ("movies", "tmdb-api-key", "TMDB_API_KEY", "restaurants"),
        ("restaurants", "places-api-key", "PLACES_API_KEY", "movies"),
    ],
)
def test_list_app_functions_read_only_their_secret_and_table(
    templates: dict[str, Template], app: str, param: str, variable: str, other: str
) -> None:
    api = templates["Api"]
    role = resource_name(ACCOUNT, "eu-south-2", "iam", f"fn-api-{app}")
    statements = _statements(api, role)
    ssm = [s for s in statements if "ssm:" in str(s["Action"])]
    assert _actions(ssm) == {"ssm:GetParameter"}
    assert f"tiagosr_param_{param}" in str(ssm[0]["Resource"])
    assert "*" not in str(ssm[0]["Resource"])
    assert not any(
        "cognito-idp:" in str(s["Action"]) or "s3:" in str(s["Action"]) for s in statements
    )
    # Cross-stack references carry the table's logical id: its own table, never another's.
    assert f"{app.title()}Table" in str(statements)
    assert f"{other.title()}Table" not in str(statements)
    fn = next(
        f["Properties"]
        for f in api.find_resources("AWS::Lambda::Function").values()
        if f["Properties"]["Handler"] == f"portal.apps.{app}.handler.handler"
    )
    variables = fn["Environment"]["Variables"]
    assert variables[f"{variable}_PARAM"].endswith(f"_tiagosr_param_{param}")
    assert variable not in variables


def test_notes_function_has_no_secrets(templates: dict[str, Template]) -> None:
    api = templates["Api"]
    statements = _statements(api, resource_name(ACCOUNT, "eu-south-2", "iam", "fn-api-notes"))
    assert not any("ssm:" in str(s["Action"]) for s in statements)
    assert "NotesTable" in str(statements)
    assert "MoviesTable" not in str(statements)
    assert "RestaurantsTable" not in str(statements)
