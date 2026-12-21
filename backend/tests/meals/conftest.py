import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

import pytest
from sqlmodel import Session, select

from app.modules.accounts.models import Membership, Role
from app.modules.homes.models import Home
from app.modules.ledger import service as ledger
from app.modules.ledger.models import Fund, FundKind
from app.modules.meals import service
from app.modules.meals.models import MealSession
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
    sessions: dict[str, MealSession]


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
    return Flat(home_id, owner, hijam, maruf, {row.name: row for row in rows})


@dataclass
class Funds:
    """Our Flat's two funds."""

    grocery: Fund
    home: Fund


@pytest.fixture
def funds(session: Session, flat: Flat) -> Funds:
    """Our Flat's grocery fund and home fund, as sign-up makes them."""
    ledger.add_starting_funds(session, session.get_one(Home, flat.home_id))
    session.flush()
    rows = session.exec(select(Fund).where(Fund.home_id == flat.home_id))
    by_kind = {fund.kind: fund for fund in rows}
    return Funds(by_kind[FundKind.GROCERY], by_kind[FundKind.HOME])
