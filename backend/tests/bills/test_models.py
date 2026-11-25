from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.bills.models import BillCategory, BillClass, StartingBill
from app.modules.homes.models import Home


def our_flat(session: Session) -> Home:
    """Save "Our Flat" (first month November 2026)."""
    home = Home(code="OF-4827", name="Our Flat", first_month=date(2026, 11, 1))
    session.add(home)
    session.flush()
    return home


def bill(home: Home, **changes: Any) -> BillCategory:
    """A bill of ``home``: Cook, postpaid, unless changed."""
    fields: dict[str, Any] = {
        "home_id": home.id,
        "name": "Cook",
        "bill_class": BillClass.POSTPAID,
    }
    return BillCategory(**(fields | changes))


def test_database_refuses_a_second_household_for_one_home(session: Session) -> None:
    """
    GIVEN "Our Flat" has its Household bill
    WHEN  a second Household starting bill is saved, past the service
    THEN  the database refuses it
    """
    home = our_flat(session)
    session.add(
        bill(
            home,
            name="Household",
            bill_class=BillClass.OTHER,
            starting=StartingBill.HOUSEHOLD,
        )
    )
    session.flush()

    session.add(
        bill(
            home,
            name="Home things",
            bill_class=BillClass.OTHER,
            starting=StartingBill.HOUSEHOLD,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_refuses_two_active_bills_with_one_name(session: Session) -> None:
    """
    GIVEN "Our Flat" has a Cook bill
    WHEN  another bill called "COOK" is saved, past the service
    THEN  the database refuses it
    """
    home = our_flat(session)
    session.add(bill(home))
    session.flush()

    session.add(bill(home, name="COOK"))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"default_estimate": Decimal("-1.00")}, id="negative estimate"),
        pytest.param({"bill_class": "utility"}, id="unknown class"),
    ],
)
def test_database_checks_bill_estimate_and_class(
    session: Session, changes: dict[str, object]
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  a bill with a negative estimate or an unknown class is saved, past the API
    THEN  the database refuses it
    """
    session.add(bill(our_flat(session), **changes))

    with pytest.raises(IntegrityError):
        session.flush()
