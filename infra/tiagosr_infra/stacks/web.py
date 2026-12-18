"""Static sites: S3 bucket and CloudFront for tiagosr.pt (landing). The dashboard
(app.tiagosr.pt) joins in Phase 2 as a second distribution on the same bucket.

The bucket is private and reached only through CloudFront Origin Access Control. Security
headers come from frontend/landing/security-headers.json, the same file the local test
server reads, with a sha256 for each inline script computed here from the script file.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
from typing import Any

from aws_cdk import Acknowledgment, CfnOutput, Duration, RemovalPolicy, Tags, Validations
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_s3 as s3
from constructs import Construct

from ..base import TiagosrStack
from ..config import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
LANDING_HEADERS = REPO_ROOT / "frontend" / "landing" / "security-headers.json"
LANDING_PREFIX = "landing"
APP_HEADERS = REPO_ROOT / "frontend" / "dashboard" / "security-headers.json"
APP_PREFIX = "app"

# Viewer-request function: www -> apex redirect, and /path or /path/ -> /path/index.html
# (S3 through OAC has no directory indexes).
REWRITE_FUNCTION = """
function handler(event) {
  var request = event.request;
  var host = request.headers.host ? request.headers.host.value : '';
  if (host.indexOf('www.') === 0) {
    return {
      statusCode: 301,
      statusDescription: 'Moved Permanently',
      headers: { location: { value: 'https://' + host.substring(4) + request.uri } }
    };
  }
  var uri = request.uri;
  if (uri.charAt(uri.length - 1) === '/') {
    request.uri = uri + 'index.html';
  } else if (uri.substring(uri.lastIndexOf('/') + 1).indexOf('.') === -1) {
    request.uri = uri + '/index.html';
  }
  return request;
}
""".strip()


# The dashboard routes in the browser: any path that is not a file gets index.html.
SPA_FUNCTION = """
function handler(event) {
  var request = event.request;
  var last = request.uri.substring(request.uri.lastIndexOf('/') + 1);
  if (last.indexOf('.') === -1) {
    request.uri = '/index.html';
  }
  return request;
}
""".strip()


def script_hash(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).digest()
    return f"'sha256-{base64.b64encode(digest).decode()}'"


def content_security_policy(config_path: Path = LANDING_HEADERS) -> str:
    """Same algorithm as frontend/landing/scripts/headers.mjs."""
    config = json.loads(config_path.read_text())
    directives: dict[str, list[str]] = {
        k: list(v) for k, v in config["contentSecurityPolicy"].items()
    }
    directives["script-src"] += [script_hash(REPO_ROOT / p) for p in config["inlineScripts"]]
    return "; ".join(" ".join([name, *values]) for name, values in directives.items())


class WebStack(TiagosrStack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        settings: Settings,
        certificate: acm.ICertificate,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            settings=settings,
            name="web",
            component="frontend",
            region=settings.primary_region,
            description="tiagosr.pt: site bucket and CloudFront for the landing page",
            cross_region_references=True,
            **kwargs,
        )
        domain = settings.domain

        self.bucket = s3.Bucket(
            self,
            "SiteBucket",
            bucket_name=self._name("storage", "site"),
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            removal_policy=RemovalPolicy.RETAIN,
        )
        Validations.of(self.bucket).acknowledge(
            Acknowledgment(
                id="AwsSolutions-S1",
                reason="Site content is public and rebuilt from git on every deploy; server "
                "access logs would cost money and add nothing.",
            )
        )

        headers_policy = self._headers_policy(
            "LandingHeaders", "landing-headers", LANDING_HEADERS, f"Security headers for {domain}"
        )

        rewrite = cloudfront.Function(
            self,
            "LandingRewrite",
            function_name=self._name("cdn", "landing-rewrite"),
            comment="www to apex redirect and directory index rewrite",
            code=cloudfront.FunctionCode.from_inline(REWRITE_FUNCTION),
            runtime=cloudfront.FunctionRuntime.JS_2_0,
        )

        not_found = cloudfront.ErrorResponse(
            http_status=404,
            response_http_status=404,
            response_page_path="/404.html",
            ttl=Duration.minutes(5),
        )
        distribution_name = self._name("cdn", "landing")
        self.distribution = cloudfront.Distribution(
            self,
            "Landing",
            comment=distribution_name,
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(
                    self.bucket,
                    origin_path=f"/{LANDING_PREFIX}",
                    origin_access_control=cloudfront.S3OriginAccessControl(
                        self,
                        "LandingOac",
                        origin_access_control_name=self._name("cdn", "landing-oac"),
                        description="tiagosr.pt landing reads the site bucket",
                    ),
                ),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                response_headers_policy=headers_policy,
                compress=True,
                function_associations=[
                    cloudfront.FunctionAssociation(
                        function=rewrite, event_type=cloudfront.FunctionEventType.VIEWER_REQUEST
                    )
                ],
            ),
            domain_names=[domain, f"www.{domain}"],
            certificate=certificate,
            minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            default_root_object="index.html",
            # Without ListBucket, S3 answers 403 for a missing key: serve the 404 page.
            error_responses=[
                not_found,
                cloudfront.ErrorResponse(
                    http_status=403,
                    response_http_status=404,
                    response_page_path="/404.html",
                    ttl=Duration.minutes(5),
                ),
            ],
        )
        Tags.of(self.distribution).add("Name", distribution_name)
        self._acknowledge_distribution(self.distribution)

        self.app_distribution = self._dashboard(certificate)

        CfnOutput(self, "SiteBucketName", value=self.bucket.bucket_name)
        CfnOutput(self, "LandingDistributionId", value=self.distribution.distribution_id)
        CfnOutput(
            self,
            "LandingDistributionDomain",
            value=self.distribution.distribution_domain_name,
            description="Point tiagosr.pt and www.tiagosr.pt here (Cloudflare, DNS only)",
        )
        CfnOutput(self, "AppDistributionId", value=self.app_distribution.distribution_id)
        CfnOutput(
            self,
            "AppDistributionDomain",
            value=self.app_distribution.distribution_domain_name,
            description=f"Point app.{domain} here (Cloudflare, DNS only)",
        )

    def _dashboard(self, certificate: acm.ICertificate) -> cloudfront.Distribution:
        """app.tiagosr.pt: the dashboard, a single-page app under the bucket's app/ prefix."""
        domain = f"app.{self.settings.domain}"
        spa = cloudfront.Function(
            self,
            "AppRewrite",
            function_name=self._name("cdn", "app-rewrite"),
            comment="Serve index.html for app routes; files as they are",
            code=cloudfront.FunctionCode.from_inline(SPA_FUNCTION),
            runtime=cloudfront.FunctionRuntime.JS_2_0,
        )
        name = self._name("cdn", "app")
        distribution = cloudfront.Distribution(
            self,
            "App",
            comment=name,
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(
                    self.bucket,
                    origin_path=f"/{APP_PREFIX}",
                    origin_access_control=cloudfront.S3OriginAccessControl(
                        self,
                        "AppOac",
                        origin_access_control_name=self._name("cdn", "app-oac"),
                        description=f"{domain} reads the site bucket",
                    ),
                ),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                response_headers_policy=self._headers_policy(
                    "AppHeaders", "app-headers", APP_HEADERS, f"Security headers for {domain}"
                ),
                compress=True,
                function_associations=[
                    cloudfront.FunctionAssociation(
                        function=spa, event_type=cloudfront.FunctionEventType.VIEWER_REQUEST
                    )
                ],
            ),
            domain_names=[domain],
            certificate=certificate,
            minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            default_root_object="index.html",
        )
        Tags.of(distribution).add("Name", name)
        self._acknowledge_distribution(distribution)
        return distribution

    def _headers_policy(
        self, construct_id: str, name: str, config_path: Path, comment: str
    ) -> cloudfront.ResponseHeadersPolicy:
        """Security headers from a site's security-headers.json (the local servers read the
        same file)."""
        headers = json.loads(config_path.read_text())
        return cloudfront.ResponseHeadersPolicy(
            self,
            construct_id,
            response_headers_policy_name=self._name("cdn", name),
            comment=comment,
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                content_security_policy=cloudfront.ResponseHeadersContentSecurityPolicy(
                    content_security_policy=content_security_policy(config_path), override=True
                ),
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.seconds(63072000),
                    include_subdomains=True,
                    preload=True,
                    override=True,
                ),
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(override=True),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.DENY, override=True
                ),
                referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                    referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                    override=True,
                ),
            ),
            custom_headers_behavior=cloudfront.ResponseCustomHeadersBehavior(
                custom_headers=[
                    cloudfront.ResponseCustomHeader(
                        header="Permissions-Policy",
                        value=headers["permissionsPolicy"],
                        override=True,
                    ),
                    cloudfront.ResponseCustomHeader(
                        header="Cross-Origin-Opener-Policy",
                        value=headers["crossOriginOpenerPolicy"],
                        override=True,
                    ),
                ]
            ),
            remove_headers=["Server"],
        )

    @staticmethod
    def _acknowledge_distribution(distribution: cloudfront.Distribution) -> None:
        Validations.of(distribution).acknowledge(
            Acknowledgment(
                id="AwsSolutions-CFR1",
                reason="A public portfolio: no reason to block any country.",
            ),
            Acknowledgment(
                id="AwsSolutions-CFR2",
                reason="WAF costs from about 6 USD a month, twice the whole budget; static "
                "content behind CloudFront needs none (plan: cost guards).",
            ),
            Acknowledgment(
                id="AwsSolutions-CFR3",
                reason="Access logs cost money and the site has no tracking by design.",
            ),
        )
