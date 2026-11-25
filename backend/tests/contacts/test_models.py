from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.contacts.models import (
    Contact,
    ContactMethod,
    HomeContactKind,
    MethodKind,
)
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
        "kind": HomeContactKind.COOK,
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
    session.add(contact(home, kind=HomeContactKind.LANDLORD, name="Nurul Hossain"))
    session.flush()

    session.add(contact(home, kind=HomeContactKind.LANDLORD, name="Someone Else"))

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_refuses_two_primary_phones_for_one_contact(session: Session) -> None:
    """
    GIVEN Rahima Begum has a primary phone
    WHEN  a second primary phone is saved for her, past the API
    THEN  the database refuses it
    """
    home = our_flat(session)
    cook = contact(home)
    session.add(cook)
    session.flush()
    for value in ("+8801911223344", "+8801711234567"):
        session.add(
            ContactMethod(
                home_id=home.id,
                contact_id=cook.id,
                kind=MethodKind.PHONE,
                value=value,
                is_primary=True,
            )
        )

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        pytest.param(MethodKind.PHONE, "01911223344", id="phone not in E.164"),
        pytest.param(MethodKind.EMAIL, "Rahima@Example.com", id="email not lower case"),
    ],
)
def test_database_checks_contact_phones_and_emails(
    session: Session, kind: MethodKind, value: str
) -> None:
    """
    GIVEN Rahima Begum
    WHEN  a phone not in E.164, or an email not in lower case, is saved for
          her past the API
    THEN  the database refuses it
    """
    home = our_flat(session)
    cook = contact(home)
    session.add(cook)
    session.flush()

    session.add(
        ContactMethod(home_id=home.id, contact_id=cook.id, kind=kind, value=value)
    )

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_refuses_an_end_before_the_start(session: Session) -> None:
    """
    GIVEN "Our Flat"
    WHEN  a contact who started on 1 Oct 2026 is saved as ending on 30 Sep,
          past the service
    THEN  the database refuses it
    """
    session.add(contact(our_flat(session), ended_on=date(2026, 9, 30)))

    with pytest.raises(IntegrityError):
        session.flush()
