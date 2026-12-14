import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlmodel import Session

from app.modules.accounts.models import Membership
from app.modules.files.models import Attachment, AttachmentPurpose
from app.modules.ledger import service
from app.modules.ledger.models import EntryStatus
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
