import uuid
from datetime import date
from typing import Any

from sqlmodel import Session

from app.modules.bills.models import BillCategory, BillClass
from app.modules.contacts.models import (
    Contact,
    ContactMethod,
    HomeContactKind,
    MethodKind,
)
from tests.meals.conftest import Funds, clock, flat, funds

__all__ = ["Funds", "a_category", "a_contact", "clock", "flat", "funds"]


def a_category(
    session: Session,
    home_id: uuid.UUID,
    name: str = "Cook",
    bill_class: BillClass = BillClass.POSTPAID,
    **changes: Any,
) -> BillCategory:
    """A bill category of the home, saved straight in the database."""
    category = BillCategory(
        home_id=home_id, name=name, bill_class=bill_class, **changes
    )
    session.add(category)
    session.flush()
    return category


def a_contact(
    session: Session,
    home_id: uuid.UUID,
    name: str = "Rahima Begum",
    kind: HomeContactKind = HomeContactKind.COOK,
    phone: str | None = None,
    **changes: Any,
) -> Contact:
    """A contact of the home from 1 Nov 2026, with a primary phone if given,
    saved straight in the database."""
    contact = Contact(
        home_id=home_id,
        kind=kind,
        name=name,
        started_on=date(2026, 11, 1),
        **changes,
    )
    session.add(contact)
    session.flush()
    if phone is not None:
        session.add(
            ContactMethod(
                home_id=home_id,
                contact_id=contact.id,
                kind=MethodKind.PHONE,
                value=phone,
                is_primary=True,
            )
        )
        session.flush()
    return contact
