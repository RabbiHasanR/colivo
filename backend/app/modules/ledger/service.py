"""Money entries, funds and cash per holder (Phase 4).

Every balance is summed from entries, never stored. See
specs/data-model.md → Money storage and → Groceries and funds.
"""

from datetime import datetime

from sqlmodel import Session
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import STAFF, Membership, MembershipStatus
from app.modules.ledger.constants import NOT_CURRENT_MEMBER
from app.modules.ledger.models import Entry, EntryKind, EntryStatus
from app.modules.ledger.schemas import EntryOut, GroceryIn, MemberRef


def record_groceries(
    session: Session, recorder: Membership, data: GroceryIn, now: datetime
) -> tuple[EntryOut, bool]:
    """Record groceries someone bought, all from their own pocket (B1, B2).

    A member's entry waits for the owner or a manager; the owner's and a
    manager's, for themselves or anyone, are saved confirmed (FR-75).

    Args:
        session: The database session.
        recorder: Who records them.
        data: The groceries; ``member_id`` names the buyer, none for me.
        now: The current time.

    Returns:
        The saved entry, and True when it was saved now.

    Raises:
        HTTPException: 400 for a member who left; 404 for another home's.
    """
    buyer = get_member(session, recorder.home_id, data.member_id or recorder.id)
    if buyer.status != MembershipStatus.ACTIVE:
        raise HTTPException(400, NOT_CURRENT_MEMBER.format(name=buyer.name))
    staff = recorder.role in STAFF
    entry = Entry(
        id=data.id,
        home_id=recorder.home_id,
        kind=EntryKind.GROCERY,
        occurred_on=data.occurred_on,
        amount=data.amount,
        pocket_part=data.amount,
        member_id=buyer.id,
        note=data.items,
        receipt_id=data.receipt_id,
        status=EntryStatus.CONFIRMED if staff else EntryStatus.WAITING,
        created_by=recorder.id,
    )
    session.add(entry)
    session.commit()
    return entry_out(session, entry, recorder), True


def entry_out(session: Session, entry: Entry, viewer: Membership) -> EntryOut:
    """An entry as ``viewer`` sees it.

    Args:
        session: The database session.
        entry: The entry.
        viewer: Who is asking.

    Returns:
        The entry with its names.
    """
    member = session.get_one(Membership, entry.member_id)
    return EntryOut(
        id=entry.id,
        kind=entry.kind,
        occurred_on=entry.occurred_on,
        amount=entry.amount,
        pocket_part=entry.pocket_part,
        member=MemberRef(id=member.id, name=member.name),
        note=entry.note,
        receipt_id=entry.receipt_id,
        status=entry.status,
        created_by=session.get_one(Membership, entry.created_by).name,
        decided_by=None,
        decided_at=entry.decided_at,
        reject_reason=entry.reject_reason,
        reject_note=entry.reject_note,
        can_confirm=False,
        can_withdraw=(
            entry.status == EntryStatus.WAITING and entry.created_by == viewer.id
        ),
    )
