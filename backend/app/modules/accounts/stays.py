"""Stay corrections (Phase 3b): a member's stays, changed dates, undo a leaving.

See specs/data-model.md → Stay corrections.
"""

import uuid

from sqlmodel import Session, col, select

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership, MembershipPeriod, Role
from app.modules.accounts.schemas import StayOut, StaysOut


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
