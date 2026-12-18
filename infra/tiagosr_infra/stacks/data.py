"""Data that outlives every deploy: users, settings and app tables, and the files bucket.

Tables and the bucket are retained when the stack is deleted, have point-in-time recovery
or versioning, and use AWS-owned encryption keys (no KMS cost). Each app adds its own table
here in later phases.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import Acknowledgment, CfnOutput, Duration, RemovalPolicy, Validations
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_s3 as s3
from constructs import Construct

from ..base import TiagosrStack
from ..config import Settings


class DataStack(TiagosrStack):
    def __init__(self, scope: Construct, construct_id: str, *, settings: Settings, **kwargs: Any):
        super().__init__(
            scope,
            construct_id,
            settings=settings,
            name="data",
            component="database",
            region=settings.primary_region,
            description="tiagosr.pt: users and settings tables, files bucket",
            **kwargs,
        )
        self.users_table = self._table(
            "UsersTable", "users", partition_key="userId", description="One item per person"
        )
        self.settings_table = self._table(
            "SettingsTable",
            "settings",
            partition_key="scope",
            sort_key="key",
            description="Portal configuration edited on the admin page",
        )

        # App tables: one per app, keys pk/sk, items may expire through expiresAt.
        self.files_table = self.app_table("FilesTable", "files")
        self.movies_table = self.app_table("MoviesTable", "movies")
        self.restaurants_table = self.app_table("RestaurantsTable", "restaurants")
        self.notes_table = self.app_table("NotesTable", "notes")

        self.files_bucket = s3.Bucket(
            self,
            "FilesBucket",
            bucket_name=self._name("storage", "files"),
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            versioned=True,
            removal_policy=RemovalPolicy.RETAIN,
            # Browsers upload and download with presigned URLs from the dashboard only.
            cors=[
                s3.CorsRule(
                    allowed_origins=[f"https://app.{settings.domain}"],
                    allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.PUT],
                    allowed_headers=["content-type", "content-length", "x-amz-*"],
                    max_age=3600,
                )
            ],
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="tidy-up",
                    abort_incomplete_multipart_upload_after=Duration.days(1),
                    noncurrent_version_expiration=Duration.days(30),
                    expired_object_delete_marker=True,
                )
            ],
        )
        Validations.of(self.files_bucket).acknowledge(
            Acknowledgment(
                id="AwsSolutions-S1",
                reason="Server access logs would cost more than the bucket; uploads are traced "
                "in the API logs, which record who asked for each presigned URL.",
            )
        )

        CfnOutput(self, "UsersTableName", value=self.users_table.table_name)
        CfnOutput(self, "SettingsTableName", value=self.settings_table.table_name)
        CfnOutput(self, "FilesBucketName", value=self.files_bucket.bucket_name)

    def app_table(self, construct_id: str, name: str) -> dynamodb.TableV2:
        """A table for one app (``files``, ``movies``, ...): generic ``pk``/``sk`` keys, as
        the lists core expects, and TTL on ``expiresAt`` for rate counters and retries."""
        return self._table(
            construct_id,
            name,
            partition_key="pk",
            sort_key="sk",
            description=f"The {name} app",
            time_to_live_attribute="expiresAt",
        )

    def _table(
        self,
        construct_id: str,
        name: str,
        *,
        partition_key: str,
        sort_key: str | None = None,
        description: str,
        time_to_live_attribute: str | None = None,
    ) -> dynamodb.TableV2:
        string = dynamodb.AttributeType.STRING
        table = dynamodb.TableV2(
            self,
            construct_id,
            table_name=self._name("db", name),
            partition_key=dynamodb.Attribute(name=partition_key, type=string),
            sort_key=dynamodb.Attribute(name=sort_key, type=string) if sort_key else None,
            billing=dynamodb.Billing.on_demand(),
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=True
            ),
            deletion_protection=self.settings.env == "prod",
            time_to_live_attribute=time_to_live_attribute,
            removal_policy=RemovalPolicy.RETAIN,
        )
        table.node.add_metadata("description", description)
        return table
