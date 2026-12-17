"""Third-party API keys, from SSM Parameter Store (SecureString). Never in code or templates.

In AWS a function gets the parameter's name (``<NAME>_PARAM``) and reads the value once per
container. Locally the value itself may be set as ``<NAME>`` (e.g. ``TMDB_API_KEY``).
"""

from __future__ import annotations

import os
from functools import lru_cache

import boto3

from .config import get_config


class NotConfigured(Exception):  # noqa: N818 - reads better at the call site
    pass


@lru_cache(maxsize=8)
def secret(name: str) -> str:
    config = get_config()
    if config.is_local:
        value = os.environ.get(name)
        if not value:
            raise NotConfigured(name)
        return value
    parameter = os.environ.get(f"{name}_PARAM")
    if not parameter:
        raise NotConfigured(name)
    ssm = boto3.client("ssm", region_name=config.region)
    result = ssm.get_parameter(Name=parameter, WithDecryption=True)
    return str(result["Parameter"]["Value"])
