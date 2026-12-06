import uuid

from fastapi import Request, Response

from app.api.deps import CurrentMemberDep, OwnerDep, OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.contacts import service
from app.modules.contacts.schemas import (
    ContactEndIn,
    ContactIn,
    ContactOut,
    ContactPatch,
    ContactPublicOut,
    ContactStatus,
    LandlordIn,
)
from app.modules.files.schemas import DocumentsIn, PhotoIn

router = CoreRouter()


@router.put("/home/landlord")
def set_landlord(
    request: Request,
    response: Response,
    data: LandlordIn,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> ContactOut:
    """Save the home's landlord: name, phones and emails (owner only)."""
    landlord = service.set_landlord(session, owner, data, clock())
    set_response_message(request, "Landlord saved")
    response.status_code = 200
    return service.contact_out(session, landlord)


@router.post("/contacts")
def add_contact(
    request: Request,
    response: Response,
    data: ContactIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> ContactOut:
    """Add a contact: cook, provider, caretaker… (owner or manager)."""
    contact = service.add_contact(session, editor, data, clock())
    set_response_message(request, "Contact added")
    response.status_code = 201
    return service.contact_out(session, contact)


@router.patch("/contacts/{contact_id}")
def update_contact(
    request: Request,
    response: Response,
    contact_id: uuid.UUID,
    data: ContactPatch,
    editor: OwnerOrManagerDep,
    session: SessionDep,
) -> ContactOut:
    """Change a contact; phones and emails are replaced (owner or manager)."""
    contact = service.update_contact(session, editor, contact_id, data)
    set_response_message(request, "Contact saved")
    response.status_code = 200
    return service.contact_out(session, contact)


@router.post("/contacts/{contact_id}/end")
def end_contact(
    request: Request,
    response: Response,
    contact_id: uuid.UUID,
    data: ContactEndIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> ContactOut:
    """Mark a contact as left from a date; they move to Past (owner or manager)."""
    contact = service.end_contact(session, editor, contact_id, data, clock())
    set_response_message(request, "Marked as left")
    response.status_code = 200
    return service.contact_out(session, contact)


@router.post("/contacts/{contact_id}/reactivate")
def reactivate_contact(
    request: Request,
    response: Response,
    contact_id: uuid.UUID,
    editor: OwnerOrManagerDep,
    session: SessionDep,
) -> ContactOut:
    """Bring back a contact who left; they move to Current (owner or manager)."""
    contact = service.reactivate_contact(session, editor, contact_id)
    set_response_message(request, "Working again")
    response.status_code = 200
    return service.contact_out(session, contact)


@router.get("/contacts")
def list_contacts(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    status: ContactStatus = ContactStatus.CURRENT,
) -> list[ContactOut] | list[ContactPublicOut]:
    """The home's contacts, as the one asking may see them (FR-112).

    Everything for the owner and managers; for members, the names, kinds and
    phones of current contacts other than the landlord.
    """
    set_response_message(request, "Contacts")
    response.status_code = 200
    return service.list_contacts_for(session, membership, status)


@router.put("/contacts/{contact_id}/photo")
def set_contact_photo(
    request: Request,
    response: Response,
    contact_id: uuid.UUID,
    data: PhotoIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
) -> ContactOut:
    """Set or remove a contact's photo (owner or manager; the landlord's: owner)."""
    contact = service.set_contact_photo(session, editor, contact_id, data)
    set_response_message(request, "Photo saved")
    response.status_code = 200
    return service.contact_out(session, contact)


@router.post("/contacts/{contact_id}/documents")
def add_contact_documents(
    request: Request,
    response: Response,
    contact_id: uuid.UUID,
    data: DocumentsIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
) -> ContactOut:
    """Add documents to a contact (owner or manager; the landlord's: owner)."""
    contact = service.add_contact_documents(session, editor, contact_id, data)
    set_response_message(request, "Documents added")
    response.status_code = 201
    return service.contact_out(session, contact)


@router.delete("/contacts/{contact_id}/documents/{attachment_id}")
def remove_contact_document(
    request: Request,
    response: Response,
    contact_id: uuid.UUID,
    attachment_id: uuid.UUID,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> ContactOut:
    """Take a document off a contact; it is kept, marked removed."""
    contact = service.remove_contact_document(
        session, editor, contact_id, attachment_id, clock()
    )
    set_response_message(request, "Document removed")
    response.status_code = 200
    return service.contact_out(session, contact)
