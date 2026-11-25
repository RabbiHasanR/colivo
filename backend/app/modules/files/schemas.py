import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.modules.files.constants import FILENAME_MAX
from app.modules.files.models import AttachmentPurpose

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
