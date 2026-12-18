"""The HTTP API on api.tiagosr.pt: one Lambda per app, all behind Cognito sign-in.

* Every route needs a valid Cognito access token (JWT authorizer); there is no public route.
  Roles are checked again inside each app (``portal.core.auth``).
* The ``$default`` stage is throttled; the kill switch in the Ops stack finds this API by
  name and sets the throttling to zero.
* The api.tiagosr.pt certificate lives here, in eu-south-2, as regional API domains need.
* Each function's role can only touch the tables and pool actions its app uses.
"""

from __future__ import annotations

from typing import Any

import jsii
from aws_cdk import Acknowledgment, CfnOutput, Duration, RemovalPolicy, Validations
from aws_cdk import aws_apigateway as apigw_v1
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct

from ..base import TiagosrStack
from ..config import Settings
from ..constructs import StandardFunction, backend_code
from ..constructs.function import LOG_RETENTION
from .auth import AuthStack
from .data import DataStack

ACCESS_LOG_FORMAT = (
    '{"requestId":"$context.requestId","ip":"$context.identity.sourceIp",'
    '"time":"$context.requestTime","method":"$context.httpMethod",'
    '"route":"$context.routeKey","status":"$context.status",'
    '"latencyMs":"$context.responseLatency","sub":"$context.authorizer.claims.sub",'
    '"error":"$context.error.message","integrationError":"$context.integrationErrorMessage"}'
)


# What the lists core does with an app table (lists_api, suggestions, guards).
LIST_TABLE_ACTIONS = (
    "dynamodb:GetItem",
    "dynamodb:PutItem",
    "dynamodb:UpdateItem",
    "dynamodb:DeleteItem",
    "dynamodb:Query",
    "dynamodb:BatchGetItem",
    "dynamodb:BatchWriteItem",
    "dynamodb:ConditionCheckItem",
)


@jsii.implements(apigw.IAccessLogSettings)
class _AccessLogs:
    def __init__(self, log_group: logs.ILogGroup) -> None:
        self._destination = apigw.LogGroupLogDestination(log_group)

    @property
    def destination(self) -> apigw.IAccessLogDestination:
        return self._destination

    @property
    def format(self) -> apigw_v1.AccessLogFormat:
        return apigw_v1.AccessLogFormat.custom(ACCESS_LOG_FORMAT)


class ApiStack(TiagosrStack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        settings: Settings,
        data: DataStack,
        auth: AuthStack,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            settings=settings,
            name="api",
            component="api",
            region=settings.primary_region,
            description="tiagosr.pt: HTTP API on api.tiagosr.pt and its Lambda functions",
            **kwargs,
        )
        api_domain = f"api.{settings.domain}"
        code = backend_code()
        env = {
            "STAGE": "aws",
            "USERS_TABLE": data.users_table.table_name,
            "SETTINGS_TABLE": data.settings_table.table_name,
        }

        me = StandardFunction(
            self,
            "MeFunction",
            name="api-me",
            code=code,
            handler="portal.apps.me.handler.handler",
            description="/v1/me: profile and the people you can share with",
            environment=env,
        )
        data.users_table.grant(me.role, "dynamodb:GetItem", "dynamodb:UpdateItem", "dynamodb:Scan")
        data.settings_table.grant(me.role, "dynamodb:GetItem")

        admin = StandardFunction(
            self,
            "AdminFunction",
            name="api-admin",
            code=code,
            handler="portal.apps.admin.handler.handler",
            description="/v1/admin: portal settings and roles (admin only)",
            environment={**env, "USER_POOL_ID": auth.user_pool.user_pool_id},
        )
        data.users_table.grant(
            admin.role, "dynamodb:GetItem", "dynamodb:UpdateItem", "dynamodb:Scan"
        )
        data.settings_table.grant(admin.role, "dynamodb:GetItem", "dynamodb:PutItem")
        admin.role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "cognito-idp:ListUsers",
                    "cognito-idp:AdminListGroupsForUser",
                    "cognito-idp:AdminAddUserToGroup",
                    "cognito-idp:AdminRemoveUserFromGroup",
                ],
                resources=[auth.user_pool.user_pool_arn],
            )
        )

        files = StandardFunction(
            self,
            "FilesFunction",
            name="api-files",
            code=code,
            handler="portal.apps.files.handler.handler",
            description="/v1/files: presigned uploads and downloads",
            environment={
                **env,
                "FILES_TABLE": data.files_table.table_name,
                "FILES_BUCKET": data.files_bucket.bucket_name,
            },
        )
        data.files_table.grant(files.role, "dynamodb:PutItem", "dynamodb:UpdateItem")
        # Presigned URLs carry the function's permissions: only people's own folders.
        files.role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:PutObject", "s3:GetObject"],
                resources=[data.files_bucket.arn_for_objects("users/*")],
            )
        )
        Validations.of(files.role).acknowledge(
            Acknowledgment(
                id="AwsSolutions-IAM5",
                reason="Objects under users/ only; each key is built server-side from the "
                "caller's own id and S3 enforces it through the presigned policy.",
            )
        )

        movies = self._list_app(
            "Movies",
            name="movies",
            code=code,
            env=env,
            data=data,
            table=data.movies_table,
            description="/v1/movies: movie and series lists, suggestions, TMDB search",
            secrets={"TMDB_API_KEY": self._name("param", "tmdb-api-key")},
        )

        restaurants = self._list_app(
            "Restaurants",
            name="restaurants",
            code=code,
            env=env,
            data=data,
            table=data.restaurants_table,
            description="/v1/restaurants: restaurant lists, suggestions, Google Places search",
            secrets={"PLACES_API_KEY": self._name("param", "places-api-key")},
        )

        notes = self._list_app(
            "Notes",
            name="notes",
            code=code,
            env=env,
            data=data,
            table=data.notes_table,
            description="/v1/notes: markdown notebooks, shared",
        )

        certificate = acm.Certificate(
            self,
            "ApiCertificate",
            certificate_name=self._name("cert", "api"),
            domain_name=api_domain,
            validation=acm.CertificateValidation.from_dns(),
        )
        self.domain_name = apigw.DomainName(
            self,
            "ApiDomain",
            domain_name=api_domain,
            certificate=certificate,
            security_policy=apigw.SecurityPolicy.TLS_1_2,
        )

        authorizer = authorizers.HttpJwtAuthorizer(
            "CognitoAuthorizer",
            auth.issuer,
            authorizer_name=self._name("auth", "api-jwt"),
            jwt_audience=[auth.client.user_pool_client_id],
        )
        self.http_api = apigw.HttpApi(
            self,
            "HttpApi",
            api_name=self._name("api", "http"),
            description="tiagosr.pt API",
            create_default_stage=False,
            disable_execute_api_endpoint=True,
            default_authorizer=authorizer,
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=[f"https://app.{settings.domain}"],
                allow_methods=[
                    apigw.CorsHttpMethod.GET,
                    apigw.CorsHttpMethod.POST,
                    apigw.CorsHttpMethod.PUT,
                    apigw.CorsHttpMethod.PATCH,
                    apigw.CorsHttpMethod.DELETE,
                ],
                allow_headers=["authorization", "content-type", "idempotency-key"],
                expose_headers=["x-request-id"],
                max_age=Duration.days(1),
            ),
        )
        apps = (
            ("me", me),
            ("admin", admin),
            ("files", files),
            ("movies", movies),
            ("restaurants", restaurants),
            ("notes", notes),
        )
        for app, fn in apps:
            integration = integrations.HttpLambdaIntegration(
                f"{app.title()}Integration", fn.function
            )
            for path in (f"/v1/{app}", f"/v1/{app}/{{proxy+}}"):
                self.http_api.add_routes(
                    path=path, methods=[apigw.HttpMethod.ANY], integration=integration
                )

        access_logs = logs.LogGroup(
            self,
            "AccessLogs",
            log_group_name=f"/aws/apigateway/{self._name('api', 'http')}",
            retention=LOG_RETENTION,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.stage = apigw.HttpStage(
            self,
            "DefaultStage",
            http_api=self.http_api,
            stage_name="$default",
            auto_deploy=True,
            throttle=apigw.ThrottleSettings(
                rate_limit=settings.api_throttle.rate_limit,
                burst_limit=settings.api_throttle.burst_limit,
            ),
            access_log_settings=_AccessLogs(access_logs),
            domain_mapping=apigw.DomainMappingOptions(domain_name=self.domain_name),
        )

        CfnOutput(self, "ApiUrl", value=f"https://{api_domain}")
        CfnOutput(
            self,
            "ApiDomainTarget",
            value=self.domain_name.regional_domain_name,
            description=f"Cloudflare: CNAME {api_domain} to this, DNS only (grey cloud)",
        )
        Validations.of(self.http_api).acknowledge(
            Acknowledgment(
                id="AwsSolutions-APIG4",
                reason="Every route uses the Cognito JWT authorizer; only CORS preflight "
                "(OPTIONS), answered by API Gateway itself, is open.",
            )
        )

    def _list_app(
        self,
        construct_id: str,
        *,
        name: str,
        code: lambda_.Code,
        env: dict[str, str],
        data: DataStack,
        table: dynamodb.ITableV2,
        description: str,
        secrets: dict[str, str] | None = None,
    ) -> StandardFunction:
        """A list app's function: its own table, read access to people and settings, and
        read access to its SSM secrets (``<NAME>_PARAM`` holds each parameter's name)."""
        secrets = secrets or {}
        fn = StandardFunction(
            self,
            f"{construct_id}Function",
            name=f"api-{name}",
            code=code,
            handler=f"portal.apps.{name}.handler.handler",
            description=description,
            environment={
                **env,
                f"{name.upper()}_TABLE": table.table_name,
                **{f"{key}_PARAM": parameter for key, parameter in secrets.items()},
            },
        )
        table.grant(fn.role, *LIST_TABLE_ACTIONS)
        data.users_table.grant(fn.role, "dynamodb:GetItem", "dynamodb:BatchGetItem")
        data.settings_table.grant(fn.role, "dynamodb:GetItem")
        if secrets:
            fn.role.add_to_policy(
                iam.PolicyStatement(
                    actions=["ssm:GetParameter"],
                    resources=[
                        f"arn:aws:ssm:{self.region}:{self.account}:parameter/{parameter}"
                        for parameter in secrets.values()
                    ],
                )
            )
        return fn
