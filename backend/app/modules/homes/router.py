import uuid

from fastapi import Request, Response

from app.api.deps import OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.homes import service
from app.modules.homes.schemas import RoomIn, RoomOut, RoomPatch, RoomsOut, SetupOut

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


@router.patch("/rooms/{room_id}")
def update_room(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    data: RoomPatch,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomOut:
    """Change a room's name, rent or beds (owner or manager)."""
    room = service.update_room(session, membership, room_id, data, clock())
    set_response_message(request, "Room saved")
    response.status_code = 200
    return service.room_out(session, room)


@router.get("/rooms")
def list_rooms(
    request: Request,
    response: Response,
    membership: OwnerOrManagerDep,
    session: SessionDep,
) -> RoomsOut:
    """The home's rooms with who is in them (owner or manager)."""
    set_response_message(request, "Rooms")
    response.status_code = 200
    return service.list_rooms(session, membership.home_id)


@router.delete("/rooms/{room_id}")
def remove_room(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomOut:
    """Remove an empty room; it is archived (owner or manager)."""
    room = service.remove_room(session, membership, room_id, clock())
    set_response_message(request, "Room removed")
    response.status_code = 200
    return service.room_out(session, room)
