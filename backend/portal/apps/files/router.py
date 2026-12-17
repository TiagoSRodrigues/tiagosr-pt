"""/v1/files: upload and download files (avatars, photos, attachments) through S3.

The API never handles file bytes: it hands out short-lived presigned URLs.

* Uploads are a presigned POST that S3 itself enforces: exact content type, a size range,
  and a key under the uploader's own folder ``users/<userId>/``. Only images and PDFs.
* Each upload is recorded (``USER#<id>`` / ``FILE#<fileId>`` in the files table), and counts
  toward a daily limit per person.
* Downloads are presigned GETs for your own files (the admin may read any). Every URL
  carries ``expiresAt``; clients must ask again after it rather than reuse a URL.
"""

from __future__ import annotations

import re
import time
from functools import lru_cache
from typing import TYPE_CHECKING, Annotated, Any, Literal

import boto3
from botocore.config import Config as BotoConfig
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from ...core.auth import CurrentPrincipal, Role, Writer
from ...core.config import app_setting, get_config
from ...core.db import table
from ...core.errors import NotFound, Problem
from ...core.guards import daily_limit
from ...core.ids import new_id
from ...core.users import now

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

router = APIRouter(prefix="/v1/files", tags=["files"])

URL_SECONDS = 300
UPLOADS_PER_DAY = 100
MB = 1024 * 1024
# Content type -> (file extension, largest size in bytes).
ALLOWED: dict[str, tuple[str, int]] = {
    "image/jpeg": ("jpg", 5 * MB),
    "image/png": ("png", 5 * MB),
    "image/webp": ("webp", 5 * MB),
    "image/avif": ("avif", 5 * MB),
    "application/pdf": ("pdf", 10 * MB),
}
ContentType = Literal["image/jpeg", "image/png", "image/webp", "image/avif", "application/pdf"]
KEY_RE = re.compile(r"^users/([0-9a-zA-Z-]{1,64})/([0-9a-f]{26})\.(jpg|png|webp|avif|pdf)$")


@lru_cache(maxsize=1)
def s3() -> S3Client:
    # Regional endpoint and SigV4, so URLs work in eu-south-2 straight away.
    return boto3.client(
        "s3",
        region_name=get_config().region,
        config=BotoConfig(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


class UploadRequest(BaseModel):
    file_name: str = Field(alias="fileName", min_length=1, max_length=200)
    content_type: ContentType = Field(alias="contentType")
    size: int = Field(gt=0)

    model_config = {"populate_by_name": True, "extra": "forbid"}


class Upload(BaseModel):
    file_id: str = Field(alias="fileId")
    key: str
    url: str
    fields: dict[str, str]
    expires_at: int = Field(alias="expiresAt")

    model_config = {"populate_by_name": True}


class Download(BaseModel):
    url: str
    expires_at: int = Field(alias="expiresAt")

    model_config = {"populate_by_name": True}


@router.post("/uploads", status_code=201, response_model=Upload, response_model_by_alias=True)
def create_upload(body: UploadRequest, principal: Writer) -> Any:
    extension, max_size = ALLOWED[body.content_type]
    if body.size > max_size:
        raise Problem(413, f"That file is too large; the limit is {max_size // MB} MB.")
    files = table(app_setting("FILES_TABLE"))
    daily_limit(files, principal.user_id, "uploads", UPLOADS_PER_DAY)
    file_id = new_id()
    key = f"users/{principal.user_id}/{file_id}.{extension}"
    post = s3().generate_presigned_post(
        Bucket=app_setting("FILES_BUCKET"),
        Key=key,
        Fields={"Content-Type": body.content_type},
        Conditions=[
            {"Content-Type": body.content_type},
            ["content-length-range", 1, max_size],
        ],
        ExpiresIn=URL_SECONDS,
    )
    files.put_item(
        Item={
            "pk": f"USER#{principal.user_id}",
            "sk": f"FILE#{file_id}",
            "fileId": file_id,
            "key": key,
            "fileName": body.file_name,
            "contentType": body.content_type,
            "size": body.size,
            "createdAt": now(),
        }
    )
    return Upload(
        file_id=file_id,
        key=key,
        url=post["url"],
        fields=post["fields"],
        expires_at=int(time.time()) + URL_SECONDS,
    )


@router.get("/download", response_model=Download, response_model_by_alias=True)
def download(principal: CurrentPrincipal, key: Annotated[str, Query(max_length=200)]) -> Any:
    match = KEY_RE.match(key)
    owner = match.group(1) if match else None
    if owner is None or (owner != principal.user_id and principal.role is not Role.ADMIN):
        raise NotFound("No such file.")
    url = s3().generate_presigned_url(
        "get_object",
        Params={"Bucket": app_setting("FILES_BUCKET"), "Key": key},
        ExpiresIn=URL_SECONDS,
    )
    return Download(url=url, expires_at=int(time.time()) + URL_SECONDS)
