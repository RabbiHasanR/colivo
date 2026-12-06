import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.modules.files.constants import FILENAME_MAX
from app.modules.files.models import AttachmentPurpose

Filename = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=FILENAME_MAX)
]


def without_repeats(ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Keep each id once, in the order first sent."""
    return list(dict.fromkeys(ids))


# Finished uploads to save together; the same one sent twice is saved once.
AttachmentIds = Annotated[list[uuid.UUID], AfterValidator(without_repeats)]


class UploadIn(BaseModel):
    """A file about to be uploaded: what it is for and what it is."""

    purpose: AttachmentPurpose
    content_type: str
    size_bytes: int = Field(gt=0)
    filename: Filename


class UploadOut(BaseModel):
    """Where to send the file: a presigned POST's address and form fields."""

    id: uuid.UUID
    url: str
    fields: dict[str, str]


class LinkOut(BaseModel):
    """A link that opens one file, and when it stops working."""

    url: str
    expires_at: datetime


class PhotoIn(BaseModel):
    """Set a photo (a finished upload), or remove it with null."""

    attachment_id: uuid.UUID | None


class DocumentsIn(BaseModel):
    """Add documents, saved together: finished uploads (B112)."""

    attachment_ids: Annotated[AttachmentIds, Field(min_length=1)]


class DocumentOut(BaseModel):
    """A record's document: open it through its link (owner and managers)."""

    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int


class PhotoOut(BaseModel):
    """One of several photos, and a 5-minute link that shows it."""

    id: uuid.UUID
    url: str
