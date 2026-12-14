import uuid
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.accounts.models import Membership
from app.modules.files.models import AttachmentPurpose
from app.modules.ledger.models import Entry, EntryKind, EntryStatus
from tests.conftest import a_file
from tests.meals.conftest import TODAY, Flat


def grocery_row(session: Session, buyer: Membership, **changes: Any) -> Entry:
    """A waiting ৳450 grocery entry ``buyer`` sent with a new receipt, with
    changes (unsaved)."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "home_id": buyer.home_id,
        "kind": EntryKind.GROCERY,
        "occurred_on": TODAY,
        "amount": Decimal(450),
        "pocket_part": Decimal(450),
        "member_id": buyer.id,
        "note": "Potatoes, onions, eggs",
        "receipt_id": a_file(session, buyer, purpose=AttachmentPurpose.RECEIPT).id,
        "status": EntryStatus.WAITING,
        "created_by": buyer.id,
    }
    return Entry(**(fields | changes))


def test_two_entries_never_share_a_receipt(session: Session, flat: Flat) -> None:
    """
    GIVEN Maruf's grocery entry with his receipt
    WHEN  a second entry is saved with the same receipt
    THEN  the database refuses it
    """
    first = grocery_row(session, flat.maruf)
    session.add(first)
    session.flush()

    session.add(grocery_row(session, flat.maruf, receipt_id=first.receipt_id))

    with pytest.raises(IntegrityError, match="uq_entry_receipt_id"):
        session.flush()
