import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

import pytest
from sqlmodel import Session, select

from app.modules.accounts.models import Membership, Role
from app.modules.homes.models import Home
from app.modules.meals import service
from app.modules.meals.models import MealSession, MealSessionKind
from tests.conftest import MovableClock, new_member

# Meals tests run at 10 am in Dhaka on 21 Nov 2026: breakfast has closed,
# lunch and dinner are still open (B36).
MEALS_NOW = datetime(2026, 11, 21, 4, 0, tzinfo=UTC)
TODAY = date(2026, 11, 21)


@pytest.fixture
def clock() -> MovableClock:
    """The clock the app uses in a meals test, starting at ``MEALS_NOW``."""
    return MovableClock(now=MEALS_NOW)


@dataclass
class Flat:
    """ "Our Flat" with its meal sessions and three people living there."""

    home_id: uuid.UUID
    rabbi: Membership
    hijam: Membership
    maruf: Membership
    sessions: dict[MealSessionKind, MealSession]


@pytest.fixture
def flat(session: Session, owner: Membership) -> Flat:
    """Rabbi (owner), Hijam (manager) and Maruf (member) live in "Our Flat"
    from 1 Nov 2026; Lunch and Dinner are on, Breakfast off.
    """
    home_id = owner.home_id
    hijam = new_member(session, home_id, "Hijam Shusil", "+8801911223344", Role.MANAGER)
    maruf = new_member(session, home_id, "Maruf", "+8801812345678")
    service.add_meal_sessions(session, session.get_one(Home, home_id))
    session.flush()
    rows = session.exec(select(MealSession).where(MealSession.home_id == home_id))
    return Flat(home_id, owner, hijam, maruf, {row.kind: row for row in rows})
