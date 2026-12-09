import uuid
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.dates import day_text, home_today
from app.modules.homes.models import Home
from app.modules.meals import service
from app.modules.meals.constants import PLAN_OUT_OF_RANGE
from app.modules.meals.models import MealEntry, MealSession
from app.modules.meals.schemas import (
    CookForOut,
    MealPlanIn,
    MealPlanOut,
    MealUndoIn,
    PlannedOut,
    PlannedSessionOut,
    SkippedOut,
    SkipReason,
    TodayChangeOut,
)


def plan_meals(
    session: Session, member: Membership, data: MealPlanIn, now: datetime
) -> MealPlanOut:
    """Set my own meals, eating or not, with the mark (B55, B56).

    A meal that can't change is left as it is and listed with why.

    Args:
        session: The database session.
        member: Whose meals: the one asking.
        data: The dates, eating or not, and the sessions.
        now: The current time.

    Returns:
        How many meals were saved, which were skipped, and today's meals
        after.

    Raises:
        HTTPException: 400 for dates before today or after the end of next
            month; 404 for another home's session.
    """
    # Two saves for one member wait for each other on the member's row.
    member = get_member(session, member.home_id, member.id, lock=True)
    today = home_today(session, member.home_id, now)
    check_plan_dates(today, data)
    # Every session is the home's before anything is saved.
    sessions = [
        service.get_meal_session(session, member.home_id, wanted.meal_session_id)
        for wanted in data.sessions
    ]
    zone = ZoneInfo(session.get_one(Home, member.home_id).time_zone)
    defaults = service.default_rows(session, member.home_id)
    saved = 0
    skipped: list[SkippedOut] = []
    changed_today: set[uuid.UUID] = set()
    for day in service.dates_between(data.served_on, data.until or data.served_on):
        for meal_session, wanted in zip(sessions, data.sessions, strict=True):
            reason = skip_reason(session, member, meal_session, day, now, zone)
            if reason:
                skipped.append(
                    SkippedOut(
                        meal_session_id=meal_session.id, served_on=day, reason=reason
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
                member,
                member,
                meal_session.id,
                day,
                own=own,
                sure=True,
                now=now,
            )
            saved += 1
            if day == today:
                changed_today.add(meal_session.id)
    session.commit()
    return MealPlanOut(
        saved=saved,
        skipped=skipped,
        today=today_change(session, member, changed_today, today),
    )


def today_change(
    session: Session, member: Membership, changed: set[uuid.UUID], today: date
) -> TodayChangeOut | None:
    """What changed today for Home: my meals and Cook for in those sessions (B62).

    Args:
        session: The database session.
        member: Whose meals changed.
        changed: The sessions whose meal changed today.
        today: Today in the home.

    Returns:
        My meals in the changed sessions, in the order of the day, my total,
        their Cook for and the day's; None when nothing changed today.
    """
    if not changed:
        return None
    day = service.meals_on(session, member.home_id, today)
    day_guests = service.days_on(session, member.home_id, today)
    mine = {
        each.meal_session_id: each for each in day if each.membership_id == member.id
    }
    ids = [
        each.id
        for each in service.sessions_on(session, member.home_id)
        if each.id in changed
    ]
    return TodayChangeOut(
        meals=[service.meal_count(mine.get(each), each) for each in ids],
        member_total=service.plates(mine.values()),
        sessions=[
            CookForOut(
                id=each,
                cook_for=service.cook_for(
                    (meal for meal in day if meal.meal_session_id == each),
                    (row for row in day_guests if row.meal_session_id == each),
                ),
            )
            for each in ids
        ],
        cook_for_total=service.cook_for(day, day_guests),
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
    member: Membership,
    meal_session: MealSession,
    day: date,
    now: datetime,
    zone: ZoneInfo,
) -> SkipReason | None:
    """Why my meal in a session on a date can't change now, if it can't (B56).

    Args:
        session: The database session.
        member: Whose meal.
        meal_session: The session.
        day: The date.
        now: The current time.
        zone: The home's time zone.

    Returns:
        Off, outside my stay, or locked (closed or confirmed); None when it
        can change.
    """
    if not meal_session.is_on:
        return SkipReason.OFF
    if not service.lives_on(session, member, day):
        return SkipReason.OUTSIDE_STAY
    closed = service.is_closed(member, meal_session, day, now, zone)
    if closed or service.is_locked(
        member, service.session_day(session, meal_session, day)
    ):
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
    session: Session, member: Membership, data: MealUndoIn, now: datetime
) -> MealPlanOut:
    """Put my meals back to the default, clearing the mark (B57, B63).

    Each entry is removed, so the default is read live again; with guest
    meals it stays, with own meals back at the default.

    Args:
        session: The database session.
        member: Whose meals: the one asking.
        data: The dates and the sessions.
        now: The current time.

    Returns:
        How many meals are back at the default, which were skipped (locked,
        off, outside my stay) and why, and what changed today.

    Raises:
        HTTPException: 400 for dates before today or after the end of next
            month; 404 for another home's session.
    """
    member = get_member(session, member.home_id, member.id, lock=True)
    today = home_today(session, member.home_id, now)
    check_plan_dates(today, data)
    sessions = [
        service.get_meal_session(session, member.home_id, each)
        for each in data.meal_session_ids
    ]
    zone = ZoneInfo(session.get_one(Home, member.home_id).time_zone)
    saved = 0
    skipped: list[SkippedOut] = []
    changed_today: set[uuid.UUID] = set()
    for day in service.dates_between(data.served_on, data.until or data.served_on):
        for meal_session in sessions:
            reason = skip_reason(session, member, meal_session, day, now, zone)
            if reason:
                skipped.append(
                    SkippedOut(
                        meal_session_id=meal_session.id, served_on=day, reason=reason
                    )
                )
                continue
            put_back(session, member, meal_session.id, day, now)
            saved += 1
            if day == today:
                changed_today.add(meal_session.id)
    session.commit()
    return MealPlanOut(
        saved=saved,
        skipped=skipped,
        today=today_change(session, member, changed_today, today),
    )


def put_back(
    session: Session,
    member: Membership,
    meal_session_id: uuid.UUID,
    day: date,
    now: datetime,
) -> None:
    """Put one meal of mine back to the default, unmarked (B57; not committed).

    Args:
        session: The database session.
        member: Whose meal.
        meal_session_id: The session.
        day: The date.
        now: The current time.
    """
    entry = service.entry_of(session, member.id, meal_session_id, day)
    if entry and entry.guests:
        # Guest meals stay: own goes back to the default (0 with none).
        default = service.default_own(
            service.default_rows(session, member.home_id), member, meal_session_id
        )
        service.put_entry(
            session,
            member,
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
            changed_by=member.id,
            entity=ChangeEntity.MEAL_ENTRY,
            entity_id=entry.id,
            action=ChangeAction.DELETE,
            old_values=service.counts(entry),
        )
        session.delete(entry)


def planned_meals(
    session: Session, member: Membership, now: datetime
) -> list[PlannedOut]:
    """My answered meals from today to the end of this month, as runs (B65, B74).

    Args:
        session: The database session.
        member: Whose meals: the one asking.
        now: The current time.

    Returns:
        Runs of consecutive days answered the same way, in sessions that are
        on, by first day, eating first.
    """
    today = home_today(session, member.home_id, now)
    order = {
        each.id: place
        for place, each in enumerate(service.sessions_on(session, member.home_id))
    }
    answered = session.exec(
        select(MealEntry).where(
            MealEntry.membership_id == member.id,
            col(MealEntry.served_on).between(today, service.last_meal_day(today)),
            col(MealEntry.sure_at).is_not(None),
        )
    ).all()
    return runs_of(
        (each.served_on, each.meal_session_id, each.own)
        for each in sorted(
            (each for each in answered if each.meal_session_id in order),
            key=lambda each: (each.served_on, order[each.meal_session_id]),
        )
    )


def runs_of(meals: Iterable[tuple[date, uuid.UUID, Decimal]]) -> list[PlannedOut]:
    """Group answered meals into runs of days answered the same way (B65).

    Args:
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
                    id=f"{served_on}:{'eating' if answer else 'not-eating'}",
                    served_on=served_on,
                    until=served_on,
                    eating=answer,
                    sessions=sessions,
                )
                runs.append(latest[answer])
    return runs
