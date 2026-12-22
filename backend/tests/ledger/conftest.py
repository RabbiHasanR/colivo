import uuid
from typing import Any

from sqlmodel import Session

from app.modules.bills.models import BillCategory, BillClass
from tests.meals.conftest import Funds, clock, flat, funds

__all__ = ["Funds", "a_category", "clock", "flat", "funds"]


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
