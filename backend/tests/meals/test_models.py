from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.accounts.models import Membership, Person
from app.modules.homes.models import Home
from app.modules.meals.models import MealEntry, MealSession, MealSessionKind


def our_flat(session: Session) -> Home:
    """Save "Our Flat" (first month November 2026)."""
    home = Home(code="OF-4827", name="Our Flat", first_month=date(2026, 11, 1))
    session.add(home)
    session.flush()
    return home


def test_database_allows_each_meal_session_once_per_home(session: Session) -> None:
    """
    GIVEN "Our Flat" has a Lunch session
    WHEN  a second Lunch is saved for it, past the service
    THEN  the database refuses it
    """
    home = our_flat(session)
    session.add(MealSession(home_id=home.id, kind=MealSessionKind.LUNCH, is_on=True))
    session.flush()

    session.add(MealSession(home_id=home.id, kind=MealSessionKind.LUNCH, is_on=False))

    with pytest.raises(IntegrityError):
        session.flush()


def lunch_entry(session: Session, **changes: Any) -> MealEntry:
    """Maruf's lunch on 21 Nov 2026 in "Our Flat": 1 own meal, with changes."""
    home = our_flat(session)
    person = Person(phone="+8801812345678")
    session.add(person)
    session.flush()
    maruf = Membership(home_id=home.id, person_id=person.id, name="Maruf")
    lunch = MealSession(home_id=home.id, kind=MealSessionKind.LUNCH, is_on=True)
    session.add_all([maruf, lunch])
    session.flush()
    fields: dict[str, Any] = {
        "home_id": home.id,
        "membership_id": maruf.id,
        "meal_session_id": lunch.id,
        "served_on": date(2026, 11, 21),
        "own": Decimal(1),
    }
    return MealEntry(**(fields | changes))


def test_database_allows_one_entry_per_member_date_and_session(
    session: Session,
) -> None:
    """
    GIVEN Maruf's lunch on 21 Nov 2026 is saved
    WHEN  a second lunch for him that day is saved, past the service
    THEN  the database refuses it
    """
    entry = lunch_entry(session)
    session.add(entry)
    session.flush()

    session.add(
        MealEntry(
            home_id=entry.home_id,
            membership_id=entry.membership_id,
            meal_session_id=entry.meal_session_id,
            served_on=entry.served_on,
            own=Decimal("0.5"),
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()
