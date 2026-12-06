import uuid

from fastapi import Request, Response

from app.api.deps import CurrentMemberDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.files import service
from app.modules.files.schemas import LinkOut, UploadIn, UploadOut

router = CoreRouter()


@router.post("/attachments")
def start_upload(
    request: Request,
    response: Response,
    data: UploadIn,
    uploader: CurrentMemberDep,
    session: SessionDep,
) -> UploadOut:
    """Start an upload: where to POST the file (who may, by its purpose)."""
    started = service.start_upload(session, uploader, data)
    set_response_message(request, "Upload started")
    response.status_code = 201
    return started


@router.get("/attachments/{attachment_id}/link")
def view_link(
    request: Request,
    response: Response,
    attachment_id: uuid.UUID,
    viewer: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> LinkOut:
    """A link that opens the file for 5 minutes (whoever may see it)."""
    link = service.view_link(session, viewer, attachment_id, clock())
    set_response_message(request, "File link")
    response.status_code = 200
    return link
