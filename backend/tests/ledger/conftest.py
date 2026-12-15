"""Ledger tests run in "Our Flat" at 10 am in Dhaka on 21 Nov 2026, as meals.

Rabbi (owner), Hijam (manager) and Maruf (member) live there from 1 Nov 2026.
"""

from dataclasses import dataclass

import pytest
from sqlmodel import Session, select

from app.modules.homes.models import Home
from app.modules.ledger import service
from app.modules.ledger.models import Fund, FundKind
from tests.meals.conftest import Flat, clock, flat

__all__ = ["clock", "flat"]


@dataclass
class Funds:
    """Our Flat's two funds."""

    grocery: Fund
    home: Fund


@pytest.fixture
def funds(session: Session, flat: Flat) -> Funds:
    """Our Flat's grocery fund and home fund, as sign-up makes them."""
    service.add_starting_funds(session, session.get_one(Home, flat.home_id))
    session.flush()
    rows = session.exec(select(Fund).where(Fund.home_id == flat.home_id))
    by_kind = {fund.kind: fund for fund in rows}
    return Funds(by_kind[FundKind.GROCERY], by_kind[FundKind.HOME])
