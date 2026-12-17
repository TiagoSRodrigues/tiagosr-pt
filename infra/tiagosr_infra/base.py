"""Base stack every tiagosr stack extends: mandatory tags and resource names."""

from __future__ import annotations

from typing import Any, Literal

from aws_cdk import Environment, Stack, Tags
from constructs import Construct

from .config import PROJECT, Settings
from .naming import resource_name

TagComponent = Literal["database", "frontend", "backend", "auth", "api"]
TAG_COMPONENTS: tuple[str, ...] = ("database", "frontend", "backend", "auth", "api")

MANDATORY_TAGS: tuple[str, ...] = (
    "env",
    "project",
    "app",
    "version",
    "component",
    "managedBy",
    "Monitoring",
    "AutoShutdown",
    "Patch",
)


class TiagosrStack(Stack):
    """A stack named and tagged by the project rules.

    ``name`` is the short stack name (``ops`` becomes ``8d6f4-c800b-tiagosr-stack-ops``),
    ``component`` is the value of the ``component`` tag on every resource in the stack.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        settings: Settings,
        name: str,
        component: TagComponent,
        region: str,
        **kwargs: Any,
    ) -> None:
        if component not in TAG_COMPONENTS:
            raise ValueError(f"component tag must be one of {', '.join(TAG_COMPONENTS)}")
        self.settings = settings
        self.tag_component = component
        stack_name = resource_name(settings.account, region, "stack", name)
        super().__init__(
            scope,
            construct_id,
            stack_name=stack_name,
            env=Environment(account=settings.account, region=region),
            termination_protection=settings.env == "prod",
            **kwargs,
        )
        self._apply_tags()

    def _name(self, component: str, name: str, *, hyphens: bool | None = None) -> str:
        """Name a resource in this stack's account and region."""
        return resource_name(self.settings.account, self.region, component, name, hyphens=hyphens)

    def _apply_tags(self) -> None:
        """Add the nine mandatory tags to every taggable resource in the stack."""
        s = self.settings
        tags = {
            "env": s.env,
            "project": PROJECT,
            "app": s.app,
            "version": s.version,
            "component": self.tag_component,
            "managedBy": "cdk",
            "Monitoring": s.monitoring,
            "AutoShutdown": s.auto_shutdown,
            "Patch": s.patch,
        }
        for key, value in tags.items():
            Tags.of(self).add(key, value)
