from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.contacts.models import Contact, ContactKind
from app.modules.homes.models import Home


def our_flat(session: Session) -> Home:
    """Save "Our Flat" (first month November 2026)."""
    home = Home(code="OF-4827", name="Our Flat", first_month=date(2026, 11, 1))
    session.add(home)
    session.flush()
    return home


def contact(home: Home, **changes: object) -> Contact:
    """A contact of ``home``: Rahima Begum, the cook since 1 Oct 2026."""
    fields: dict[str, object] = {
        "home_id": home.id,
        "kind": ContactKind.COOK,
        "name": "Rahima Begum",
        "started_on": date(2026, 10, 1),
    }
    return Contact.model_validate(fields | changes)


def test_database_refuses_a_second_active_landlord(session: Session) -> None:
    """
    GIVEN "Our Flat" has a landlord, Nurul Hossain
    WHEN  a second active landlord is saved, past the service
    THEN  the database refuses it
    """
    home = our_flat(session)
    session.add(contact(home, kind=ContactKind.LANDLORD, name="Nurul Hossain"))
    session.flush()

    session.add(contact(home, kind=ContactKind.LANDLORD, name="Someone Else"))

    with pytest.raises(IntegrityError):
        session.flush()
