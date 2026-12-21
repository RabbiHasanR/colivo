import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.core.config import settings
from app.modules.accounts.models import Membership, Role
from app.modules.files import service, storage
from app.modules.files.models import Attachment, AttachmentPurpose, AttachmentStatus
from app.modules.files.schemas import UploadIn
from app.modules.files.storage import storage_client
from app.modules.homes.models import Home
from app.modules.ledger import service as ledger
from app.modules.ledger.schemas import GroceryIn, PaidFrom
from tests.conftest import PNG, TEST_NOW, a_file, new_member, stored_keys

MB = 1024 * 1024


def photo_upload(**changes: object) -> UploadIn:
    """A profile photo upload: a 1 MB JPEG, with changes."""
    fields: dict[str, object] = {
        "purpose": "profile_photo",
        "content_type": "image/jpeg",
        "size_bytes": MB,
        "filename": "maruf.jpg",
    }
    return UploadIn.model_validate(fields | changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"content_type": "application/pdf", "filename": "maruf.pdf"},
        {"size_bytes": 6 * MB},
        {"content_type": "application/x-msdownload", "filename": "photo.exe"},
    ],
    ids=["a PDF photo", "a 6 MB photo", "an exe"],
)
def test_an_upload_is_refused_outside_its_purposes_types_and_size(
    session: Session, owner: Membership, changes: dict[str, object]
) -> None:
    """
    GIVEN the owner of "Our Flat"
    WHEN  they start a profile photo upload that is a PDF, 6 MB or an .exe
    THEN  it is refused (400) and nothing is saved
    """
    with pytest.raises(HTTPException) as refused:
        service.start_upload(session, owner, photo_upload(**changes))

    assert refused.value.status_code == 400
    assert session.exec(select(Attachment)).all() == []


def upload_outcome(session: Session, uploader: Membership, data: UploadIn) -> int | str:
    """How starting an upload ends: the refusal's status code, or the saved
    attachment's status when it is the uploader's."""
    try:
        started = service.start_upload(session, uploader, data)
    except HTTPException as refused:
        return refused.status_code
    saved = session.get_one(Attachment, started.id)
    return saved.status if saved.created_by == uploader.id else "someone else's"


@pytest.mark.parametrize(
    ("role", "purpose", "outcome"),
    [
        (Role.MEMBER, "id_document", 403),
        (Role.MEMBER, "profile_photo", "pending"),
        (Role.MANAGER, "id_document", "pending"),
    ],
    ids=["a member's ID document", "a member's photo", "a manager's ID document"],
)
def test_only_the_owner_or_a_manager_starts_an_id_document_upload(
    session: Session, owner: Membership, role: Role, purpose: str, outcome: int | str
) -> None:
    """
    GIVEN Maruf in "Our Flat", a member or a manager
    WHEN  he starts an ID document or a profile photo upload
    THEN  a member's ID document is refused (403); the others are started,
          pending, as his
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678", role)

    assert upload_outcome(session, maruf, photo_upload(purpose=purpose)) == outcome


def store(key: str, stored: tuple[bytes, str] | None) -> None:
    """Put ``stored`` (content and type) in the test bucket at ``key``, if any."""
    if stored is not None:
        content, content_type = stored
        storage_client().put_object(
            Bucket=settings.s3_bucket, Key=key, Body=content, ContentType=content_type
        )


def attach_outcome(
    session: Session, home_id: uuid.UUID, attachment_id: uuid.UUID
) -> int | str:
    """How a record using an upload ends: the file's status, or the refusal."""
    try:
        return service.ready_attachment(
            session, home_id, attachment_id, AttachmentPurpose.PROFILE_PHOTO
        ).status
    except HTTPException as refused:
        return refused.status_code


@pytest.mark.parametrize(
    ("stored", "outcome"),
    [
        pytest.param(None, 400, id="nothing uploaded"),
        pytest.param((PNG[:-1], "image/png"), 400, id="a smaller file"),
        pytest.param((PNG, "image/jpeg"), 400, id="another type"),
        pytest.param((PNG, "image/png"), "ready", id="the file asked for"),
    ],
)
def test_a_record_checks_a_pending_file_arrived(
    session: Session,
    owner: Membership,
    clean_storage: str,
    stored: tuple[bytes, str] | None,
    outcome: int | str,
) -> None:
    """
    GIVEN the owner started a PNG profile photo upload, and the bucket holds
          nothing, a smaller file, the file as a JPEG, or the file
    WHEN  a profile photo is given that upload (there is no finish step)
    THEN  it is accepted and ready only when the file matches; otherwise 400
    """
    data = photo_upload(content_type="image/png", size_bytes=len(PNG))
    started = service.start_upload(session, owner, data)
    store(storage.object_key(owner.home_id, started.id), stored)

    assert attach_outcome(session, owner.home_id, started.id) == outcome


def ready_outcome(
    session: Session, home_id: uuid.UUID, attachment: Attachment
) -> int | str:
    """What an ID document gets for ``attachment``: its id, or the refusal's code."""
    try:
        found = service.ready_attachment(
            session, home_id, attachment.id, AttachmentPurpose.ID_DOCUMENT
        )
    except HTTPException as refused:
        return refused.status_code
    return "accepted" if found.id == attachment.id else "another file"


@pytest.mark.parametrize(
    ("changes", "in_old_fort", "outcome"),
    [
        pytest.param(
            {"status": AttachmentStatus.PENDING},
            False,
            400,
            id="a pending upload with nothing stored",
        ),
        pytest.param(
            {"purpose": AttachmentPurpose.PROFILE_PHOTO},
            False,
            400,
            id="another purpose's file",
        ),
        pytest.param({}, True, 404, id="another home's file"),
        pytest.param({}, False, "accepted", id="a finished ID document"),
    ],
)
def test_a_record_refuses_an_unfinished_another_purposes_or_another_homes_file(
    session: Session,
    owner: Membership,
    changes: dict[str, Any],
    in_old_fort: bool,
    outcome: int | str,
) -> None:
    """
    GIVEN a file: unfinished, a profile photo, Old Fort's, or a finished ID
          document of "Our Flat"
    WHEN  an ID document of "Our Flat" is given it
    THEN  only the finished ID document of Our Flat is accepted; the others
          are refused (400, 400, 404)
    """
    old_fort = Home(code="OL-0001", name="Old Fort", first_month=date(2026, 10, 1))
    session.add(old_fort)
    session.flush()
    nadia = new_member(session, old_fort.id, "Nadia", "+8801912345678", Role.OWNER)
    attachment = a_file(session, nadia if in_old_fort else owner, **changes)

    assert ready_outcome(session, owner.home_id, attachment) == outcome


def test_clean_up_removes_unfinished_uploads_older_than_a_day(
    session: Session, owner: Membership, clean_storage: str
) -> None:
    """
    GIVEN three uploads with their files stored: unfinished from 25 hours
          ago, unfinished from 23 hours ago, and finished from 25 hours ago
    WHEN  the clean-up runs
    THEN  only the old unfinished one is removed, its row and its file
    """
    pending = AttachmentStatus.PENDING
    old = a_file(
        session, owner, status=pending, created_at=TEST_NOW - timedelta(hours=25)
    )
    young = a_file(
        session, owner, status=pending, created_at=TEST_NOW - timedelta(hours=23)
    )
    ready = a_file(session, owner, created_at=TEST_NOW - timedelta(hours=25))
    keys = {
        each.id: storage.object_key(owner.home_id, each.id)
        for each in (old, young, ready)
    }
    for key in keys.values():
        store(key, (PNG, "image/png"))

    service.clean_up_pending(session, TEST_NOW)

    assert {each.id for each in session.exec(select(Attachment)).all()} == {
        young.id,
        ready.id,
    }
    assert stored_keys(clean_storage) == sorted([keys[young.id], keys[ready.id]])


def test_every_member_may_view_a_receipt_once_an_entry_uses_it(
    session: Session, owner: Membership
) -> None:
    """
    GIVEN Maruf and Karim, members of "Our Flat"; Maruf uploaded a receipt
    WHEN  Karim may see it before Maruf records groceries with it, and after
    THEN  before, only Maruf may; after, Karim may too
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    karim = new_member(session, owner.home_id, "Karim", "+8801612345678")
    receipt = a_file(session, maruf, purpose=AttachmentPurpose.RECEIPT)
    before = (
        service.may_view(session, maruf, receipt),
        service.may_view(session, karim, receipt),
    )

    ledger.record_groceries(
        session,
        maruf,
        GroceryIn(
            id=uuid.uuid7(),
            occurred_on=date(2026, 11, 21),
            amount=Decimal(450),
            items="Potatoes, onions, eggs",
            receipt_id=receipt.id,
            paid_from=PaidFrom.POCKET,
        ),
        TEST_NOW,
    )

    assert before == (True, False)
    assert service.may_view(session, karim, receipt) is True
