import uuid
from datetime import date
from decimal import Decimal

from redis import Redis
from sqlmodel import Session, select

from app.modules.accounts.models import Membership
from app.modules.meals import service
from app.modules.meals.models import MealEntry, MealSession, MealSessionKind
from app.modules.meals.schemas import MealEntryIn
from tests.accounts.test_service import sign_up_with_new_code
from tests.conftest import MovableClock
from tests.meals.conftest import TODAY, Flat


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


def meals(
    flat: Flat,
    member: Membership,
    kind: MealSessionKind = MealSessionKind.LUNCH,
    served_on: date = TODAY,
    own: str = "1",
    guests: str = "0",
) -> MealEntryIn:
    """A member's meals for one date and session."""
    return MealEntryIn(
        membership_id=member.id,
        meal_session_id=flat.sessions[kind].id,
        served_on=served_on,
        own=Decimal(own),
        guests=Decimal(guests),
    )


def test_member_sets_their_own_meals_for_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lives in "Our Flat"; it's 21 Nov 2026 there
    WHEN  he sets his own lunch for today to half a meal
    THEN  his lunch for today is saved with 0.5 own meals and no guests
    """
    saved = service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, own="0.5"), clock()
    )

    assert (saved.membership_id, saved.served_on, saved.own, saved.guests) == (
        flat.maruf.id,
        TODAY,
        Decimal("0.5"),
        Decimal(0),
    )


def test_saving_again_changes_the_same_entry(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has 1 lunch today
    WHEN  he sets today's lunch again, to 0
    THEN  he has one lunch entry for today, with 0 own meals
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())

    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, own="0"), clock()
    )

    rows = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert [(row.served_on, row.own) for row in rows] == [(TODAY, Decimal(0))]


def test_member_sets_guest_meals_apart_from_their_own(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lives in "Our Flat"
    WHEN  he sets today's dinner to 1 own meal and 1.5 guest meals
    THEN  his dinner keeps 1 own and 1.5 guests apart, and counts 2.5 meals
    """
    saved = service.save_meal_entry(
        session,
        flat.maruf,
        meals(flat, flat.maruf, MealSessionKind.DINNER, guests="1.5"),
        clock(),
    )

    assert (saved.own, saved.guests, saved.member_total) == (
        Decimal(1),
        Decimal("1.5"),
        Decimal("2.5"),
    )
