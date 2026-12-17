"""Lambda function with its own named role and a log group kept for 14 days."""

from __future__ import annotations

from collections.abc import Mapping

from aws_cdk import Acknowledgment, Duration, RemovalPolicy, Stack, Validations
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct

from ..base import TiagosrStack

LOG_RETENTION = logs.RetentionDays.TWO_WEEKS
# The plan pins Python 3.13 for every function, matching the local toolchain.
RUNTIME = lambda_.Runtime.PYTHON_3_13


class StandardFunction(Construct):
    """Python 3.13 arm64 Lambda named ``..._fn_<name>`` with role ``..._iam_fn-<name>``.

    The role starts with no permissions except writing its own log group; callers grant
    exactly what the function needs.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        name: str,
        code_path: str | None = None,
        code: lambda_.Code | None = None,
        handler: str,
        description: str,
        environment: Mapping[str, str] | None = None,
        timeout_seconds: int = 10,
        memory_size: int = 256,
        reserved_concurrency: int | None = None,
    ) -> None:
        if (code is None) == (code_path is None):
            raise ValueError("pass exactly one of code or code_path")
        super().__init__(scope, construct_id)
        stack = Stack.of(self)
        if not isinstance(stack, TiagosrStack):
            raise TypeError("StandardFunction must live in a TiagosrStack")

        function_name = stack._name("fn", name)
        self.log_group = logs.LogGroup(
            self,
            "Logs",
            log_group_name=f"/aws/lambda/{function_name}",
            retention=LOG_RETENTION,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.role = iam.Role(
            self,
            "Role",
            role_name=stack._name("iam", f"fn-{name}"),
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            description=f"Execution role for {function_name}",
        )
        self.log_group.grant_write(self.role)

        self.function = lambda_.Function(
            self,
            "Function",
            function_name=function_name,
            description=description,
            runtime=RUNTIME,
            architecture=lambda_.Architecture.ARM_64,
            code=code if code is not None else lambda_.Code.from_asset(_required(code_path)),
            handler=handler,
            role=self.role,
            log_group=self.log_group,
            logging_format=lambda_.LoggingFormat.JSON,
            timeout=Duration.seconds(timeout_seconds),
            memory_size=memory_size,
            reserved_concurrent_executions=reserved_concurrency,
            environment=dict(environment or {}),
        )
        Validations.of(self.function).acknowledge(
            Acknowledgment(
                id="AwsSolutions-L1",
                reason="Python 3.13 is pinned project-wide to match local development and CI; "
                "moving to a newer runtime is a deliberate, tested upgrade.",
            )
        )


def _required(value: str | None) -> str:
    if value is None:
        raise ValueError("code_path is required")
    return value
