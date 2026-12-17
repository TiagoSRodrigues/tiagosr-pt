"""Sign-in: Cognito user pool with Managed Login on auth.tiagosr.pt.

* E-mail and password, passkeys, and Google (added by ``scripts/google-idp.sh``, because
  its client secret must not live in a template; then deploy with ``-c googleIdp=true``).
* Groups ``admin``, ``user`` and ``guest`` carry the role in the access token.
* Triggers: pre sign-up (pause sign-ups, link Google to a verified e-mail account) and post
  confirmation (default role and profile).
* The custom domain needs the us-east-1 certificate and an A record on tiagosr.pt (the
  landing page), so this stack deploys after Cert and Web. See docs/runbooks/first-deploy.md.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import Acknowledgment, CfnOutput, Duration, RemovalPolicy, Validations
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_iam as iam
from constructs import Construct

from ..base import TiagosrStack
from ..config import Settings
from ..constructs import StandardFunction, backend_code
from .data import DataStack

GROUPS = {"admin": 0, "user": 10, "guest": 20}
# The dashboard dev server (Vite) runs here; Cognito redirects back to it during local tests.
LOCAL_APP = "http://localhost:5173"


class AuthStack(TiagosrStack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        settings: Settings,
        data: DataStack,
        certificate: acm.ICertificate,
        google_idp: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            settings=settings,
            name="auth",
            component="auth",
            region=settings.primary_region,
            description="tiagosr.pt: Cognito user pool, groups, triggers and sign-in domain",
            cross_region_references=True,
            **kwargs,
        )
        domain = settings.domain
        self.auth_domain = f"auth.{domain}"
        app_url = f"https://app.{domain}"
        code = backend_code()
        env = {
            "STAGE": "aws",
            "USERS_TABLE": data.users_table.table_name,
            "SETTINGS_TABLE": data.settings_table.table_name,
        }

        pre_signup = StandardFunction(
            self,
            "PreSignUp",
            name="auth-pre-signup",
            code=code,
            handler="portal.triggers.pre_signup.handler",
            description="Pauses sign-ups and links Google to verified e-mail accounts",
            environment=env,
        )
        post_confirmation = StandardFunction(
            self,
            "PostConfirmation",
            name="auth-post-confirmation",
            code=code,
            handler="portal.triggers.post_confirmation.handler",
            description="Gives new people the default role and creates their profile",
            environment=env,
        )
        data.settings_table.grant(pre_signup.role, "dynamodb:GetItem")
        data.settings_table.grant(post_confirmation.role, "dynamodb:GetItem")
        data.users_table.grant(post_confirmation.role, "dynamodb:PutItem")
        # The pool ARN would make a cycle (pool -> trigger -> role -> pool), so the triggers
        # may act on any pool in this account and region. There is only one.
        any_pool = f"arn:aws:cognito-idp:{self.region}:{self.account}:userpool/*"
        pre_signup.role.add_to_policy(
            iam.PolicyStatement(
                actions=["cognito-idp:ListUsers", "cognito-idp:AdminLinkProviderForUser"],
                resources=[any_pool],
            )
        )
        post_confirmation.role.add_to_policy(
            iam.PolicyStatement(actions=["cognito-idp:AdminAddUserToGroup"], resources=[any_pool])
        )
        for fn in (pre_signup, post_confirmation):
            Validations.of(fn.role).acknowledge(
                Acknowledgment(
                    id="AwsSolutions-IAM5",
                    reason="Triggers cannot name the pool that invokes them without a "
                    "dependency cycle; the wildcard covers user pools in this account and "
                    "region only, and there is one.",
                )
            )

        self.user_pool = cognito.UserPool(
            self,
            "UserPool",
            user_pool_name=self._name("auth", "users"),
            feature_plan=cognito.FeaturePlan.ESSENTIALS,
            self_sign_up_enabled=True,
            sign_in_aliases=cognito.SignInAliases(email=True),
            sign_in_case_sensitive=False,
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            keep_original=cognito.KeepOriginalAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True),
                fullname=cognito.StandardAttribute(required=False, mutable=True),
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=12,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=True,
                temp_password_validity=Duration.days(3),
            ),
            sign_in_policy=cognito.SignInPolicy(
                allowed_first_auth_factors=cognito.AllowedFirstAuthFactors(
                    password=True, passkey=True
                )
            ),
            passkey_relying_party_id=self.auth_domain,
            passkey_user_verification=cognito.PasskeyUserVerification.PREFERRED,
            mfa=cognito.Mfa.OPTIONAL,
            mfa_second_factor=cognito.MfaSecondFactor(sms=False, otp=True),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            lambda_triggers=cognito.UserPoolTriggers(
                pre_sign_up=pre_signup.function,
                post_confirmation=post_confirmation.function,
            ),
            deletion_protection=settings.env == "prod",
            removal_policy=RemovalPolicy.RETAIN,
        )
        Validations.of(self.user_pool).acknowledge(
            Acknowledgment(
                id="AwsSolutions-COG2",
                reason="MFA is optional: passkeys and Google sign-in already resist phishing, "
                "and the few people here can turn on an authenticator app.",
            ),
            Acknowledgment(
                id="AwsSolutions-COG8",
                reason="The Plus plan (threat protection) costs far more than the 3 EUR budget.",
            ),
        )

        for group, precedence in GROUPS.items():
            cognito.CfnUserPoolGroup(
                self,
                f"Group{group.title()}",
                user_pool_id=self.user_pool.user_pool_id,
                group_name=group,
                precedence=precedence,
                description=f"Portal role: {group}",
            )

        providers = [cognito.UserPoolClientIdentityProvider.COGNITO]
        if google_idp:
            providers.append(cognito.UserPoolClientIdentityProvider.GOOGLE)
        self.client = self.user_pool.add_client(
            "DashboardClient",
            user_pool_client_name=self._name("auth", "dashboard"),
            generate_secret=False,
            auth_flows=cognito.AuthFlow(user_srp=True, user=True),
            o_auth=cognito.OAuthSettings(
                flows=cognito.OAuthFlows(authorization_code_grant=True),
                scopes=[
                    cognito.OAuthScope.OPENID,
                    cognito.OAuthScope.EMAIL,
                    cognito.OAuthScope.PROFILE,
                ],
                callback_urls=[f"{app_url}/auth/callback", f"{LOCAL_APP}/auth/callback"],
                logout_urls=[f"{app_url}/", f"{LOCAL_APP}/"],
            ),
            supported_identity_providers=providers,
            prevent_user_existence_errors=True,
            enable_token_revocation=True,
            access_token_validity=Duration.hours(1),
            id_token_validity=Duration.hours(1),
            refresh_token_validity=Duration.days(30),
        )

        self.domain = self.user_pool.add_domain(
            "Domain",
            custom_domain=cognito.CustomDomainOptions(
                domain_name=self.auth_domain, certificate=certificate
            ),
            managed_login_version=cognito.ManagedLoginVersion.NEWER_MANAGED_LOGIN,
        )
        # Cognito's default look for now; Phase 2c brings colours and fonts from the tokens.
        branding = cognito.CfnManagedLoginBranding(
            self,
            "Branding",
            user_pool_id=self.user_pool.user_pool_id,
            client_id=self.client.user_pool_client_id,
            use_cognito_provided_values=True,
        )
        branding.node.add_dependency(self.domain)

        self.issuer = (
            f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool.user_pool_id}"
        )
        CfnOutput(self, "UserPoolId", value=self.user_pool.user_pool_id)
        CfnOutput(self, "DashboardClientId", value=self.client.user_pool_client_id)
        CfnOutput(self, "Issuer", value=self.issuer)
        CfnOutput(
            self,
            "SignInDomainTarget",
            value=self.domain.cloud_front_endpoint,
            description=f"Cloudflare: CNAME {self.auth_domain} to this, DNS only (grey cloud)",
        )
