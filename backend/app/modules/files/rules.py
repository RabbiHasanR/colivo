from dataclasses import dataclass

from app.modules.accounts.models import Role
from app.modules.files.constants import (
    DOCUMENT_MAX_BYTES,
    DOCUMENT_TYPES,
    IMAGE_MAX_BYTES,
    IMAGE_TYPES,
    IMAGES_ONLY,
    IMAGES_OR_PDF,
)
from app.modules.files.models import AttachmentPurpose

# The owner and managers: they upload most files, and see ID documents.
STAFF = (Role.OWNER, Role.MANAGER)


@dataclass(frozen=True)
class PurposeRule:
    """What files one purpose allows (B37)."""

    content_types: tuple[str, ...]
    max_bytes: int
    # Shown when another type is chosen.
    type_message: str
    # Who may start one (requirements.md → API, group 5).
    uploaders: tuple[Role, ...] = STAFF


IMAGE = PurposeRule(IMAGE_TYPES, IMAGE_MAX_BYTES, IMAGES_ONLY)

PURPOSE_RULES: dict[AttachmentPurpose, PurposeRule] = {
    # Anyone, for themselves; the owner or a manager, for anyone.
    AttachmentPurpose.PROFILE_PHOTO: PurposeRule(
        IMAGE_TYPES, IMAGE_MAX_BYTES, IMAGES_ONLY, uploaders=tuple(Role)
    ),
    AttachmentPurpose.ID_DOCUMENT: IMAGE,
    AttachmentPurpose.CONTACT_PHOTO: IMAGE,
    AttachmentPurpose.CONTACT_DOCUMENT: PurposeRule(
        DOCUMENT_TYPES, DOCUMENT_MAX_BYTES, IMAGES_OR_PDF
    ),
    AttachmentPurpose.HOME_PHOTO: PurposeRule(
        IMAGE_TYPES, IMAGE_MAX_BYTES, IMAGES_ONLY, uploaders=(Role.OWNER,)
    ),
    AttachmentPurpose.ROOM_PHOTO: IMAGE,
}
