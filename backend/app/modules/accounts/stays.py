"""Stay corrections (Phase 3b): a member's stays, changed dates, undo a leaving.

See specs/data-model.md → Stay corrections.
"""

import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import check_name_free, get_member
from app.modules.accounts.models import (
    Membership,
    MembershipPeriod,
    MembershipStatus,
    Role,
)
from app.modules.accounts.schemas import (
    StayChangeIn,
    StayMealIn,
    StayMealsIn,
    StayOut,
    StaysChange,
    StaysOut,
)
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes import service as homes_service
from app.modules.homes.dates import day_text, home_today
from app.modules.meals import service as meals_service

STAY_NOT_FOUND = "Stay not found."
OWNER_CHANGES = "Only the owner can change a manager's or the owner's stays."
LEFT_BEFORE_START = "The day they left can't be before the start."
LEFT_AFTER_TODAY = "The day they left is today or earlier."
STILL_OPEN = "This stay hasn't ended. Deactivate them to end it."
OVERLAPS = (
    "This overlaps their stay from {start}. If they never left, use Undo leaving."
)
NOT_ENDED = "This stay hasn't ended."
# Past every date a meal can have: the end of "the rest of time".
LAST_DAY = date.max


def may_change(editor: Membership, member: Membership) -> bool:
    """Whether ``editor`` may correct ``member``'s stays (B9).

    The owner may change anyone's; a manager only a member's, as with
    deactivating (FR-80).
    """
    return editor.role == Role.OWNER or member.role == Role.MEMBER


def list_stays(session: Session, viewer: Membership, member_id: uuid.UUID) -> StaysOut:
    """A member's stays, latest first (B4).

    Args:
        session: The database session.
        viewer: The owner or a manager.
        member_id: Whose stays.

    Returns:
        The stays, and whether ``viewer`` may change them.

    Raises:
        HTTPException: 404 for another home's member.
    """
    member = get_member(session, viewer.home_id, member_id)
    rows = session.exec(
        select(MembershipPeriod)
        .where(
            MembershipPeriod.home_id == member.home_id,
            MembershipPeriod.membership_id == member.id,
        )
        .order_by(col(MembershipPeriod.starts_on).desc())
    ).all()
    return StaysOut(
        editable=may_change(viewer, member),
        stays=[
            StayOut(id=row.id, starts_on=row.starts_on, ends_on=row.ends_on)
            for row in rows
        ],
    )


def stay_values(stay: MembershipPeriod) -> dict[str, str | None]:
    """A stay's dates, as the history keeps them."""
    return {
        "starts_on": stay.starts_on.isoformat(),
        "ends_on": stay.ends_on.isoformat() if stay.ends_on else None,
    }


def get_stay(
    session: Session, member: Membership, stay_id: uuid.UUID
) -> MembershipPeriod:
    """One of ``member``'s stays; anyone else's is never found.

    Raises:
        HTTPException: 404 for a stay that isn't theirs.
    """
    stay = session.get(MembershipPeriod, stay_id)
    if stay is None or stay.membership_id != member.id:
        raise HTTPException(404, STAY_NOT_FOUND)
    return stay


def apply_dates(
    session: Session,
    editor: Membership,
    member: Membership,
    stay: MembershipPeriod,
    starts_on: date,
    ends_on: date | None,
    meals: Sequence[StayMealIn],
    now: datetime,
) -> tuple[Decimal, Decimal]:
    """Give a stay new dates (not committed): the one rule for both forms (B7).

    The member's meals follow: days added get the meals given, 0 for the
    rest (B10); days removed lose their meals and pending requests (B11).
    The room stay and shares that ended with it move with the day they left
    (B12).

    Args:
        session: The database session.
        editor: Who changes it.
        member: Whose stay.
        stay: The stay.
        starts_on: Its start.
        ends_on: The day they left, or None for an open stay.
        meals: What they ate on the days added; the rest are 0.
        now: The current time.

    Returns:
        How many meals were written and removed.

    Raises:
        HTTPException: 400 when the day they left is before the start or
            after today, or the stay would overlap another of theirs (one may
            end on the day the next starts).
    """
    today = home_today(session, member.home_id, now)
    if ends_on is not None and ends_on < starts_on:
        raise HTTPException(400, LEFT_BEFORE_START)
    if ends_on is not None and ends_on > today:
        raise HTTPException(400, LEFT_AFTER_TODAY)
    others = session.exec(
        select(MembershipPeriod).where(
            MembershipPeriod.membership_id == stay.membership_id,
            MembershipPeriod.id != stay.id,
        )
    ).all()
    for other in others:
        if (other.ends_on is None or starts_on < other.ends_on) and (
            ends_on is None or other.starts_on < ends_on
        ):
            raise HTTPException(400, OVERLAPS.format(start=day_text(other.starts_on)))
    # Only up to today can a session be confirmed.
    tomorrow = today + timedelta(days=1)
    added = []
    if starts_on < stay.starts_on:
        added.append((starts_on, stay.starts_on))
    if stay.ends_on is not None and (ends_on is None or ends_on > stay.ends_on):
        added.append((stay.ends_on, min(ends_on or tomorrow, tomorrow)))
    removed = []
    if starts_on > stay.starts_on:
        removed.append((stay.starts_on, starts_on))
    if ends_on is not None and (stay.ends_on is None or ends_on < stay.ends_on):
        removed.append((ends_on, stay.ends_on or LAST_DAY))
    if stay.ends_on is not None and ends_on is not None and ends_on != stay.ends_on:
        homes_service.move_leaving(session, member, stay.ends_on, ends_on)
    stay.starts_on, stay.ends_on = starts_on, ends_on
    written = meals_service.write_stay_meals(session, editor, member, added, meals, now)
    gone = sum(
        (
            meals_service.remove_meals_between(session, editor, member, start, end, now)
            for start, end in removed
        ),
        Decimal(0),
    )
    return written, gone


def change_stay(
    session: Session,
    editor: Membership,
    member_id: uuid.UUID,
    stay_id: uuid.UUID,
    data: StayChangeIn,
    now: datetime,
) -> StaysChange:
    """Correct a stay's start, or the day they left (B6), kept in history.

    The member's row is locked first, so two corrections never overlap.

    Args:
        session: The database session.
        editor: The owner or a manager.
        member_id: Whose stay.
        stay_id: Which stay.
        data: The new start, the new day they left, or both.
        now: The current time.

    Returns:
        The member's stays after it, and the meals written and removed.

    Raises:
        HTTPException: 404 for another home's member or a stay not theirs;
            403 for a manager changing a manager's or the owner's (B9);
            400 for the day an open stay was left, or dates that don't fit
            (``apply_dates``).
    """
    member = get_member(session, editor.home_id, member_id, lock=True)
    if not may_change(editor, member):
        raise HTTPException(403, OWNER_CHANGES)
    stay = get_stay(session, member, stay_id)
    if data.ends_on is not None and stay.ends_on is None:
        raise HTTPException(400, STILL_OPEN)
    old_values = stay_values(stay)
    written, removed = apply_dates(
        session,
        editor,
        member,
        stay,
        data.starts_on or stay.starts_on,
        data.ends_on or stay.ends_on,
        data.meals,
        now,
    )
    history.record_change(
        session,
        home_id=member.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEMBERSHIP_PERIOD,
        entity_id=stay.id,
        action=ChangeAction.UPDATE,
        old_values=old_values,
        new_values=stay_values(stay),
    )
    session.commit()
    listed = list_stays(session, editor, member.id)
    return StaysChange(
        **listed.model_dump(),
        meals_written=written,
        meals_removed=removed,
    )


def next_stay(
    session: Session, member: Membership, stay: MembershipPeriod
) -> MembershipPeriod | None:
    """The member's stay after ``stay``, if they came back."""
    return session.exec(
        select(MembershipPeriod)
        .where(
            MembershipPeriod.membership_id == member.id,
            MembershipPeriod.starts_on > stay.starts_on,
        )
        .order_by(col(MembershipPeriod.starts_on))
    ).first()


def undo_leaving(
    session: Session,
    editor: Membership,
    member_id: uuid.UUID,
    stay_id: uuid.UUID,
    data: StayMealsIn,
    now: datetime,
) -> StaysChange:
    """Undo the leaving that ended a stay (B15), kept in history.

    With a later stay, the two become one row: this stay takes the later
    one's end, and the later row is deleted, its dates kept in history. On
    the last stay it reopens it (B16): the member is active again, with the
    room stay and shares that ended that day.

    Args:
        session: The database session.
        editor: The owner or a manager.
        member_id: Whose stay.
        stay_id: The stay whose leaving is undone.
        data: What they ate on the days that come back; the rest are 0.
        now: The current time.

    Returns:
        The member's stays after it, and the meals written.

    Raises:
        HTTPException: 404 for another home's member or a stay not theirs;
            403 for a manager undoing a manager's or the owner's (B19);
            409 for a stay that hasn't ended (B18), or, on the last one, a
            room that is full now or an active member with their name (B17).
    """
    member = get_member(session, editor.home_id, member_id, lock=True)
    if not may_change(editor, member):
        raise HTTPException(403, OWNER_CHANGES)
    stay = get_stay(session, member, stay_id)
    left_on = stay.ends_on
    if left_on is None:
        raise HTTPException(409, NOT_ENDED)
    old_values = stay_values(stay)
    written = Decimal(0)
    later = next_stay(session, member, stay)
    if later is not None:
        history.record_change(
            session,
            home_id=member.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.MEMBERSHIP_PERIOD,
            entity_id=later.id,
            action=ChangeAction.DELETE,
            old_values=stay_values(later),
        )
        # One open stay per member: the later row goes before this one opens.
        session.delete(later)
        session.flush()
        stay.ends_on = later.ends_on
        # Only the days between come back: the later stay's days had their
        # meals, and one undone there stays undone.
        written = meals_service.write_stay_meals(
            session, editor, member, [(left_on, later.starts_on)], data.meals, now
        )
    else:
        # As Reactivate: the name must still be free here.
        check_name_free(session, member.home_id, member.name, except_id=member.id)
        homes_service.reopen_leaving(session, member, left_on)
        stay.ends_on = None
        # The days up to today come back; later ones count as usual.
        tomorrow = home_today(session, member.home_id, now) + timedelta(days=1)
        written = meals_service.write_stay_meals(
            session, editor, member, [(left_on, tomorrow)], data.meals, now
        )
        history.record_change(
            session,
            home_id=member.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.MEMBERSHIP,
            entity_id=member.id,
            action=ChangeAction.UPDATE,
            old_values={"status": member.status},
            new_values={"status": MembershipStatus.ACTIVE},
        )
        member.status = MembershipStatus.ACTIVE
    history.record_change(
        session,
        home_id=member.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEMBERSHIP_PERIOD,
        entity_id=stay.id,
        action=ChangeAction.UPDATE,
        old_values=old_values,
        new_values=stay_values(stay),
    )
    session.commit()
    listed = list_stays(session, editor, member.id)
    return StaysChange(
        **listed.model_dump(),
        meals_written=written,
        meals_removed=Decimal(0),
    )
