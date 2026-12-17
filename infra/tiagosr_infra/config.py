"""Settings for every stack, read once from CDK context and environment variables.

Values that change per deploy (account, version) come from CDK context (``-c key=value``) or
environment variables, never from the repository: the repository is public, so the account
id stays out of it. The alert e-mail address is not even in the templates: stacks read it
at deploy time from an SSM parameter (see ``OpsStack``), so it never shows in a public
``cdk diff`` comment either.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Literal

from constructs import Node

EnvTag = Literal["dev", "qa", "prod"]
MonitoringTag = Literal["basic", "enhanced", "none"]
AutoShutdownTag = Literal["false", "true", "weekends"]
PatchTag = Literal["scheduled", "immediate", "manual"]

ENV_VALUES: tuple[str, ...] = ("dev", "qa", "prod")
MONITORING_VALUES: tuple[str, ...] = ("basic", "enhanced", "none")
AUTO_SHUTDOWN_VALUES: tuple[str, ...] = ("false", "true", "weekends")
PATCH_VALUES: tuple[str, ...] = ("scheduled", "immediate", "manual")

VERSION_RE = re.compile(r"^v\d+\.\d+\.\d+$")
ACCOUNT_RE = re.compile(r"^\d{12}$")

PROJECT = "tiagosr"
PRIMARY_REGION = "eu-south-2"
# CloudFront certificates, the Cognito custom domain certificate and billing (Budgets,
# Cost Anomaly Detection) all live in us-east-1.
GLOBAL_REGION = "us-east-1"
GITHUB_REPO = "TiagoSRodrigues/tiagosr-pt"
DOMAIN = "tiagosr.pt"


class ConfigError(ValueError):
    """Raised when a required setting is missing or invalid."""


@dataclass(frozen=True)
class BudgetSettings:
    """Cost guard thresholds, in EUR. AWS Budgets only works in USD, see ``to_usd``."""

    monthly_target_eur: float = 3.0
    first_alert_eur: float = 1.0
    alert_percentages: tuple[int, ...] = (50, 80, 100)
    kill_switch_eur: float = 10.0
    # How many USD one EUR buys. Budgets are set in USD, so EUR limits are converted with
    # this rate. Rounded up on purpose: a slightly high rate makes alerts fire slightly late,
    # never early. Review it when the euro moves a lot.
    usd_per_eur: float = 1.05

    def to_usd(self, eur: float) -> float:
        return round(eur * self.usd_per_eur, 2)


@dataclass(frozen=True)
class ApiThrottle:
    """Normal HTTP API stage throttling; the kill switch sets both to zero."""

    rate_limit: int = 20
    burst_limit: int = 40


@dataclass(frozen=True)
class Settings:
    account: str
    env: EnvTag = "prod"
    app: str = PROJECT
    version: str = "v1.0.0"
    monitoring: MonitoringTag = "basic"
    auto_shutdown: AutoShutdownTag = "false"
    patch: PatchTag = "scheduled"
    primary_region: str = PRIMARY_REGION
    global_region: str = GLOBAL_REGION
    github_repo: str = GITHUB_REPO
    domain: str = DOMAIN
    budget: BudgetSettings = BudgetSettings()
    api_throttle: ApiThrottle = ApiThrottle()
    # Only one GitHub OIDC provider and one dimensional SERVICE anomaly monitor can exist per
    # account. When they already exist, pass their ARNs so the stack reuses them.
    existing_github_oidc_provider_arn: str | None = None
    existing_anomaly_monitor_arn: str | None = None

    def __post_init__(self) -> None:
        if not ACCOUNT_RE.match(self.account):
            raise ConfigError(f"account must be a 12-digit AWS account id, got {self.account!r}")
        _check_choice("env", self.env, ENV_VALUES)
        _check_choice("monitoring", self.monitoring, MONITORING_VALUES)
        _check_choice("autoShutdown", self.auto_shutdown, AUTO_SHUTDOWN_VALUES)
        _check_choice("patch", self.patch, PATCH_VALUES)
        if not VERSION_RE.match(self.version):
            raise ConfigError(f"version must look like vX.Y.Z, got {self.version!r}")
        if not re.fullmatch(r"[a-z0-9-]+", self.app):
            raise ConfigError("app must be lowercase letters, digits and hyphens")

    @classmethod
    def from_context(cls, node: Node) -> Settings:
        """Build settings from ``-c`` context values, falling back to environment variables."""

        def get(key: str, env_var: str | None = None) -> str | None:
            value = node.try_get_context(key)
            if value is None and env_var:
                value = os.environ.get(env_var)
            return None if value in (None, "") else str(value)

        account = get("account", "CDK_DEFAULT_ACCOUNT")
        if account is None:
            raise ConfigError(
                "No AWS account: sign in to AWS (CDK_DEFAULT_ACCOUNT) or pass -c account=<id>"
            )

        optional: dict[str, Any] = {}
        for attr, key, env_var in (
            ("env", "env", None),
            ("app", "app", None),
            ("version", "version", "TIAGOSR_VERSION"),
            ("monitoring", "monitoring", None),
            ("auto_shutdown", "autoShutdown", None),
            ("patch", "patch", None),
            ("existing_github_oidc_provider_arn", "githubOidcProviderArn", None),
            ("existing_anomaly_monitor_arn", "anomalyMonitorArn", None),
        ):
            value = get(key, env_var)
            if value is not None:
                optional[attr] = value

        return cls(account=account, **optional)


def _check_choice(name: str, value: str, allowed: tuple[str, ...]) -> None:
    if value not in allowed:
        raise ConfigError(f"{name} must be one of {', '.join(allowed)}, got {value!r}")
