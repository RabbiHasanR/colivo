from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlmodel import Session, col, select

from app.modules.accounts.models import Membership, MembershipPeriod
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.meals import defaults, eating, service
from app.modules.meals.schemas import (
    MealDefaultIn,
    MealPlanIn,
    MyDefaultsIn,
    PlanSessionIn,
    SkippedOut,
    SkipReason,
    TodaysMealsOut,
)
from tests.conftest import MovableClock
from tests.meals.conftest import TODAY, Flat
from tests.meals.test_service import confirm, meals


def plan(
    flat: Flat, *kinds: str, eating: bool = True, own: str | None = None
) -> MealPlanIn:
    """A plan for today in the sessions named, with ``own`` meals in each."""
    return MealPlanIn(
        served_on=TODAY,
        eating=eating,
        sessions=[
            PlanSessionIn(
                meal_session_id=flat.sessions[kind].id,
                own=None if own is None else Decimal(own),
            )
            for kind in kinds
        ],
    )


def meal_in(
    today: TodaysMealsOut, member: Membership, at: int = 0
) -> tuple[Decimal, Decimal, bool]:
    """A member's own and guest meals and mark in today's ``at``-th session
    (lunch is the first while breakfast is off)."""
    row = next(each for each in today.members if each.membership_id == member.id)
    meal = row.meals[at]
    return meal.own, meal.guests, meal.sure


def test_im_eating_saves_the_count_sent_and_marks_it(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov, where Maruf set nothing
    WHEN  Maruf says he is eating lunch, with 2 own meals
    THEN  his lunch is 2, marked, and his billable meals stay 0 (lunch isn't
          confirmed)
    """
    planned = eating.plan_meals(
        session, flat.maruf, plan(flat, "Lunch", own="2"), clock()
    )

    assert (planned.saved, planned.skipped) == (1, [])
    assert meal_in(planned.today, flat.maruf) == (Decimal(2), Decimal(0), True)
    assert flat.maruf.id not in service.billable_meals(
        session, flat.home_id, TODAY.replace(day=1)
    )


@pytest.mark.parametrize(
    ("my_default", "own"),
    [("1.5", Decimal("1.5")), ("0", Decimal(1)), (None, Decimal(1))],
    ids=["my default 1.5", "my default 0", "no default"],
)
def test_im_eating_with_no_count_uses_my_default_else_1(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    my_default: str | None,
    own: Decimal,
) -> None:
    """
    GIVEN Maruf's own default lunch of 1.5, of 0, or no default at all
    WHEN  Maruf says he is eating lunch, with no count
    THEN  his lunch is 1.5 (his default); 1 when his default is 0 or there
          is none, marked
    """
    if my_default is not None:
        defaults.save_my_defaults(
            session,
            flat.maruf,
            MyDefaultsIn(
                uses_home_default=True,
                defaults=[
                    MealDefaultIn(
                        meal_session_id=flat.sessions["Lunch"].id,
                        own=Decimal(my_default),
                    )
                ],
            ),
        )

    planned = eating.plan_meals(session, flat.maruf, plan(flat, "Lunch"), clock())

    assert meal_in(planned.today, flat.maruf) == (own, Decimal(0), True)


def test_each_planned_meal_is_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf set nothing for lunch today
    WHEN  he says he is eating lunch with 1, then with 2
    THEN  the history has its creation, then its change, both by Maruf, with
          the mark
    """
    eating.plan_meals(session, flat.maruf, plan(flat, "Lunch", own="1"), clock())
    eating.plan_meals(session, flat.maruf, plan(flat, "Lunch", own="2"), clock())

    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
        .order_by(col(ChangeLog.id))
    ).all()
    assert [
        (row.changed_by, row.action, row.old_values, row.new_values) for row in rows
    ] == [
        (
            flat.maruf.id,
            ChangeAction.CREATE,
            None,
            {"own": "1.0", "guests": "0.0", "sure": True},
        ),
        (
            flat.maruf.id,
            ChangeAction.UPDATE,
            {"own": "1.0", "guests": "0.0", "sure": True},
            {"own": "2.0", "guests": "0.0", "sure": True},
        ),
    ]


def test_not_eating_today_sets_each_open_session_to_0_and_marks_it(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 Maruf has lunch 1 and dinner 1 today
    WHEN  he says he is not eating today, in lunch and dinner
    THEN  both are 0, marked
    """
    for kind in ("Lunch", "Dinner"):
        service.save_meal_entry(
            session, flat.maruf, meals(flat, flat.maruf, kind), clock()
        )

    planned = eating.plan_meals(
        session, flat.maruf, plan(flat, "Lunch", "Dinner", eating=False), clock()
    )

    assert planned.saved == 2
    assert [meal_in(planned.today, flat.maruf, at) for at in (0, 1)] == [
        (Decimal(0), Decimal(0), True),
        (Decimal(0), Decimal(0), True),
    ]


def test_not_eating_keeps_guest_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 Maruf has lunch 1 and 1 guest today
    WHEN  he says he is not eating lunch
    THEN  his lunch is 0 with 1 guest, marked
    """
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, guests="1"), clock()
    )

    planned = eating.plan_meals(
        session, flat.maruf, plan(flat, "Lunch", eating=False), clock()
    )

    assert meal_in(planned.today, flat.maruf) == (Decimal(0), Decimal(1), True)


def breakfast_on(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Breakfast is on; at 10:00 it has closed (7:00)."""
    flat.sessions["Breakfast"].is_on = True
    session.add(flat.sessions["Breakfast"])
    session.flush()


def lunch_confirmed(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Hijam (manager) confirmed lunch today."""
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())


def nothing(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Breakfast stays off."""


def maruf_leaves_today(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Maruf's stay ends today."""
    stay = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).one()
    stay.ends_on = TODAY
    session.add(stay)
    session.flush()


TOMORROW = TODAY + timedelta(days=1)


@pytest.mark.parametrize(
    ("given", "kind", "day", "reason"),
    [
        pytest.param(breakfast_on, "Breakfast", TODAY, SkipReason.LOCKED, id="closed"),
        pytest.param(
            lunch_confirmed, "Lunch", TODAY, SkipReason.LOCKED, id="confirmed"
        ),
        pytest.param(nothing, "Breakfast", TODAY, SkipReason.OFF, id="off"),
        pytest.param(
            maruf_leaves_today, "Lunch", TOMORROW, SkipReason.OUTSIDE_STAY, id="away"
        ),
    ],
)
def test_a_meal_that_cant_change_is_skipped_with_why(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    given: Callable[[Session, Flat, MovableClock], None],
    kind: str,
    day: date,
    reason: SkipReason,
) -> None:
    """
    GIVEN at 10:00 breakfast is on and closed at 7:00; or lunch is
          confirmed; or breakfast is off; or Maruf's stay ends today
    WHEN  Maruf says he is not eating in that session, and in dinner, on its
          day
    THEN  that session is skipped with why, and nothing is saved for it;
          dinner is saved while he lives here that day
    """
    given(session, flat, clock)
    data = plan(flat, kind, "Dinner", eating=False)
    data.served_on = day

    planned = eating.plan_meals(session, flat.maruf, data, clock())

    skipped = SkippedOut(
        meal_session_id=flat.sessions[kind].id, served_on=day, reason=reason
    )
    assert planned.skipped[0] == skipped
    assert service.entry_of(session, flat.maruf.id, flat.sessions[kind].id, day) is None
    assert planned.saved == (0 if reason == SkipReason.OUTSIDE_STAY else 1)
