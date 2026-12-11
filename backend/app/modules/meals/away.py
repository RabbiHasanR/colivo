"""Away days (Phase 3c): a member out for some days, their meals Not eating.

See specs/data-model.md → Away days.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership
from app.modules.homes.dates import home_today, month_start
from app.modules.homes.models import Home
from app.modules.meals import eating, service
from app.modules.meals.models import Absence, AbsenceStatus, MealSession
from app.modules.meals.schemas import (
    AwayChangedOut,
    AwayIn,
    AwayOut,
    SkippedOut,
    SkipReason,
)


def list_away(
    session: Session, viewer: Membership, member_id: uuid.UUID | None
) -> list[AwayOut]:
    """A member's away days, latest first; cancelled ones left out (B1).

    Args:
        session: The database session.
        viewer: Who reads them (the router checks who may be named).
        member_id: Whose; None is the viewer's.

    Returns:
        Their away days, with who added each.

    Raises:
        HTTPException: 404 for another home's member.
    """
    member = get_member(session, viewer.home_id, member_id or viewer.id)
    rows = session.exec(
        select(Absence, Membership)
        .join(Membership, col(Membership.id) == Absence.created_by)
        .where(
            Absence.membership_id == member.id,
            Absence.status != AbsenceStatus.CANCELLED,
        )
        .order_by(col(Absence.first_day).desc())
    ).all()
    return [away_out(absence, added_by) for absence, added_by in rows]


def add_away(
    session: Session, adder: Membership, data: AwayIn, now: datetime
) -> AwayChangedOut:
    """Add away days for a member: mine, or anyone's for the owner and managers (B1).

    Args:
        session: The database session.
        adder: Who adds them (the router checks who may be named).
        data: Whose, the first and last day, and the note.
        now: The current time.

    Returns:
        The away days, with the meals they changed.

    Raises:
        HTTPException: 404 for another home's member.
    """
    [member] = eating.members_of(session, adder, [data.membership_id or adder.id])
    absence = Absence(
        home_id=member.home_id,
        membership_id=member.id,
        first_day=data.first_day,
        last_day=data.last_day,
        note=data.note,
        created_by=adder.id,
    )
    session.add(absence)
    zone = ZoneInfo(session.get_one(Home, member.home_id).time_zone)
    sessions = service.sessions_on(session, member.home_id)
    today = home_today(session, member.home_id, now)
    skipped: list[SkippedOut] = []
    changed: set[eating.MealKey] = set()
    for day in service.dates_between(absence.first_day, absence.last_day):
        for meal_session in sessions:
            reason = why_left(session, adder, meal_session, day, now, zone)
            if reason:
                skipped.append(
                    SkippedOut(
                        membership_id=member.id,
                        meal_session_id=meal_session.id,
                        served_on=day,
                        reason=reason,
                    )
                )
                continue
            # Not eating, the mark set; guest meals stay (B2).
            service.put_entry(
                session,
                adder,
                member,
                meal_session.id,
                day,
                own=Decimal(0),
                sure=True,
                now=now,
            )
            changed.add((member.id, meal_session.id, day))
    session.commit()
    return changed_out(session, absence, adder, skipped, changed, today)


def changed_out(
    session: Session,
    absence: Absence,
    added_by: Membership,
    skipped: list[SkippedOut],
    changed: set[eating.MealKey],
    today: date,
) -> AwayChangedOut:
    """The answer to a change of away days, so the web reads nothing again (B2).

    Args:
        session: The database session, after the commit.
        absence: The away days after the change.
        added_by: Who added them.
        skipped: The meals left as they were, with why.
        changed: Whose meal, in which session, on which date, for each
            changed.
        today: Today in the home.

    Returns:
        The away days; the meals skipped; today's change; this month's grid
        change (later months aren't on the grid yet); and the member's last
        away day when away today.
    """
    home_id = absence.home_id
    today_sessions = {session_id for _, session_id, day in changed if day == today}
    return AwayChangedOut(
        away=away_out(absence, added_by),
        skipped=skipped,
        today=eating.today_change(
            session,
            home_id,
            {absence.membership_id: today_sessions} if today_sessions else {},
            today,
        ),
        month=eating.month_change(
            session,
            home_id,
            {key for key in changed if month_start(key[2]) == month_start(today)},
            today,
        ),
        away_until=service.away_today(session, home_id, today).get(
            absence.membership_id
        ),
    )


def away_out(absence: Absence, added_by: Membership) -> AwayOut:
    """Away days as the list and the answers show them.

    Args:
        absence: The away days.
        added_by: Who added them.

    Returns:
        Their dates, note, status, and the name of who added them.
    """
    return AwayOut(
        id=absence.id,
        membership_id=absence.membership_id,
        first_day=absence.first_day,
        last_day=absence.last_day,
        note=absence.note,
        status=absence.status,
        added_by=added_by.name,
    )


def why_left(
    session: Session,
    editor: Membership,
    meal_session: MealSession,
    day: date,
    now: datetime,
    zone: ZoneInfo,
) -> SkipReason | None:
    """Why a meal is left as it is by away days: confirmed, or closed (B2).

    ``eating.skip_reason`` would call every away day "away".

    Args:
        session: The database session.
        editor: Who changes the away days: the closing time is theirs.
        meal_session: The session, which is on.
        day: The date, inside the member's stay.
        now: The current time.
        zone: The home's time zone.

    Returns:
        Confirmed, or locked (closed for the editor); None when it can change.
    """
    if service.session_day(session, meal_session, day).confirmed_at is not None:
        return SkipReason.CONFIRMED
    if service.is_closed(editor, meal_session, day, now, zone):
        return SkipReason.LOCKED
    return None
