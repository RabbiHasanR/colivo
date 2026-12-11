"""Members' change requests after the lock (B40 to B42)."""

import uuid
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import STAFF, Membership
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.dates import day_text, home_today
from app.modules.homes.models import Home
from app.modules.meals import service
from app.modules.meals.constants import (
    ALREADY_DECIDED,
    NOT_LOCKED,
    REQUEST_NOT_FOUND,
    REQUEST_OPEN,
)
from app.modules.meals.models import MealChangeRequest, MealSession, RequestStatus
from app.modules.meals.schemas import (
    ChangeRequestIn,
    ChangeRequestOut,
    MealEntryIn,
    RequestDecidedOut,
)


def ask_change(
    session: Session, asker: Membership, data: ChangeRequestIn, now: datetime
) -> ChangeRequestOut:
    """Ask to change one's own meals after the lock (B40), or on an away day (B6).

    Args:
        session: The database session.
        asker: The member asking, for their own meal.
        data: The session, date and the counts asked for.
        now: The current time.

    Returns:
        The pending request.

    Raises:
        HTTPException: 400 for a session that is off or a day the member
            doesn't live in the home; while the meal is still open for the
            member and they aren't away that day, or while it has an open
            request; 404 for another home's
            session.
    """
    # Two asks by one member wait for each other on the member's row.
    get_member(session, asker.home_id, asker.id, lock=True)
    meal_session = service.get_meal_session(
        session, asker.home_id, data.meal_session_id
    )
    service.check_on(meal_session)
    service.check_lives_on(session, asker, data.served_on)
    zone = ZoneInfo(session.get_one(Home, asker.home_id).time_zone)
    day = service.session_day(session, meal_session, data.served_on)
    locked = service.is_closed(
        asker, meal_session, data.served_on, now, zone
    ) or service.is_locked(asker, day)
    # A member away can't change their own meals, so they ask even while open.
    if not locked and not service.is_away(session, asker, data.served_on):
        raise HTTPException(400, NOT_LOCKED.format(session=meal_session.name))
    if open_request(session, asker, data) is not None:
        raise HTTPException(
            400,
            REQUEST_OPEN.format(
                session=meal_session.name, day=day_text(data.served_on)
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
    return request_out(session, request, meal_session, asker, now)


def decide_request(
    session: Session,
    decider: Membership,
    request_id: uuid.UUID,
    *,
    approve: bool,
    now: datetime,
) -> RequestDecidedOut:
    """Approve or decline a member's change request (B41).

    Approving changes the member's meal in the same transaction.

    Args:
        session: The database session.
        decider: The owner or a manager.
        request_id: The request.
        approve: True to approve, False to decline.
        now: The current time.

    Returns:
        The decided request and, when approved, the meal's new totals.

    Raises:
        HTTPException: 400 for a request already decided; 404 for another
            home's request or an unknown id.
    """
    request = session.exec(
        select(MealChangeRequest)
        .where(
            MealChangeRequest.id == request_id,
            MealChangeRequest.home_id == decider.home_id,
        )
        .with_for_update()
    ).first()
    if request is None:
        raise HTTPException(404, REQUEST_NOT_FOUND)
    if request.status != RequestStatus.PENDING:
        raise HTTPException(400, ALREADY_DECIDED.format(status=request.status))
    old_values = request_values(request)
    request.status = RequestStatus.APPROVED if approve else RequestStatus.DECLINED
    request.decided_by, request.decided_at = decider.id, now
    session.add(request)
    session.flush()
    history.record_change(
        session,
        home_id=decider.home_id,
        changed_by=decider.id,
        entity=ChangeEntity.MEAL_CHANGE_REQUEST,
        entity_id=request.id,
        action=ChangeAction.UPDATE,
        old_values=old_values,
        new_values=request_values(request),
    )
    entry = None
    if approve:
        # Saving the meal commits the decision with it.
        entry = service.save_meal_entry(
            session,
            decider,
            MealEntryIn(
                membership_id=request.membership_id,
                meal_session_id=request.meal_session_id,
                served_on=request.served_on,
                own=request.own,
                guests=request.guests,
            ),
            now,
        )
    else:
        session.commit()
    member = session.get_one(Membership, request.membership_id)
    meal_session = session.get_one(MealSession, request.meal_session_id)
    return RequestDecidedOut(
        request=request_out(session, request, meal_session, member, now),
        entry=entry,
    )


def pending_requests(
    session: Session, viewer: Membership, now: datetime
) -> list[ChangeRequestOut]:
    """The open change requests the viewer sees, oldest first (B41).

    Args:
        session: The database session.
        viewer: Who is asking.
        now: The current time.

    Returns:
        For the owner or a manager, everyone's in the home; for a member,
        their own.
    """
    query = select(MealChangeRequest).where(
        MealChangeRequest.home_id == viewer.home_id,
        MealChangeRequest.status == RequestStatus.PENDING,
    )
    if viewer.role not in STAFF:
        query = query.where(MealChangeRequest.membership_id == viewer.id)
    return [
        request_out(
            session,
            request,
            session.get_one(MealSession, request.meal_session_id),
            session.get_one(Membership, request.membership_id),
            now,
        )
        for request in session.exec(
            query.order_by(
                col(MealChangeRequest.requested_at), col(MealChangeRequest.id)
            )
        )
    ]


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
    now: datetime,
) -> ChangeRequestOut:
    """A request as the screens show it, with the counts the member has now.

    Args:
        session: The database session.
        request: The change request.
        meal_session: Its session.
        member: Whose meal it is.
        now: The current time.

    Returns:
        The request.
    """
    meal = service.meal_on(
        session,
        member,
        request.meal_session_id,
        request.served_on,
        home_today(session, member.home_id, now),
    )
    return ChangeRequestOut(
        id=request.id,
        membership_id=member.id,
        name=member.name,
        meal_session_id=meal_session.id,
        session_name=meal_session.name,
        served_on=request.served_on,
        own=request.own,
        guests=request.guests,
        was_own=meal.own if meal else Decimal(0),
        was_guests=meal.guests if meal else Decimal(0),
        status=request.status,
        requested_at=request.requested_at,
    )
