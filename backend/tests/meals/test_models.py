from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.homes.models import Home
from app.modules.meals.models import MealSession, MealSessionKind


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
