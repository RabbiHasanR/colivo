"""Away days (Phase 3c): a member out for some days, their meals Not eating.

See specs/data-model.md → Away days.
"""

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import STAFF, Membership, MembershipPeriod
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.dates import day_text, home_today, month_start
from app.modules.homes.models import Home
from app.modules.meals import eating, service
from app.modules.meals.constants import (
    ALREADY_AWAY,
    AWAY_ANSWERED,
    AWAY_CANCELLED,
    AWAY_DECLINED,
    AWAY_MOST_DAYS,
    AWAY_NOT_FOUND,
    AWAY_PAST_DAYS,
    AWAY_REQUEST_GUESTS,
    AWAY_TOO_LONG,
    AWAY_WAITING,
    NOT_YOUR_AWAY,
    OUTSIDE_STAY,
)
from app.modules.meals.models import Absence, AbsenceStatus, MealSession
from app.modules.meals.schemas import (
    AwayChangedOut,
    AwayChangeIn,
    AwayGuestsIn,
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


def away_requests(session: Session, viewer: Membership) -> list[AwayOut]:
    """The home's away requests waiting for an answer, oldest first (B16).

    Args:
        session: The database session.
        viewer: The owner or a manager (the router checks).

    Returns:
        The requests, with who asked.
    """
    rows = session.exec(
        select(Absence, Membership)
        .join(Membership, col(Membership.id) == Absence.created_by)
        .where(
            Absence.home_id == viewer.home_id,
            Absence.status == AbsenceStatus.PENDING,
        )
        .order_by(col(Absence.created_at), col(Absence.id))
    ).all()
    return [away_out(absence, added_by) for absence, added_by in rows]


def add_away(
    session: Session, adder: Membership, data: AwayIn, now: datetime
) -> AwayChangedOut:
    """Add away days for a member: mine, or anyone's for the owner and managers (B1).

    A member's days from before today are a request, with nothing written
    until it is answered (B15).

    Args:
        session: The database session.
        adder: Who adds them (the router checks who may be named).
        data: Whose, the first and last day, and the note.
        now: The current time.

    Returns:
        The away days, with the meals they changed.

    Raises:
        HTTPException: 404 for another home's member; 400 for guest meals on
            a request.
    """
    [member] = eating.members_of(session, adder, [data.membership_id or adder.id])
    today = home_today(session, member.home_id, now)
    # A member's days from before today wait for the owner or a manager,
    # who add any days (B12, B15).
    waits = adder.role not in STAFF and data.first_day < today
    # A request carries no guest meals: nothing is written until approved.
    if waits and data.guests:
        raise HTTPException(400, AWAY_REQUEST_GUESTS)
    check_days(session, member, data.first_day, data.last_day, None)
    guests = checked_guests(session, member.home_id, data.guests)
    absence = Absence(
        home_id=member.home_id,
        membership_id=member.id,
        first_day=data.first_day,
        last_day=data.last_day,
        note=data.note,
        status=AbsenceStatus.PENDING if waits else AbsenceStatus.APPROVED,
        created_by=adder.id,
    )
    session.add(absence)
    record(session, adder, absence, None)
    changed, skipped = (
        (set(), [])
        if waits
        else go_away(session, adder, member, days_of(absence), guests, now)
    )
    session.commit()
    return changed_out(session, adder, absence, skipped, changed, now)


def change_away(
    session: Session,
    editor: Membership,
    away_id: uuid.UUID,
    data: AwayChangeIn,
    now: datetime,
) -> AwayChangedOut:
    """Change the dates or note of away days: only the fields sent (B5).

    Days added become Not eating; days taken out go back to the usual meals.
    Guest meals sent are set on every away day (B18). A member changes today
    and later; the owner and managers any day (B12).

    Args:
        session: The database session.
        editor: Who changes them (the router checks whose they may be).
        away_id: The away days.
        data: The new first or last day, or note.
        now: The current time.

    Returns:
        The away days, with the meals they changed.
    """
    absence = away_in(session, editor, away_id, {AbsenceStatus.APPROVED})
    [member] = eating.members_of(session, editor, [absence.membership_id])
    today = home_today(session, member.home_id, now)
    if editor.role not in STAFF:
        check_from_today(today, absence, data)
    first = data.first_day or absence.first_day
    last = data.last_day or absence.last_day
    check_days(session, member, first, last, absence.id)
    guests = checked_guests(session, member.home_id, data.guests)
    old_values = away_values(absence)
    before = days_of(absence)
    absence.first_day, absence.last_day = first, last
    if "note" in data.model_fields_set:
        absence.note = data.note
    session.add(absence)
    record(session, editor, absence, old_values)
    after = days_of(absence)
    # Guest meals sent cover every away day; a member's, today and later (B18).
    away_days = after if guests else after - before
    if editor.role not in STAFF:
        away_days = {day for day in away_days if day >= today}
    changed, skipped = go_away(session, editor, member, away_days, guests, now)
    back, kept = come_back(session, editor, member, before - after, now)
    session.commit()
    return changed_out(session, editor, absence, skipped + kept, changed | back, now)


def check_days(
    session: Session,
    member: Membership,
    first: date,
    last: date,
    changing: uuid.UUID | None,
) -> None:
    """Check away days: at most 92 days, inside one stay, overlapping none (B7).

    Args:
        session: The database session.
        member: Whose away days, their row locked.
        first: The first day.
        last: The last day.
        changing: The away days being changed, which may overlap themselves;
            None when adding.

    Raises:
        HTTPException: 400 for more than 92 days, or for the first day no
            stay of theirs covers with the days before it; 409 for days
            overlapping their other away days or request.
    """
    if (last - first).days + 1 > AWAY_MOST_DAYS:
        raise HTTPException(400, AWAY_TOO_LONG)
    stays = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == member.id)
    ).all()
    stay = next((each for each in stays if service.stay_has(each, first)), None)
    outside = next(
        (
            day
            for day in service.dates_between(first, last)
            if stay is None or not service.stay_has(stay, day)
        ),
        None,
    )
    if outside:
        raise HTTPException(
            400, OUTSIDE_STAY.format(name=member.name, day=day_text(outside))
        )
    other = session.exec(
        select(Absence)
        .where(
            Absence.membership_id == member.id,
            # A request blocks them as approved days do (B15).
            col(Absence.status).in_([AbsenceStatus.APPROVED, AbsenceStatus.PENDING]),
            Absence.id != changing,
            col(Absence.first_day) <= last,
            col(Absence.last_day) >= first,
        )
        .order_by(col(Absence.first_day))
    ).first()
    if other:
        raise HTTPException(
            409,
            ALREADY_AWAY.format(
                name=member.name, days=days_text(other.first_day, other.last_day)
            ),
        )


def days_text(first: date, last: date) -> str:
    """Write away days as people read them: ``21–23 Nov 2026``.

    Args:
        first: The first day.
        last: The last day.

    Returns:
        The days, the month and year written once where they are shared.
    """
    if first == last:
        return day_text(first)
    if first.year != last.year:
        return f"{day_text(first)}–{day_text(last)}"
    if first.month != last.month:
        return f"{first.day} {first:%b}–{day_text(last)}"
    return f"{first.day}–{day_text(last)}"


def check_from_today(today: date, absence: Absence, data: AwayChangeIn) -> None:
    """Refuse a change to away days before today (B5).

    Args:
        today: Today in the home.
        absence: The away days, as they are.
        data: The change.

    Raises:
        HTTPException: 400 for a first day moved when it or the new one is
            before today, or a last day before today.
    """
    moves_past_start = data.first_day is not None and (
        min(absence.first_day, data.first_day) < today
    )
    if moves_past_start or (data.last_day is not None and data.last_day < today):
        raise HTTPException(400, AWAY_PAST_DAYS)


def cancel_away(
    session: Session, editor: Membership, away_id: uuid.UUID, now: datetime
) -> AwayChangedOut:
    """Cancel away days, or a request for them (B5, B13, B15).

    A member's started away days end yesterday, the days already past
    staying away; others, and any the owner or a manager cancels, are
    cancelled, the row kept.

    Args:
        session: The database session.
        editor: Who cancels them (the router checks whose they may be).
        away_id: The away days.
        now: The current time.

    Returns:
        The away days, with the meals put back.
    """
    absence = away_in(
        session, editor, away_id, {AbsenceStatus.APPROVED, AbsenceStatus.PENDING}
    )
    [member] = eating.members_of(session, editor, [absence.membership_id])
    today = home_today(session, member.home_id, now)
    old_values = away_values(absence)
    # A request wrote no meal, so none goes back (B15).
    approved = absence.status == AbsenceStatus.APPROVED
    before = days_of(absence) if approved else set()
    # A member's started away days keep their past; the owner and managers
    # cancel them whole, and anyone a request (B13, B15).
    if approved and editor.role not in STAFF and absence.first_day < today:
        absence.last_day = today - timedelta(days=1)
        after = days_of(absence)
    else:
        absence.status = AbsenceStatus.CANCELLED
        after = set()
    session.add(absence)
    record(session, editor, absence, old_values)
    back, kept = come_back(session, editor, member, before - after, now)
    session.commit()
    return changed_out(session, editor, absence, kept, back, now)


def approve_away(
    session: Session, decider: Membership, away_id: uuid.UUID, now: datetime
) -> AwayChangedOut:
    """Approve a member's request for away days: their meals become Not eating (B16).

    Args:
        session: The database session.
        decider: The owner or a manager (the router checks).
        away_id: The request.
        now: The current time.

    Returns:
        The away days, with the meals they changed.

    Raises:
        HTTPException: 409 for days now overlapping other away days (B17).
    """
    absence = waiting_request(session, decider, away_id)
    [member] = eating.members_of(session, decider, [absence.membership_id])
    # Away days added since the member asked may overlap the request (B17).
    check_days(session, member, absence.first_day, absence.last_day, absence.id)
    answer(session, decider, absence, AbsenceStatus.APPROVED, now)
    changed, skipped = go_away(session, decider, member, days_of(absence), {}, now)
    session.commit()
    return changed_out(session, decider, absence, skipped, changed, now)


def decline_away(
    session: Session, decider: Membership, away_id: uuid.UUID, now: datetime
) -> AwayOut:
    """Decline a member's request for away days: kept, no meal written (B16).

    Args:
        session: The database session.
        decider: The owner or a manager (the router checks).
        away_id: The request.
        now: The current time.

    Returns:
        The away days, declined.
    """
    absence = waiting_request(session, decider, away_id)
    answer(session, decider, absence, AbsenceStatus.DECLINED, now)
    session.commit()
    return away_out(absence, session.get_one(Membership, absence.created_by))


def waiting_request(
    session: Session, decider: Membership, away_id: uuid.UUID
) -> Absence:
    """A request for away days still waiting for an answer.

    Args:
        session: The database session.
        decider: The owner or a manager.
        away_id: The request.

    Returns:
        The request.

    Raises:
        HTTPException: 404 for another home's or unknown ones; 409 for one
            no longer waiting (B17).
    """
    absence = away_in(session, decider, away_id, set(AbsenceStatus))
    if absence.status != AbsenceStatus.PENDING:
        raise HTTPException(409, AWAY_ANSWERED)
    return absence


def answer(
    session: Session,
    decider: Membership,
    absence: Absence,
    status: AbsenceStatus,
    now: datetime,
) -> None:
    """Answer a request for away days, kept in the history (B16; not committed).

    Args:
        session: The database session.
        decider: The owner or a manager.
        absence: The request, waiting.
        status: Approved or declined.
        now: The current time.
    """
    old_values = away_values(absence)
    absence.status = status
    absence.decided_by, absence.decided_at = decider.id, now
    session.add(absence)
    record(session, decider, absence, old_values)


# Why away days in a status can't take a change (B5, B15).
WHY_NOT = {
    AbsenceStatus.CANCELLED: AWAY_CANCELLED,
    AbsenceStatus.PENDING: AWAY_WAITING,
    AbsenceStatus.DECLINED: AWAY_DECLINED,
}


def away_in(
    session: Session,
    editor: Membership,
    away_id: uuid.UUID,
    statuses: set[AbsenceStatus],
) -> Absence:
    """Away days ``editor`` may change, in one of ``statuses``.

    Args:
        session: The database session.
        editor: Who changes them: their own, or anyone's for the owner and
            managers.
        away_id: The away days.
        statuses: Where they must be for the change.

    Returns:
        The away days.

    Raises:
        HTTPException: 404 for another home's or unknown ones; 403 for a
            member's change to someone else's (B10); 409 for any other status.
    """
    absence = session.exec(
        select(Absence).where(Absence.id == away_id, Absence.home_id == editor.home_id)
    ).first()
    if absence is None:
        raise HTTPException(404, AWAY_NOT_FOUND)
    if not service.may_change_meals_of(editor, absence.membership_id):
        raise HTTPException(403, NOT_YOUR_AWAY)
    if absence.status not in statuses:
        raise HTTPException(409, WHY_NOT[absence.status])
    return absence


def away_values(absence: Absence) -> dict[str, str | None]:
    """Away days as their history keeps them.

    Args:
        absence: The away days.

    Returns:
        Their days, note and status.
    """
    return {
        "first_day": absence.first_day.isoformat(),
        "last_day": absence.last_day.isoformat(),
        "note": absence.note,
        "status": absence.status,
    }


def record(
    session: Session,
    editor: Membership,
    absence: Absence,
    old_values: dict[str, str | None] | None,
) -> None:
    """Keep a change of away days in the history (B9; not committed).

    Args:
        session: The database session.
        editor: Who changed them.
        absence: The away days after the change.
        old_values: Their values before; None when added.
    """
    session.flush()
    history.record_change(
        session,
        home_id=absence.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.ABSENCE,
        entity_id=absence.id,
        action=ChangeAction.CREATE if old_values is None else ChangeAction.UPDATE,
        old_values=old_values,
        new_values=away_values(absence),
    )


def days_of(absence: Absence) -> set[date]:
    """Every day of away days, both ends counted.

    Args:
        absence: The away days.

    Returns:
        The days.
    """
    return set(service.dates_between(absence.first_day, absence.last_day))


def go_away(
    session: Session,
    editor: Membership,
    member: Membership,
    days: set[date],
    guests: dict[uuid.UUID, Decimal],
    now: datetime,
) -> tuple[set[eating.MealKey], list[SkippedOut]]:
    """Make a member's meals Not eating on away days (B2, B18).

    Guest meals are set in the sessions named; the others keep theirs. Not
    committed.

    Args:
        session: The database session.
        editor: Who changes the away days.
        member: Whose meals.
        days: The days that became away.
        guests: Guest meals by session.
        now: The current time.

    Returns:
        The meals changed, and those left as they were, with why.
    """
    meals, skipped = open_meals(session, editor, member, days, now)
    for meal_session_id, day in meals:
        service.put_entry(
            session,
            editor,
            member,
            meal_session_id,
            day,
            own=Decimal(0),
            guests=guests.get(meal_session_id),
            sure=True,
            now=now,
        )
    return {(member.id, sid, day) for sid, day in meals}, skipped


def checked_guests(
    session: Session, home_id: uuid.UUID, sent: list[AwayGuestsIn] | None
) -> dict[uuid.UUID, Decimal]:
    """Guest meals by session, as sent with away days, each in a session on (B18).

    Args:
        session: The database session.
        home_id: The member's home.
        sent: The guest meals sent; none for none.

    Returns:
        The guest meals by session.

    Raises:
        HTTPException: 404 for another home's or an unknown session; 400 for
            one that is off.
    """
    for each in sent or []:
        service.check_on(
            service.get_meal_session(session, home_id, each.meal_session_id)
        )
    return {each.meal_session_id: each.guests for each in sent or []}


def come_back(
    session: Session,
    editor: Membership,
    member: Membership,
    days: set[date],
    now: datetime,
) -> tuple[set[eating.MealKey], list[SkippedOut]]:
    """Put a member's meals back to the usual on days no longer away (B5, B13).

    As Undo: the entry goes, so the default counts again on today and
    earlier, and a later day counts what is planned; guest meals stay. A
    confirmed day counts no live default, so its default is written, as
    confirming did. Not committed.

    Args:
        session: The database session.
        editor: Who changes the away days.
        member: Whose meals.
        days: The days no longer away.
        now: The current time.

    Returns:
        The meals put back, and those left as they were, with why.
    """
    today = home_today(session, member.home_id, now)
    sessions = {each.id: each for each in service.sessions_on(session, member.home_id)}
    defaults = service.default_rows(session, member.home_id)
    meals, skipped = open_meals(session, editor, member, days, now)
    for meal_session_id, day in meals:
        meal_day = service.session_day(session, sessions[meal_session_id], day)
        if meal_day.confirmed_at is None:
            eating.put_back(session, editor, member, meal_session_id, day, today, now)
            continue
        own = service.default_own(defaults, member, meal_session_id)
        service.put_entry(
            session,
            editor,
            member,
            meal_session_id,
            day,
            own=own or Decimal(0),
            sure=False,
            now=now,
        )
    return {(member.id, sid, day) for sid, day in meals}, skipped


def open_meals(
    session: Session,
    editor: Membership,
    member: Membership,
    days: set[date],
    now: datetime,
) -> tuple[list[tuple[uuid.UUID, date]], list[SkippedOut]]:
    """A member's meals away days can change, in the sessions that are on (B2).

    Args:
        session: The database session.
        editor: Who changes the away days: the closing time is theirs.
        member: Whose meals.
        days: The days.
        now: The current time.

    Returns:
        Each meal's session and date that can change, and those left as
        they were (closed or confirmed), with why.
    """
    zone = ZoneInfo(session.get_one(Home, member.home_id).time_zone)
    sessions = service.sessions_on(session, member.home_id)
    meals: list[tuple[uuid.UUID, date]] = []
    skipped: list[SkippedOut] = []
    for day in sorted(days):
        for meal_session in sessions:
            reason = why_left(session, editor, meal_session, day, now, zone)
            if reason:
                skipped.append(
                    SkippedOut(
                        membership_id=member.id,
                        meal_session_id=meal_session.id,
                        served_on=day,
                        reason=reason,
                    )
                )
            else:
                meals.append((meal_session.id, day))
    return meals, skipped


def changed_out(
    session: Session,
    viewer: Membership,
    absence: Absence,
    skipped: list[SkippedOut],
    changed: set[eating.MealKey],
    now: datetime,
) -> AwayChangedOut:
    """The answer to a change of away days, so the web reads nothing again (B2).

    Args:
        session: The database session, after the commit.
        viewer: Who changed them: the answer has their last planned day.
        absence: The away days after the change.
        skipped: The meals left as they were, with why.
        changed: Whose meal, in which session, on which date, for each
            changed.
        now: The current time.

    Returns:
        The away days; the meals skipped; today's change; this month's grid
        change (later months aren't on the grid yet); the member's last
        away day when away today; and the viewer's last planned day.
    """
    home_id = absence.home_id
    today = home_today(session, home_id, now)
    today_sessions = {session_id for _, session_id, day in changed if day == today}
    return AwayChangedOut(
        away=away_out(absence, session.get_one(Membership, absence.created_by)),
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
        my_planned_until=service.my_planned_until(session, viewer, today),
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
        Confirmed, or locked (closed), for a member; None when it can
        change, always for the owner and managers (B12).
    """
    if service.is_locked(editor, service.session_day(session, meal_session, day)):
        return SkipReason.CONFIRMED
    if service.is_closed(editor, meal_session, day, now, zone):
        return SkipReason.LOCKED
    return None
