from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import aws_cdk as cdk
import pytest
from app import build
from aws_cdk.assertions import Template

# Feature flags from cdk.json, so tests synthesize exactly what `cdk synth` does.
FEATURE_FLAGS: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parents[1] / "cdk.json").read_text()
)["context"]
# Fake values: tests never touch a real account.
CONTEXT: dict[str, Any] = {
    **FEATURE_FLAGS,
    "account": "123456789012",
    # Skip Lambda bundling: tests check templates, not packages.
    "aws:cdk:bundling-stacks": [],
}


def make_app(**context: Any) -> cdk.App:
    return cdk.App(context={**CONTEXT, **context})


@pytest.fixture(scope="session")
def stacks() -> dict[str, cdk.Stack]:
    return {stack.node.id: stack for stack in build(make_app())}


@pytest.fixture(scope="session")
def templates(stacks: dict[str, cdk.Stack]) -> dict[str, Template]:
    return {name: Template.from_stack(stack) for name, stack in stacks.items()}


@pytest.fixture(scope="session")
def ops(templates: dict[str, Template]) -> Template:
    return templates["Ops"]
