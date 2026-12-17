# local

Arrives in Phase 2 with the API: a Docker Compose file with DynamoDB Local and an
S3-compatible store, plus seed scripts, so `make dev` runs the whole portal without AWS.

Note for Phase 2: MinIO stopped publishing free container images in late 2025, so the S3
stand-in will be chosen then (LocalStack's S3 or another S3-compatible server).
