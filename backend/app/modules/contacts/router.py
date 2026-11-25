from fastapi import Request, Response

from app.api.deps import OwnerDep, OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.contacts import service
from app.modules.contacts.schemas import ContactIn, ContactOut, LandlordIn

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
