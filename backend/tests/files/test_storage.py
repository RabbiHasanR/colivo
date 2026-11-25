import httpx2
import pytest

from app.modules.files import storage
from app.modules.files.storage import storage_client
from tests.conftest import PNG

KEY = "homes/test/photo"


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
