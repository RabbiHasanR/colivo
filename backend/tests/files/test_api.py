from datetime import datetime, timedelta
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session

from app.core.config import settings
from tests.accounts.test_api import maruf_body, member_of_old_fort, sign_up_owner
from tests.conftest import PNG, TEST_NOW, MovableClock, attachment, upload
from tests.meals.test_api import log_in_as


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


def test_the_uploader_gets_a_view_link_that_ends_in_five_minutes(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat" uploaded a photo
    WHEN  they ask for its view link
    THEN  it answers 200 with a link that opens the photo, ending 5 minutes
          from now
    """
    sign_up_owner(client, redis_client, clock)
    photo_id = upload(client, "profile_photo")

    response = client.get(f"/api/v1/attachments/{photo_id}/link")

    link = response.json()["data"]
    assert response.status_code == 200
    assert httpx2.get(link["url"]).content == PNG
    assert datetime.fromisoformat(link["expires_at"]) == TEST_NOW + timedelta(minutes=5)


def test_a_view_link_for_another_homes_file_answers_404(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in; Karim of "Old Fort" uploaded a photo
    WHEN  the owner asks for its view link
    THEN  it answers 404
    """
    sign_up_owner(client, redis_client, clock)
    their_photo = attachment(member_of_old_fort(session))
    session.add(their_photo)
    session.flush()

    response = client.get(f"/api/v1/attachments/{their_photo.id}/link")

    assert response.status_code == 404


MB = 1024 * 1024


@pytest.mark.parametrize(
    ("changes", "status_code"),
    [
        ({}, 201),
        ({"size_bytes": 10 * MB + 1}, 400),
        ({"content_type": "image/gif", "filename": "receipt.gif"}, 400),
    ],
    ids=["a 10 MB PDF", "10 MB and 1 byte", "a GIF"],
)
def test_a_member_starts_a_receipt_upload_a_pdf_or_image_up_to_10_mb(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, Any],
    status_code: int,
) -> None:
    """
    GIVEN Maruf, a member of "Our Flat", is logged in
    WHEN  he starts a receipt upload: a 10 MB PDF, one byte more, or a GIF
    THEN  the PDF is started (201); the others are refused (400)
    """
    sign_up_owner(client, redis_client, clock)
    client.post("/api/v1/members", json=maruf_body())
    log_in_as(client, session, redis_client, clock, "+8801812345678")
    body = {
        "purpose": "receipt",
        "content_type": "application/pdf",
        "size_bytes": 10 * MB,
        "filename": "receipt.pdf",
    }

    response = client.post("/api/v1/attachments", json=body | changes)

    assert response.status_code == status_code
