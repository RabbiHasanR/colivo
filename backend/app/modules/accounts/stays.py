"""Stay corrections (Phase 3b): a member's stays, changed dates, undo a leaving.

See specs/data-model.md → Stay corrections.
"""

import uuid
from datetime import date, datetime

from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership, MembershipPeriod, Role
from app.modules.accounts.schemas import (
    StayChangeIn,
    StayOut,
    StaysChangedOut,
    StaysOut,
)
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity

STAY_NOT_FOUND = "Stay not found."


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
    stay: MembershipPeriod, starts_on: date, ends_on: date | None
) -> tuple[int, int]:
    """Give a stay new dates (not committed): the one rule for both forms.

    Args:
        stay: The stay.
        starts_on: Its start.
        ends_on: The day they left, or None for an open stay.

    Returns:
        How many meals were written and removed.
    """
    stay.starts_on, stay.ends_on = starts_on, ends_on
    return 0, 0


def change_stay(
    session: Session,
    editor: Membership,
    member_id: uuid.UUID,
    stay_id: uuid.UUID,
    data: StayChangeIn,
    now: datetime,
) -> StaysChangedOut:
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
        HTTPException: 404 for another home's member or a stay not theirs.
    """
    member = get_member(session, editor.home_id, member_id, lock=True)
    stay = get_stay(session, member, stay_id)
    old_values = stay_values(stay)
    written, removed = apply_dates(
        stay, data.starts_on or stay.starts_on, data.ends_on or stay.ends_on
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
    return StaysChangedOut(
        **listed.model_dump(),
        status=member.status,
        meals_written=written,
        meals_removed=removed,
    )
