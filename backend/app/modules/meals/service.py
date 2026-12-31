import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement
from sqlmodel import Session, and_, col, func, or_, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import STAFF, Membership, MembershipPeriod
from app.modules.accounts.schemas import StayMealIn
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.dates import (
    check_month,
    day_text,
    home_today,
    month_start,
    next_month_start,
    time_text,
)
from app.modules.homes.models import Home
from app.modules.homes.service import PAISA
from app.modules.ledger import service as ledger
from app.modules.ledger.models import FundKind
from app.modules.meals.constants import (
    AWAY_ON_DAY,
    BEFORE_FIRST_MONTH,
    CONFIRMATION_STAYS,
    MEALS_OUTSIDE,
    NO_SESSION_ON,
    NOT_TODAY,
    OUT_OF_RANGE,
    OUTSIDE_STAY,
    SESSION_CLOSED,
    SESSION_CONFIRMED,
    SESSION_NAME_TAKEN,
    SESSION_NOT_FOUND,
    SESSION_OFF,
    SESSIONS_CHANGED,
    STARTING_DEFAULT,
    STARTING_SESSIONS,
    TOO_EARLY,
)
from app.modules.meals.models import (
    Absence,
    AbsenceStatus,
    MealChangeRequest,
    MealDefault,
    MealEntry,
    MealSession,
    MealSessionDay,
    MealSessionWeight,
    RequestStatus,
)
from app.modules.meals.schemas import (
    BillableOut,
    ColumnTotalOut,
    ConfirmedOut,
    ConfirmIn,
    DayTotalOut,
    FundHolderOut,
    GridAwayOut,
    GridEntryOut,
    GridMemberOut,
    GridSessionOut,
    HomeFundOut,
    HomeGuestsIn,
    HomeGuestsSessionIn,
    HomeSummaryOut,
    MealCountOut,
    MealDayKeyIn,
    MealDayOut,
    MealEntryIn,
    MealEntryOut,
    MealMonthOut,
    MealSessionIn,
    MealSessionOut,
    NewMealSessionIn,
    SessionDayOut,
    TodayAwayOut,
    TodayMemberOut,
    TodaySessionOut,
    TodaysMealsOut,
    WrittenMealOut,
)


@dataclass(frozen=True)
class Meal:
    """A member's meals in one session on one date: saved, or a default (B44)."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    own: Decimal
    guests: Decimal
    # "✓ I'm eating" (B43).
    sure: bool
    # Nothing was set for this date: the member's default counts.
    is_default: bool


def add_meal_sessions(session: Session, home: Home) -> None:
    """Give a new home its sessions and their weights (not committed).

    Breakfast, Lunch and Dinner with their closing times, counting from the
    home's first month.

    Args:
        session: The database session.
        home: The new home.
    """
    for order, (name, is_on, weight, closes_at) in enumerate(STARTING_SESSIONS, 1):
        meal_session = MealSession(
            home_id=home.id,
            name=name,
            sort_order=order,
            is_on=is_on,
            closes_at=closes_at,
        )
        session.add(meal_session)
        session.add(
            MealSessionWeight(
                home_id=home.id,
                meal_session_id=meal_session.id,
                starts_on=home.first_month,
                weight=weight,
            )
        )


def list_meal_sessions(
    session: Session, viewer: Membership, now: datetime
) -> list[MealSessionOut]:
    """The home's meal sessions for Home rules (FR-106, B26).

    Args:
        session: The database session.
        viewer: Who is asking.
        now: The current time.

    Returns:
        The sessions not removed, in the order of the day, each on or off,
        with its weight this month.
    """
    home_id = viewer.home_id
    month = month_start(home_today(session, home_id, now))
    weights = session.exec(
        select(MealSessionWeight).where(MealSessionWeight.home_id == home_id)
    ).all()
    return [
        MealSessionOut(
            id=each.id,
            name=each.name,
            is_on=each.is_on,
            weight=weight_for(weights, each.id, month),
            closes_at=each.closes_at,
        )
        for each in home_sessions(session, home_id)
        if each.removed_at is None
    ]


def save_meal_sessions(
    session: Session, editor: Membership, data: list[MealSessionIn], now: datetime
) -> list[MealSessionOut]:
    """Set the home's meal sessions: names, order, on or off, weights, closing times.

    A session that is off leaves Today's meals from today (B26); a weight
    change covers the whole month it is made in (B28).

    Args:
        session: The database session.
        editor: The owner or a manager (B32).
        data: The home's sessions, each once, in the order of the day (B51).
        now: The current time.

    Returns:
        The sessions as saved, with their weights this month.

    Raises:
        HTTPException: 400 when every session would be off (B27), or when
            the sessions sent aren't the home's current ones; 404 for
            another home's session; 409 for two with one name (B52).
    """
    if not any(each.is_on for each in data):
        raise HTTPException(400, NO_SESSION_ON)
    rows = session.exec(
        select(MealSession).where(MealSession.home_id == editor.home_id)
    ).all()
    by_id = {row.id: row for row in rows}
    sent = {each.id for each in data}
    if not sent <= by_id.keys():
        raise HTTPException(404, SESSION_NOT_FOUND)
    if sent != {row.id for row in rows if row.removed_at is None}:
        raise HTTPException(400, SESSIONS_CHANGED)
    check_names([each.name for each in data])
    month = month_start(home_today(session, editor.home_id, now))
    weights = session.exec(
        select(MealSessionWeight).where(MealSessionWeight.home_id == editor.home_id)
    ).all()
    for place, each in enumerate(data, 1):
        meal_session = by_id[each.id]
        old = rule_of(meal_session, weight_for(weights, meal_session.id, month))
        meal_session.name = each.name
        meal_session.sort_order = place
        meal_session.is_on = each.is_on
        meal_session.closes_at = each.closes_at
        new = rule_of(meal_session, each.weight)
        if new == old:
            continue
        if old["weight"] != new["weight"]:
            set_weight(session, weights, meal_session, month, each.weight)
        history.record_change(
            session,
            home_id=editor.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.MEAL_SESSION,
            entity_id=meal_session.id,
            action=ChangeAction.UPDATE,
            old_values=old,
            new_values=new,
        )
    session.commit()
    return list_meal_sessions(session, editor, now)


def add_starting_defaults(session: Session, home: Home) -> None:
    """Give each of a new home's sessions a home default of 1 plate (B54).

    Not committed; the sessions must be flushed first.

    Args:
        session: The database session.
        home: The new home.
    """
    for each in home_sessions(session, home.id):
        session.add(
            MealDefault(home_id=home.id, meal_session_id=each.id, own=STARTING_DEFAULT)
        )


def add_meal_session(
    session: Session, editor: Membership, data: NewMealSessionIn, now: datetime
) -> list[MealSessionOut]:
    """Add a session to the home: on, and last in the day's order (B50).

    It counts as ``data.weight`` from the home's first month, so a meal set
    on any date the home offers has a weight.

    Args:
        session: The database session.
        editor: The owner or a manager.
        data: Its name, weight and closing time.
        now: The current time.

    Returns:
        The home's sessions after, in order.

    Raises:
        HTTPException: 409 when another session has its name (B52).
    """
    rows = home_sessions(session, editor.home_id)
    check_names([each.name for each in rows if each.removed_at is None] + [data.name])
    meal_session = MealSession(
        home_id=editor.home_id,
        name=data.name,
        sort_order=max(each.sort_order for each in rows) + 1,
        is_on=True,
        closes_at=data.closes_at,
    )
    home = session.get_one(Home, editor.home_id)
    session.add(meal_session)
    session.add(
        MealSessionWeight(
            home_id=editor.home_id,
            meal_session_id=meal_session.id,
            starts_on=home.first_month,
            weight=data.weight,
        )
    )
    history.record_change(
        session,
        home_id=editor.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEAL_SESSION,
        entity_id=meal_session.id,
        action=ChangeAction.CREATE,
        old_values=None,
        new_values=rule_of(meal_session, data.weight),
    )
    # Its default needs the session's row first (B54).
    session.flush()
    put_default(session, editor, None, None, meal_session.id, STARTING_DEFAULT)
    session.commit()
    return list_meal_sessions(session, editor, now)


def put_default(
    session: Session,
    editor: Membership,
    row: MealDefault | None,
    membership_id: uuid.UUID | None,
    meal_session_id: uuid.UUID,
    own: Decimal,
) -> None:
    """Set one default, making its row when there is none, with its history (B49).

    One already at ``own`` is left as it is, with nothing recorded.

    Args:
        session: The database session.
        editor: Who sets it.
        row: The default's row, if it has one.
        membership_id: Whose default; None for the home's.
        meal_session_id: The session.
        own: The default own meals.
    """
    old = row and default_values(row.own)
    if old == default_values(own):
        return
    row = row or MealDefault(
        home_id=editor.home_id,
        membership_id=membership_id,
        meal_session_id=meal_session_id,
        own=own,
    )
    row.own = own
    session.add(row)
    session.flush()
    history.record_change(
        session,
        home_id=editor.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEAL_DEFAULT,
        entity_id=row.id,
        action=ChangeAction.UPDATE if old else ChangeAction.CREATE,
        old_values=old,
        new_values=default_values(own),
    )


def default_values(own: Decimal) -> dict[str, str]:
    """A default's own meals for the history, as the database keeps them: ``1.0``.

    Args:
        own: The default own meals.

    Returns:
        Own meals as text.
    """
    return {"own": str(own.quantize(Decimal("0.1")))}


def remove_meal_session(
    session: Session, editor: Membership, meal_session_id: uuid.UUID, now: datetime
) -> list[MealSessionOut]:
    """Remove a session from today (B53).

    It is turned off as well, so it takes no meals from now on; its past
    meals stay in the grid and in billable meals, and its name is free.

    Args:
        session: The database session.
        editor: The owner or a manager.
        meal_session_id: The session.
        now: The current time.

    Returns:
        The home's sessions left, in order.

    Raises:
        HTTPException: 400 for the last session on (B27); 404 for another
            home's session.
    """
    meal_session = get_meal_session(session, editor.home_id, meal_session_id)
    if meal_session.is_on and len(sessions_on(session, editor.home_id)) == 1:
        raise HTTPException(400, NO_SESSION_ON)
    month = month_start(home_today(session, editor.home_id, now))
    weights = session.exec(
        select(MealSessionWeight).where(
            MealSessionWeight.meal_session_id == meal_session.id
        )
    ).all()
    old = rule_of(meal_session, weight_for(weights, meal_session.id, month))
    meal_session.is_on = False
    meal_session.removed_at = now
    session.add(meal_session)
    history.record_change(
        session,
        home_id=editor.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEAL_SESSION,
        entity_id=meal_session.id,
        action=ChangeAction.DELETE,
        old_values=old,
        new_values=None,
    )
    session.commit()
    return list_meal_sessions(session, editor, now)


def check_names(names: list[str]) -> None:
    """Refuse two sessions of a home with one name, ignoring case (B52).

    Args:
        names: The names of the home's sessions that aren't removed.

    Raises:
        HTTPException: 409 naming the session that has the name first.
    """
    seen: dict[str, str] = {}
    for name in names:
        if name.lower() in seen:
            raise HTTPException(409, SESSION_NAME_TAKEN.format(name=seen[name.lower()]))
        seen[name.lower()] = name


def rule_of(meal_session: MealSession, weight: Decimal) -> dict[str, bool | int | str]:
    """A session's rule for the history, its weight as the database keeps it.

    Args:
        meal_session: The session, as it is or is about to be saved.
        weight: How many meals one serving counts as.

    Returns:
        Its name and place, on or off, the weight as text with two places
        (``0.50``), and the closing time as ``12:00``.
    """
    return {
        "name": meal_session.name,
        "sort_order": meal_session.sort_order,
        "is_on": meal_session.is_on,
        "weight": str(weight.quantize(Decimal("0.01"))),
        "closes_at": meal_session.closes_at.isoformat("minutes"),
    }


def set_weight(
    session: Session,
    weights: Sequence[MealSessionWeight],
    meal_session: MealSession,
    month: date,
    weight: Decimal,
) -> None:
    """Make a session count as ``weight`` from ``month`` (B28).

    The month's row is changed when it has one, else a row is added, so a
    change covers the whole month and earlier months keep theirs.

    Args:
        session: The database session.
        weights: The home's weight rows.
        meal_session: The session.
        month: The month's 1st.
        weight: Above 0, up to 10.
    """
    row = next(
        (
            each
            for each in weights
            if each.meal_session_id == meal_session.id and each.starts_on == month
        ),
        None,
    )
    if row is None:
        row = MealSessionWeight(
            home_id=meal_session.home_id,
            meal_session_id=meal_session.id,
            starts_on=month,
            weight=weight,
        )
    row.weight = weight
    session.add(row)


def last_meal_day(today: date) -> date:
    """The last day meals can be set for: the end of this month (B74).

    Args:
        today: Today in the home.

    Returns:
        The last day of today's month.
    """
    return next_month_start(today) - timedelta(days=1)


def may_change_meals_of(editor: Membership, membership_id: uuid.UUID) -> bool:
    """Whether ``editor`` may change this member's meals (B6, B16).

    Args:
        editor: Who changes them.
        membership_id: Whose meals.

    Returns:
        True for their own, and for the owner and managers anyone's.
    """
    return editor.role in STAFF or editor.id == membership_id


def open_between(editor: Membership, home: Home, today: date) -> tuple[date, date]:
    """The first and last day ``editor`` may set meals for on the grid (FR-09).

    A member sets their own meals for today only (B76); the owner and
    managers from the home's first month, days that have ended included
    (B16), to the end of this month (B74).

    Args:
        editor: Who sets them.
        home: Their home.
        today: Today in the home.

    Returns:
        The first and the last open day.
    """
    if editor.role in STAFF:
        return home.first_month, last_meal_day(today)
    return today, today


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
            or one after the end of this month, a day the member doesn't
            live in the home, or a session that is off;
            404 for another home's member or session.
    """
    # Two saves for one member wait for each other on the member's row.
    member = get_member(session, editor.home_id, data.membership_id, lock=True)
    meal_session = get_meal_session(session, member.home_id, data.meal_session_id)
    check_can_change(session, editor, meal_session, data.served_on, now)
    check_lives_on(session, member, data.served_on)
    check_not_away(session, editor, member, data.served_on)
    entry = put_entry(
        session,
        editor,
        member,
        data.meal_session_id,
        data.served_on,
        own=data.own,
        guests=data.guests,
        sure=data.sure,
        now=now,
    )
    session.commit()
    return entry_out(session, member, entry.meal_session_id, entry.served_on, now)


def entry_out(
    session: Session,
    member: Membership,
    meal_session_id: uuid.UUID,
    served_on: date,
    now: datetime,
) -> MealEntryOut:
    """A member's meals in one session on one date, with the day's totals.

    Args:
        session: The database session.
        member: The member.
        meal_session_id: The session.
        served_on: The date.
        now: The current time.

    Returns:
        Their meals as they count now, a default included, and the totals
        the screens show.
    """
    today = home_today(session, member.home_id, now)
    meal = meal_count(
        meal_on(session, member, meal_session_id, served_on, today), meal_session_id
    )
    day = meals_on(session, member.home_id, served_on, today)
    day_guests = days_on(session, member.home_id, served_on)
    start = month_start(served_on)
    month = meals_between(
        session, member.home_id, start, next_month_start(start), today
    )
    billable = billable_meals(session, member.home_id, start)
    return MealEntryOut(
        membership_id=member.id,
        meal_session_id=meal_session_id,
        served_on=served_on,
        own=meal.own,
        guests=meal.guests,
        sure=meal.sure,
        is_default=meal.is_default,
        member_total=plates(each for each in day if each.membership_id == member.id),
        cook_for=cook_for(
            (each for each in day if each.meal_session_id == meal_session_id),
            (each for each in day_guests if each.meal_session_id == meal_session_id),
        ),
        cook_for_total=cook_for(day, day_guests),
        day_total=plates(each for each in month if each.served_on == served_on),
        column_total=plates(
            each
            for each in month
            if each.membership_id == member.id
            and each.meal_session_id == meal_session_id
        ),
        month_total=plates(month),
        billable=billable.get(member.id, Decimal(0)),
        billable_meals=sum(billable.values(), Decimal(0)),
    )


def check_can_change(
    session: Session,
    editor: Membership,
    meal_session: MealSession,
    served_on: date,
    now: datetime,
) -> None:
    """Check ``editor`` may change meals in a session on a date (B21, B36).

    Args:
        session: The database session.
        editor: Who changes them.
        meal_session: The session.
        served_on: The date.
        now: The current time.

    Raises:
        HTTPException: 400 as ``check_open`` does, and for a member once the
            session is confirmed.
    """
    check_open(session, editor, meal_session, served_on, now)
    day = session_day(session, meal_session, served_on)
    if is_locked(editor, day):
        confirmer = session.get_one(Membership, day.confirmed_by)
        raise HTTPException(
            400,
            SESSION_CONFIRMED.format(
                session=meal_session.name,
                name=confirmer.name.split()[0],
            ),
        )


def put_entry(
    session: Session,
    editor: Membership,
    member: Membership,
    meal_session_id: uuid.UUID,
    served_on: date,
    *,
    own: Decimal,
    guests: Decimal | None = None,
    sure: bool | None = None,
    now: datetime,
) -> MealEntry:
    """Set a member's meals for one date and session, with its history.

    Not committed; the checks are the caller's.

    Args:
        session: The database session.
        editor: Who sets them.
        member: Whose meals.
        meal_session_id: The session.
        served_on: The date.
        own: Their own meals.
        guests: Their guest meals; none keeps them (0 for a new entry).
        sure: "✓ I'm eating" (B43); none keeps it.
        now: The current time.

    Returns:
        The saved entry.
    """
    entry = entry_of(session, member.id, meal_session_id, served_on)
    old_values = entry and counts(entry)
    entry = entry or MealEntry(
        home_id=member.home_id,
        membership_id=member.id,
        meal_session_id=meal_session_id,
        served_on=served_on,
        own=own,
    )
    entry.own = own
    if guests is not None:
        entry.guests = guests
    if sure is not None:
        # A mark keeps when it was first made (B43).
        entry.sure_at = (entry.sure_at or now) if sure else None
    session.add(entry)
    session.flush()
    history.record_change(
        session,
        home_id=member.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEAL_ENTRY,
        entity_id=entry.id,
        action=ChangeAction.UPDATE if old_values else ChangeAction.CREATE,
        old_values=old_values,
        new_values=counts(entry),
    )
    return entry


def entry_of(
    session: Session,
    membership_id: uuid.UUID,
    meal_session_id: uuid.UUID,
    served_on: date,
) -> MealEntry | None:
    """A member's meal entry for one date and session, if they have one.

    Args:
        session: The database session.
        membership_id: The member.
        meal_session_id: The session.
        served_on: The date.

    Returns:
        The entry, or None.
    """
    return session.exec(
        select(MealEntry).where(
            MealEntry.membership_id == membership_id,
            MealEntry.served_on == served_on,
            MealEntry.meal_session_id == meal_session_id,
        )
    ).first()


def is_locked(viewer: Membership, day: MealSessionDay) -> bool:
    """Whether ``viewer`` can no longer change their meals in a session day.

    Once a session is confirmed, only the owner or a manager changes its
    meals (B21).

    Args:
        viewer: Who would change them.
        day: The session day.

    Returns:
        True for a member, once the session is confirmed.
    """
    return viewer.role not in STAFF and day.confirmed_at is not None


def check_on(meal_session: MealSession) -> None:
    """Refuse a session that is off (B8, B26).

    One that is off takes no meals, home guests or confirmations, even on
    past days.

    Args:
        meal_session: The session.

    Raises:
        HTTPException: 400 when the session is off.
    """
    if not meal_session.is_on:
        raise HTTPException(400, SESSION_OFF.format(session=meal_session.name))


def closes_at_on(
    meal_session: MealSession, served_on: date, zone: ZoneInfo
) -> datetime:
    """When a session closes on a date, in the home's time zone (B36).

    Args:
        meal_session: The session.
        served_on: The date.
        zone: The home's time zone.

    Returns:
        The moment a member's meals for it lock.
    """
    return datetime.combine(served_on, meal_session.closes_at, tzinfo=zone)


def is_closed(
    viewer: Membership,
    meal_session: MealSession,
    served_on: date,
    now: datetime,
    zone: ZoneInfo,
) -> bool:
    """Whether a session has closed for ``viewer`` on a date (B36).

    Args:
        viewer: Who would change their meals.
        meal_session: The session.
        served_on: The date.
        now: The current time.
        zone: The home's time zone.

    Returns:
        True for a member from the session's closing time on that date; never
        for the owner or a manager.
    """
    return viewer.role not in STAFF and now >= closes_at_on(
        meal_session, served_on, zone
    )


def can_undo(
    viewer: Membership,
    meal_session: MealSession,
    day: MealSessionDay | None,
    now: datetime,
    zone: ZoneInfo,
) -> bool:
    """Whether ``viewer`` may undo a session day's confirmation (B38, B39).

    Args:
        viewer: Who would undo it.
        meal_session: The session.
        day: Its saved day, if any.
        now: The current time.
        zone: The home's time zone.

    Returns:
        True for the owner or a manager, while the day is confirmed and the
        session hasn't closed.
    """
    return (
        viewer.role in STAFF
        and day is not None
        and day.confirmed_at is not None
        and now < closes_at_on(meal_session, day.served_on, zone)
    )


def check_open(
    session: Session,
    editor: Membership,
    meal_session: MealSession,
    served_on: date,
    now: datetime,
) -> None:
    """Check ``editor`` may set meals or home guests in a session on a date.

    Args:
        session: The database session.
        editor: Who sets them.
        meal_session: The session.
        served_on: The date.
        now: The current time.

    Raises:
        HTTPException: 400 for a session that is off; for a member, a day
            after today (B75) or once the session has closed on that date
            (B36); for the owner and managers, a day before the home's first
            month (B16); or a day after the end of this month.
    """
    check_on(meal_session)
    home = session.get_one(Home, meal_session.home_id)
    today = home_today(session, home.id, now)
    if editor.role in STAFF and served_on < home.first_month:
        raise HTTPException(
            400, BEFORE_FIRST_MONTH.format(first=day_text(home.first_month))
        )
    if editor.role not in STAFF and served_on > today:
        raise HTTPException(400, NOT_TODAY)
    if is_closed(editor, meal_session, served_on, now, ZoneInfo(home.time_zone)):
        raise HTTPException(
            400,
            SESSION_CLOSED.format(
                session=meal_session.name,
                time=time_text(meal_session.closes_at),
            ),
        )
    last = last_meal_day(today)
    if served_on > last:
        raise HTTPException(400, OUT_OF_RANGE.format(last=day_text(last)))


def save_home_guests(
    session: Session, editor: Membership, data: HomeGuestsIn, now: datetime
) -> list[MealDayOut]:
    """Set a day's home guests in one or more sessions, all or none (FR-107, B71).

    Args:
        session: The database session.
        editor: The owner or a manager.
        data: The date, and each session's home guests.
        now: The current time.

    Returns:
        Each session's day, in the order sent, with the day's Cook for and the
        month's home guests after the save.
    """
    # Every session is checked before any is saved.
    meal_sessions = [
        get_meal_session(session, editor.home_id, each.meal_session_id)
        for each in data.sessions
    ]
    for meal_session in meal_sessions:
        check_open(session, editor, meal_session, data.served_on, now)
    days = [
        set_home_guests(
            session, editor, session_day(session, meal_session, data.served_on), each
        )
        for meal_session, each in zip(meal_sessions, data.sessions, strict=True)
    ]
    session.commit()
    return [meal_day_out(session, editor, day, now) for day in days]


def set_home_guests(
    session: Session,
    editor: Membership,
    day: MealSessionDay,
    wanted: HomeGuestsSessionIn,
) -> MealSessionDay:
    """Set one session day's home guests, with its history; not committed.

    Args:
        session: The database session.
        editor: The owner or a manager.
        day: The session day, saved or new.
        wanted: Its home guests.

    Returns:
        The saved session day.
    """
    old_values = {"home_guests": day.home_guests} if day in session else None
    day.home_guests = wanted.home_guests
    session.add(day)
    session.flush()
    history.record_change(
        session,
        home_id=day.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEAL_SESSION_DAY,
        entity_id=day.id,
        action=ChangeAction.UPDATE if old_values else ChangeAction.CREATE,
        old_values=old_values,
        new_values={"home_guests": day.home_guests},
    )
    return day


def dates_between(first: date, last: date) -> list[date]:
    """Every date from ``first`` to ``last``, both included.

    Args:
        first: The first date.
        last: The last date.

    Returns:
        The dates in order.
    """
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def confirm_days(
    session: Session, editor: Membership, data: ConfirmIn, now: datetime
) -> ConfirmedOut:
    """Confirm sessions of one date or a range of dates (FR-108, B37).

    Each default that counts is saved as that member's meals (B48).

    Args:
        session: The database session.
        editor: The owner or a manager.
        data: The date, or the first and last dates, and the sessions; with
            none named, every session that is on.
        now: The current time.

    Returns:
        The confirmed session days, and the month's billable meals after.

    Raises:
        HTTPException: 400 for a session that is off, or a date after today
            in the home (B20); 404 for another home's session.
    """
    today = home_today(session, editor.home_id, now)
    meal_sessions = (
        [
            get_meal_session(session, editor.home_id, each)
            for each in data.meal_session_ids
        ]
        if data.meal_session_ids
        else sessions_on(session, editor.home_id)
    )
    for meal_session in meal_sessions:
        check_on(meal_session)
    last = data.until or data.served_on
    if last > today:
        raise HTTPException(
            400,
            TOO_EARLY.format(
                session=meal_sessions[0].name,
                day=day_text(max(data.served_on, today + timedelta(days=1))),
            ),
        )
    # Read before any is confirmed: a confirmed day counts no default.
    waiting = [
        meal
        for meal in meals_between(
            session, editor.home_id, data.served_on, last + timedelta(days=1), today
        )
        if meal.is_default
    ]
    days = []
    written = []
    for served_on in dates_between(data.served_on, last):
        for meal_session in meal_sessions:
            day = session_day(session, meal_session, served_on)
            days.append(day)
            if day.confirmed_at:
                # Confirming again keeps the first (B20).
                continue
            for meal in waiting:
                if (meal.meal_session_id, meal.served_on) == (
                    meal_session.id,
                    served_on,
                ):
                    write_default(session, editor, meal)
                    written.append(
                        WrittenMealOut(
                            membership_id=meal.membership_id,
                            meal_session_id=meal.meal_session_id,
                            served_on=meal.served_on,
                        )
                    )
            is_new = day not in session
            day.confirmed_by, day.confirmed_at = editor.id, now
            session.add(day)
            session.flush()
            history.record_change(
                session,
                home_id=day.home_id,
                changed_by=editor.id,
                entity=ChangeEntity.MEAL_SESSION_DAY,
                entity_id=day.id,
                action=ChangeAction.CREATE if is_new else ChangeAction.UPDATE,
                old_values=None if is_new else {"confirmed_at": None},
                new_values={"confirmed_at": now.isoformat()},
            )
    session.commit()
    return confirmed_out(session, editor, days, now, written)


def write_default(session: Session, editor: Membership, meal: Meal) -> None:
    """Save a default as the member's meals, as the session is confirmed (B48).

    A later change to the default then never changes that date.

    Args:
        session: The database session.
        editor: Who confirms.
        meal: The default that counts.
    """
    entry = MealEntry(
        home_id=editor.home_id,
        membership_id=meal.membership_id,
        meal_session_id=meal.meal_session_id,
        served_on=meal.served_on,
        own=meal.own,
    )
    session.add(entry)
    session.flush()
    history.record_change(
        session,
        home_id=editor.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEAL_ENTRY,
        entity_id=entry.id,
        action=ChangeAction.CREATE,
        old_values=None,
        new_values=counts(entry),
    )


def write_stay_meals(
    session: Session,
    editor: Membership,
    member: Membership,
    added: Sequence[tuple[date, date]],
    meals: Sequence[StayMealIn],
    now: datetime,
) -> Decimal:
    """Days a stay correction adds: the meals given, 0 for the rest (B10).

    Every day before today and session that is on gets an entry, so no usual
    meal counts on a past day nobody said was eaten; today and later count
    their usual meals, as for anyone living there. Each entry is kept in
    history. Not committed.

    Args:
        session: The database session.
        editor: Who corrected the stay.
        member: The member.
        added: The days added, as (first day, day after the last) ranges.
        meals: What they ate on some of those days and sessions.
        now: The current time.

    Returns:
        The meals written: own and guests, in total.

    Raises:
        HTTPException: 400 for a meal on another day, today or later, or
            in a session that is off.
    """
    on = sessions_on(session, member.home_id)
    today = home_today(session, member.home_id, now)
    slots = [
        (start + timedelta(days=offset), each.id)
        for start, end in added
        for offset in range((min(end, today) - start).days)
        for each in on
    ]
    given = {(meal.served_on, meal.meal_session_id): meal for meal in meals}
    if not given.keys() <= set(slots):
        raise HTTPException(400, MEALS_OUTSIDE)
    total = Decimal(0)
    for served_on, meal_session_id in slots:
        meal = given.get((served_on, meal_session_id))
        own = meal.own if meal else Decimal(0)
        guests = meal.guests if meal else Decimal(0)
        put_entry(
            session,
            editor,
            member,
            meal_session_id,
            served_on,
            own=own,
            guests=guests,
            now=now,
        )
        total += own + guests
    return total


def remove_meals_between(
    session: Session,
    editor: Membership,
    member: Membership,
    start: date,
    end: date,
    now: datetime,
) -> Decimal:
    """Days taken out of a member's stay: their meals go, their asks close (B11).

    Each meal removed and each request declined is kept in history. Not
    committed.

    Args:
        session: The database session.
        editor: Who corrected the stay.
        member: The member.
        start: The first day removed.
        end: The day after the last.
        now: The current time, for the decision.

    Returns:
        The meals removed: own and guests, in total.
    """
    entries = [
        entry
        for entry in entries_between(session, member.home_id, start, end)
        if entry.membership_id == member.id
    ]
    for entry in entries:
        history.record_change(
            session,
            home_id=member.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.MEAL_ENTRY,
            entity_id=entry.id,
            action=ChangeAction.DELETE,
            old_values=counts(entry),
        )
        session.delete(entry)
    asked = session.exec(
        select(MealChangeRequest).where(
            MealChangeRequest.membership_id == member.id,
            MealChangeRequest.status == RequestStatus.PENDING,
            col(MealChangeRequest.served_on) >= start,
            col(MealChangeRequest.served_on) < end,
        )
    ).all()
    for request in asked:
        request.status = RequestStatus.DECLINED
        request.decided_by, request.decided_at = editor.id, now
        history.record_change(
            session,
            home_id=member.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.MEAL_CHANGE_REQUEST,
            entity_id=request.id,
            action=ChangeAction.UPDATE,
            old_values={"status": RequestStatus.PENDING},
            new_values={"status": RequestStatus.DECLINED},
        )
    session.flush()
    return sum((entry.own + entry.guests for entry in entries), Decimal(0))


def undo_confirm(
    session: Session, editor: Membership, data: MealDayKeyIn, now: datetime
) -> ConfirmedOut:
    """Undo a session's confirmation on one date (B38).

    Args:
        session: The database session.
        editor: The owner or a manager.
        data: The session and the date.
        now: The current time.

    Returns:
        The session day, waiting again, and the month's billable meals after.

    Raises:
        HTTPException: 400 once the session has closed that day; 404 for
            another home's session.
    """
    meal_session = get_meal_session(session, editor.home_id, data.meal_session_id)
    zone = ZoneInfo(session.get_one(Home, editor.home_id).time_zone)
    if now >= closes_at_on(meal_session, data.served_on, zone):
        raise HTTPException(
            400,
            CONFIRMATION_STAYS.format(
                session=meal_session.name,
                time=time_text(meal_session.closes_at),
            ),
        )
    day = session_day(session, meal_session, data.served_on)
    if day.confirmed_at:
        confirmed_at = day.confirmed_at.astimezone(UTC).isoformat()
        day.confirmed_by, day.confirmed_at = None, None
        session.add(day)
        session.flush()
        history.record_change(
            session,
            home_id=day.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.MEAL_SESSION_DAY,
            entity_id=day.id,
            action=ChangeAction.UPDATE,
            old_values={"confirmed_at": confirmed_at},
            new_values={"confirmed_at": None},
        )
    session.commit()
    return confirmed_out(session, editor, [day], now, [])


def confirmed_out(
    session: Session,
    editor: Membership,
    days: list[MealSessionDay],
    now: datetime,
    written: list[WrittenMealOut],
) -> ConfirmedOut:
    """The answer to a confirm or an undo: the days and the month's billable meals.

    Args:
        session: The database session.
        editor: Who confirmed or undid.
        days: The session days, all in one month.
        now: The current time.
        written: The defaults a confirm saved as members' meals (B48).

    Returns:
        The session days, the defaults written, and the month's billable
        meals after.
    """
    billable = billable_meals(session, editor.home_id, month_start(days[0].served_on))
    return ConfirmedOut(
        days=[meal_day_out(session, editor, day, now) for day in days],
        written=written,
        billable=[
            BillableOut(membership_id=member_id, billable=meals)
            for member_id, meals in billable.items()
        ],
        billable_meals=sum(billable.values(), Decimal(0)),
    )


def session_day(
    session: Session, meal_session: MealSession, served_on: date
) -> MealSessionDay:
    """A session's day: the saved one, or a new one not yet added.

    Args:
        session: The database session.
        meal_session: The meal session.
        served_on: The date.

    Returns:
        The session day.
    """
    saved = session.exec(
        select(MealSessionDay).where(
            MealSessionDay.meal_session_id == meal_session.id,
            MealSessionDay.served_on == served_on,
        )
    ).first()
    return saved or MealSessionDay(
        home_id=meal_session.home_id,
        meal_session_id=meal_session.id,
        served_on=served_on,
    )


def meal_day_out(
    session: Session, viewer: Membership, day: MealSessionDay, now: datetime
) -> MealDayOut:
    """A saved session day, with its Cook for and the month's home guests.

    Args:
        session: The database session.
        viewer: Who saved it.
        day: The saved session day.
        now: The current time.

    Returns:
        The session day and its totals.
    """
    today = home_today(session, day.home_id, now)
    entries = meals_on(session, day.home_id, day.served_on, today)
    days = days_on(session, day.home_id, day.served_on)
    start = month_start(day.served_on)
    month = days_between(session, day.home_id, start, next_month_start(start))
    in_session = day.meal_session_id
    zone = ZoneInfo(session.get_one(Home, day.home_id).time_zone)
    return MealDayOut(
        **session_day_out(viewer, day, confirmers(session, [day]), zone).model_dump(),
        cook_for=cook_for(
            (e for e in entries if e.meal_session_id == in_session),
            (d for d in days if d.meal_session_id == in_session),
        ),
        cook_for_total=cook_for(entries, days),
        day_home_guests=sum(each.home_guests for each in days),
        home_guests_total=sum(each.home_guests for each in month),
        can_undo=can_undo(
            viewer, session.get_one(MealSession, in_session), day, now, zone
        ),
    )


def session_day_out(
    viewer: Membership,
    day: MealSessionDay,
    names: dict[uuid.UUID, str],
    zone: ZoneInfo,
) -> SessionDayOut:
    """A session day as the screens show it to the viewer.

    Args:
        viewer: Who is asking.
        day: The session day.
        names: The names of who confirmed it, by membership.
        zone: The home's time zone.

    Returns:
        Its session, date, home guests, who confirmed it and when, in the
        home's time zone, and whether the viewer may no longer change it.
    """
    return SessionDayOut(
        meal_session_id=day.meal_session_id,
        served_on=day.served_on,
        home_guests=day.home_guests,
        confirmed_by=names.get(day.confirmed_by) if day.confirmed_by else None,
        confirmed_at=day.confirmed_at and day.confirmed_at.astimezone(zone),
        locked=is_locked(viewer, day),
    )


def confirmers(
    session: Session, days: Iterable[MealSessionDay]
) -> dict[uuid.UUID, str]:
    """The names of who confirmed some session days.

    Args:
        session: The database session.
        days: The session days.

    Returns:
        Names by membership.
    """
    ids = {day.confirmed_by for day in days if day.confirmed_by}
    rows = session.exec(select(Membership).where(col(Membership.id).in_(ids)))
    return {member.id: member.name for member in rows}


def cook_for(entries: Iterable[Meal], days: Iterable[MealSessionDay]) -> Decimal:
    """Plates to cook: own + guest meals and home guests, without weights (BR-24).

    Args:
        entries: The members' meal entries to count.
        days: The session days whose home guests count.

    Returns:
        The number of plates.
    """
    return plates(entries) + sum(each.home_guests for each in days)


def days_on(session: Session, home_id: uuid.UUID, day: date) -> list[MealSessionDay]:
    """A home's session days for one date, in the sessions that are on.

    Args:
        session: The database session.
        home_id: The home.
        day: The date.

    Returns:
        The session days.
    """
    return list(
        session.exec(
            select(MealSessionDay)
            .join(MealSession, col(MealSession.id) == MealSessionDay.meal_session_id)
            .where(
                MealSessionDay.home_id == home_id,
                MealSessionDay.served_on == day,
                col(MealSession.is_on),
            )
        )
    )


def days_between(
    session: Session, home_id: uuid.UUID, start: date, end: date
) -> list[MealSessionDay]:
    """A home's session days from ``start`` up to the day before ``end``.

    Args:
        session: The database session.
        home_id: The home.
        start: The first day.
        end: The day after the last.

    Returns:
        The session days, in every session.
    """
    return list(
        session.exec(
            select(MealSessionDay).where(
                MealSessionDay.home_id == home_id,
                col(MealSessionDay.served_on) >= start,
                col(MealSessionDay.served_on) < end,
            )
        )
    )


def weight_for(
    weights: Iterable[MealSessionWeight], meal_session_id: uuid.UUID, month: date
) -> Decimal:
    """How many meals one serving of a session counts as in a month (FR-106).

    Args:
        weights: The home's weight rows.
        meal_session_id: The session.
        month: The month's 1st.

    Returns:
        The weight of the latest row that has started by that month.
    """
    started = [
        each
        for each in weights
        if each.meal_session_id == meal_session_id and each.starts_on <= month
    ]
    return max(started, key=lambda each: each.starts_on).weight


def billable_meals(
    session: Session, home_id: uuid.UUID, month: date
) -> dict[uuid.UUID, Decimal]:
    """Each member's billable meals in a month (BR-2).

    Only confirmed sessions count: own + guest meals, times the session's weight
    that month. Home guests are never billable.

    Args:
        session: The database session.
        home_id: The home.
        month: The month's 1st.

    Returns:
        Billable meals by membership; a member with none is left out.
    """
    end = next_month_start(month)
    confirmed = {
        (day.meal_session_id, day.served_on)
        for day in days_between(session, home_id, month, end)
        if day.confirmed_at
    }
    weights = session.exec(
        select(MealSessionWeight).where(MealSessionWeight.home_id == home_id)
    ).all()
    billable: dict[uuid.UUID, Decimal] = {}
    for entry in entries_between(session, home_id, month, end):
        if (entry.meal_session_id, entry.served_on) in confirmed:
            weight = weight_for(weights, entry.meal_session_id, month)
            meals = (entry.own + entry.guests) * weight
            billable[entry.membership_id] = billable.get(entry.membership_id, 0) + meals
    return billable


def home_summary(session: Session, viewer: Membership, now: datetime) -> HomeSummaryOut:
    """The numbers on Home's cards, in one small answer (B58).

    Args:
        session: The database session.
        viewer: Who is asking.
        now: The current time.

    Returns:
        The home fund's cash now; this month's groceries, billable meals and
        cost per meal; what ``viewer`` paid this month; and what the home
        still owes.
    """
    month = month_start(home_today(session, viewer.home_id, now))
    home_fund = ledger.fund_by_kind(session, viewer.home_id, FundKind.HOME)
    holders = ledger.holders_of(session, home_fund)
    billable, groceries, cost = month_cost(session, viewer.home_id, month)
    return HomeSummaryOut(
        home_fund=HomeFundOut(
            # The home fund's money is never with a shopper (group 5).
            total=sum((each.cash for each in holders), Decimal("0.00")),
            holders=[FundHolderOut(name=each.name, cash=each.cash) for each in holders],
        ),
        cost_per_meal=None
        if cost is None
        else cost.quantize(PAISA, rounding=ROUND_HALF_UP),
        billable_meals=sum(billable.values(), Decimal(0)),
        groceries=groceries,
        i_paid=ledger.paid_by(session, viewer, month),
        bills_to_pay=ledger.bills_to_pay(session, viewer, month, now).total,
    )


def month_cost(
    session: Session, home_id: uuid.UUID, month: date
) -> tuple[dict[uuid.UUID, Decimal], Decimal, Decimal | None]:
    """What a month's meals cost, for the grid (B5) and Home's cards (B58).

    Args:
        session: The database session.
        home_id: The home.
        month: The month's 1st.

    Returns:
        Each member's billable meals, the confirmed groceries, and the cost
        per meal in full precision; none while there are no groceries, so
        Phase 3's "—" stays.
    """
    billable = billable_meals(session, home_id, month)
    groceries = ledger.confirmed_groceries(session, home_id, month)
    if not groceries:
        return billable, groceries, None
    cost = cost_per_meal(groceries, sum(billable.values(), Decimal(0)))
    return billable, groceries, cost


def cost_per_meal(groceries: Decimal, meals: Decimal) -> Decimal:
    """The cost of one billable meal (BR-2), in full precision (BR-10).

    Args:
        groceries: The month's grocery spending.
        meals: The home's billable meals that month.

    Returns:
        Groceries divided by billable meals; 0 with none (B24).
    """
    return groceries / meals if meals else Decimal(0)


def meal_cost(meals: Decimal, cost: Decimal) -> Decimal:
    """What a member's billable meals cost, to the paisa (BR-10).

    Args:
        meals: The member's billable meals.
        cost: The cost per meal, in full precision.

    Returns:
        Meals times the cost, rounded half up to the paisa.
    """
    return (meals * cost).quantize(PAISA, rounding=ROUND_HALF_UP)


def counts(entry: MealEntry) -> dict[str, str | bool]:
    """An entry's counts for the history, as the database keeps them: ``1.0``.

    Args:
        entry: The meal entry.

    Returns:
        Own and guest meals as text, and whether "✓ I'm eating" is ticked.
    """
    tenth = Decimal("0.1")
    return {
        "own": str(entry.own.quantize(tenth)),
        "guests": str(entry.guests.quantize(tenth)),
        "sure": entry.sure_at is not None,
    }


def meal_on(
    session: Session,
    member: Membership,
    meal_session_id: uuid.UUID,
    day: date,
    today: date,
) -> Meal | None:
    """A member's meals in one session on one date, a default included.

    Args:
        session: The database session.
        member: The member.
        meal_session_id: The session.
        day: The date.
        today: Today in the home.

    Returns:
        The meals; None with nothing set and no default.
    """
    return next(
        (
            each
            for each in meals_between(
                session, member.home_id, day, day + timedelta(days=1), today
            )
            if each.membership_id == member.id
            and each.meal_session_id == meal_session_id
        ),
        None,
    )


def meals_on(
    session: Session, home_id: uuid.UUID, day: date, today: date
) -> list[Meal]:
    """A home's meals on one day, defaults included, in the sessions that are on.

    Args:
        session: The database session.
        home_id: The home.
        day: The date.
        today: Today in the home.

    Returns:
        The meals.
    """
    on = {each.id for each in sessions_on(session, home_id)}
    return [
        each
        for each in meals_between(session, home_id, day, day + timedelta(days=1), today)
        if each.meal_session_id in on
    ]


def entries_between(
    session: Session, home_id: uuid.UUID, start: date, end: date
) -> list[MealEntry]:
    """A home's meal entries from ``start`` up to the day before ``end``.

    Args:
        session: The database session.
        home_id: The home.
        start: The first day.
        end: The day after the last.

    Returns:
        The entries, in every session.
    """
    return list(
        session.exec(
            select(MealEntry).where(
                MealEntry.home_id == home_id,
                col(MealEntry.served_on) >= start,
                col(MealEntry.served_on) < end,
            )
        )
    )


def meal_of(entry: MealEntry) -> Meal:
    """A saved entry as a meal.

    Args:
        entry: The meal entry.

    Returns:
        Its meals, not a default.
    """
    return Meal(
        membership_id=entry.membership_id,
        meal_session_id=entry.meal_session_id,
        served_on=entry.served_on,
        own=entry.own,
        guests=entry.guests,
        sure=entry.sure_at is not None,
        is_default=False,
    )


def default_rows(session: Session, home_id: uuid.UUID) -> Sequence[MealDefault]:
    """A home's default rows: the home's and each member's own (B44, B45).

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The rows.
    """
    return session.exec(select(MealDefault).where(MealDefault.home_id == home_id)).all()


def default_own(
    defaults: Iterable[MealDefault], member: Membership, meal_session_id: uuid.UUID
) -> Decimal | None:
    """A member's default own meals in a session (B44, B45).

    Their own default beats the home's, which counts only while they use it
    (B46).

    Args:
        defaults: The home's default rows.
        member: The member.
        meal_session_id: The session.

    Returns:
        Their own default, else the home's if they use it; None with neither.
    """
    mine = own_default(defaults, member.id, meal_session_id)
    if mine is not None or not member.uses_home_meal_default:
        return mine
    return own_default(defaults, None, meal_session_id)


def own_default(
    defaults: Iterable[MealDefault],
    membership_id: uuid.UUID | None,
    meal_session_id: uuid.UUID,
) -> Decimal | None:
    """The own meals of one default row: a member's, or the home's with None.

    Args:
        defaults: The home's default rows.
        membership_id: The member; None for the home's.
        meal_session_id: The session.

    Returns:
        Its own meals; None with no row.
    """
    return next(
        (
            each.own
            for each in defaults
            if each.membership_id == membership_id
            and each.meal_session_id == meal_session_id
        ),
        None,
    )


def meals_between(
    session: Session, home_id: uuid.UUID, start: date, end: date, today: date
) -> list[Meal]:
    """A home's meals from ``start`` up to the day before ``end`` (B44, B81).

    The saved entries, and for each member living in the home and not away,
    in each session that is on and not confirmed, the default where nothing
    was set, on today and earlier days only.

    Args:
        session: The database session.
        home_id: The home.
        start: The first day.
        end: The day after the last.
        today: Today in the home.

    Returns:
        The meals, saved ones in every session.
    """
    saved = [meal_of(each) for each in entries_between(session, home_id, start, end)]
    keys = {(m.membership_id, m.meal_session_id, m.served_on) for m in saved}
    # Confirming wrote the defaults that counted: none count after (B48).
    confirmed = {
        (day.meal_session_id, day.served_on)
        for day in days_between(session, home_id, start, end)
        if day.confirmed_at
    }
    defaults = default_rows(session, home_id)
    members = living_between(session, home_id, start, end)
    stays = session.exec(
        select(MembershipPeriod).where(
            col(MembershipPeriod.membership_id).in_([m.id for m in members])
        )
    ).all()
    sessions = sessions_on(session, home_id)
    # A default never counts on an away day (B3).
    away = away_between(session, home_id, start, end)
    found = [
        Meal(
            membership_id=member.id,
            meal_session_id=each.id,
            served_on=day,
            own=own,
            guests=Decimal(0),
            sure=False,
            is_default=True,
        )
        # A later day counts only what was planned (B81).
        for day in dates_between(start, min(end - timedelta(days=1), today))
        for member in members
        if any(s.membership_id == member.id and stay_has(s, day) for s in stays)
        and not any(
            a.membership_id == member.id and a.first_day <= day <= a.last_day
            for a in away
        )
        for each in sessions
        if (each.id, day) not in confirmed
        and (member.id, each.id, day) not in keys
        and (own := default_own(defaults, member, each.id))
    ]
    return saved + found


def plates(entries: Iterable[Meal]) -> Decimal:
    """Own + guest meals, without weights: the plates to cook (BR-24).

    Args:
        entries: The meal entries to count.

    Returns:
        The number of plates.
    """
    return sum((entry.own + entry.guests for entry in entries), Decimal(0))


def todays_meals(session: Session, viewer: Membership, now: datetime) -> TodaysMealsOut:
    """Today's meals in the viewer's home, with Cook for (B9, BR-24).

    Args:
        session: The database session.
        viewer: Who is asking.
        now: The current time.

    Returns:
        Everyone living in the home today with their meals in each session
        that is on, their totals, and the plates to cook.
    """
    home_id = viewer.home_id
    today = home_today(session, home_id, now)
    zone = ZoneInfo(session.get_one(Home, home_id).time_zone)
    sessions = sessions_on(session, home_id)
    members = living_on(session, home_id, today)
    entries = meals_on(session, home_id, today, today)
    days = days_on(session, home_id, today)
    found = {(each.membership_id, each.meal_session_id): each for each in entries}
    guests = {day.meal_session_id: day.home_guests for day in days}
    names = confirmers(session, days)
    saved = {day.meal_session_id: day for day in days}
    shown = {
        day.meal_session_id: session_day_out(viewer, day, names, zone) for day in days
    }
    asked = my_requests(session, viewer, today)
    away = away_today(session, home_id, today)
    # Away days to the end of this month, of those living here today: the
    # line names them (B21).
    living = {member.id for member in members}
    coming = sorted(
        (
            each
            for each in away_between(
                session, home_id, today, last_meal_day(today) + timedelta(days=1)
            )
            if each.membership_id in living
        ),
        key=lambda each: each.first_day,
    )
    return TodaysMealsOut(
        date=today,
        last_day=last_meal_day(today),
        sessions=[
            TodaySessionOut(
                id=each.id,
                name=each.name,
                closes_at=each.closes_at,
                home_guests=guests.get(each.id, 0),
                confirmed_by=shown[each.id].confirmed_by if each.id in shown else None,
                confirmed_at=shown[each.id].confirmed_at if each.id in shown else None,
                # Closed, or confirmed, for a member (B21, B36).
                locked=is_closed(viewer, each, today, now, zone)
                or (each.id in shown and shown[each.id].locked),
                can_undo=can_undo(viewer, each, saved.get(each.id), now, zone),
                my_request=asked.get(each.id),
                cook_for=cook_for(
                    (e for e in entries if e.meal_session_id == each.id),
                    (d for d in days if d.meal_session_id == each.id),
                ),
            )
            for each in sessions
        ],
        cook_for_total=cook_for(entries, days),
        home_guests_total=sum(guests.values()),
        members=[
            TodayMemberOut(
                membership_id=member.id,
                name=member.name,
                meals=[
                    meal_count(found.get((member.id, each.id)), each.id)
                    for each in sessions
                ],
                total=plates(e for e in entries if e.membership_id == member.id),
                away_until=away.get(member.id),
            )
            for member in members
        ],
        my_membership_id=viewer.id if viewer in members else None,
        away=[
            TodayAwayOut(
                id=each.id,
                membership_id=each.membership_id,
                first_day=each.first_day,
                last_day=each.last_day,
            )
            for each in coming
        ],
        my_planned_until=my_planned_until(session, viewer, today),
    )


def my_planned_until(session: Session, viewer: Membership, today: date) -> date | None:
    """The viewer's last planned day, for Home's Plan days button (B23).

    Args:
        session: The database session.
        viewer: Who is asking.
        today: Today in the home.

    Returns:
        The last day after today, up to the end of this month, on which the
        viewer answered a meal in a session that is on, their away days not
        counted; None when there is none or they don't live here today.
    """
    if not lives_on(session, viewer, today):
        return None
    first, last = today + timedelta(days=1), last_meal_day(today)
    on = [each.id for each in sessions_on(session, viewer.home_id)]
    days = session.exec(
        select(col(MealEntry.served_on)).where(
            MealEntry.membership_id == viewer.id,
            col(MealEntry.meal_session_id).in_(on),
            col(MealEntry.served_on).between(first, last),
            col(MealEntry.sure_at).is_not(None),
        )
    ).all()
    away = [
        each
        for each in away_between(
            session, viewer.home_id, first, last + timedelta(days=1)
        )
        if each.membership_id == viewer.id
    ]
    return max(
        (
            day
            for day in days
            if not any(each.first_day <= day <= each.last_day for each in away)
        ),
        default=None,
    )


def my_requests(
    session: Session, viewer: Membership, day: date
) -> dict[uuid.UUID, RequestStatus]:
    """Where the viewer's latest change request for each session on a date is.

    Args:
        session: The database session.
        viewer: Who is asking.
        day: The date.

    Returns:
        The latest request's status, by session; sessions asked about only.
    """
    asked = session.exec(
        select(MealChangeRequest)
        .where(
            MealChangeRequest.membership_id == viewer.id,
            MealChangeRequest.served_on == day,
        )
        .order_by(col(MealChangeRequest.requested_at), col(MealChangeRequest.id))
    )
    # Later requests overwrite earlier ones.
    return {each.meal_session_id: each.status for each in asked}


def sessions_on(session: Session, home_id: uuid.UUID) -> list[MealSession]:
    """The home's sessions that are on, in the order of the day.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The sessions.
    """
    return [each for each in home_sessions(session, home_id) if each.is_on]


def home_sessions(session: Session, home_id: uuid.UUID) -> list[MealSession]:
    """All the home's sessions, on, off and removed, in the order of the day.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The sessions.
    """
    return list(
        session.exec(
            select(MealSession)
            .where(MealSession.home_id == home_id)
            .order_by(col(MealSession.sort_order))
        )
    )


def stay_covers(day: date) -> ColumnElement[bool]:
    """The stays a member lives in the home under on ``day``.

    A stay covers its start and every day until it ends; it ends on the
    first day they no longer live there.

    Args:
        day: The date.

    Returns:
        The condition on ``membership_period``.
    """
    return and_(
        col(MembershipPeriod.starts_on) <= day,
        or_(
            col(MembershipPeriod.ends_on).is_(None), col(MembershipPeriod.ends_on) > day
        ),
    )


def stay_has(stay: MembershipPeriod, day: date) -> bool:
    """Whether ``stay`` covers ``day``: the rule of ``stay_covers``, in Python.

    Args:
        stay: One stay of a member.
        day: The date.

    Returns:
        True from its start until the day before it ends.
    """
    return stay.starts_on <= day and (stay.ends_on is None or stay.ends_on > day)


def check_not_away(
    session: Session, editor: Membership, member: Membership, day: date
) -> None:
    """Refuse a member's change to their own meals on an away day (B6).

    The owner and managers still change anyone's.

    Args:
        session: The database session.
        editor: Who changes the meals.
        member: Whose meals.
        day: The date.

    Raises:
        HTTPException: 400 for a member away that day.
    """
    if editor.role not in STAFF and is_away(session, member, day):
        raise HTTPException(400, AWAY_ON_DAY.format(day=day_text(day)))


def is_away(session: Session, member: Membership, day: date) -> bool:
    """Whether a member is away on a day.

    Args:
        session: The database session.
        member: The member.
        day: The date.

    Returns:
        True when approved away days of theirs cover the day.
    """
    return any(
        each.membership_id == member.id
        for each in away_between(session, member.home_id, day, day + timedelta(days=1))
    )


def check_lives_on(session: Session, member: Membership, day: date) -> None:
    """Refuse meals on a day the member doesn't live in the home (B6).

    Args:
        session: The database session.
        member: The member.
        day: The date.

    Raises:
        HTTPException: 400 when no stay of theirs covers the day.
    """
    if not lives_on(session, member, day):
        raise HTTPException(
            400, OUTSIDE_STAY.format(name=member.name, day=day_text(day))
        )


def lives_on(session: Session, member: Membership, day: date) -> bool:
    """Whether a member lives in the home on a day.

    Args:
        session: The database session.
        member: The member.
        day: The date.

    Returns:
        True when one of their stays covers the day.
    """
    return (
        session.exec(
            select(MembershipPeriod.id).where(
                MembershipPeriod.membership_id == member.id, stay_covers(day)
            )
        ).first()
        is not None
    )


def living_on(session: Session, home_id: uuid.UUID, day: date) -> list[Membership]:
    """Everyone who lives in the home on a day, A to Z.

    Args:
        session: The database session.
        home_id: The home.
        day: The date.

    Returns:
        Their memberships.
    """
    return list(
        session.exec(
            select(Membership)
            .join(
                MembershipPeriod,
                col(MembershipPeriod.membership_id) == Membership.id,
            )
            .where(Membership.home_id == home_id, stay_covers(day))
            .order_by(func.lower(Membership.name))
        )
    )


def meal_count(meal: Meal | None, session_id: uuid.UUID) -> MealCountOut:
    """A member's meals in one session; none logged means 0."""
    if meal is None:
        return MealCountOut(
            meal_session_id=session_id,
            own=Decimal(0),
            guests=Decimal(0),
            sure=False,
            is_default=False,
        )
    return MealCountOut(
        meal_session_id=session_id,
        own=meal.own,
        guests=meal.guests,
        sure=meal.sure,
        is_default=meal.is_default,
    )


def meal_month(
    session: Session, viewer: Membership, month: date, now: datetime
) -> MealMonthOut:
    """The meal grid for a month (B12): logged meals, without weights.

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.
        now: The current time.

    Returns:
        Who lived in the home that month, the sessions on or with meals,
        every entry, and the totals per day, per column and in all.

    Raises:
        HTTPException: 400 for a month the grid doesn't offer (B14).
    """
    home = session.get_one(Home, viewer.home_id)
    today = home_today(session, home.id, now)
    months = check_month(home.first_month, today, month)
    end = next_month_start(month)
    entries = meals_between(session, home.id, month, end, today)
    month_days = days_between(session, home.id, month, end)
    names = confirmers(session, month_days)
    sessions = grid_sessions(session, home.id, entries)
    members = living_between(session, home.id, month, end)
    days = [month + timedelta(days=n) for n in range((end - month).days)]
    first, last = open_between(viewer, home, today)
    stays = session.exec(
        select(MembershipPeriod).where(
            col(MembershipPeriod.membership_id).in_([m.id for m in members])
        )
    ).all()
    billable, groceries, cost = month_cost(session, home.id, month)
    away = sorted(away_between(session, home.id, month, end), key=lambda a: a.first_day)
    grid_members = [
        grid_member(
            viewer,
            member,
            stays,
            days,
            (first, last),
            billable.get(member.id, Decimal(0)),
            away,
            cost,
        )
        for member in members
    ]
    return MealMonthOut(
        month=month,
        months=months,
        today=today,
        sessions=[
            GridSessionOut(
                id=each.id,
                name=each.name,
                is_on=each.is_on,
                closed_today=is_closed(
                    viewer, each, today, now, ZoneInfo(home.time_zone)
                ),
            )
            for each in sessions
        ],
        members=grid_members,
        entries=[
            GridEntryOut.model_validate(entry, from_attributes=True)
            for entry in entries
        ],
        day_totals=[
            DayTotalOut(
                served_on=day, total=plates(e for e in entries if e.served_on == day)
            )
            for day in days
        ],
        column_totals=[
            ColumnTotalOut(
                membership_id=member.id,
                meal_session_id=each.id,
                total=plates(
                    e
                    for e in entries
                    if e.membership_id == member.id and e.meal_session_id == each.id
                ),
            )
            for member in members
            for each in sessions
        ],
        total=plates(entries),
        days=[
            session_day_out(viewer, day, names, ZoneInfo(home.time_zone))
            for day in month_days
        ],
        home_guests_total=sum(day.home_guests for day in month_days),
        billable_meals=sum(billable.values(), Decimal(0)),
        groceries=groceries,
        cost_per_meal=None
        if cost is None
        else cost.quantize(PAISA, rounding=ROUND_HALF_UP),
        cost_total=None
        if cost is None
        else sum((each.cost or Decimal(0) for each in grid_members), Decimal(0)),
    )


def grid_member(
    viewer: Membership,
    member: Membership,
    stays: Sequence[MembershipPeriod],
    days: list[date],
    open_between: tuple[date, date],
    billable: Decimal,
    away: Sequence[Absence],
    cost: Decimal | None,
) -> GridMemberOut:
    """A member's column heading in the grid, with their days (B13, B15, B20).

    Args:
        viewer: Who is asking.
        member: The member.
        stays: Every stay of the grid's members.
        days: The month's days.
        open_between: The first and last day ``viewer`` may set meals for.
        billable: Their billable meals that month.
        away: The month's approved away days, everyone's, first day first.
        cost: The month's cost per meal in full precision; none before
            groceries.

    Returns:
        Their name, the days they lived in the home, the days of those whose
        meals ``viewer`` may change, their billable meals, what they cost and
        their away days.
    """
    first, last = open_between
    lived = [
        day
        for day in days
        if any(s.membership_id == member.id and stay_has(s, day) for s in stays)
    ]
    may_change = may_change_meals_of(viewer, member.id)
    return GridMemberOut(
        membership_id=member.id,
        name=member.name,
        lived_days=lived,
        open_days=[day for day in lived if may_change and first <= day <= last],
        billable=billable,
        cost=None if cost is None else meal_cost(billable, cost),
        away=[
            GridAwayOut.model_validate(each, from_attributes=True)
            for each in away
            if each.membership_id == member.id
        ],
    )


def grid_sessions(
    session: Session, home_id: uuid.UUID, entries: list[Meal]
) -> list[MealSession]:
    """The grid's sessions: those on, or with meals in its month (B13).

    Args:
        session: The database session.
        home_id: The home.
        entries: The month's meal entries.

    Returns:
        The sessions, in the order of the day.
    """
    with_meals = {entry.meal_session_id for entry in entries}
    return [
        each
        for each in home_sessions(session, home_id)
        if each.is_on or each.id in with_meals
    ]


def living_between(
    session: Session, home_id: uuid.UUID, start: date, end: date
) -> list[Membership]:
    """Everyone who lived in the home between two days, A to Z (B13).

    Any day from ``start`` up to the day before ``end`` counts.

    Args:
        session: The database session.
        home_id: The home.
        start: The first day.
        end: The day after the last.

    Returns:
        Their memberships, each once.
    """
    rows = session.exec(
        select(Membership)
        .join(
            MembershipPeriod,
            col(MembershipPeriod.membership_id) == Membership.id,
        )
        .where(
            Membership.home_id == home_id,
            col(MembershipPeriod.starts_on) < end,
            or_(
                col(MembershipPeriod.ends_on).is_(None),
                col(MembershipPeriod.ends_on) > start,
            ),
        )
        .order_by(func.lower(Membership.name))
    )
    # Someone who left and came back has two stays: listed once.
    by_id = {member.id: member for member in rows}
    return list(by_id.values())


def away_today(
    session: Session, home_id: uuid.UUID, today: date
) -> dict[uuid.UUID, date]:
    """Who is away today, with their last away day (B4).

    Args:
        session: The database session.
        home_id: The home.
        today: Today in the home.

    Returns:
        The last day of the approved away days covering today, by member.
    """
    return {
        each.membership_id: each.last_day
        for each in away_between(session, home_id, today, today + timedelta(days=1))
    }


def away_between(
    session: Session, home_id: uuid.UUID, start: date, end: date
) -> list[Absence]:
    """A home's approved away days touching ``start`` up to the day before ``end``.

    Args:
        session: The database session.
        home_id: The home.
        start: The first day.
        end: The day after the last.

    Returns:
        The away days.
    """
    return list(
        session.exec(
            select(Absence).where(
                Absence.home_id == home_id,
                Absence.status == AbsenceStatus.APPROVED,
                col(Absence.first_day) < end,
                col(Absence.last_day) >= start,
            )
        )
    )
