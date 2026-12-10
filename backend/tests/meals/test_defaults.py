from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlmodel import Session, col, select

from app.modules.accounts.models import Membership
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.meals import defaults, requests, service
from app.modules.meals.models import MealEntry
from app.modules.meals.schemas import (
    HomeGuestsIn,
    HomeGuestsSessionIn,
    MealDayKeyIn,
    MealDefaultIn,
    MyDefaultsIn,
    TodaysMealsOut,
)
from tests.conftest import MovableClock, new_member
from tests.meals.conftest import TODAY, Flat
from tests.meals.test_service import ask, confirm, meals


def default_of(flat: Flat, kind: str, own: str) -> MealDefaultIn:
    """A default of ``own`` meals in one session."""
    return MealDefaultIn(meal_session_id=flat.sessions[kind].id, own=Decimal(own))


def meal_of(
    today: TodaysMealsOut, member: Membership, at: int = 0
) -> tuple[Decimal, bool]:
    """A member's own meals and whether they are a default, in today's ``at``-th
    session (lunch is the first while breakfast is off)."""
    row = next(each for each in today.members if each.membership_id == member.id)
    return row.meals[at].own, row.meals[at].is_default


def test_my_default_counts_where_i_set_nothing(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's own default lunch is 1, and he has set nothing for today
    WHEN  today's meals are read
    THEN  Maruf has lunch 1, marked default; his total and lunch's Cook for
          are 1
    """
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", "1")],
        ),
    )

    today = service.todays_meals(session, flat.maruf, clock())

    assert meal_of(today, flat.maruf) == (Decimal(1), True)
    maruf = next(e for e in today.members if e.membership_id == flat.maruf.id)
    assert maruf.total == 1
    assert today.sessions[0].cook_for == 1


def test_a_count_set_for_a_date_replaces_the_default(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's own default lunch is 1
    WHEN  he sets his lunch today (21 Nov) to 0
    THEN  today his lunch is 0, not a default; tomorrow it is 1, a default
    """
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", "1")],
        ),
    )

    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, own="0"), clock()
    )

    today = service.todays_meals(session, flat.maruf, clock())
    clock.advance(timedelta(days=1))
    tomorrow = service.todays_meals(session, flat.maruf, clock())
    assert meal_of(today, flat.maruf) == (Decimal(0), False)
    assert meal_of(tomorrow, flat.maruf) == (Decimal(1), True)


def test_the_grid_shows_defaults_and_counts_them(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lives in "Our Flat" from 1 Nov; his own default lunch is 1
    WHEN  November's grid is read
    THEN  he has lunch 1, a default, on each day up to today (21 Nov);
          21 Nov's total is 1, his lunch column's 21, and the month's 21
    """
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", "1")],
        ),
    )

    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())

    lunch = flat.sessions["Lunch"].id
    assert {
        (e.membership_id, e.meal_session_id, e.own, e.is_default) for e in grid.entries
    } == {(flat.maruf.id, lunch, Decimal(1), True)}
    assert len(grid.entries) == 21
    assert next(d.total for d in grid.day_totals if d.served_on == TODAY) == 1
    assert (
        next(
            c.total
            for c in grid.column_totals
            if c.membership_id == flat.maruf.id and c.meal_session_id == lunch
        )
        == 21
    )
    assert grid.total == 21


def test_the_grid_counts_no_default_on_a_later_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1 for its 3 members; it's 21 Nov
    WHEN  November's grid is read
    THEN  no cell after 21 Nov has a meal; 22 Nov's day total is 0; Maruf's
          lunch column is 21 and the month's total 63 (1-21 Nov only)
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])

    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())

    lunch = flat.sessions["Lunch"].id
    assert max(e.served_on for e in grid.entries) == TODAY
    assert all(
        d.total == 0 for d in grid.day_totals if d.served_on == TODAY + timedelta(1)
    )
    assert (
        next(
            c.total
            for c in grid.column_totals
            if c.membership_id == flat.maruf.id and c.meal_session_id == lunch
        )
        == 21
    )
    assert grid.total == 63


def test_a_later_days_default_counts_once_it_is_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1 for its 3 members; on 21 Nov 22 Nov
          has no meal
    WHEN  November's grid is read on 22 Nov
    THEN  Maruf's 22 Nov lunch is 1, a default, and 22 Nov's day total 3
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])
    clock.advance(timedelta(days=1))

    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())

    tomorrow = TODAY + timedelta(days=1)
    assert [
        (e.own, e.is_default)
        for e in grid.entries
        if e.membership_id == flat.maruf.id and e.served_on == tomorrow
    ] == [(Decimal(1), True)]
    assert next(d.total for d in grid.day_totals if d.served_on == tomorrow) == 3


def test_a_saves_answer_counts_defaults_in_its_totals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's own default lunch is 1, every day of November
    WHEN  Rabbi sets his dinner today to 1
    THEN  the answer's day total and Cook for today are 2, and November's
          total is 22 (Maruf's 21 default lunches up to today and Rabbi's
          dinner)
    """
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", "1")],
        ),
    )

    saved = service.save_meal_entry(
        session,
        flat.rabbi,
        meals(flat, flat.rabbi, "Dinner"),
        clock(),
    )

    assert (saved.day_total, saved.cook_for_total, saved.month_total) == (2, 2, 22)


def test_a_later_days_save_counts_only_planned_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1 for its 3 members; it's 21 Nov
    WHEN  Hijam (manager) sets his dinner on 25 Nov to 1
    THEN  the answer's day total is 1 and November's total 64 (63 default
          lunches up to today and his dinner)
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])

    saved = service.save_meal_entry(
        session,
        flat.hijam,
        meals(flat, flat.hijam, "Dinner", served_on=date(2026, 11, 25)),
        clock(),
    )

    assert (saved.day_total, saved.month_total) == (1, 64)


def test_home_guests_answer_counts_defaults_in_cook_for(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's own default lunch is 1, and nobody set lunch today
    WHEN  Hijam (manager) sets 2 home guests for lunch today
    THEN  the answer's lunch Cook for, and today's, are 3
    """
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", "1")],
        ),
    )

    [saved] = service.save_home_guests(
        session,
        flat.hijam,
        HomeGuestsIn(
            served_on=TODAY,
            sessions=[
                HomeGuestsSessionIn(
                    meal_session_id=flat.sessions["Lunch"].id, home_guests=2
                )
            ],
        ),
        clock(),
    )

    assert (saved.cook_for, saved.cook_for_total) == (3, 3)


def test_home_guests_on_a_later_day_cook_for_counts_no_default(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1 for its 3 members; it's 21 Nov
    WHEN  Hijam (manager) sets 2 home guests for lunch on 25 Nov
    THEN  the answer's lunch Cook for, and the day's, are 2
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])

    [saved] = service.save_home_guests(
        session,
        flat.hijam,
        HomeGuestsIn(
            served_on=date(2026, 11, 25),
            sessions=[
                HomeGuestsSessionIn(
                    meal_session_id=flat.sessions["Lunch"].id, home_guests=2
                )
            ],
        ),
        clock(),
    )

    assert (saved.cook_for, saved.cook_for_total) == (2, 2)


def test_a_change_request_shows_the_default_it_changes(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's own default lunch is 1, and at 12:30 pm lunch has closed
    WHEN  he asks to change his lunch today to 2
    THEN  the request shows he had 1 and no guests
    """
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", "1")],
        ),
    )
    clock.advance(timedelta(hours=2, minutes=30))

    asked = requests.ask_change(
        session, flat.maruf, ask(flat, own="2", guests="0"), clock()
    )

    assert (asked.was_own, asked.was_guests) == (Decimal(1), Decimal(0))


def test_saving_my_defaults_replaces_my_whole_set(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's own defaults are lunch 1 and dinner 1
    WHEN  he saves his defaults with lunch 2 only
    THEN  today he has lunch 2, a default, and no dinner (no default left)
    """
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[
                default_of(flat, "Lunch", "1"),
                default_of(flat, "Dinner", "1"),
            ],
        ),
    )

    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", "2")],
        ),
    )

    today = service.todays_meals(session, flat.maruf, clock())
    assert meal_of(today, flat.maruf) == (Decimal(2), True)
    assert meal_of(today, flat.maruf, at=1) == (Decimal(0), False)


def test_manager_sets_the_homes_default_for_everyone(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi, Hijam and Maruf live in "Our Flat"; nobody set lunch today
    WHEN  Hijam (manager) sets the home's default lunch to 1
    THEN  each of them has lunch 1 today, a default
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])

    today = service.todays_meals(session, flat.maruf, clock())

    assert [meal_of(today, each) for each in (flat.rabbi, flat.hijam, flat.maruf)] == [
        (Decimal(1), True)
    ] * 3


@pytest.mark.parametrize("mine", ["2", "0"])
def test_my_own_default_beats_the_homes(
    session: Session, flat: Flat, clock: MovableClock, mine: str
) -> None:
    """
    GIVEN the home's default lunch is 1
    WHEN  Maruf sets his own default lunch to 2, or to 0
    THEN  today he has lunch 2, or 0; Rabbi and Hijam have 1
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])

    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Lunch", mine)],
        ),
    )

    today = service.todays_meals(session, flat.maruf, clock())
    assert [
        meal_of(today, each)[0] for each in (flat.rabbi, flat.hijam, flat.maruf)
    ] == [Decimal(1), Decimal(1), Decimal(mine)]


def test_turning_the_homes_default_off_leaves_only_mine(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch and dinner are 1
    WHEN  Maruf turns the home's default off, with his own default dinner 1
    THEN  today he has no lunch, and dinner 1, a default
    """
    defaults.save_home_defaults(
        session,
        flat.hijam,
        [
            default_of(flat, "Lunch", "1"),
            default_of(flat, "Dinner", "1"),
        ],
    )

    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=False,
            defaults=[default_of(flat, "Dinner", "1")],
        ),
    )

    today = service.todays_meals(session, flat.maruf, clock())
    assert meal_of(today, flat.maruf) == (Decimal(0), False)
    assert meal_of(today, flat.maruf, at=1) == (Decimal(1), True)


def test_a_default_counts_only_on_dates_the_member_lives_here(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Nadia moves into "Our Flat" on 15 Nov
    WHEN  the home's default lunch is 1
    THEN  November's grid has her default lunch from the 15th to today
          (21 Nov) only
    """
    nadia = new_member(
        session, flat.home_id, "Nadia", "+8801700000001", joined_on=date(2026, 11, 15)
    )

    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])

    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())
    days = sorted(e.served_on.day for e in grid.entries if e.membership_id == nadia.id)
    assert days == list(range(15, 22))


def test_a_default_counts_only_in_sessions_that_are_on(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast is off in "Our Flat"
    WHEN  the home's default breakfast is 1
    THEN  neither today's meals nor November's grid have any breakfast
    """
    breakfast = flat.sessions["Breakfast"].id

    defaults.save_home_defaults(
        session, flat.hijam, [default_of(flat, "Breakfast", "1")]
    )

    today = service.todays_meals(session, flat.maruf, clock())
    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())
    assert today.cook_for_total == 0
    assert [e for e in grid.entries if e.meal_session_id == breakfast] == []


def saved_lunches(
    session: Session, flat: Flat, served_on: date
) -> set[tuple[str, Decimal]]:
    """Who has a saved lunch on a date, and how many own meals."""
    rows = session.exec(
        select(MealEntry, Membership)
        .join(Membership, col(Membership.id) == MealEntry.membership_id)
        .where(
            MealEntry.meal_session_id == flat.sessions["Lunch"].id,
            MealEntry.served_on == served_on,
        )
    ).all()
    return {(member.name, entry.own) for entry, member in rows}


def test_confirming_writes_defaults_as_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1; Rabbi set 2 lunches today
    WHEN  Hijam (manager) confirms lunch today
    THEN  Hijam and Maruf each have 1 lunch saved, Rabbi keeps 2, billable
          meals are 4, and both writes are in the history, by Hijam
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, own="2"), clock()
    )

    confirmed = service.confirm_days(
        session, flat.hijam, confirm(flat, "Lunch"), clock()
    )

    assert saved_lunches(session, flat, TODAY) == {
        ("Rabbi Hasan", Decimal(2)),
        ("Hijam Shusil", Decimal(1)),
        ("Maruf", Decimal(1)),
    }
    assert confirmed.billable_meals == 4
    created = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEAL_ENTRY,
            ChangeLog.action == ChangeAction.CREATE,
            ChangeLog.changed_by == flat.hijam.id,
        )
    ).all()
    assert len(created) == 2


def test_confirming_answers_the_defaults_it_wrote(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1; Rabbi set 2 lunches today
    WHEN  Hijam (manager) confirms lunch today
    THEN  the answer lists Hijam's and Maruf's lunches today as written, and
          not Rabbi's, which was already set
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, own="2"), clock()
    )

    confirmed = service.confirm_days(
        session, flat.hijam, confirm(flat, "Lunch"), clock()
    )

    lunch = flat.sessions["Lunch"].id
    assert {
        (each.membership_id, each.meal_session_id, each.served_on)
        for each in confirmed.written
    } == {(flat.hijam.id, lunch, TODAY), (flat.maruf.id, lunch, TODAY)}


def test_changing_a_default_later_never_moves_a_confirmed_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch was 1 when Hijam confirmed lunch today
    WHEN  he changes the home's default lunch to 2, and the grid is read the
          next day
    THEN  21 Nov each still has 1 lunch and billable meals stay 3; 22 Nov
          each has 2
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "2")])
    clock.advance(timedelta(days=1))

    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())
    lunches = {
        (e.served_on, e.own)
        for e in grid.entries
        if e.served_on in (TODAY, TODAY + timedelta(days=1))
    }
    assert lunches == {(TODAY, Decimal(1)), (TODAY + timedelta(days=1), Decimal(2))}
    assert grid.billable_meals == 3


def test_undoing_a_confirmation_keeps_the_written_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1, and Hijam confirmed lunch today
    WHEN  he undoes the confirmation before lunch closes
    THEN  Rabbi, Hijam and Maruf each still have 1 lunch saved today
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    service.undo_confirm(
        session,
        flat.hijam,
        MealDayKeyIn(meal_session_id=flat.sessions["Lunch"].id, served_on=TODAY),
        clock(),
    )

    assert saved_lunches(session, flat, TODAY) == {
        ("Rabbi Hasan", Decimal(1)),
        ("Hijam Shusil", Decimal(1)),
        ("Maruf", Decimal(1)),
    }


def test_a_default_doesnt_count_on_a_day_confirmed_before_it_was_set(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam confirmed lunch on 20 Nov, when nobody had a lunch or a default
    WHEN  he sets the home's default lunch to 1
    THEN  November's grid has no lunch on 20 Nov, and 1 each on 21 Nov
    """
    yesterday = TODAY - timedelta(days=1)
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", served_on=yesterday),
        clock(),
    )

    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])

    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())
    assert [e for e in grid.entries if e.served_on == yesterday] == []
    assert len([e for e in grid.entries if e.served_on == TODAY]) == 3


def default_history(session: Session) -> list[tuple[str, object, object]]:
    """Every change to default meals, oldest first: action, old and new values."""
    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_DEFAULT)
        .order_by(col(ChangeLog.id))
    ).all()
    return [(row.action, row.old_values, row.new_values) for row in rows]


def test_every_default_change_is_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN no defaults
    WHEN  Hijam sets the home's default lunch to 1, then to 2, and Maruf sets
          his own default dinner to 1, then saves his defaults without it
    THEN  the history has each: created, changed, created, deleted
    """
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "1")])
    defaults.save_home_defaults(session, flat.hijam, [default_of(flat, "Lunch", "2")])
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[default_of(flat, "Dinner", "1")],
        ),
    )

    defaults.save_my_defaults(
        session, flat.maruf, MyDefaultsIn(uses_home_default=True, defaults=[])
    )

    assert default_history(session) == [
        (ChangeAction.CREATE, None, {"own": "1.0"}),
        (ChangeAction.UPDATE, {"own": "1.0"}, {"own": "2.0"}),
        (ChangeAction.CREATE, None, {"own": "1.0"}),
        (ChangeAction.DELETE, {"own": "1.0"}, None),
    ]


def test_turning_the_homes_default_off_is_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf uses the home's default meals
    WHEN  he turns them off
    THEN  the history has his membership changed from using them to not, by him
    """
    defaults.save_my_defaults(
        session, flat.maruf, MyDefaultsIn(uses_home_default=False, defaults=[])
    )

    rows = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEMBERSHIP,
            ChangeLog.entity_id == flat.maruf.id,
        )
    ).all()
    assert [(r.action, r.changed_by, r.old_values, r.new_values) for r in rows] == [
        (
            ChangeAction.UPDATE,
            flat.maruf.id,
            {"uses_home_meal_default": True},
            {"uses_home_meal_default": False},
        )
    ]


def test_saving_unchanged_defaults_records_nothing(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch is 1; Maruf's own default dinner is 1 and he
          uses the home's
    WHEN  both are saved again as they are
    THEN  the history gains nothing
    """
    home = [default_of(flat, "Lunch", "1")]
    mine = MyDefaultsIn(
        uses_home_default=True,
        defaults=[default_of(flat, "Dinner", "1")],
    )
    defaults.save_home_defaults(session, flat.hijam, home)
    defaults.save_my_defaults(session, flat.maruf, mine)
    before = len(session.exec(select(ChangeLog)).all())

    defaults.save_home_defaults(session, flat.hijam, home)
    defaults.save_my_defaults(session, flat.maruf, mine)

    assert len(session.exec(select(ChangeLog)).all()) == before
