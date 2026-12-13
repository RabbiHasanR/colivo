import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlmodel import Session, col, select

from app.modules.accounts.models import Membership, MembershipPeriod
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.meals import defaults, eating, service
from app.modules.meals.models import MealEntry
from app.modules.meals.schemas import (
    MealCountOut,
    MealDefaultIn,
    MealPlanIn,
    MealUndoIn,
    MonthChangeOut,
    MyDefaultsIn,
    PlanSessionIn,
    SkippedOut,
    SkipReason,
    TodayChangeOut,
)
from tests.conftest import MovableClock
from tests.meals.conftest import TODAY, Flat
from tests.meals.test_api import away_row, old_fort_session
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


def meal_in(today: TodayChangeOut | None, at: int = 0) -> tuple[Decimal, Decimal, bool]:
    """My own and guest meals and mark in the ``at``-th session that changed
    today (lunch is the first while breakfast is off)."""
    assert today is not None
    meal = today.members[0].meals[at]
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
    assert meal_in(planned.today) == (Decimal(2), Decimal(0), True)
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

    assert meal_in(planned.today) == (own, Decimal(0), True)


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
    assert [meal_in(planned.today, at) for at in (0, 1)] == [
        (Decimal(0), Decimal(0), True),
        (Decimal(0), Decimal(0), True),
    ]


def test_planning_a_range_saves_every_date_and_session(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf set nothing
    WHEN  he plans not eating from 27 to 29 Nov in lunch and dinner
    THEN  6 meals are saved: each date and session 0, marked
    """
    away = plan(flat, "Lunch", "Dinner", eating=False).model_copy(
        update={"served_on": date(2026, 11, 27), "until": date(2026, 11, 29)}
    )

    planned = eating.plan_meals(session, flat.maruf, away, clock())

    entries = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert planned.saved == 6
    assert sorted(
        (each.served_on.day, each.own, each.sure_at is not None) for each in entries
    ) == [(day, Decimal(0), True) for day in (27, 27, 28, 28, 29, 29)]


def test_a_plan_answers_only_my_changed_meals_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 the home's default is 1 for lunch and dinner, so Rabbi,
          Hijam and Maruf count 1 in each
    WHEN  Maruf says he is eating lunch
    THEN  today's answer has only his lunch (1, marked), his total 2, lunch's
          Cook for 3 and the day's Cook for 6
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    defaults.save_home_defaults(
        session,
        flat.hijam,
        [
            MealDefaultIn(meal_session_id=lunch, own=Decimal(1)),
            MealDefaultIn(meal_session_id=dinner, own=Decimal(1)),
        ],
    )

    planned = eating.plan_meals(session, flat.maruf, plan(flat, "Lunch"), clock())

    assert planned.today is not None
    assert [
        (m.meal_session_id, m.own, m.sure) for m in planned.today.members[0].meals
    ] == [(lunch, Decimal(1), True)]
    assert planned.today.members[0].member_total == 2
    assert [(s.id, s.cook_for) for s in planned.today.sessions] == [(lunch, 3)]
    assert planned.today.cook_for_total == 6


def test_a_plan_with_no_meal_today_answers_no_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf set nothing
    WHEN  he plans not eating on 23 and 24 Nov in lunch and dinner
    THEN  4 meals are saved, and nothing is answered for today
    """
    away = plan(flat, "Lunch", "Dinner", eating=False).model_copy(
        update={"served_on": date(2026, 11, 23), "until": date(2026, 11, 24)}
    )

    planned = eating.plan_meals(session, flat.maruf, away, clock())

    assert (planned.saved, planned.today) == (4, None)


def test_a_plan_whose_today_was_skipped_answers_no_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 19:00 on 21 Nov: today's lunch (12:00) and dinner (18:00)
          have closed
    WHEN  Maruf plans eating today and tomorrow in lunch and dinner
    THEN  today's two are skipped, tomorrow's two saved, and nothing is
          answered for today
    """
    clock.advance(timedelta(hours=9))
    data = plan(flat, "Lunch", "Dinner").model_copy(update={"until": TOMORROW})

    planned = eating.plan_meals(session, flat.maruf, data, clock())

    assert [(each.served_on, each.reason) for each in planned.skipped] == [
        (TODAY, SkipReason.LOCKED),
        (TODAY, SkipReason.LOCKED),
    ]
    assert (planned.saved, planned.today) == (2, None)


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

    assert meal_in(planned.today) == (Decimal(0), Decimal(1), True)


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
            lunch_confirmed, "Lunch", TODAY, SkipReason.CONFIRMED, id="confirmed"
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
        membership_id=flat.maruf.id,
        meal_session_id=flat.sessions[kind].id,
        served_on=day,
        reason=reason,
    )
    assert planned.skipped[0] == skipped
    assert service.entry_of(session, flat.maruf.id, flat.sessions[kind].id, day) is None
    assert planned.saved == (0 if reason == SkipReason.OUTSIDE_STAY else 1)


def home_default_lunch(session: Session, flat: Flat) -> None:
    """Hijam (manager) set the home's default lunch to 1."""
    defaults.save_home_defaults(
        session,
        flat.hijam,
        [MealDefaultIn(meal_session_id=flat.sessions["Lunch"].id, own=Decimal(1))],
    )


def undo_lunch(session: Session, flat: Flat, clock: MovableClock) -> MealCountOut:
    """Maruf undoes his lunch today; his lunch after, as the answer has it."""
    undone = eating.undo_meals(
        session,
        flat.maruf,
        MealUndoIn(served_on=TODAY, meal_session_ids=[flat.sessions["Lunch"].id]),
        clock(),
    )
    assert undone.today is not None
    return undone.today.members[0].meals[0]


def test_undo_puts_the_meal_back_to_the_default(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 the home's default lunch is 1, and Maruf said he is not
          eating lunch (0, marked)
    WHEN  he undoes it
    THEN  his lunch is 1, the default, unmarked; his entry is gone, and the
          history has its removal by Maruf
    """
    home_default_lunch(session, flat)
    eating.plan_meals(session, flat.maruf, plan(flat, "Lunch", eating=False), clock())

    meal = undo_lunch(session, flat, clock)

    assert (meal.own, meal.guests, meal.sure, meal.is_default) == (
        Decimal(1),
        Decimal(0),
        False,
        True,
    )
    assert session.exec(select(MealEntry)).all() == []
    row = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
        .order_by(col(ChangeLog.id).desc())
    ).first()
    assert row is not None
    assert (row.changed_by, row.action, row.old_values, row.new_values) == (
        flat.maruf.id,
        ChangeAction.DELETE,
        {"own": "0.0", "guests": "0.0", "sure": True},
        None,
    )


def test_undo_keeps_guest_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 the home's default lunch is 1, and Maruf has 1 guest at
          lunch and said he is not eating it (0 + 1, marked)
    WHEN  he undoes it
    THEN  his lunch is 1 + 1, unmarked, kept as an entry, and the history
          has its change by Maruf
    """
    home_default_lunch(session, flat)
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, own="0", guests="1"), clock()
    )
    eating.plan_meals(session, flat.maruf, plan(flat, "Lunch", eating=False), clock())

    meal = undo_lunch(session, flat, clock)

    assert (meal.own, meal.guests, meal.sure) == (Decimal(1), Decimal(1), False)
    row = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
        .order_by(col(ChangeLog.id).desc())
    ).first()
    assert row is not None
    assert (row.changed_by, row.action, row.new_values) == (
        flat.maruf.id,
        ChangeAction.UPDATE,
        {"own": "1.0", "guests": "1.0", "sure": False},
    )


def lunch_closes(session: Session, flat: Flat, clock: MovableClock) -> None:
    """It is 12:30 pm: lunch closed at 12:00 pm."""
    clock.advance(timedelta(hours=2, minutes=30))


@pytest.mark.parametrize(
    ("given", "reason"),
    [
        pytest.param(lunch_closes, SkipReason.LOCKED, id="closed"),
        pytest.param(lunch_confirmed, SkipReason.CONFIRMED, id="confirmed"),
    ],
)
def test_undo_skips_a_meal_that_cant_change(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    given: Callable[[Session, Flat, MovableClock], None],
    reason: SkipReason,
) -> None:
    """
    GIVEN at 10:00 Maruf said he is not eating lunch and dinner (0, marked);
          then lunch closes, or Hijam confirms it
    WHEN  Maruf undoes lunch and dinner
    THEN  lunch is skipped as locked (closed) or confirmed and stays 0,
          marked; dinner is undone
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    eating.plan_meals(
        session, flat.maruf, plan(flat, "Lunch", "Dinner", eating=False), clock()
    )
    given(session, flat, clock)

    undone = eating.undo_meals(
        session,
        flat.maruf,
        MealUndoIn(served_on=TODAY, meal_session_ids=[lunch, dinner]),
        clock(),
    )

    assert undone.skipped == [
        SkippedOut(
            membership_id=flat.maruf.id,
            meal_session_id=lunch,
            served_on=TODAY,
            reason=reason,
        )
    ]
    assert undone.saved == 1
    entry = service.entry_of(session, flat.maruf.id, lunch, TODAY)
    assert entry is not None
    assert (entry.own, entry.sure_at is not None) == (Decimal(0), True)
    assert service.entry_of(session, flat.maruf.id, dinner, TODAY) is None


def test_undo_with_nothing_set_changes_nothing(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 the home's default lunch is 1, and Maruf set nothing
    WHEN  he undoes lunch (a retried undo, NFR-08)
    THEN  his lunch is 1, the default, and the history has no meal change
    """
    home_default_lunch(session, flat)

    meal = undo_lunch(session, flat, clock)

    assert (meal.own, meal.is_default) == (Decimal(1), True)
    assert (
        session.exec(
            select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
        ).all()
        == []
    )


def test_undo_puts_every_meal_asked_back_to_the_default(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov the home's default is 1 for lunch and dinner,
          and Maruf said he is not eating either on 21 and 22 Nov
    WHEN  he undoes lunch and dinner on both days in one undo
    THEN  4 meals are undone: today's two are back to 1, the default,
          unmarked; tomorrow's two have no meal, as a later day counts only
          what was planned (B81)
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    defaults.save_home_defaults(
        session,
        flat.hijam,
        [
            MealDefaultIn(meal_session_id=lunch, own=Decimal(1)),
            MealDefaultIn(meal_session_id=dinner, own=Decimal(1)),
        ],
    )
    away = plan(flat, "Lunch", "Dinner", eating=False).model_copy(
        update={"until": TOMORROW}
    )
    eating.plan_meals(session, flat.maruf, away, clock())

    undone = eating.undo_meals(
        session,
        flat.maruf,
        MealUndoIn(served_on=TODAY, until=TOMORROW, meal_session_ids=[lunch, dinner]),
        clock(),
    )

    assert undone.saved == 4
    assert [
        (meal.own, meal.sure, meal.is_default)
        for day in (TODAY, TOMORROW)
        for each in (lunch, dinner)
        for meal in [
            service.meal_count(
                service.meal_on(session, flat.maruf, each, day, TODAY), each
            )
        ]
    ] == [(Decimal(1), False, True)] * 2 + [(Decimal(0), False, False)] * 2


def test_undo_on_a_later_day_with_guest_meals_puts_own_to_0(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1; on 21 Nov Hijam (manager) set
          Maruf's lunch on 23 Nov to 1 with 1 guest
    WHEN  Maruf undoes his lunch on 23 Nov
    THEN  the guest stays and his own lunch is 0, not the default
    """
    lunch = flat.sessions["Lunch"].id
    later = date(2026, 11, 23)
    defaults.save_home_defaults(
        session, flat.hijam, [MealDefaultIn(meal_session_id=lunch, own=Decimal(1))]
    )
    service.save_meal_entry(
        session,
        flat.hijam,
        meals(flat, flat.maruf, served_on=later, guests="1"),
        clock(),
    )

    eating.undo_meals(
        session,
        flat.maruf,
        MealUndoIn(served_on=later, meal_session_ids=[lunch]),
        clock(),
    )

    entry = service.entry_of(session, flat.maruf.id, lunch, later)
    assert entry is not None
    assert (entry.own, entry.guests) == (Decimal(0), Decimal(1))


def test_the_grid_marks_the_meals_their_member_answered(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 the home's default lunch is 1; Maruf said he is eating
          lunch and not eating dinner; Rabbi set his dinner to 1 by hand
    WHEN  anyone reads November's grid
    THEN  today's cells: Maruf's lunch and dinner are marked; Rabbi's dinner
          and the defaults (Rabbi's and Hijam's lunch) are not
    """
    home_default_lunch(session, flat)
    eating.plan_meals(session, flat.maruf, plan(flat, "Lunch"), clock())
    eating.plan_meals(session, flat.maruf, plan(flat, "Dinner", eating=False), clock())
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, "Dinner"), clock()
    )

    grid = service.meal_month(session, flat.hijam, TODAY.replace(day=1), clock())

    names = {
        flat.rabbi.id: "Rabbi",
        flat.hijam.id: "Hijam",
        flat.maruf.id: "Maruf",
    }
    kinds = {each.id: name for name, each in flat.sessions.items()}
    marks = sorted(
        (names[each.membership_id], kinds[each.meal_session_id], each.sure)
        for each in grid.entries
        if each.served_on == TODAY
    )
    assert marks == [
        ("Hijam", "Lunch", False),
        ("Maruf", "Dinner", True),
        ("Maruf", "Lunch", True),
        ("Rabbi", "Dinner", False),
        ("Rabbi", "Lunch", False),
    ]


LUNCH = uuid.UUID("01a1fd00-0000-7000-8000-0000000003a1")
DINNER = uuid.UUID("01a1fd00-0000-7000-8000-0000000003a2")
NOV = 11


def day(number: int) -> date:
    """A day of November 2026."""
    return date(2026, NOV, number)


@pytest.mark.parametrize(
    ("meals", "runs"),
    [
        pytest.param(
            [(day(d), s, 0) for d in (27, 28, 29) for s in (LUNCH, DINNER)],
            [(day(27), day(29), False, [(LUNCH, 0), (DINNER, 0)])],
            id="three days, one run",
        ),
        pytest.param(
            [(day(27), LUNCH, 0), (day(29), LUNCH, 0)],
            [
                (day(27), day(27), False, [(LUNCH, 0)]),
                (day(29), day(29), False, [(LUNCH, 0)]),
            ],
            id="a gap, two runs",
        ),
        pytest.param(
            [(day(27), LUNCH, 2), (day(28), LUNCH, 1)],
            [
                (day(27), day(27), True, [(LUNCH, 2)]),
                (day(28), day(28), True, [(LUNCH, 1)]),
            ],
            id="another count, two runs",
        ),
        pytest.param(
            [
                (day(d), s, 1 if s == LUNCH else 0)
                for d in (27, 28)
                for s in (LUNCH, DINNER)
            ],
            [
                (day(27), day(28), True, [(LUNCH, 1)]),
                (day(27), day(28), False, [(DINNER, 0)]),
            ],
            id="eating and not eating, eating first",
        ),
    ],
)
def test_runs_join_consecutive_days_with_the_same_answer(
    meals: list[tuple[date, uuid.UUID, int]],
    runs: list[tuple[date, date, bool, list[tuple[uuid.UUID, int]]]],
) -> None:
    """
    GIVEN a member's answered meals, by date and in the order of the day
    WHEN  they are grouped into runs
    THEN  consecutive days with the same answer, sessions and counts are one
          run; a gap, another count or the other answer starts another
    """
    found = eating.runs_of(
        uuid.uuid7(),
        ((served_on, session_id, Decimal(own)) for served_on, session_id, own in meals),
    )

    assert [
        (
            run.served_on,
            run.until,
            run.eating,
            [(each.meal_session_id, each.own) for each in run.sessions],
        )
        for run in found
    ] == runs


def answer(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    member: Membership,
    kind: str,
    served_on: date,
    own: int = 0,
    sure: bool = True,
) -> None:
    """``member``'s own meals in a session on a date, marked unless not
    ``sure``, set straight in the database (no checks)."""
    service.put_entry(
        session,
        member,
        member,
        flat.sessions[kind].id,
        served_on,
        own=Decimal(own),
        sure=sure,
        now=clock(),
    )


def test_planned_meals_are_mine_answered_from_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf said not eating lunch on 20, 21 and 22
          Nov, and set lunch 1 on 23 Nov without a mark; Rabbi said eating
          lunch on 22 Nov
    WHEN  Maruf's planned meals are read
    THEN  they are one run: not eating lunch on 21 and 22 Nov
    """
    for number in (20, 21, 22):
        answer(session, flat, clock, flat.maruf, "Lunch", day(number))
    answer(session, flat, clock, flat.maruf, "Lunch", day(23), own=1, sure=False)
    answer(session, flat, clock, flat.rabbi, "Lunch", day(22), own=1)

    planned = eating.planned_meals(session, flat.maruf, clock())

    lunch = flat.sessions["Lunch"].id
    assert [
        (
            run.served_on,
            run.until,
            run.eating,
            [(s.meal_session_id, s.own) for s in run.sessions],
        )
        for run in planned
    ] == [(day(21), day(22), False, [(lunch, 0)])]


def test_staff_get_every_members_planned_runs_with_their_member(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf said not eating lunch on 22 and 23 Nov,
          and Rabbi eating lunch on 22 Nov
    WHEN  Hijam (manager) reads the planned meals
    THEN  he gets both runs, each with its member and an id starting with
          the member's id
    """
    for number in (22, 23):
        answer(session, flat, clock, flat.maruf, "Lunch", day(number))
    answer(session, flat, clock, flat.rabbi, "Lunch", day(22), own=1)

    planned = eating.planned_meals(session, flat.hijam, clock())

    maruf, rabbi = flat.maruf.id, flat.rabbi.id
    assert sorted(
        (run.membership_id, run.id, run.served_on, run.until) for run in planned
    ) == sorted(
        [
            (maruf, f"{maruf}:2026-11-22:not-eating", day(22), day(23)),
            (rabbi, f"{rabbi}:2026-11-22:eating", day(22), day(22)),
        ]
    )


def test_staff_never_see_another_homes_plans(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Karim in "Old Fort", another home, said eating lunch on 22 Nov
    WHEN  Hijam (manager of "Our Flat") reads the planned meals
    THEN  the list is empty
    """
    lunch = old_fort_session(session, "Lunch")
    karim = session.exec(
        select(Membership).where(Membership.home_id == lunch.home_id)
    ).one()
    service.put_entry(
        session, karim, karim, lunch.id, day(22), own=Decimal(1), sure=True, now=clock()
    )

    planned = eating.planned_meals(session, flat.hijam, clock())

    assert planned == []


def test_planned_meals_leave_out_sessions_that_are_off(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf said not eating breakfast and lunch on
          22 Nov, and breakfast is off
    WHEN  his planned meals are read
    THEN  the run has lunch only
    """
    for kind in ("Breakfast", "Lunch"):
        answer(session, flat, clock, flat.maruf, kind, day(22))

    planned = eating.planned_meals(session, flat.maruf, clock())

    assert [[s.meal_session_id for s in run.sessions] for run in planned] == [
        [flat.sessions["Lunch"].id]
    ]


def test_planned_days_stop_at_the_end_of_this_month(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov Maruf has eating lunch on 30 Nov, and on 2 Dec (saved
          before plans stopped at this month)
    WHEN  his planned meals are read
    THEN  they are one run, 30 Nov only; the 2 Dec meal stays
    """
    for served_on in (day(30), date(2026, 12, 2)):
        answer(session, flat, clock, flat.maruf, "Lunch", served_on, own=1)

    planned = eating.planned_meals(session, flat.maruf, clock())

    assert [(run.served_on, run.until) for run in planned] == [(day(30), day(30))]
    assert session.exec(
        select(MealEntry).where(MealEntry.served_on == date(2026, 12, 2))
    ).one()


def test_manager_plans_for_chosen_members_as_their_own_plans(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov Maruf's own default lunch is 2; Rabbi has none
    WHEN  Hijam (manager) plans eating lunch on 22 Nov for Maruf and Rabbi
    THEN  Maruf's lunch is 2 and Rabbi's 1, both marked, each saved by Hijam
    """
    lunch = flat.sessions["Lunch"].id
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[MealDefaultIn(meal_session_id=lunch, own=Decimal(2))],
        ),
    )
    tomorrow = day(22)

    eating.plan_meals(
        session,
        flat.hijam,
        MealPlanIn(
            served_on=tomorrow,
            eating=True,
            sessions=[PlanSessionIn(meal_session_id=lunch)],
            membership_ids=[flat.maruf.id, flat.rabbi.id],
        ),
        clock(),
    )

    saved = [
        service.entry_of(session, member.id, lunch, tomorrow)
        for member in (flat.maruf, flat.rabbi)
    ]
    assert [(each.own, each.sure_at is not None) for each in saved if each] == [
        (Decimal(2), True),
        (Decimal(1), True),
    ]
    editors = session.exec(
        select(ChangeLog.changed_by).where(
            col(ChangeLog.entity_id).in_([each.id for each in saved if each])
        )
    ).all()
    assert editors == [flat.hijam.id, flat.hijam.id]


def plan_for(
    flat: Flat, members: list[Membership], *kinds: str, **changes: Any
) -> MealPlanIn:
    """A plan for ``members``: eating today in the sessions named, with changes."""
    return MealPlanIn(
        served_on=TODAY,
        eating=True,
        sessions=[PlanSessionIn(meal_session_id=flat.sessions[k].id) for k in kinds],
        membership_ids=[member.id for member in members],
    ).model_copy(update=changes)


def test_the_closing_time_never_stops_the_owner_and_managers_plans(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 12:30 on 21 Nov; lunch closed at 12:00
    WHEN  Hijam (manager) plans Maruf eating lunch today
    THEN  it is saved, with nothing skipped
    """
    clock.now = datetime(2026, 11, 21, 6, 30, tzinfo=UTC)

    planned = eating.plan_meals(
        session, flat.hijam, plan_for(flat, [flat.maruf], "Lunch"), clock()
    )

    assert (planned.saved, planned.skipped) == (1, [])


def test_a_plan_skips_a_confirmed_session_for_everyone(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Hijam (manager) confirmed today's lunch
    WHEN  Hijam plans eating lunch today for himself and Maruf
    THEN  nothing is saved; both are skipped as confirmed, each with its
          member
    """
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())
    lunch = flat.sessions["Lunch"].id

    planned = eating.plan_meals(
        session, flat.hijam, plan_for(flat, [flat.hijam, flat.maruf], "Lunch"), clock()
    )

    assert (planned.saved, planned.skipped) == (
        0,
        [
            SkippedOut(
                membership_id=member.id,
                meal_session_id=lunch,
                served_on=TODAY,
                reason=SkipReason.CONFIRMED,
            )
            for member in (flat.hijam, flat.maruf)
        ],
    )


def test_a_plan_for_others_skips_days_the_member_doesnt_live_there(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov Maruf's stay ends on 22 Nov (he no longer lives there)
    WHEN  Hijam (manager) plans lunch on 21 and 22 Nov for Maruf
    THEN  21 Nov is saved; 22 Nov is skipped as not living there, with Maruf
    """
    stay_of_maruf = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).one()
    stay_of_maruf.ends_on = day(22)
    session.flush()

    planned = eating.plan_meals(
        session,
        flat.hijam,
        plan_for(flat, [flat.maruf], "Lunch", until=day(22)),
        clock(),
    )

    assert (planned.saved, planned.skipped) == (
        1,
        [
            SkippedOut(
                membership_id=flat.maruf.id,
                meal_session_id=flat.sessions["Lunch"].id,
                served_on=day(22),
                reason=SkipReason.OUTSIDE_STAY,
            )
        ],
    )


def test_a_plan_for_others_answers_each_changed_members_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov nobody set dinner
    WHEN  Hijam (manager) plans Maruf and Rabbi eating dinner today
    THEN  today has each of them with dinner 1 and a total of 1, in the
          order sent, and dinner's Cook for 2 once, as the day's
    """
    dinner = flat.sessions["Dinner"].id

    planned = eating.plan_meals(
        session, flat.hijam, plan_for(flat, [flat.maruf, flat.rabbi], "Dinner"), clock()
    )

    assert planned.today is not None
    assert [
        (
            each.membership_id,
            [(meal.meal_session_id, meal.own) for meal in each.meals],
            each.member_total,
        )
        for each in planned.today.members
    ] == [
        (flat.maruf.id, [(dinner, Decimal(1))], Decimal(1)),
        (flat.rabbi.id, [(dinner, Decimal(1))], Decimal(1)),
    ]
    assert [(each.id, each.cook_for) for each in planned.today.sessions] == [
        (dinner, Decimal(2))
    ]
    assert planned.today.cook_for_total == Decimal(2)


def lunch_cells(
    change: MonthChangeOut | None, flat: Flat
) -> list[tuple[date, Decimal, bool, bool]]:
    """Maruf's lunch cells in a grid change: date, own, marked, default."""
    assert change is not None
    lunch = flat.sessions["Lunch"].id
    return sorted(
        (c.served_on, c.own, c.sure, c.is_default)
        for c in change.cells
        if c.membership_id == flat.maruf.id and c.meal_session_id == lunch
    )


def lunch_totals(
    change: MonthChangeOut | None, flat: Flat
) -> tuple[dict[date, Decimal], Decimal, Decimal]:
    """A grid change's day totals, Maruf's lunch column and the month's total."""
    assert change is not None
    lunch = flat.sessions["Lunch"].id
    [column] = [
        c.total
        for c in change.column_totals
        if c.membership_id == flat.maruf.id and c.meal_session_id == lunch
    ]
    return {d.served_on: d.total for d in change.day_totals}, column, change.total


def test_a_plans_answer_gives_the_grid_cells_it_changed_with_totals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1 for its 3 members; it's 10:00 on
          21 Nov
    WHEN  Maruf says he is not eating lunch on 21 and 22 Nov
    THEN  the answer's `month` is November: both cells 0, marked; 21 Nov
          total 2, 22 Nov 0; his lunch column 20; the month 62
    """
    lunch = flat.sessions["Lunch"].id
    defaults.save_home_defaults(
        session, flat.hijam, [MealDefaultIn(meal_session_id=lunch, own=Decimal(1))]
    )

    planned = eating.plan_meals(
        session,
        flat.maruf,
        plan(flat, "Lunch", eating=False).model_copy(update={"until": TOMORROW}),
        clock(),
    )

    assert planned.month is not None
    assert planned.month.month == date(2026, 11, 1)
    assert lunch_cells(planned.month, flat) == [
        (TODAY, 0, True, False),
        (TOMORROW, 0, True, False),
    ]
    assert lunch_totals(planned.month, flat) == ({TODAY: 2, TOMORROW: 0}, 20, 62)


def test_an_undos_answer_gives_each_cell_as_it_now_counts(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1 for its 3 members; at 10:00 on
          21 Nov Maruf said he is not eating lunch on 21 and 22 Nov
    WHEN  he undoes both
    THEN  the answer's 21 Nov cell is 1, a default, and 22 Nov's 0, not a
          default; 21 Nov total 3, 22 Nov 0; his lunch column 21; the
          month 63
    """
    lunch = flat.sessions["Lunch"].id
    defaults.save_home_defaults(
        session, flat.hijam, [MealDefaultIn(meal_session_id=lunch, own=Decimal(1))]
    )
    eating.plan_meals(
        session,
        flat.maruf,
        plan(flat, "Lunch", eating=False).model_copy(update={"until": TOMORROW}),
        clock(),
    )

    undone = eating.undo_meals(
        session,
        flat.maruf,
        MealUndoIn(served_on=TODAY, until=TOMORROW, meal_session_ids=[lunch]),
        clock(),
    )

    assert lunch_cells(undone.month, flat) == [
        (TODAY, 1, False, True),
        (TOMORROW, 0, False, False),
    ]
    assert lunch_totals(undone.month, flat) == ({TODAY: 3, TOMORROW: 0}, 21, 63)


def test_a_plan_that_saves_nothing_answers_no_grid_change(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam (manager) confirmed lunch today
    WHEN  Maruf says he is not eating lunch today
    THEN  it is skipped, and the answer has no grid change
    """
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    planned = eating.plan_meals(
        session, flat.maruf, plan(flat, "Lunch", eating=False), clock()
    )

    assert (planned.saved, planned.month) == (0, None)


def test_manager_undoes_a_members_meals_with_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf said he is not eating lunch on 22 Nov
    WHEN  Hijam (manager) undoes it for Maruf
    THEN  1 is undone, Maruf's lunch that day has no entry, and the history's
          delete is by Hijam
    """
    lunch = flat.sessions["Lunch"].id
    later = TODAY + timedelta(days=1)
    eating.plan_meals(
        session,
        flat.maruf,
        plan(flat, "Lunch", eating=False).model_copy(update={"served_on": later}),
        clock(),
    )

    undone = eating.undo_meals(
        session,
        flat.hijam,
        MealUndoIn(
            served_on=later, meal_session_ids=[lunch], membership_ids=[flat.maruf.id]
        ),
        clock(),
    )

    assert undone.saved == 1
    assert service.entry_of(session, flat.maruf.id, lunch, later) is None
    deleted = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEAL_ENTRY,
            ChangeLog.action == ChangeAction.DELETE,
        )
    ).one()
    assert deleted.changed_by == flat.hijam.id


@pytest.mark.parametrize("undo", [False, True], ids=["plan", "undo"])
def test_plan_days_and_undo_skip_away_days_with_away(
    session: Session, flat: Flat, clock: MovableClock, undo: bool
) -> None:
    """
    GIVEN Maruf is away 22-23 Nov; it is 10:00 on 21 Nov
    WHEN  he plans lunch, or undoes lunch, from today to 24 Nov
    THEN  22 and 23 Nov are skipped as away; 21 and 24 Nov change
    """
    away_row(session, flat.maruf, "2026-11-22", "2026-11-23")
    lunch = flat.sessions["Lunch"].id
    last = date(2026, 11, 24)

    answer = (
        eating.undo_meals(
            session,
            flat.maruf,
            MealUndoIn(served_on=TODAY, until=last, meal_session_ids=[lunch]),
            clock(),
        )
        if undo
        else eating.plan_meals(
            session,
            flat.maruf,
            plan(flat, "Lunch").model_copy(update={"until": last}),
            clock(),
        )
    )

    assert answer.saved == 2
    assert answer.skipped == [
        SkippedOut(
            membership_id=flat.maruf.id,
            meal_session_id=lunch,
            served_on=date(2026, 11, day),
            reason=SkipReason.AWAY,
        )
        for day in (22, 23)
    ]


@pytest.mark.parametrize(
    ("undo", "planned_until"),
    [(False, date(2026, 11, 26)), (True, None)],
    ids=["a plan", "an undo"],
)
def test_a_plan_and_an_undo_answer_my_planned_until(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    undo: bool,
    planned_until: date | None,
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Rabbi plans eating at lunch on 26 Nov
    WHEN  the plan answers, or he then undoes it
    THEN  the answer's last planned day is 26 Nov, or there is none
    """
    lunch = flat.sessions["Lunch"].id
    answered = eating.plan_meals(
        session,
        flat.rabbi,
        MealPlanIn(
            served_on=date(2026, 11, 26),
            eating=True,
            sessions=[PlanSessionIn(meal_session_id=lunch)],
        ),
        clock(),
    )
    if undo:
        answered = eating.undo_meals(
            session,
            flat.rabbi,
            MealUndoIn(served_on=date(2026, 11, 26), meal_session_ids=[lunch]),
            clock(),
        )

    assert answered.my_planned_until == planned_until
