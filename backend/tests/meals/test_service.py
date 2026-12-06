import uuid

from redis import Redis
from sqlmodel import Session, select

from app.modules.meals.models import MealSession
from tests.accounts.test_service import sign_up_with_new_code
from tests.conftest import MovableClock


def sessions_of(session: Session, home_id: uuid.UUID) -> list[tuple[str, bool]]:
    """A home's meal sessions as (kind, on), in the order of the day."""
    rows = session.exec(select(MealSession).where(MealSession.home_id == home_id))
    order = ["breakfast", "lunch", "dinner"]
    return sorted(
        ((row.kind, row.is_on) for row in rows), key=lambda r: order.index(r[0])
    )


def test_a_new_home_gets_breakfast_off_and_lunch_and_dinner_on(
    session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN nobody has signed up
    WHEN  Rabbi Hasan signs up and creates "Our Flat"
    THEN  the home has Breakfast (off), Lunch (on) and Dinner (on)
    """
    owner = sign_up_with_new_code(session, redis_client, clock)

    assert sessions_of(session, owner.home_id) == [
        ("breakfast", False),
        ("lunch", True),
        ("dinner", True),
    ]
