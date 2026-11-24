from fastapi import Request, Response

from app.api.deps import OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.homes import service
from app.modules.homes.schemas import RoomIn, RoomOut, SetupOut

router = CoreRouter()


@router.get("/home/setup")
def get_setup(
    request: Request,
    response: Response,
    membership: OwnerOrManagerDep,
    session: SessionDep,
) -> SetupOut:
    """The setup checklist of the logged-in owner's or manager's home."""
    set_response_message(request, "Setup checklist")
    response.status_code = 200
    return service.get_setup(session, membership.home_id)


@router.post("/rooms")
def add_room(
    request: Request,
    response: Response,
    data: RoomIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomOut:
    """Add a room with its rent and beds (owner or manager)."""
    room = service.add_room(session, membership, data, clock())
    set_response_message(request, "Room added")
    response.status_code = 201
    return service.room_out(session, room)
