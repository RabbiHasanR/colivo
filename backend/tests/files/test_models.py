from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.accounts.models import Membership
from app.modules.files.models import Attachment, AttachmentPurpose
from tests.conftest import PNG


def attachment(uploader: Membership, **changes: Any) -> Attachment:
    """A ready PNG profile photo ``uploader`` uploaded, unless changed."""
    fields: dict[str, Any] = {
        "home_id": uploader.home_id,
        "purpose": AttachmentPurpose.PROFILE_PHOTO,
        "status": "ready",
        "content_type": "image/png",
        "size_bytes": len(PNG),
        "filename": "rabbi.png",
        "created_by": uploader.id,
    }
    return Attachment(**(fields | changes))


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"size_bytes": 0}, id="a size of 0"),
        pytest.param({"purpose": "selfie"}, id="an unknown purpose"),
        pytest.param({"status": "uploading"}, id="an unknown status"),
    ],
)
def test_database_checks_attachment_values(
    session: Session, owner: Membership, changes: dict[str, Any]
) -> None:
    """
    GIVEN the owner of "Our Flat"
    WHEN  a file with a size of 0, an unknown purpose or an unknown status is
          saved, past the API
    THEN  the database refuses it
    """
    session.add(attachment(owner, **changes))

    with pytest.raises(IntegrityError):
        session.flush()
