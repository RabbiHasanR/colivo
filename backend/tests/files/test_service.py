import pytest
from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, Role
from app.modules.files import service
from app.modules.files.models import Attachment
from app.modules.files.schemas import UploadIn
from tests.conftest import new_member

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
