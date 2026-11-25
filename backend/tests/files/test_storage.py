from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from sqlmodel import Session

from app.core.config import settings
from app.modules.accounts.models import Membership
from app.modules.files import service, storage
from app.modules.files.models import AttachmentPurpose
from app.modules.files.schemas import UploadIn
from app.modules.files.storage import storage_client
from tests.conftest import PNG

KEY = "homes/test/photo"
# The KMS key ID documents are encrypted with (S3_KMS_KEY_ID).
KMS_KEY = settings.s3_kms_key_id or "unset"


def stored_keys(bucket: str) -> list[str]:
    """The keys in the test bucket."""
    listed = storage_client().list_objects_v2(Bucket=bucket)
    return [item.get("Key", "") for item in listed.get("Contents", [])]


@pytest.mark.parametrize(
    ("content", "content_type", "status"),
    [
        # S3's EntityTooLarge; the policy's AccessDenied.
        pytest.param(PNG + b"!", "image/png", 400, id="a bigger file"),
        pytest.param(PNG, "image/jpeg", 403, id="another type"),
    ],
)
def test_the_presigned_post_refuses_a_bigger_file_or_another_type(
    clean_storage: str, content: bytes, content_type: str, status: int
) -> None:
    """
    GIVEN a presigned POST for the PNG, as image/png
    WHEN  a bigger file, or the file as image/jpeg, is posted with it
    THEN  the storage refuses it (400 too large, 403 the policy) and keeps
          nothing
    """
    url, fields = storage.presigned_upload(KEY, "image/png", len(PNG))

    posted = httpx2.post(
        url,
        data=fields | {"Content-Type": content_type},
        files={"file": ("photo.png", content, content_type)},
    )

    assert posted.status_code == status
    assert stored_keys(clean_storage) == []


def put_png(bucket: str) -> None:
    """Store the PNG at ``KEY`` in the test bucket, as an upload would."""
    storage_client().put_object(
        Bucket=bucket, Key=KEY, Body=PNG, ContentType="image/png"
    )


def test_a_stored_file_has_no_public_url(clean_storage: str) -> None:
    """
    GIVEN a photo stored in the bucket
    WHEN  its plain address is opened, with no signature
    THEN  the storage refuses it (403)
    """
    put_png(clean_storage)

    opened = httpx2.get(f"{settings.s3_endpoint_url}/{clean_storage}/{KEY}")

    assert opened.status_code == 403


def test_a_view_link_works_and_ends_after_five_minutes(clean_storage: str) -> None:
    """
    GIVEN a photo stored in the bucket
    WHEN  a view link is made for it
    THEN  the link opens the photo, and is signed to end after 300 seconds
    """
    put_png(clean_storage)

    link = storage.presigned_view(KEY)

    assert parse_qs(urlsplit(link).query)["X-Amz-Expires"] == ["300"]
    assert httpx2.get(link).content == PNG


@pytest.mark.parametrize(
    ("purpose", "encryption"),
    [
        pytest.param("id_document", ("aws:kms", True), id="an ID document"),
        pytest.param("profile_photo", ("AES256", False), id="a profile photo"),
    ],
)
def test_id_document_uploads_are_encrypted_with_the_kms_key(
    session: Session,
    owner: Membership,
    clean_storage: str,
    purpose: str,
    encryption: tuple[str, bool],
) -> None:
    """
    GIVEN the owner of "Our Flat"
    WHEN  they upload an ID document image, or a profile photo
    THEN  the ID document is stored encrypted with Colivo's KMS key; the
          photo only with the bucket's own encryption
    """
    data = UploadIn(
        purpose=AttachmentPurpose(purpose),
        content_type="image/png",
        size_bytes=len(PNG),
        filename="front.png",
    )
    started = service.start_upload(session, owner, data)

    httpx2.post(
        started.url,
        data=started.fields,
        files={"file": ("front.png", PNG, "image/png")},
    )

    stored = storage_client().head_object(
        Bucket=clean_storage, Key=storage.object_key(owner.home_id, started.id)
    )
    key_id = stored.get("SSEKMSKeyId", "")
    assert (stored.get("ServerSideEncryption"), key_id.endswith(KMS_KEY)) == encryption
