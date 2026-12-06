import uuid
from functools import cache
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings
from app.modules.files.constants import UPLOAD_LIFETIME, VIEW_LIFETIME

if TYPE_CHECKING:
    # Dev-only stubs (boto3-stubs); the image has only runtime packages.
    from mypy_boto3_s3 import S3Client


def make_client(endpoint_url: str | None) -> S3Client:
    """Make an S3 client for the configured bucket's storage.

    A custom endpoint (MinIO locally) is addressed by path,
    ``http://localhost:9000/colivo/<key>``, because its bucket names aren't
    host names; real AWS S3 picks its own style.

    Args:
        endpoint_url: The storage address, or None for real AWS S3.

    Returns:
        A client signing with Signature Version 4.
    """
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if endpoint_url else "auto"},
            connect_timeout=settings.connect_timeout_seconds,
        ),
    )


@cache
def storage_client() -> S3Client:
    """Return the client the backend itself talks to the storage with.

    Returns:
        A client for ``S3_ENDPOINT_URL``, made once.
    """
    return make_client(settings.s3_endpoint_url)


@cache
def signing_client() -> S3Client:
    """Return the client that signs presigned URLs for browsers.

    A presigned URL's signature covers its host, so it is signed for the
    address a browser reaches (``S3_PUBLIC_ENDPOINT_URL``), which differs
    from the backend's inside Compose. Signing makes no request.

    Returns:
        A client for the public storage address, made once.
    """
    return make_client(settings.s3_public_endpoint_url or settings.s3_endpoint_url)


def object_key(home_id: uuid.UUID, attachment_id: uuid.UUID) -> str:
    """The bucket key of a file: ``homes/<home_id>/<attachment_id>``.

    Args:
        home_id: The file's home.
        attachment_id: The file's attachment.

    Returns:
        The key.
    """
    return f"homes/{home_id}/{attachment_id}"


def encryption_fields(encrypted: bool) -> dict[str, str]:
    """The form fields that store a file with SSE-KMS under Colivo's key.

    Args:
        encrypted: Whether the file is sensitive (ID and contact documents).

    Returns:
        The fields, or none: the bucket's own encryption is enough.
    """
    if not encrypted:
        return {}
    fields = {"x-amz-server-side-encryption": "aws:kms"}
    if settings.s3_kms_key_id:
        fields["x-amz-server-side-encryption-aws-kms-key-id"] = settings.s3_kms_key_id
    return fields


def presigned_upload(
    key: str, content_type: str, size_bytes: int, *, encrypted: bool = False
) -> tuple[str, dict[str, str]]:
    """Sign a POST that uploads one file straight to the bucket (no request).

    The policy makes the storage itself refuse a bigger file, another type,
    or a sensitive file without its encryption.

    Args:
        key: Where the file goes.
        content_type: The only type it may have.
        size_bytes: The most bytes it may have.
        encrypted: Store it with SSE-KMS under Colivo's key (B43).

    Returns:
        The address to POST to and the form fields to send with the file.
    """
    fields = {"Content-Type": content_type} | encryption_fields(encrypted)
    post = signing_client().generate_presigned_post(
        Bucket=settings.s3_bucket,
        Key=key,
        Fields=fields,
        Conditions=[
            ["content-length-range", 1, size_bytes],
            *({name: value} for name, value in fields.items()),
        ],
        ExpiresIn=int(UPLOAD_LIFETIME.total_seconds()),
    )
    return post["url"], post["fields"]


def object_info(key: str) -> tuple[int, str] | None:
    """Read a stored file's size and type, without its bytes.

    Args:
        key: The file's key.

    Returns:
        Its size in bytes and its content type, or None when nothing is there.
    """
    try:
        head = storage_client().head_object(Bucket=settings.s3_bucket, Key=key)
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in {"404", "NoSuchKey"}:
            return None
        raise
    return head["ContentLength"], head["ContentType"]


def presigned_view(key: str) -> str:
    """Sign a link that opens one file for about 5 minutes (no request).

    Args:
        key: The file's key.

    Returns:
        The link.
    """
    return signing_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": key},
        ExpiresIn=int(VIEW_LIFETIME.total_seconds()),
    )


def delete_object(key: str) -> None:
    """Delete a stored file; nothing happens when it isn't there.

    Args:
        key: The file's key.
    """
    storage_client().delete_object(Bucket=settings.s3_bucket, Key=key)
