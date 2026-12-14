import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, MembershipStatus
from app.modules.files.models import Attachment, AttachmentPurpose
from app.modules.ledger import service
from app.modules.ledger.models import Entry, EntryStatus
from app.modules.ledger.schemas import GroceryIn, PaidFrom
from tests.conftest import MovableClock, a_file
from tests.meals.conftest import TODAY, Flat


def a_receipt(session: Session, uploader: Membership) -> Attachment:
    """A ready receipt photo ``uploader`` uploaded (no bytes stored)."""
    return a_file(session, uploader, purpose=AttachmentPurpose.RECEIPT)


def groceries(receipt: Attachment, **changes: Any) -> GroceryIn:
    """৳450 of potatoes, onions and eggs bought today from my pocket, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "occurred_on": TODAY,
        "amount": Decimal("450.00"),
        "items": "Potatoes, onions, eggs",
        "receipt_id": receipt.id,
        "paid_from": PaidFrom.POCKET,
    }
    return GroceryIn(**(fields | changes))


def test_a_members_groceries_wait_for_the_owner_or_a_manager(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) bought ৳450 of potatoes, onions and eggs today
    WHEN  he records them with his receipt
    THEN  they wait for the owner or a manager, all from his pocket, bought
          and entered by him
    """
    receipt = a_receipt(session, flat.maruf)

    entry, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )

    assert entry.status == EntryStatus.WAITING
    assert (entry.amount, entry.pocket_part) == (Decimal("450.00"), Decimal("450.00"))
    assert (entry.member.name, entry.created_by) == ("Maruf", "Maruf")
    assert (entry.note, entry.occurred_on) == (
        "Potatoes, onions, eggs",
        date(2026, 11, 21),
    )


@pytest.mark.parametrize("recorder_name", ["rabbi", "hijam"])
@pytest.mark.parametrize("buyer_name", ["themselves", "maruf"])
def test_the_owners_and_a_managers_groceries_are_saved_confirmed(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    recorder_name: str,
    buyer_name: str,
) -> None:
    """
    GIVEN Rabbi (owner) or Hijam (manager)
    WHEN  they record ৳450 of groceries bought by themselves or by Maruf
    THEN  the entry is saved confirmed at once, bought by that member and
          entered by them, with nobody deciding it later
    """
    recorder: Membership = getattr(flat, recorder_name)
    buyer = recorder if buyer_name == "themselves" else flat.maruf

    entry, _ = service.record_groceries(
        session,
        recorder,
        groceries(a_receipt(session, recorder), member_id=buyer.id),
        clock(),
    )

    assert entry.status == EntryStatus.CONFIRMED
    assert (entry.member.name, entry.created_by) == (buyer.name, recorder.name)
    assert (entry.decided_by, entry.decided_at) == (None, None)


def test_groceries_for_a_member_who_left_are_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has left the home (deactivated)
    WHEN  Rabbi (owner) records groceries bought by Maruf
    THEN  it is refused with 400 "Maruf isn't a current member.", and nothing
          is saved
    """
    flat.maruf.status = MembershipStatus.INACTIVE
    session.add(flat.maruf)
    session.flush()

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(
            session,
            flat.rabbi,
            groceries(a_receipt(session, flat.rabbi), member_id=flat.maruf.id),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Maruf isn't a current member.",
    )
    assert session.exec(select(Entry)).all() == []
