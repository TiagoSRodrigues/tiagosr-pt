"""Cost guards and CI access: budgets, the 10 EUR API kill switch, anomaly detection,
alarms and the GitHub Actions OIDC roles.

Lives in us-east-1 because AWS billing (Budgets, Cost Explorer, Cost Anomaly Detection) is
anchored there. The kill switch function reaches the API in eu-south-2 across regions.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aws_cdk import Acknowledgment, CfnOutput, Duration, Validations
from aws_cdk import aws_budgets as budgets
from aws_cdk import aws_ce as ce
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_iam as iam
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as subs
from constructs import Construct

from ..base import TiagosrStack
from ..config import Settings
from ..constructs import StandardFunction
from ..naming import resource_name

FUNCTIONS_DIR = Path(__file__).resolve().parents[2] / "functions"
GITHUB_OIDC_URL = "token.actions.githubusercontent.com"
CDK_QUALIFIER = "hnb659fds"


class OpsStack(TiagosrStack):
    def __init__(self, scope: Construct, construct_id: str, *, settings: Settings, **kwargs: Any):
        super().__init__(
            scope,
            construct_id,
            settings=settings,
            name="ops",
            component="backend",
            region=settings.global_region,
            description="tiagosr.pt: budgets, API kill switch, cost alerts, GitHub OIDC roles",
            **kwargs,
        )
        # The alert address lives in an SSM parameter created once by scripts/bootstrap.sh.
        # CloudFormation resolves it at deploy time, so it is in no template or diff.
        self.alert_email_parameter = self._name("param", "alert-email")
        self.alert_email = f"{{{{resolve:ssm:{self.alert_email_parameter}}}}}"
        self.alerts_topic = self._alerts_topic()
        self.kill_switch = self._kill_switch()
        self._budgets()
        self._anomaly_detection()
        self._github_roles()

    # Notifications -----------------------------------------------------------------

    def _alerts_topic(self) -> sns.Topic:
        topic = sns.Topic(
            self,
            "AlertsTopic",
            topic_name=self._name("ops", "alerts"),
            display_name="tiagosr.pt alerts",
            enforce_ssl=True,
        )
        topic.add_subscription(subs.EmailSubscription(self.alert_email))
        topic.add_to_resource_policy(
            iam.PolicyStatement(
                sid="AllowCloudWatchAlarms",
                principals=[iam.ServicePrincipal("cloudwatch.amazonaws.com")],
                actions=["sns:Publish"],
                resources=[topic.topic_arn],
                conditions={"StringEquals": {"aws:SourceAccount": self.account}},
            )
        )
        Validations.of(topic).acknowledge(
            Acknowledgment(
                id="AwsSolutions-SNS2",
                reason="Alert messages hold no sensitive data; an AWS-managed SNS key "
                "would block CloudWatch from publishing and a customer key costs 1 USD/month.",
            )
        )
        return topic

    # Kill switch -------------------------------------------------------------------

    def _kill_switch(self) -> StandardFunction:
        s = self.settings
        api_name = resource_name(s.account, s.primary_region, "api", "http")
        fn = StandardFunction(
            self,
            "KillSwitch",
            name="killswitch",
            code_path=str(FUNCTIONS_DIR / "kill_switch"),
            handler="handler.handler",
            description="Sets the HTTP API throttling to zero when spend reaches the hard limit",
            environment={
                "API_NAME": api_name,
                "API_REGION": s.primary_region,
                "ALERTS_TOPIC_ARN": self.alerts_topic.topic_arn,
                "NORMAL_RATE_LIMIT": str(s.api_throttle.rate_limit),
                "NORMAL_BURST_LIMIT": str(s.api_throttle.burst_limit),
            },
            timeout_seconds=30,
        )
        api_arn_base = f"arn:aws:apigateway:{s.primary_region}::/apis"
        fn.role.add_to_policy(
            iam.PolicyStatement(
                sid="FindApis",
                actions=["apigateway:GET"],
                resources=[api_arn_base, f"{api_arn_base}/*/stages", f"{api_arn_base}/*/stages/*"],
            )
        )
        fn.role.add_to_policy(
            iam.PolicyStatement(
                sid="ThrottleStages",
                actions=["apigateway:PATCH"],
                resources=[f"{api_arn_base}/*/stages/*"],
            )
        )
        self.alerts_topic.grant_publish(fn.role)
        Validations.of(fn.role).acknowledge(
            Acknowledgment(
                id="AwsSolutions-IAM5",
                reason="The API id is only known after the API stack exists; the function "
                "finds it by name, so it may read and throttle any HTTP API stage in the "
                "primary region. Log stream ARNs are unknown before creation.",
            )
        )

        self.kill_switch_topic = sns.Topic(
            self,
            "KillSwitchTopic",
            topic_name=self._name("ops", "killswitch"),
            display_name="tiagosr.pt API kill switch",
            enforce_ssl=True,
        )
        self.kill_switch_topic.add_to_resource_policy(
            iam.PolicyStatement(
                sid="AllowBudgets",
                principals=[iam.ServicePrincipal("budgets.amazonaws.com")],
                actions=["sns:Publish"],
                resources=[self.kill_switch_topic.topic_arn],
                conditions={"StringEquals": {"aws:SourceAccount": self.account}},
            )
        )
        self.kill_switch_topic.add_subscription(subs.LambdaSubscription(fn.function))
        Validations.of(self.kill_switch_topic).acknowledge(
            Acknowledgment(
                id="AwsSolutions-SNS2",
                reason="Budget notifications hold no sensitive data, and AWS Budgets "
                "cannot publish to a topic encrypted with an AWS-managed key.",
            )
        )

        errors_alarm = cloudwatch.Alarm(
            self,
            "KillSwitchErrors",
            alarm_name=self._name("ops", "killswitch-errors"),
            alarm_description="The API kill switch failed: the API may still be running.",
            metric=fn.function.metric_errors(period=Duration.minutes(5)),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        errors_alarm.add_alarm_action(cw_actions.SnsAction(self.alerts_topic))

        CfnOutput(self, "KillSwitchFunctionName", value=fn.function.function_name)
        return fn

    # Budgets -----------------------------------------------------------------------

    def _budgets(self) -> None:
        b = self.settings.budget
        email = budgets.CfnBudget.SubscriberProperty(
            subscription_type="EMAIL", address=self.alert_email
        )

        def notification(
            threshold: float, threshold_type: str, notification_type: str = "ACTUAL"
        ) -> budgets.CfnBudget.NotificationWithSubscribersProperty:
            return budgets.CfnBudget.NotificationWithSubscribersProperty(
                notification=budgets.CfnBudget.NotificationProperty(
                    comparison_operator="GREATER_THAN",
                    notification_type=notification_type,
                    threshold=threshold,
                    threshold_type=threshold_type,
                ),
                subscribers=[email],
            )

        # Budgets allows five notifications per budget, so alerts and the kill switch are
        # two budgets. Both are free (budgets without actions cost nothing).
        alerts = [notification(b.to_usd(b.first_alert_eur), "ABSOLUTE_VALUE")]
        alerts += [notification(p, "PERCENTAGE") for p in b.alert_percentages]
        alerts.append(notification(100, "PERCENTAGE", "FORECASTED"))
        budgets.CfnBudget(
            self,
            "MonthlyBudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name=self._name("ops", "budget"),
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(
                    amount=b.to_usd(b.monthly_target_eur), unit="USD"
                ),
            ),
            notifications_with_subscribers=alerts,
        )

        kill_budget = budgets.CfnBudget(
            self,
            "KillSwitchBudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name=self._name("ops", "budget-killswitch"),
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(
                    amount=b.to_usd(b.kill_switch_eur), unit="USD"
                ),
            ),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        comparison_operator="GREATER_THAN",
                        notification_type="ACTUAL",
                        threshold=100,
                        threshold_type="PERCENTAGE",
                    ),
                    subscribers=[
                        email,
                        budgets.CfnBudget.SubscriberProperty(
                            subscription_type="SNS", address=self.kill_switch_topic.topic_arn
                        ),
                    ],
                )
            ],
        )
        # Budgets checks it may publish when the budget is created.
        policy = self.kill_switch_topic.node.try_find_child("Policy")
        if policy is not None:
            kill_budget.node.add_dependency(policy)

    # Cost Anomaly Detection --------------------------------------------------------

    def _anomaly_detection(self) -> None:
        monitor_arn = self.settings.existing_anomaly_monitor_arn
        if monitor_arn is None:
            monitor = ce.CfnAnomalyMonitor(
                self,
                "AnomalyMonitor",
                monitor_name=self._name("ops", "anomaly"),
                monitor_type="DIMENSIONAL",
                monitor_dimension="SERVICE",
            )
            monitor_arn = monitor.attr_monitor_arn
        ce.CfnAnomalySubscription(
            self,
            "AnomalySubscription",
            subscription_name=self._name("ops", "anomaly-alerts"),
            frequency="DAILY",
            monitor_arn_list=[monitor_arn],
            subscribers=[
                ce.CfnAnomalySubscription.SubscriberProperty(type="EMAIL", address=self.alert_email)
            ],
            # Alert on anomalies with at least 1 USD of impact.
            threshold_expression=(
                '{"Dimensions":{"Key":"ANOMALY_TOTAL_IMPACT_ABSOLUTE",'
                '"MatchOptions":["GREATER_THAN_OR_EQUAL"],"Values":["1"]}}'
            ),
        )

    # GitHub Actions ----------------------------------------------------------------

    def _github_roles(self) -> None:
        s = self.settings
        provider: iam.IOidcProvider
        if s.existing_github_oidc_provider_arn:
            provider = iam.OidcProviderNative.from_oidc_provider_arn(
                self, "GitHubOidc", s.existing_github_oidc_provider_arn
            )
        else:
            provider = iam.OidcProviderNative(
                self,
                "GitHubOidc",
                url=f"https://{GITHUB_OIDC_URL}",
                client_ids=["sts.amazonaws.com"],
            )

        def github_principal(subject: str) -> iam.WebIdentityPrincipal:
            return iam.WebIdentityPrincipal(
                provider.oidc_provider_arn,
                conditions={
                    "StringEquals": {
                        f"{GITHUB_OIDC_URL}:aud": "sts.amazonaws.com",
                        f"{GITHUB_OIDC_URL}:sub": subject,
                    }
                },
            )

        def cdk_roles(*kinds: str) -> list[str]:
            return [
                f"arn:aws:iam::{s.account}:role/cdk-{CDK_QUALIFIER}-{kind}-role-{s.account}-{region}"
                for kind in kinds
                for region in (s.primary_region, s.global_region)
            ]

        # Deploys: only jobs in the protected "prod" environment of this repository.
        deploy_role = iam.Role(
            self,
            "GitHubDeployRole",
            role_name=self._name("iam", "github-deploy"),
            description="GitHub Actions deploys from the prod environment: assumes the CDK "
            "bootstrap roles and publishes the built sites",
            assumed_by=github_principal(f"repo:{s.github_repo}:environment:prod"),
            max_session_duration=Duration.hours(1),
        )
        deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="AssumeCdkRoles",
                actions=["sts:AssumeRole", "sts:TagSession"],
                resources=cdk_roles("deploy", "file-publishing", "image-publishing", "lookup"),
            )
        )

        # Publishing the built sites after the CDK deploy (scripts/publish-site.sh).
        site_bucket = resource_name(s.account, s.primary_region, "storage", "site")
        web_stack = resource_name(s.account, s.primary_region, "stack", "web")
        deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="ReadWebStackOutputs",
                actions=["cloudformation:DescribeStacks"],
                resources=[
                    f"arn:aws:cloudformation:{s.primary_region}:{s.account}:stack/{web_stack}/*"
                ],
            )
        )
        deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="ListSiteBucket",
                actions=["s3:ListBucket"],
                resources=[f"arn:aws:s3:::{site_bucket}"],
            )
        )
        deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="WriteSiteContent",
                actions=["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
                resources=[
                    f"arn:aws:s3:::{site_bucket}/{prefix}/*" for prefix in ("landing", "app")
                ],
            )
        )
        deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="InvalidateSiteCache",
                actions=["cloudfront:CreateInvalidation", "cloudfront:GetInvalidation"],
                resources=[f"arn:aws:cloudfront::{s.account}:distribution/*"],
            )
        )
        Validations.of(deploy_role).acknowledge(
            Acknowledgment(
                id="AwsSolutions-IAM5",
                reason="Site publishing writes any object under the landing/ and app/ prefixes "
                "of the site bucket, and invalidates CloudFront caches; distribution ids are "
                "only known after the web stack exists. The CDK bootstrap roles are named by "
                "pattern.",
            )
        )

        # Pull requests: read-only, for `cdk diff` comments.
        diff_role = iam.Role(
            self,
            "GitHubDiffRole",
            role_name=self._name("iam", "github-diff"),
            description="GitHub Actions on pull requests; can only assume the CDK lookup role "
            "(read-only) to post cdk diff",
            assumed_by=github_principal(f"repo:{s.github_repo}:pull_request"),
            max_session_duration=Duration.hours(1),
        )
        diff_role.add_to_policy(
            iam.PolicyStatement(
                sid="AssumeCdkLookupRole",
                actions=["sts:AssumeRole", "sts:TagSession"],
                resources=cdk_roles("lookup"),
            )
        )

        CfnOutput(self, "GitHubDeployRoleArn", value=deploy_role.role_arn)
        CfnOutput(self, "GitHubDiffRoleArn", value=diff_role.role_arn)
