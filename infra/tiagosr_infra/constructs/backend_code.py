"""Lambda code for the backend package (``backend/portal``) and its dependencies.

Bundled with uv on the machine running ``cdk synth``: dependencies are installed as arm64
manylinux wheels for Python 3.13, so no Docker is needed, and the ``portal`` package is
copied next to them without its local-only module. If uv is missing, CDK falls back to
the official Lambda Python image in Docker. Tests skip bundling (see infra/tests/conftest.py).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, cast

import jsii
from aws_cdk import BundlingOptions, ILocalBundling
from aws_cdk import aws_lambda as lambda_

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND = REPO_ROOT / "backend"
# Only ever used on a laptop: mock sign-in (imports pyjwt) and the demo data seed.
LOCAL_ONLY = ("local.py", "local_seed.py")
EXCLUDE = ["tests", "**/__pycache__", ".pytest_cache", "*.egg-info", "dist"]


def _uv() -> str:
    uv = shutil.which("uv")
    if uv is None:
        raise FileNotFoundError("uv is not installed")
    return uv


def _requirements() -> str:
    result = subprocess.run(  # noqa: S603 - fixed arguments, no shell
        [
            _uv(),
            "export",
            "--color",
            "never",  # the CDK CLI forces colour, which would end up in the file
            "--package",
            "tiagosr-backend",
            "--frozen",
            "--no-dev",
            "--no-hashes",
            "--no-emit-workspace",
            "--no-header",
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    # boto3 and botocore come with the Lambda runtime.
    lines = [
        line
        for line in result.stdout.splitlines()
        if line.strip() and not line.lstrip().startswith(("#", "boto3", "botocore", "s3transfer"))
    ]
    return "\n".join(lines) + "\n"


def install(output_dir: Path) -> None:
    """Write the Lambda package into ``output_dir``."""
    with tempfile.TemporaryDirectory() as tmp:
        requirements = Path(tmp) / "requirements.txt"
        requirements.write_text(_requirements())
        result = subprocess.run(  # noqa: S603 - fixed arguments, no shell
            [
                _uv(),
                "pip",
                "install",
                "--color",
                "never",
                "--quiet",
                "--requirement",
                str(requirements),
                "--target",
                str(output_dir),
                "--python-platform",
                "aarch64-manylinux2014",
                "--python-version",
                "3.13",
                "--only-binary",
                ":all:",
                "--no-compile",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"uv pip install failed:\n{result.stderr}")
    shutil.copytree(
        BACKEND / "portal",
        output_dir / "portal",
        ignore=shutil.ignore_patterns("__pycache__", *LOCAL_ONLY),
        dirs_exist_ok=True,
    )


@jsii.implements(ILocalBundling)
class _UvBundling:
    def try_bundle(self, output_dir: str, options: Any) -> bool:
        if shutil.which("uv") is None:
            return False
        install(Path(output_dir))
        return True


DOCKER_COMMAND = [
    "bash",
    "-c",
    "pip install --quiet --no-compile --target /asset-output fastapi mangum pydantic "
    "&& cp -r portal /asset-output/ "
    "&& rm -f /asset-output/portal/local.py /asset-output/portal/local_seed.py",
]


def backend_code() -> lambda_.Code:
    """The backend asset. Create one per stack and share it between that stack's functions:
    an asset belongs to a single stack."""
    return lambda_.Code.from_asset(
        str(BACKEND),
        exclude=EXCLUDE,
        bundling=BundlingOptions(
            image=lambda_.Runtime.PYTHON_3_13.bundling_image,
            command=DOCKER_COMMAND,
            # jsii passes the options as one positional struct, unlike the typed protocol.
            local=cast(ILocalBundling, _UvBundling()),
        ),
    )
