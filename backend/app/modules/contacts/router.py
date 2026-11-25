from fastapi import Request, Response

from app.api.deps import OwnerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.contacts import service
from app.modules.contacts.schemas import ContactOut, LandlordIn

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
