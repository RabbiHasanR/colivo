"""Members' change requests after the lock (B40 to B42)."""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.dates import day_text
from app.modules.homes.models import Home
from app.modules.meals import service
from app.modules.meals.constants import NOT_LOCKED, REQUEST_OPEN
from app.modules.meals.models import MealChangeRequest, MealSession, RequestStatus
from app.modules.meals.schemas import ChangeRequestIn, ChangeRequestOut


def ask_change(
    session: Session, asker: Membership, data: ChangeRequestIn, now: datetime
) -> ChangeRequestOut:
    """Ask to change one's own meals in a session after the lock (B40).

    Args:
        session: The database session.
        asker: The member asking, for their own meal.
        data: The session, date and the counts asked for.
        now: The current time.

    Returns:
        The pending request.

    Raises:
        HTTPException: 400 while the meal is still open for the member, or
            while it has an open request.
    """
    # Two asks by one member wait for each other on the member's row.
    get_member(session, asker.home_id, asker.id, lock=True)
    meal_session = service.get_meal_session(
        session, asker.home_id, data.meal_session_id
    )
    zone = ZoneInfo(session.get_one(Home, asker.home_id).time_zone)
    day = service.session_day(session, meal_session, data.served_on)
    locked = service.is_closed(
        asker, meal_session, data.served_on, now, zone
    ) or service.is_locked(asker, day)
    if not locked:
        raise HTTPException(
            400, NOT_LOCKED.format(session=meal_session.kind.capitalize())
        )
    if open_request(session, asker, data) is not None:
        raise HTTPException(
            400,
            REQUEST_OPEN.format(
                session=meal_session.kind, day=day_text(data.served_on)
            ),
        )
    request = MealChangeRequest(
        home_id=asker.home_id,
        membership_id=asker.id,
        requested_at=now,
        **data.model_dump(),
    )
    session.add(request)
    session.flush()
    history.record_change(
        session,
        home_id=asker.home_id,
        changed_by=asker.id,
        entity=ChangeEntity.MEAL_CHANGE_REQUEST,
        entity_id=request.id,
        action=ChangeAction.CREATE,
        old_values=None,
        new_values=request_values(request),
    )
    session.commit()
    return request_out(session, request, meal_session, asker)


def open_request(
    session: Session, member: Membership, data: ChangeRequestIn
) -> MealChangeRequest | None:
    """A member's pending request for one date and session, if any.

    Args:
        session: The database session.
        member: The member.
        data: The session and date.

    Returns:
        The pending request, or None.
    """
    return session.exec(
        select(MealChangeRequest).where(
            MealChangeRequest.membership_id == member.id,
            MealChangeRequest.meal_session_id == data.meal_session_id,
            MealChangeRequest.served_on == data.served_on,
            MealChangeRequest.status == RequestStatus.PENDING,
        )
    ).first()


def request_values(request: MealChangeRequest) -> dict[str, str]:
    """A request's counts and status for the history, as the database keeps them.

    Args:
        request: The change request.

    Returns:
        Own and guest meals as text (``2.0``), and the status.
    """
    tenth = Decimal("0.1")
    return {
        "own": str(request.own.quantize(tenth)),
        "guests": str(request.guests.quantize(tenth)),
        "status": request.status,
    }


def request_out(
    session: Session,
    request: MealChangeRequest,
    meal_session: MealSession,
    member: Membership,
) -> ChangeRequestOut:
    """A request as the screens show it, with the counts the member has now.

    Args:
        session: The database session.
        request: The change request.
        meal_session: Its session.
        member: Whose meal it is.

    Returns:
        The request.
    """
    entry = service.entry_of(
        session, member.id, request.meal_session_id, request.served_on
    )
    return ChangeRequestOut(
        id=request.id,
        membership_id=member.id,
        name=member.name,
        meal_session_id=meal_session.id,
        kind=meal_session.kind,
        served_on=request.served_on,
        own=request.own,
        guests=request.guests,
        was_own=entry.own if entry else Decimal(0),
        was_guests=entry.guests if entry else Decimal(0),
        status=request.status,
        requested_at=request.requested_at,
    )
