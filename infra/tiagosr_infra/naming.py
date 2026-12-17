"""Resource naming: ``<md5(account)[:5]>_<md5(region)[:5]>_tiagosr_<component>_<name>``.

Both hashes are the first five hex characters of an MD5 digest, so the name carries no
hyphenated region and underscores only ever separate parts. S3 buckets and CloudFormation
stacks do not allow underscores, so for those the same parts are joined with hyphens.

CloudFormation stack names must also start with a letter, and the account hash can start
with a digit (it does for the production account), so stack names lead with the project:
``tiagosr-<account hash>-<region hash>-stack-<name>``.
"""

from __future__ import annotations

import hashlib
import re
from typing import Literal

from .config import PROJECT

Component = Literal[
    "db",
    "storage",
    "fn",
    "api",
    "auth",
    "cdn",
    "cert",
    "iam",
    "param",
    "ops",
    "stack",
    "vpc",
]
COMPONENTS: tuple[str, ...] = (
    "db",
    "storage",
    "fn",
    "api",
    "auth",
    "cdn",
    "cert",
    "iam",
    "param",
    "ops",
    "stack",
    "vpc",
)
# Components whose AWS names forbid underscores.
HYPHEN_COMPONENTS: frozenset[str] = frozenset({"storage", "stack"})

NAME_PART_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_LENGTH = 63  # S3 bucket limit; IAM roles and Lambda functions allow 64.

# Any name built by ``resource_name``; tests use it to check every named resource.
NAME_RE = re.compile(
    rf"^[0-9a-f]{{5}}([_-])[0-9a-f]{{5}}\1{PROJECT}\1(?:{'|'.join(COMPONENTS)})\1[a-z0-9-]+$"
)
STACK_NAME_RE = re.compile(rf"^{PROJECT}-[0-9a-f]{{5}}-[0-9a-f]{{5}}-stack-[a-z0-9-]+$")


def short_hash(value: str) -> str:
    """First five hex characters of the MD5 of ``value`` (not used for security)."""
    return hashlib.md5(value.encode(), usedforsecurity=False).hexdigest()[:5]


def resource_name(
    account: str,
    region: str,
    component: str,
    name: str,
    *,
    hyphens: bool | None = None,
) -> str:
    """Build a resource name.

    ``hyphens`` defaults to True for S3 buckets (``storage``) and stacks (``stack``).
    """
    if component not in COMPONENTS:
        raise ValueError(f"unknown component {component!r}; use one of {', '.join(COMPONENTS)}")
    if not NAME_PART_RE.match(name):
        raise ValueError(f"name {name!r} must be lowercase letters and digits joined by hyphens")
    if hyphens is None:
        hyphens = component in HYPHEN_COMPONENTS
    sep = "-" if hyphens else "_"
    hashes = (short_hash(account), short_hash(region))
    if component == "stack":
        parts = (PROJECT, *hashes, component, name)
    else:
        parts = (*hashes, PROJECT, component, name)
    result = sep.join(parts)
    if len(result) > MAX_LENGTH:
        raise ValueError(f"name {result!r} is longer than {MAX_LENGTH} characters")
    return result
