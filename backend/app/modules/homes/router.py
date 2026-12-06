import uuid
from datetime import date
from typing import Annotated

from fastapi import Query, Request, Response

from app.api.deps import CurrentMemberDep, OwnerDep, OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.homes import service
from app.modules.homes.schemas import (
    HomeDetailsOut,
    HomeDetailsPatch,
    HomeDetailsPublicOut,
    HomePhotosIn,
    HomeRulesIn,
    HomeRulesOut,
    RentChangeIn,
    RoomIn,
    RoomLeaveIn,
    RoomOut,
    RoomPatch,
    RoomPersonIn,
    RoomPhotosIn,
    RoomsOut,
    SetupOut,
)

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
) -> RoomsOut:
    """Add a room with its rent and beds (owner or manager).

    Answers with the whole rooms table: every room's share, the total and
    the gap change with it (B63).
    """
    service.add_room(session, membership, data, clock())
    set_response_message(request, "Room added")
    response.status_code = 201
    return service.list_rooms(session, membership.home_id, clock())


@router.patch("/rooms/{room_id}")
def update_room(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    data: RoomPatch,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomsOut:
    """Change a room's name, rent or beds (owner or manager).

    Answers with the whole rooms table, as adding one does (B63).
    """
    service.update_room(session, membership, room_id, data, clock())
    set_response_message(request, "Room saved")
    response.status_code = 200
    return service.list_rooms(session, membership.home_id, clock())


@router.get("/rooms")
def list_rooms(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomsOut:
    """The home's rooms with who is in them, for every member (B82)."""
    set_response_message(request, "Rooms")
    response.status_code = 200
    return service.list_rooms(session, membership.home_id, clock())


@router.delete("/rooms/{room_id}")
def remove_room(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomsOut:
    """Remove an empty room; it is archived (owner or manager).

    Answers with the whole rooms table, as adding one does (B91).
    """
    service.remove_room(session, membership, room_id, clock())
    set_response_message(request, "Room removed")
    response.status_code = 200
    return service.list_rooms(session, membership.home_id, clock())


@router.get("/home/rules")
def get_rules(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeRulesOut | None:
    """The home's rules, for every member; none until first saved (B82)."""
    rules = service.current_rules(session, membership.home_id)
    set_response_message(request, "Home rules")
    response.status_code = 200
    return service.rules_out(session, rules, clock()) if rules else None


@router.put("/home/rules")
def save_rules(
    request: Request,
    response: Response,
    data: HomeRulesIn,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeRulesOut:
    """Save the home's rules, from today (owner only)."""
    rules = service.save_rules(session, owner, data, clock())
    set_response_message(request, "Home rules saved")
    response.status_code = 200
    return service.rules_out(session, rules, clock())


@router.get("/home")
def get_home(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeDetailsOut | HomeDetailsPublicOut:
    """The home and its landlord, as the one asking may see them (B81).

    Everything for the owner and managers; for a member, the home's facts
    and the landlord's name.
    """
    set_response_message(request, "Home")
    response.status_code = 200
    return service.get_home_details_for(session, membership, clock())


@router.patch("/home")
def update_home(
    request: Request,
    response: Response,
    data: HomeDetailsPatch,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeDetailsOut:
    """Change the home's name, address, lease start or landlord rent (owner)."""
    service.update_home_details(session, owner, data, clock())
    set_response_message(request, "Home saved")
    response.status_code = 200
    return service.get_home_details(session, owner.home_id, clock())


@router.post("/home/rent-changes", status_code=201)
def change_rent(
    request: Request,
    response: Response,
    data: RentChangeIn,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeDetailsOut:
    """Change the landlord's rent from a month, with the reason (owner)."""
    service.change_home_rent(session, owner, data, clock())
    set_response_message(request, "Rent changed")
    response.status_code = 201
    return service.get_home_details(session, owner.home_id, clock())


@router.delete("/home/rent-changes/{month}")
def remove_rent_change(
    request: Request,
    response: Response,
    month: date,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeDetailsOut:
    """Remove a rent change that hasn't started, by its month's 1st (owner)."""
    service.remove_rent_change(session, owner, month, clock())
    set_response_message(request, "Rent change removed")
    response.status_code = 200
    return service.get_home_details(session, owner.home_id, clock())


@router.post("/home/photos")
def add_home_photos(
    request: Request,
    response: Response,
    data: HomePhotosIn,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeDetailsOut:
    """Add one or several photos of the home, all or none (owner only)."""
    service.add_home_photos(session, owner, data)
    set_response_message(request, "Photos added")
    response.status_code = 201
    return service.get_home_details(session, owner.home_id, clock())


@router.post("/rooms/{room_id}/people")
def add_room_person(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    data: RoomPersonIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomsOut:
    """Put someone living in the home in a room, from a month (owner or manager).

    Answers with the whole rooms table: they may leave another room (B119).
    """
    service.add_room_person(session, membership, room_id, data, clock())
    set_response_message(request, "Member added to the room")
    response.status_code = 201
    return service.list_rooms(session, membership.home_id, clock())


@router.delete("/rooms/{room_id}/people/{member_id}")
def remove_room_person(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    member_id: uuid.UUID,
    data: Annotated[RoomLeaveIn, Query()],
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomsOut:
    """Take someone out of a room, from a month; they stay a member (B126).

    Someone who only has a plan to live in it loses the plan. Answers with
    the whole rooms table, as adding someone does.
    """
    service.remove_room_person(session, membership, room_id, member_id, data, clock())
    set_response_message(request, "Removed from the room")
    response.status_code = 200
    return service.list_rooms(session, membership.home_id, clock())


@router.post("/rooms/{room_id}/photos")
def add_room_photos(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    data: RoomPhotosIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomOut:
    """Add one or several photos of a room, all or none (owner or manager)."""
    room = service.add_room_photos(session, editor, room_id, data)
    set_response_message(request, "Photos added")
    response.status_code = 201
    return service.room_out(session, room, clock())


@router.delete("/rooms/{room_id}/photos/{attachment_id}")
def remove_room_photo(
    request: Request,
    response: Response,
    room_id: uuid.UUID,
    attachment_id: uuid.UUID,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RoomOut:
    """Take a photo off a room; it is kept, marked removed (owner or manager)."""
    room = service.remove_room_photo(session, editor, room_id, attachment_id, clock())
    set_response_message(request, "Photo removed")
    response.status_code = 200
    return service.room_out(session, room, clock())


@router.delete("/home/photos/{attachment_id}")
def remove_home_photo(
    request: Request,
    response: Response,
    attachment_id: uuid.UUID,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeDetailsOut:
    """Take a photo off the home; it is kept, marked removed (owner only)."""
    service.remove_home_photo(session, owner, attachment_id, clock())
    set_response_message(request, "Photo removed")
    response.status_code = 200
    return service.get_home_details(session, owner.home_id, clock())
