"""Away days (Phase 3c): a member out for some days, their meals Not eating.

See specs/data-model.md → Away days.
"""

import uuid
from datetime import datetime

from sqlmodel import Session, col, select

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership
from app.modules.meals import eating
from app.modules.meals.models import Absence, AbsenceStatus
from app.modules.meals.schemas import AwayChangedOut, AwayIn, AwayOut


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
    session.commit()
    return AwayChangedOut(
        away=away_out(absence, adder),
        skipped=[],
        today=None,
        month=None,
        away_until=None,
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
