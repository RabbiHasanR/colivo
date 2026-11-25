import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.modules.files.constants import FILENAME_MAX
from app.modules.files.models import AttachmentPurpose, AttachmentStatus

Filename = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=FILENAME_MAX)
]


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


class AttachmentOut(BaseModel):
    """An uploaded file: what it is for, what it is, and whether it is ready."""

    id: uuid.UUID
    purpose: AttachmentPurpose
    status: AttachmentStatus
    content_type: str
    size_bytes: int
    filename: str


class LinkOut(BaseModel):
    """A link that opens one file, and when it stops working."""

    url: str
    expires_at: datetime
