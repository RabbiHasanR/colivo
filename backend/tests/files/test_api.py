from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis import Redis

from app.core.config import settings
from tests.accounts.test_api import sign_up_owner
from tests.conftest import MovableClock


def photo_body(**changes: Any) -> dict[str, Any]:
    """Starting a profile photo upload: a 1 KB PNG, with changes."""
    return {
        "purpose": "profile_photo",
        "content_type": "image/png",
        "size_bytes": 1024,
        "filename": "rabbi.png",
    } | changes


def test_starting_an_upload_gives_a_presigned_post_for_the_file(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  they start a profile photo upload
    THEN  it answers 201 with the attachment's id and a POST to the bucket:
          the key homes/<home>/<id>, the type, and a signed policy
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post("/api/v1/attachments", json=photo_body())

    started = response.json()["data"]
    assert response.status_code == 201
    assert started["url"].endswith(f"/{settings.s3_bucket}")
    assert started["fields"]["key"].startswith("homes/")
    assert started["fields"]["key"].endswith(f"/{started['id']}")
    assert started["fields"]["Content-Type"] == "image/png"
    assert "policy" in started["fields"]


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"size_bytes": 0}, id="a size of 0"),
        pytest.param({"purpose": "selfie"}, id="an unknown purpose"),
    ],
)
def test_starting_an_upload_answers_422_for_a_bad_size_or_purpose(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/attachments is sent with a size of 0 or an unknown purpose
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post("/api/v1/attachments", json=photo_body(**changes))

    assert response.status_code == 422
