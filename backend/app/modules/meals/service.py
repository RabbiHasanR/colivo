import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import ColumnElement
from sqlmodel import Session, col, func, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership
from app.modules.homes.dates import day_text, home_today, next_month_start
from app.modules.homes.models import Home
from app.modules.meals.constants import (
    MEAL_LOCKED,
    OUT_OF_RANGE,
    SESSION_NOT_FOUND,
    SESSION_OFF,
    STARTING_SESSIONS,
)
from app.modules.meals.models import MealEntry, MealSession
from app.modules.meals.schemas import MealEntryIn, MealEntryOut


def add_meal_sessions(session: Session, home: Home) -> None:
    """Give a new home its Breakfast, Lunch and Dinner (not committed).

    Args:
        session: The database session.
        home: The new home.
    """
    for kind, is_on in STARTING_SESSIONS:
        session.add(MealSession(home_id=home.id, kind=kind, is_on=is_on))


def last_meal_day(today: date) -> date:
    """The last day meals can be set for: the end of next month.

    Args:
        today: Today in the home.

    Returns:
        The last day of the month after today's.
    """
    return next_month_start(next_month_start(today)) - timedelta(days=1)


def get_meal_session(
    session: Session, home_id: uuid.UUID, session_id: uuid.UUID
) -> MealSession:
    """One of the home's meal sessions; another home's are never found.

    Args:
        session: The database session.
        home_id: The home the request is for.
        session_id: The session asked for.

    Returns:
        The meal session.

    Raises:
        HTTPException: 404 for another home's session or an unknown id.
    """
    meal_session = session.exec(
        select(MealSession).where(
            MealSession.id == session_id, MealSession.home_id == home_id
        )
    ).first()
    if meal_session is None:
        raise HTTPException(404, SESSION_NOT_FOUND)
    return meal_session


def save_meal_entry(
    session: Session, editor: Membership, data: MealEntryIn, now: datetime
) -> MealEntryOut:
    """Set a member's own and guest meals for one date and session (FR-08).

    Args:
        session: The database session.
        editor: Who is setting them.
        data: The member, session, date and counts.
        now: The current time.

    Returns:
        The saved entry.

    Raises:
        HTTPException: 400 for a day that has ended in the home's time zone,
            or one after the end of next month, or a session that is off;
            404 for another home's member or session.
    """
    # Two saves for one member wait for each other on the member's row.
    member = get_member(session, editor.home_id, data.membership_id, lock=True)
    meal_session = get_meal_session(session, member.home_id, data.meal_session_id)
    if not meal_session.is_on:
        raise HTTPException(
            400, SESSION_OFF.format(session=meal_session.kind.capitalize())
        )
    today = home_today(session, member.home_id, now)
    if data.served_on < today:
        raise HTTPException(400, MEAL_LOCKED)
    last = last_meal_day(today)
    if data.served_on > last:
        raise HTTPException(400, OUT_OF_RANGE.format(last=day_text(last)))
    entry = session.exec(
        select(MealEntry).where(
            MealEntry.membership_id == member.id,
            MealEntry.served_on == data.served_on,
            MealEntry.meal_session_id == data.meal_session_id,
        )
    ).first() or MealEntry(home_id=member.home_id, **data.model_dump())
    entry.own, entry.guests = data.own, data.guests
    session.add(entry)
    session.commit()
    home_id, day = member.home_id, entry.served_on
    return MealEntryOut(
        **data.model_dump(),
        member_total=plates(
            session, home_id, day, col(MealEntry.membership_id) == member.id
        ),
        cook_for=plates(
            session,
            home_id,
            day,
            col(MealEntry.meal_session_id) == entry.meal_session_id,
        ),
        cook_for_total=plates(session, home_id, day),
    )


def plates(
    session: Session, home_id: uuid.UUID, day: date, *conditions: ColumnElement[bool]
) -> Decimal:
    """Own + guest meals of a home's day, in sessions that are on (BR-24).

    Args:
        session: The database session.
        home_id: The home.
        day: The date.
        *conditions: Only the entries that also meet these: one member, one
            session.

    Returns:
        The number of plates, without weights.
    """
    return session.exec(
        select(func.coalesce(func.sum(MealEntry.own + MealEntry.guests), 0))
        .join(MealSession, col(MealSession.id) == MealEntry.meal_session_id)
        .where(
            MealEntry.home_id == home_id,
            MealEntry.served_on == day,
            col(MealSession.is_on),
            *conditions,
        )
    ).one()
