import uuid
from datetime import datetime

from sqlmodel import Session, col, or_, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import IdDocument, Membership
from app.modules.contacts.models import Contact, ContactDocument, HomeContactKind
from app.modules.files import storage
from app.modules.files.constants import (
    FILE_FOR_SOMETHING_ELSE,
    FILE_NOT_FINISHED,
    FILE_NOT_FOUND,
    FILE_TOO_BIG,
    MB,
    NOT_UPLOADED,
    NOT_YOUR_UPLOAD,
    NOT_YOURS_TO_SEE,
    NOT_YOURS_TO_UPLOAD,
    PENDING_LIFETIME,
    UPLOAD_DIFFERS,
    VIEW_LIFETIME,
)
from app.modules.files.models import Attachment, AttachmentPurpose, AttachmentStatus
from app.modules.files.rules import PURPOSE_RULES, STAFF
from app.modules.files.schemas import LinkOut, UploadIn, UploadOut
from app.modules.homes.models import HomePhoto, Room


def check_file(uploader: Membership, data: UploadIn) -> None:
    """Refuse an upload its purpose doesn't allow, before it is sent (B37).

    Args:
        uploader: Who is uploading.
        data: The file about to be uploaded.

    Raises:
        HTTPException: 403 for a role that may not upload it; 400 for another
            type, or a file over the size limit.
    """
    rule = PURPOSE_RULES[data.purpose]
    if uploader.role not in rule.uploaders:
        raise HTTPException(403, NOT_YOURS_TO_UPLOAD)
    if data.content_type not in rule.content_types:
        raise HTTPException(400, rule.type_message)
    if data.size_bytes > rule.max_bytes:
        raise HTTPException(400, FILE_TOO_BIG.format(megabytes=rule.max_bytes // MB))


def start_upload(session: Session, uploader: Membership, data: UploadIn) -> UploadOut:
    """Start an upload: check it, save it as pending, sign a presigned POST (B37).

    Args:
        session: The database session.
        uploader: Who is uploading.
        data: What the file is for and what it is.

    Returns:
        The attachment's id and where to send the file.

    Raises:
        HTTPException: 403 for a role that may not upload it; 400 for a type
            or size the purpose doesn't allow.
    """
    check_file(uploader, data)
    attachment = Attachment(
        home_id=uploader.home_id,
        purpose=data.purpose,
        content_type=data.content_type,
        size_bytes=data.size_bytes,
        filename=data.filename,
        created_by=uploader.id,
    )
    session.add(attachment)
    session.commit()
    url, fields = storage.presigned_upload(
        storage.object_key(attachment.home_id, attachment.id),
        data.content_type,
        data.size_bytes,
        encrypted=PURPOSE_RULES[data.purpose].encrypted,
    )
    return UploadOut(id=attachment.id, url=url, fields=fields)


def get_attachment(
    session: Session, home_id: uuid.UUID, attachment_id: uuid.UUID
) -> Attachment:
    """Find one of the home's files.

    Args:
        session: The database session.
        home_id: The home.
        attachment_id: The file.

    Returns:
        The attachment.

    Raises:
        HTTPException: 404 for an unknown file or another home's.
    """
    attachment = session.get(Attachment, attachment_id)
    if attachment is None or attachment.home_id != home_id:
        raise HTTPException(404, FILE_NOT_FOUND)
    return attachment


def finish_upload(
    session: Session, uploader: Membership, attachment_id: uuid.UUID
) -> Attachment:
    """Mark an upload ready once the stored file is the one asked for (B39).

    Args:
        session: The database session.
        uploader: Who started the upload.
        attachment_id: The upload.

    Returns:
        The ready attachment.

    Raises:
        HTTPException: 404 for another home's file; 403 for someone else's
            upload; 400 when nothing arrived, or its size or type differ.
    """
    attachment = get_attachment(session, uploader.home_id, attachment_id)
    if attachment.created_by != uploader.id:
        raise HTTPException(403, NOT_YOUR_UPLOAD)
    stored = storage.object_info(storage.object_key(attachment.home_id, attachment.id))
    if stored is None:
        raise HTTPException(400, NOT_UPLOADED)
    if stored != (attachment.size_bytes, attachment.content_type):
        raise HTTPException(400, UPLOAD_DIFFERS)
    attachment.status = AttachmentStatus.READY
    session.add(attachment)
    session.commit()
    session.refresh(attachment)
    return attachment


def ready_attachment(
    session: Session,
    home_id: uuid.UUID,
    attachment_id: uuid.UUID,
    purpose: AttachmentPurpose,
) -> Attachment:
    """Find a finished file a record may use: same home, same purpose (B39).

    Args:
        session: The database session.
        home_id: The record's home.
        attachment_id: The file.
        purpose: What the record uses it for.

    Returns:
        The ready attachment.

    Raises:
        HTTPException: 404 for another home's file; 400 for an unfinished
            upload, or a file uploaded for another purpose.
    """
    attachment = get_attachment(session, home_id, attachment_id)
    if attachment.status != AttachmentStatus.READY:
        raise HTTPException(400, FILE_NOT_FINISHED)
    if attachment.purpose != purpose:
        raise HTTPException(400, FILE_FOR_SOMETHING_ELSE)
    return attachment


def id_document_holder(session: Session, attachment_id: uuid.UUID) -> uuid.UUID | None:
    """Whose ID document an image is, current or replaced.

    Args:
        session: The database session.
        attachment_id: The image.

    Returns:
        The member's id, or None when no ID document uses it.
    """
    return session.exec(
        select(IdDocument.membership_id).where(
            or_(
                col(IdDocument.front_id) == attachment_id,
                col(IdDocument.back_id) == attachment_id,
            )
        )
    ).first()


def photo_contact(session: Session, attachment_id: uuid.UUID) -> Contact | None:
    """The contact whose photo a file is, if any."""
    return session.exec(
        select(Contact).where(Contact.photo_id == attachment_id)
    ).first()


def is_contact_document(session: Session, attachment_id: uuid.UUID) -> bool:
    """Whether a file is a contact's document (removed ones included)."""
    found = session.exec(
        select(ContactDocument.id).where(ContactDocument.attachment_id == attachment_id)
    ).first()
    return found is not None


def is_shared_photo(session: Session, attachment: Attachment) -> bool:
    """Whether a file is a photo every member sees.

    The home's (removed ones included), a room's, or someone's profile photo.
    """
    match attachment.purpose:
        case AttachmentPurpose.HOME_PHOTO:
            query = select(HomePhoto.id).where(HomePhoto.attachment_id == attachment.id)
        case AttachmentPurpose.ROOM_PHOTO:
            query = select(Room.id).where(Room.photo_id == attachment.id)
        case AttachmentPurpose.PROFILE_PHOTO:
            query = select(Membership.id).where(Membership.photo_id == attachment.id)
        case _:
            return False
    return session.exec(query).first() is not None


def may_view(session: Session, viewer: Membership, attachment: Attachment) -> bool:
    """Whether ``viewer`` may see one of their home's files (B38, B42, B45, B46).

    Who uploaded it may. Once a record uses it: an ID document's images the
    owner, managers and its member; a contact's documents the owner and
    managers; a contact's photo any member, the landlord's only staff; the
    home's, a room's and profile photos any member.

    Args:
        session: The database session.
        viewer: Who wants to see it.
        attachment: The file.

    Returns:
        True when they may.
    """
    if attachment.created_by == viewer.id:
        return True
    staff = viewer.role in STAFF
    match attachment.purpose:
        case AttachmentPurpose.ID_DOCUMENT:
            holder = id_document_holder(session, attachment.id)
            return holder is not None and (staff or viewer.id == holder)
        case AttachmentPurpose.CONTACT_DOCUMENT:
            return staff and is_contact_document(session, attachment.id)
        case AttachmentPurpose.CONTACT_PHOTO:
            contact = photo_contact(session, attachment.id)
            if contact is None:
                return False
            return staff or contact.kind != HomeContactKind.LANDLORD
        case _:
            return is_shared_photo(session, attachment)


def link_to(home_id: uuid.UUID, attachment_id: uuid.UUID) -> str:
    """A 5-minute link to one of a home's files (no request is made).

    Args:
        home_id: The file's home.
        attachment_id: The file.

    Returns:
        The link.
    """
    return storage.presigned_view(storage.object_key(home_id, attachment_id))


def file_url(home_id: uuid.UUID, attachment_id: uuid.UUID | None) -> str | None:
    """A 5-minute link to a file a record shows to whoever reads it (a photo).

    Args:
        home_id: The file's home.
        attachment_id: The file, if any.

    Returns:
        The link, or None for no file.
    """
    return None if attachment_id is None else link_to(home_id, attachment_id)


def view_link(
    session: Session, viewer: Membership, attachment_id: uuid.UUID, now: datetime
) -> LinkOut:
    """Give a link that opens one of the home's files for 5 minutes (B38).

    Args:
        session: The database session.
        viewer: Who wants to see it.
        attachment_id: The file.
        now: The current time.

    Returns:
        The link and when it stops working.

    Raises:
        HTTPException: 404 for another home's file; 403 for one ``viewer``
            may not see.
    """
    attachment = get_attachment(session, viewer.home_id, attachment_id)
    if not may_view(session, viewer, attachment):
        raise HTTPException(403, NOT_YOURS_TO_SEE)
    return LinkOut(
        url=link_to(attachment.home_id, attachment.id),
        expires_at=now + VIEW_LIFETIME,
    )


def clean_up_pending(session: Session, now: datetime) -> int:
    """Remove uploads left unfinished for 24 hours: their files, then rows (B48).

    Finished ones are never touched. A file goes first, so a failed commit
    leaves only rows, which the next run removes.

    Args:
        session: The database session.
        now: The current time.

    Returns:
        How many were removed.
    """
    unfinished = session.exec(
        select(Attachment).where(
            Attachment.status == AttachmentStatus.PENDING,
            col(Attachment.created_at) < now - PENDING_LIFETIME,
        )
    ).all()
    for attachment in unfinished:
        storage.delete_object(storage.object_key(attachment.home_id, attachment.id))
        session.delete(attachment)
    session.commit()
    return len(unfinished)
