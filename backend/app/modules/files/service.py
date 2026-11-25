from sqlmodel import Session
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership
from app.modules.files import storage
from app.modules.files.constants import FILE_TOO_BIG, MB, NOT_YOURS_TO_UPLOAD
from app.modules.files.models import Attachment
from app.modules.files.rules import PURPOSE_RULES
from app.modules.files.schemas import UploadIn, UploadOut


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
    )
    return UploadOut(id=attachment.id, url=url, fields=fields)
