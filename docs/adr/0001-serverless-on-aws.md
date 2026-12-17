# 0001: Serverless on AWS, eu-south-2, CDK in Python

Status: accepted, 17 December 2026

## Context

A personal portal for a handful of users. It must cost almost nothing when idle, be
testable locally, and double as a portfolio piece.

## Decision

- Static sites on S3 and CloudFront, API on Lambda behind API Gateway HTTP API, DynamoDB on
  demand, Cognito for sign-in. No servers, no VPC, no NAT.
- Region eu-south-2 (Spain). Every service needed is available there. Only what AWS pins to
  us-east-1 lives there: the CloudFront and Cognito certificate, and billing (budgets, cost
  anomaly detection), see [0004](0004-cost-guards-and-kill-switch.md).
- Infrastructure in AWS CDK v2, Python, like the FastAPI backend. Python 3.13 everywhere.
- DNS stays at Cloudflare in DNS-only mode; ACM certificates are validated with CNAMEs added
  there by hand.
- Only free, non-exportable ACM certificates.

## Consequences

- Expected cost 0.15 to 0.65 EUR a month, mostly within the always-free allowances.
- Cold starts of about 0.5 to 1 s after idle periods; accepted.
