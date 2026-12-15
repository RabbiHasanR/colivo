from dataclasses import dataclass

from app.modules.accounts.models import STAFF, Role
from app.modules.files.constants import (
    DOCUMENT_MAX_BYTES,
    DOCUMENT_TYPES,
    IMAGE_MAX_BYTES,
    IMAGE_TYPES,
    IMAGES_ONLY,
    IMAGES_OR_PDF,
)
from app.modules.files.models import AttachmentPurpose


@dataclass(frozen=True)
class PurposeRule:
    """What files one purpose allows (B37)."""

    content_types: tuple[str, ...]
    max_bytes: int
    # Shown when another type is chosen.
    type_message: str
    # Who may start one (requirements.md → API, group 5).
    uploaders: tuple[Role, ...] = STAFF
    # Stored with SSE-KMS under Colivo's key, not only the bucket's (B43).
    encrypted: bool = False


IMAGE = PurposeRule(IMAGE_TYPES, IMAGE_MAX_BYTES, IMAGES_ONLY)

PURPOSE_RULES: dict[AttachmentPurpose, PurposeRule] = {
    # Anyone, for themselves; the owner or a manager, for anyone.
    AttachmentPurpose.PROFILE_PHOTO: PurposeRule(
        IMAGE_TYPES, IMAGE_MAX_BYTES, IMAGES_ONLY, uploaders=tuple(Role)
    ),
    AttachmentPurpose.ID_DOCUMENT: PurposeRule(
        IMAGE_TYPES, IMAGE_MAX_BYTES, IMAGES_ONLY, encrypted=True
    ),
    AttachmentPurpose.CONTACT_PHOTO: IMAGE,
    AttachmentPurpose.CONTACT_DOCUMENT: PurposeRule(
        DOCUMENT_TYPES, DOCUMENT_MAX_BYTES, IMAGES_OR_PDF, encrypted=True
    ),
    AttachmentPurpose.HOME_PHOTO: PurposeRule(
        IMAGE_TYPES, IMAGE_MAX_BYTES, IMAGES_ONLY, uploaders=(Role.OWNER,)
    ),
    AttachmentPurpose.ROOM_PHOTO: IMAGE,
    # Groceries' receipts (Phase 4): anyone, for what they record (FR-74).
    AttachmentPurpose.RECEIPT: PurposeRule(
        DOCUMENT_TYPES, DOCUMENT_MAX_BYTES, IMAGES_OR_PDF, uploaders=tuple(Role)
    ),
}
