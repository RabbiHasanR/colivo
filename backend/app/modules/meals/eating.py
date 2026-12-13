import uuid
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import STAFF, Membership
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.dates import (
    day_text,
    home_today,
    month_start,
    next_month_start,
)
from app.modules.homes.models import Home
from app.modules.meals import service
from app.modules.meals.constants import PLAN_OUT_OF_RANGE
from app.modules.meals.models import MealEntry, MealSession
from app.modules.meals.schemas import (
    ColumnTotalOut,
    CookForOut,
    DayTotalOut,
    GridEntryOut,
    MealPlanIn,
    MealPlanOut,
    MealUndoIn,
    MemberChangeOut,
    MonthChangeOut,
    PlannedOut,
    PlannedSessionOut,
    SkippedOut,
    SkipReason,
    TodayChangeOut,
)


def members_of(
    session: Session, changer: Membership, ids: list[uuid.UUID]
) -> list[Membership]:
    """The members whose meals change, each row locked (B78, B84).

    Rows are locked always in the same order, so two saves for one member
    wait for each other and two plans never wait in a ring.

    Args:
        session: The database session.
        changer: Who changes them: the home is theirs.
        ids: Whose meals, in the order asked.

    Returns:
        The members, in the order asked.

    Raises:
        HTTPException: 404 for another home's member.
    """
    locked = {
        each: get_member(session, changer.home_id, each, lock=True)
        for each in sorted(ids)
    }
    return [locked[each] for each in ids]


# Whose meal, in which session, on which date.
type MealKey = tuple[uuid.UUID, uuid.UUID, date]


def plan_meals(
    session: Session, planner: Membership, data: MealPlanIn, now: datetime
) -> MealPlanOut:
    """Set own meals, eating or not, with the mark, for me or others (B55, B56, B78).

    A meal that can't change is left as it is and listed with why.

    Args:
        session: The database session.
        planner: Who plans: their own meals, or anyone's for the owner and
            managers (the router checks who may be named).
        data: The dates, eating or not, the sessions, and whose meals.
        now: The current time.

    Returns:
        How many meals were saved, which were skipped, and today's meals
        after.

    Raises:
        HTTPException: 400 for dates before today or after the end of this
            month; 404 for another home's member or session.
    """
    members = members_of(session, planner, data.membership_ids or [planner.id])
    today = home_today(session, planner.home_id, now)
    check_plan_dates(today, data)
    # Every session is the home's before anything is saved.
    sessions = [
        service.get_meal_session(session, planner.home_id, wanted.meal_session_id)
        for wanted in data.sessions
    ]
    zone = ZoneInfo(session.get_one(Home, planner.home_id).time_zone)
    defaults = service.default_rows(session, planner.home_id)
    saved = 0
    skipped: list[SkippedOut] = []
    changed_today: dict[uuid.UUID, set[uuid.UUID]] = {}
    changed: set[MealKey] = set()
    for member in members:
        for day in service.dates_between(data.served_on, data.until or data.served_on):
            for meal_session, wanted in zip(sessions, data.sessions, strict=True):
                reason = skip_reason(
                    session, planner, member, meal_session, day, now, zone
                )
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
                own = planned_own(
                    data.eating,
                    wanted.own,
                    service.default_own(defaults, member, meal_session.id),
                )
                service.put_entry(
                    session,
                    planner,
                    member,
                    meal_session.id,
                    day,
                    own=own,
                    sure=True,
                    now=now,
                )
                saved += 1
                changed.add((member.id, meal_session.id, day))
                if day == today:
                    changed_today.setdefault(member.id, set()).add(meal_session.id)
    session.commit()
    return MealPlanOut(
        saved=saved,
        skipped=skipped,
        today=today_change(session, planner.home_id, changed_today, today),
        month=month_change(session, planner.home_id, changed, today),
        my_planned_until=service.my_planned_until(session, planner, today),
    )


def month_change(
    session: Session, home_id: uuid.UUID, changed: set[MealKey], today: date
) -> MonthChangeOut | None:
    """The grid change of the meals a plan or an undo saved (B82).

    A plan stays inside this month (B74), so every meal is in one month.

    Args:
        session: The database session.
        home_id: The home.
        changed: Whose meal, in which session, on which date, for each one
            saved.
        today: Today in the home.

    Returns:
        Each changed cell as it now counts, the changed days' and columns'
        totals, and the month's total; None when nothing was saved.
    """
    if not changed:
        return None
    start = month_start(min(day for _, _, day in changed))
    meals = service.meals_between(
        session, home_id, start, next_month_start(start), today
    )
    found = {(m.membership_id, m.meal_session_id, m.served_on): m for m in meals}
    return MonthChangeOut(
        month=start,
        cells=[cell_out(found.get(key), key) for key in sorted(changed)],
        day_totals=[
            DayTotalOut(
                served_on=day,
                total=service.plates(m for m in meals if m.served_on == day),
            )
            for day in sorted({day for _, _, day in changed})
        ],
        column_totals=[
            ColumnTotalOut(
                membership_id=member_id,
                meal_session_id=session_id,
                total=service.plates(
                    m
                    for m in meals
                    if (m.membership_id, m.meal_session_id) == (member_id, session_id)
                ),
            )
            for member_id, session_id in sorted({(m, s) for m, s, _ in changed})
        ],
        total=service.plates(meals),
    )


def cell_out(meal: service.Meal | None, key: MealKey) -> GridEntryOut:
    """A grid cell as it now counts; 0 with nothing to count (B82).

    Args:
        meal: The meal that counts there, if any.
        key: Whose meal, in which session, on which date.

    Returns:
        The cell.
    """
    if meal:
        return GridEntryOut.model_validate(meal, from_attributes=True)
    membership_id, meal_session_id, served_on = key
    return GridEntryOut(
        membership_id=membership_id,
        meal_session_id=meal_session_id,
        served_on=served_on,
        own=Decimal(0),
        guests=Decimal(0),
        sure=False,
        is_default=False,
    )


def today_change(
    session: Session,
    home_id: uuid.UUID,
    changed: dict[uuid.UUID, set[uuid.UUID]],
    today: date,
) -> TodayChangeOut | None:
    """What changed today for Home: each member's meals and Cook for (B62, B78).

    Args:
        session: The database session.
        home_id: The home.
        changed: Each member whose meals changed today, in the order planned,
            with the sessions that changed.
        today: Today in the home.

    Returns:
        Each member's meals in their changed sessions and their total; those
        sessions' Cook for, in the order of the day, and the day's; None when
        nothing changed today.
    """
    if not changed:
        return None
    day = service.meals_on(session, home_id, today, today)
    day_guests = service.days_on(session, home_id, today)
    order = [each.id for each in service.sessions_on(session, home_id)]
    touched = set().union(*changed.values())
    return TodayChangeOut(
        members=[
            member_change(day, member_id, sessions, order)
            for member_id, sessions in changed.items()
        ],
        sessions=[
            CookForOut(
                id=each,
                cook_for=service.cook_for(
                    (meal for meal in day if meal.meal_session_id == each),
                    (row for row in day_guests if row.meal_session_id == each),
                ),
            )
            for each in order
            if each in touched
        ],
        cook_for_total=service.cook_for(day, day_guests),
    )


def member_change(
    day: list[service.Meal],
    member_id: uuid.UUID,
    sessions: set[uuid.UUID],
    order: list[uuid.UUID],
) -> MemberChangeOut:
    """A member's meals today in the sessions that changed, and their total.

    Args:
        day: Everyone's meals today.
        member_id: Whose.
        sessions: The sessions that changed for them.
        order: The home's sessions, in the order of the day.

    Returns:
        Their meals in those sessions, in the order of the day, and their
        total for the day.
    """
    mine = {
        each.meal_session_id: each for each in day if each.membership_id == member_id
    }
    return MemberChangeOut(
        membership_id=member_id,
        meals=[
            service.meal_count(mine.get(each), each)
            for each in order
            if each in sessions
        ],
        member_total=service.plates(mine.values()),
    )


def check_plan_dates(today: date, data: MealPlanIn | MealUndoIn) -> None:
    """Check a plan or an undo runs from today to the end of this month at most (B74).

    Args:
        today: Today in the home.
        data: The plan or the undo.

    Raises:
        HTTPException: 400 for a date before today or after this month.
    """
    last = service.last_meal_day(today)
    if data.served_on < today or (data.until or data.served_on) > last:
        raise HTTPException(400, PLAN_OUT_OF_RANGE.format(last=day_text(last)))


def skip_reason(
    session: Session,
    planner: Membership,
    member: Membership,
    meal_session: MealSession,
    day: date,
    now: datetime,
    zone: ZoneInfo,
) -> SkipReason | None:
    """Why a member's meal in a session on a date can't change now (B56, B78).

    Args:
        session: The database session.
        planner: Who changes it: the closing time is theirs.
        member: Whose meal: the stay is theirs.
        meal_session: The session.
        day: The date.
        now: The current time.
        zone: The home's time zone.

    Returns:
        Off, outside the member's stay, away (for a member), confirmed (for
        everyone), or locked (closed for the planner); None when it can
        change.
    """
    if not meal_session.is_on:
        return SkipReason.OFF
    if not service.lives_on(session, member, day):
        return SkipReason.OUTSIDE_STAY
    # A member's own meals on an away day; the owner and managers still
    # plan them (B6).
    if planner.role not in STAFF and service.is_away(session, member, day):
        return SkipReason.AWAY
    if service.session_day(session, meal_session, day).confirmed_at is not None:
        return SkipReason.CONFIRMED
    if service.is_closed(planner, meal_session, day, now, zone):
        return SkipReason.LOCKED
    return None


def planned_own(eating: bool, sent: Decimal | None, default: Decimal | None) -> Decimal:
    """My own meals in a planned session (B55, B56).

    Args:
        eating: Whether I'm eating.
        sent: The count I sent, if any.
        default: My default in the session, if any.

    Returns:
        0 when not eating; else the count sent, else my default when it is
        above 0, else 1.
    """
    if not eating:
        return Decimal(0)
    return sent or default or Decimal(1)


def undo_meals(
    session: Session, undoer: Membership, data: MealUndoIn, now: datetime
) -> MealPlanOut:
    """Put meals back to the default, clearing the mark (B57, B63, B84).

    Each entry is removed, so the default is read live again; with guest
    meals it stays, with own meals back at the default.

    Args:
        session: The database session.
        undoer: Who undoes: their own meals, or anyone's for the owner and
            managers (the router checks who may be named).
        data: The dates, the sessions, and whose meals.
        now: The current time.

    Returns:
        How many meals are back at the default, which were skipped (locked,
        off, outside the stay, confirmed) and why, and what changed.

    Raises:
        HTTPException: 400 for dates before today or after the end of this
            month; 404 for another home's member or session.
    """
    members = members_of(session, undoer, data.membership_ids or [undoer.id])
    today = home_today(session, undoer.home_id, now)
    check_plan_dates(today, data)
    sessions = [
        service.get_meal_session(session, undoer.home_id, each)
        for each in data.meal_session_ids
    ]
    zone = ZoneInfo(session.get_one(Home, undoer.home_id).time_zone)
    saved = 0
    skipped: list[SkippedOut] = []
    changed_today: dict[uuid.UUID, set[uuid.UUID]] = {}
    changed: set[MealKey] = set()
    for member in members:
        for day in service.dates_between(data.served_on, data.until or data.served_on):
            for meal_session in sessions:
                reason = skip_reason(
                    session, undoer, member, meal_session, day, now, zone
                )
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
                put_back(session, undoer, member, meal_session.id, day, today, now)
                saved += 1
                changed.add((member.id, meal_session.id, day))
                if day == today:
                    changed_today.setdefault(member.id, set()).add(meal_session.id)
    session.commit()
    return MealPlanOut(
        saved=saved,
        skipped=skipped,
        today=today_change(session, undoer.home_id, changed_today, today),
        month=month_change(session, undoer.home_id, changed, today),
        my_planned_until=service.my_planned_until(session, undoer, today),
    )


def put_back(
    session: Session,
    editor: Membership,
    member: Membership,
    meal_session_id: uuid.UUID,
    day: date,
    today: date,
    now: datetime,
) -> None:
    """Put one meal back to the default, unmarked (B57, B84; not committed).

    Args:
        session: The database session.
        editor: Who puts it back, for its history.
        member: Whose meal.
        meal_session_id: The session.
        day: The date.
        today: Today in the home.
        now: The current time.
    """
    entry = service.entry_of(session, member.id, meal_session_id, day)
    if entry and entry.guests:
        # Guest meals stay: own goes back to the default (0 with none, and
        # on a later day, which counts only what was planned: B81).
        default = (
            service.default_own(
                service.default_rows(session, member.home_id), member, meal_session_id
            )
            if day <= today
            else None
        )
        service.put_entry(
            session,
            editor,
            member,
            meal_session_id,
            day,
            own=default or Decimal(0),
            sure=False,
            now=now,
        )
    elif entry:
        history.record_change(
            session,
            home_id=member.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.MEAL_ENTRY,
            entity_id=entry.id,
            action=ChangeAction.DELETE,
            old_values=service.counts(entry),
        )
        session.delete(entry)


def planned_meals(
    session: Session, viewer: Membership, now: datetime
) -> list[PlannedOut]:
    """Answered meals from today to the end of this month, as runs (B65, B83).

    Args:
        session: The database session.
        viewer: Who is asking: the owner and managers get every member's,
            a member their own.
        now: The current time.

    Returns:
        Each member's runs of consecutive days answered the same way, in
        sessions that are on, by first day, eating first.
    """
    today = home_today(session, viewer.home_id, now)
    order = {
        each.id: place
        for place, each in enumerate(service.sessions_on(session, viewer.home_id))
    }
    query = select(MealEntry).where(
        MealEntry.home_id == viewer.home_id,
        col(MealEntry.served_on).between(today, service.last_meal_day(today)),
        col(MealEntry.sure_at).is_not(None),
    )
    if viewer.role not in STAFF:
        query = query.where(MealEntry.membership_id == viewer.id)
    answered = sorted(
        (each for each in session.exec(query) if each.meal_session_id in order),
        key=lambda each: (each.served_on, order[each.meal_session_id]),
    )
    return [
        run
        for member_id in sorted({each.membership_id for each in answered})
        for run in runs_of(
            member_id,
            (
                (each.served_on, each.meal_session_id, each.own)
                for each in answered
                if each.membership_id == member_id
            ),
        )
    ]


def runs_of(
    membership_id: uuid.UUID, meals: Iterable[tuple[date, uuid.UUID, Decimal]]
) -> list[PlannedOut]:
    """Group a member's answered meals into runs answered the same way (B65).

    Args:
        membership_id: Whose meals.
        meals: Each answered meal's date, session and own meals, by date and
            in the order of the day.

    Returns:
        Runs of consecutive days with the same answer, sessions and counts,
        by first day, eating first.
    """
    days: dict[date, dict[bool, list[PlannedSessionOut]]] = {}
    for served_on, meal_session_id, own in meals:
        days.setdefault(served_on, {True: [], False: []})[own > 0].append(
            PlannedSessionOut(meal_session_id=meal_session_id, own=own)
        )
    runs: list[PlannedOut] = []
    latest: dict[bool, PlannedOut] = {}
    for served_on in sorted(days):
        for answer in (True, False):
            sessions = days[served_on][answer]
            run = latest.get(answer)
            if (
                run
                and run.sessions == sessions
                and run.until == served_on - timedelta(days=1)
            ):
                run.until = served_on
            elif sessions:
                latest[answer] = PlannedOut(
                    id=f"{membership_id}:{served_on}:"
                    f"{'eating' if answer else 'not-eating'}",
                    membership_id=membership_id,
                    served_on=served_on,
                    until=served_on,
                    eating=answer,
                    sessions=sessions,
                )
                runs.append(latest[answer])
    return runs
