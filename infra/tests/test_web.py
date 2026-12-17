"""Landing site hosting: private bucket, CloudFront, security headers."""

from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from aws_cdk.assertions import Match, Template
from tiagosr_infra.naming import resource_name
from tiagosr_infra.stacks.web import REPO_ROOT, REWRITE_FUNCTION, content_security_policy

ACCOUNT = "123456789012"


@pytest.fixture(scope="module")
def web(templates: dict[str, Template]) -> Template:
    return templates["Web"]


def test_bucket_is_private_encrypted_and_kept(web: Template) -> None:
    web.has_resource(
        "AWS::S3::Bucket",
        {
            "Properties": {
                "BucketName": resource_name(ACCOUNT, "eu-south-2", "storage", "site"),
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True,
                    "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True,
                    "RestrictPublicBuckets": True,
                },
                "BucketEncryption": Match.any_value(),
            },
            "DeletionPolicy": "Retain",
            "UpdateReplacePolicy": "Retain",
        },
    )


def test_distribution(web: Template) -> None:
    web.has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": Match.object_like(
                {
                    "Aliases": ["tiagosr.pt", "www.tiagosr.pt"],
                    "HttpVersion": "http2and3",
                    "PriceClass": "PriceClass_100",
                    "ViewerCertificate": Match.object_like(
                        {"MinimumProtocolVersion": "TLSv1.2_2021", "SslSupportMethod": "sni-only"}
                    ),
                    "DefaultCacheBehavior": Match.object_like(
                        {
                            "ViewerProtocolPolicy": "redirect-to-https",
                            "FunctionAssociations": [
                                Match.object_like({"EventType": "viewer-request"})
                            ],
                        }
                    ),
                    "Origins": [
                        Match.object_like(
                            {"OriginPath": "/landing", "S3OriginConfig": Match.any_value()}
                        )
                    ],
                }
            )
        },
    )


def test_certificate_comes_from_us_east_1(web: Template) -> None:
    distributions = web.find_resources("AWS::CloudFront::Distribution").values()
    assert len(distributions) == 2
    for dist in distributions:
        viewer = dist["Properties"]["DistributionConfig"]["ViewerCertificate"]
        assert viewer["AcmCertificateArn"]["Fn::GetStackOutput"]["Region"] == "us-east-1"


def test_csp_hashes_the_theme_script() -> None:
    script = REPO_ROOT / "frontend/packages/design-tokens/src/theme-init.js"
    digest = base64.b64encode(hashlib.sha256(script.read_bytes()).digest()).decode()
    csp = content_security_policy()
    assert f"'sha256-{digest}'" in csp
    assert "unsafe-inline" not in csp
    assert csp.startswith("default-src 'none'")


def test_security_headers_policy(web: Template) -> None:
    web.has_resource_properties(
        "AWS::CloudFront::ResponseHeadersPolicy",
        {
            "ResponseHeadersPolicyConfig": Match.object_like(
                {
                    "SecurityHeadersConfig": Match.object_like(
                        {
                            "ContentSecurityPolicy": {
                                "ContentSecurityPolicy": content_security_policy(),
                                "Override": True,
                            },
                            "StrictTransportSecurity": Match.object_like(
                                {"AccessControlMaxAgeSec": 63072000, "IncludeSubdomains": True}
                            ),
                            "FrameOptions": {"FrameOption": "DENY", "Override": True},
                        }
                    )
                }
            )
        },
    )


def test_csp_matches_the_local_test_server() -> None:
    """The Node helper (used by Playwright and Lighthouse) builds the same policy."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = (
        "import('./frontend/landing/scripts/headers.mjs')"
        ".then(m => console.log(m.securityHeaders()['content-security-policy']))"
    )
    out = subprocess.run(  # noqa: S603
        [node, "--input-type=module", "-e", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip() == content_security_policy()


@pytest.mark.parametrize(
    ("host", "uri", "expected"),
    [
        ("tiagosr.pt", "/", {"uri": "/index.html"}),
        ("tiagosr.pt", "/about", {"uri": "/about/index.html"}),
        ("tiagosr.pt", "/about/", {"uri": "/about/index.html"}),
        ("tiagosr.pt", "/_astro/a.css", {"uri": "/_astro/a.css"}),
        ("www.tiagosr.pt", "/about", {"statusCode": 301, "location": "https://tiagosr.pt/about"}),
    ],
)
def test_rewrite_function(host: str, uri: str, expected: dict[str, object]) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    event = {"request": {"uri": uri, "headers": {"host": {"value": host}}}}
    script = f"{REWRITE_FUNCTION}\nconsole.log(JSON.stringify(handler({json.dumps(event)})));"
    out = subprocess.run(  # noqa: S603
        [node, "-e", script], capture_output=True, text=True, check=True
    )
    result = json.loads(out.stdout)
    if "statusCode" in expected:
        assert result["statusCode"] == expected["statusCode"]
        assert result["headers"]["location"]["value"] == expected["location"]
    else:
        assert result["uri"] == expected["uri"]


def test_web_stack_reads_headers_from_the_shared_file() -> None:
    config = json.loads((REPO_ROOT / "frontend/landing/security-headers.json").read_text())
    assert Path(REPO_ROOT / config["inlineScripts"][0]).exists()


def test_dashboard_distribution(web: Template) -> None:
    web.has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": Match.object_like(
                {
                    "Aliases": ["app.tiagosr.pt"],
                    "Origins": [Match.object_like({"OriginPath": "/app"})],
                    "DefaultCacheBehavior": Match.object_like(
                        {"ViewerProtocolPolicy": "redirect-to-https"}
                    ),
                }
            )
        },
    )


def test_dashboard_csp_allows_only_the_api_and_sign_in() -> None:
    from tiagosr_infra.stacks.web import APP_HEADERS

    csp = content_security_policy(APP_HEADERS)
    connect = next(d for d in csp.split("; ") if d.startswith("connect-src"))
    assert connect.split()[1:] == [
        "'self'",
        "https://api.tiagosr.pt",
        "https://auth.tiagosr.pt",
        "https://cognito-idp.eu-south-2.amazonaws.com",
    ]
    assert "unsafe" not in csp
    assert "script-src 'self' 'sha256-" in csp


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_spa_function_rewrites_routes_not_files(tmp_path: Path) -> None:
    from tiagosr_infra.stacks.web import SPA_FUNCTION

    script = tmp_path / "spa.js"
    script.write_text(
        SPA_FUNCTION
        + "\nfor (const uri of ['/', '/admin', '/lists/abc', '/assets/app.js', '/config.json'])"
        + " console.log(handler({request: {uri}}).uri);"
    )
    node = shutil.which("node") or "node"
    out = subprocess.run([node, str(script)], check=True, capture_output=True, text=True)  # noqa: S603
    assert out.stdout.split() == [
        "/index.html",
        "/index.html",
        "/index.html",
        "/assets/app.js",
        "/config.json",
    ]
