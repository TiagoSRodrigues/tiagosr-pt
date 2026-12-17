"""us-east-1 certificate for tiagosr.pt and *.tiagosr.pt.

CloudFront (tiagosr.pt, app.tiagosr.pt) and the Cognito custom domain (auth.tiagosr.pt)
only accept certificates from us-east-1. DNS stays at Cloudflare, so validation records are
added there by hand once; the deploy waits until ACM sees them. The api.tiagosr.pt
certificate lives in eu-south-2 and arrives with the API stack in Phase 2.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import CfnOutput
from aws_cdk import aws_certificatemanager as acm
from constructs import Construct

from ..base import TiagosrStack
from ..config import Settings


class CertStack(TiagosrStack):
    def __init__(self, scope: Construct, construct_id: str, *, settings: Settings, **kwargs: Any):
        super().__init__(
            scope,
            construct_id,
            settings=settings,
            name="cert",
            component="frontend",
            region=settings.global_region,
            description="tiagosr.pt: us-east-1 certificate for the sites and sign-in domain",
            # The web stack (eu-south-2) reads the certificate ARN across regions.
            cross_region_references=True,
            **kwargs,
        )
        cert_name = self._name("cert", "site")
        self.site_certificate = acm.Certificate(
            self,
            "SiteCertificate",
            certificate_name=cert_name,  # becomes the Name tag; ACM has no names
            domain_name=settings.domain,
            subject_alternative_names=[f"*.{settings.domain}"],
            # No Route 53: CloudFormation lists the CNAME records to add in Cloudflare.
            validation=acm.CertificateValidation.from_dns(),
        )
        CfnOutput(self, "SiteCertificateArn", value=self.site_certificate.certificate_arn)
