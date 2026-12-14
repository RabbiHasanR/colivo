import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, Index, Text, text
from sqlmodel import Field

from app.core.models import TableBase, check_in, short_text_check
from app.modules.files.constants import FILENAME_MAX


class AttachmentPurpose(StrEnum):
    """What a file is for: its allowed types and size, who uploads and sees it."""

    PROFILE_PHOTO = "profile_photo"
    ID_DOCUMENT = "id_document"
    CONTACT_PHOTO = "contact_photo"
    CONTACT_DOCUMENT = "contact_document"
    HOME_PHOTO = "home_photo"
    ROOM_PHOTO = "room_photo"
    RECEIPT = "receipt"


class AttachmentStatus(StrEnum):
    """Whether the API has checked the uploaded object yet."""

    PENDING = "pending"
    READY = "ready"


class Attachment(TableBase, table=True):
    """An uploaded file; the bytes are at ``homes/<home_id>/<id>`` in the bucket.

    specs/data-model.md → Files: never public, never through the API.
    """

    __table_args__ = (
        check_in("purpose", AttachmentPurpose),
        check_in("status", AttachmentStatus),
        CheckConstraint("size_bytes > 0", name="size_bytes"),
        short_text_check("filename", max_length=FILENAME_MAX),
        # The clean-up of unfinished uploads (B48).
        Index(
            "ix_attachment_pending_created_at",
            "created_at",
            postgresql_where=text("status = 'pending'"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    purpose: AttachmentPurpose = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    status: AttachmentStatus = Field(
        default=AttachmentStatus.PENDING,
        sa_type=Text,  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": AttachmentStatus.PENDING.value},
    )
    content_type: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    size_bytes: int
    filename: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Who uploaded it: only they may finish it, or see it before it's used.
    created_by: uuid.UUID = Field(foreign_key="membership.id")
