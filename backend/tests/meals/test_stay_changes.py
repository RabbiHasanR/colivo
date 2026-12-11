"""A corrected stay and the member's meals (Phase 3b, B10 and B11)."""

from datetime import date
from decimal import Decimal

import pytest
from redis import Redis
from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.modules.accounts import service as accounts_service
from app.modules.accounts import stays
from app.modules.accounts.models import MembershipPeriod, MembershipStatus
from app.modules.accounts.schemas import (
    DeactivateIn,
    MemberUpdateIn,
    StayChangeIn,
    StayMealIn,
    StayMealsIn,
)
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.meals import service
from app.modules.meals.models import MealChangeRequest, MealEntry, RequestStatus
from app.modules.meals.schemas import ConfirmIn
from tests.conftest import FakeNotifier, MovableClock
from tests.meals.conftest import TODAY, Flat

NOVEMBER = date(2026, 11, 1)


def maruf_left_on(session: Session, flat: Flat, day: date) -> MembershipPeriod:
    """Maruf left "Our Flat" on ``day`` and came back the next day.

    Returns:
        His second stay, from the day after ``day``.
    """
    [stay] = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).all()
    stay.ends_on = day
    back = MembershipPeriod(
        home_id=flat.home_id,
        membership_id=flat.maruf.id,
        starts_on=date(day.year, day.month, day.day + 1),
    )
    session.add(back)
    session.flush()
    return back


def his_meals(session: Session, flat: Flat) -> set[tuple[date, str, Decimal, Decimal]]:
    """Maruf's meal entries: day, session, own and guests."""
    names = {each.id: name for name, each in flat.sessions.items()}
    return {
        (each.served_on, names[each.meal_session_id], each.own, each.guests)
        for each in session.exec(
            select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
        )
    }


def test_days_added_to_a_stay_get_the_meals_given(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat": Maruf left on 12 Nov 2026 and came back on 13 Nov; the
          owner confirmed lunch of 12 Nov
    WHEN  the owner moves his second stay to start on 12 Nov, saying he ate
          1 lunch with half a guest meal that day
    THEN  12 Nov has that lunch, kept in history, and a dinner of 0; 1.5
          meals are written, and he is billed the 1.5 of the confirmed lunch
    """
    back = maruf_left_on(session, flat, date(2026, 11, 12))
    lunch = flat.sessions["Lunch"].id
    service.confirm_days(
        session,
        flat.rabbi,
        ConfirmIn(served_on=date(2026, 11, 12), meal_session_ids=[lunch]),
        clock(),
    )
    ate = StayMealIn(
        served_on=date(2026, 11, 12),
        meal_session_id=lunch,
        own=Decimal(1),
        guests=Decimal("0.5"),
    )
    change = StayChangeIn(starts_on=date(2026, 11, 12), meals=[ate])

    answer = stays.change_stay(
        session, flat.rabbi, flat.maruf.id, back.id, change, clock()
    )

    assert answer.meals_written == Decimal("1.5")
    assert his_meals(session, flat) == {
        (date(2026, 11, 12), "Lunch", 1, Decimal("0.5")),
        (date(2026, 11, 12), "Dinner", 0, 0),
    }
    [entry] = session.exec(
        select(MealEntry).where(
            MealEntry.membership_id == flat.maruf.id,
            MealEntry.meal_session_id == lunch,
        )
    ).all()
    logged = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEAL_ENTRY,
            ChangeLog.entity_id == entry.id,
        )
    ).one()
    assert logged.action == ChangeAction.CREATE
    billed = service.billable_meals(session, flat.home_id, NOVEMBER)
    assert billed[flat.maruf.id] == Decimal("1.5")


def test_days_removed_from_a_stay_lose_their_meals_and_pending_requests(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has lived in "Our Flat" since 1 Nov 2026, with a lunch on
          1 and 2 Nov (both confirmed) and a pending request for dinner on
          2 Nov
    WHEN  the owner moves his stay to start on 3 Nov
    THEN  2 meals are removed, each kept in history; the request is declined
          by the owner; he is billed nothing
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    for day in (date(2026, 11, 1), date(2026, 11, 2)):
        session.add(
            MealEntry(
                home_id=flat.home_id,
                membership_id=flat.maruf.id,
                meal_session_id=lunch,
                served_on=day,
                own=Decimal(1),
            )
        )
    request = MealChangeRequest(
        home_id=flat.home_id,
        membership_id=flat.maruf.id,
        meal_session_id=dinner,
        served_on=date(2026, 11, 2),
        own=Decimal(1),
        guests=Decimal(0),
        requested_at=clock(),
    )
    session.add(request)
    session.flush()
    service.confirm_days(
        session,
        flat.rabbi,
        ConfirmIn(
            served_on=date(2026, 11, 1),
            until=date(2026, 11, 2),
            meal_session_ids=[lunch],
        ),
        clock(),
    )
    [stay] = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).all()
    change = StayChangeIn(starts_on=date(2026, 11, 3))

    answer = stays.change_stay(
        session, flat.rabbi, flat.maruf.id, stay.id, change, clock()
    )

    assert answer.meals_removed == 2
    left = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert left == []
    deleted = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEAL_ENTRY,
            ChangeLog.action == ChangeAction.DELETE,
        )
    ).all()
    assert len(deleted) == 2
    session.refresh(request)
    assert (request.status, request.decided_by) == (
        RequestStatus.DECLINED,
        flat.rabbi.id,
    )
    billable = service.billable_meals(session, flat.home_id, NOVEMBER)
    assert billable.get(flat.maruf.id, 0) == 0


def test_a_later_join_date_on_the_edit_form_removes_the_meals_before_it(
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    flat: Flat,
    clock: MovableClock,
) -> None:
    """
    GIVEN Maruf has lived in "Our Flat" since 1 Nov 2026, with a lunch on
          1 Nov
    WHEN  the owner sets his join date to 2 Nov on the Edit form
    THEN  his lunch on 1 Nov is removed, as a stay change would remove it
    """
    session.add(
        MealEntry(
            home_id=flat.home_id,
            membership_id=flat.maruf.id,
            meal_session_id=flat.sessions["Lunch"].id,
            served_on=date(2026, 11, 1),
            own=Decimal(1),
        )
    )
    session.flush()
    later = MemberUpdateIn(joined_on=date(2026, 11, 2))

    accounts_service.update_member(
        session, redis_client, notifier, flat.rabbi, flat.maruf.id, later, clock()
    )

    left = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert left == []


def test_undoing_a_leaving_writes_the_meals_given_for_the_days_between(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf left "Our Flat" on 12 Nov 2026 by mistake and came back on
          13 Nov; Lunch and Dinner are on
    WHEN  the owner undoes the leaving, saying he ate 1 lunch with 1 guest
          on 12 Nov
    THEN  12 Nov has that lunch and a dinner of 0, each kept in history; 2
          meals are written; his days back from 13 Nov get nothing
    """
    maruf_left_on(session, flat, date(2026, 11, 12))
    first = session.exec(
        select(MembershipPeriod).where(
            MembershipPeriod.membership_id == flat.maruf.id,
            MembershipPeriod.starts_on == NOVEMBER,
        )
    ).one()
    ate = StayMealIn(
        served_on=date(2026, 11, 12),
        meal_session_id=flat.sessions["Lunch"].id,
        own=Decimal(1),
        guests=Decimal(1),
    )

    answer = stays.undo_leaving(
        session, flat.rabbi, flat.maruf.id, first.id, StayMealsIn(meals=[ate]), clock()
    )

    assert answer.meals_written == 2
    assert his_meals(session, flat) == {
        (date(2026, 11, 12), "Lunch", 1, 1),
        (date(2026, 11, 12), "Dinner", 0, 0),
    }
    logged = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
    ).all()
    assert [row.action for row in logged] == [ChangeAction.CREATE] * 2


def test_undoing_the_last_leaving_writes_the_meals_given_before_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf left "Our Flat" on 19 Nov 2026 by mistake and is inactive;
          today is 21 Nov
    WHEN  the owner undoes his leaving, saying he ate half a lunch on 20 Nov
    THEN  19 and 20 Nov each get a lunch and a dinner, 0 but that half
          lunch; today gets none, so his usual meals count; half a meal is
          written
    """
    [stay] = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).all()
    stay.ends_on = date(2026, 11, 19)
    flat.maruf.status = MembershipStatus.INACTIVE
    session.flush()
    ate = StayMealIn(
        served_on=date(2026, 11, 20),
        meal_session_id=flat.sessions["Lunch"].id,
        own=Decimal("0.5"),
    )

    answer = stays.undo_leaving(
        session, flat.rabbi, flat.maruf.id, stay.id, StayMealsIn(meals=[ate]), clock()
    )

    assert answer.meals_written == Decimal("0.5")
    assert his_meals(session, flat) == {
        (day, name, Decimal("0.5") if (day.day, name) == (20, "Lunch") else 0, 0)
        for day in (date(2026, 11, 19), date(2026, 11, 20))
        for name in ("Lunch", "Dinner")
    }


def test_undoing_one_of_several_leavings_joins_only_the_stays_around_it(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in "Our Flat" 1 to 4 Nov 2026, 8 to 11 Nov, 15 to 17
          Nov and since 20 Nov, away in between
    WHEN  the owner undoes the leaving of his second stay (away 12 to 14 Nov),
          saying he ate 1 lunch on 13 Nov
    THEN  only the second and third stays join, into 8 to 17 Nov; the other
          times away stay; only 12 to 14 Nov get meals; 1 meal is written
    """
    [first] = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).all()
    first.ends_on = date(2026, 11, 5)
    second, third, fourth = (
        MembershipPeriod(
            home_id=flat.home_id,
            membership_id=flat.maruf.id,
            starts_on=starts_on,
            ends_on=ends_on,
        )
        for starts_on, ends_on in (
            (date(2026, 11, 8), date(2026, 11, 12)),
            (date(2026, 11, 15), date(2026, 11, 18)),
            (date(2026, 11, 20), None),
        )
    )
    session.add_all([second, third, fourth])
    session.flush()
    ate = StayMealIn(
        served_on=date(2026, 11, 13),
        meal_session_id=flat.sessions["Lunch"].id,
        own=Decimal(1),
    )

    answer = stays.undo_leaving(
        session, flat.rabbi, flat.maruf.id, second.id, StayMealsIn(meals=[ate]), clock()
    )

    assert [(each.starts_on, each.ends_on) for each in answer.stays] == [
        (date(2026, 11, 20), None),
        (date(2026, 11, 8), date(2026, 11, 18)),
        (date(2026, 11, 1), date(2026, 11, 5)),
    ]
    assert answer.meals_written == 1
    assert his_meals(session, flat) == {
        (date(2026, 11, day), name, 1 if (day, name) == (13, "Lunch") else 0, 0)
        for day in (12, 13, 14)
        for name in ("Lunch", "Dinner")
    }


@pytest.mark.parametrize(
    ("day", "session_name"),
    [
        pytest.param(date(2026, 11, 22), "Lunch", id="after today"),
        pytest.param(date(2026, 11, 12), "Breakfast", id="a session that is off"),
        pytest.param(TODAY, "Lunch", id="today"),
    ],
)
def test_meals_outside_the_days_that_come_back_are_refused(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    day: date,
    session_name: str,
) -> None:
    """
    GIVEN Maruf left "Our Flat" on 12 Nov 2026 by mistake and hasn't come
          back; today is 21 Nov; Breakfast is off
    WHEN  the owner undoes the leaving with a meal on 22 Nov, a breakfast
          on 12 Nov, or a lunch today
    THEN  it is refused with 400 and why, and no meal is written
    """
    [first] = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).all()
    first.ends_on = date(2026, 11, 12)
    flat.maruf.status = MembershipStatus.INACTIVE
    session.flush()
    ate = StayMealIn(
        served_on=day,
        meal_session_id=flat.sessions[session_name].id,
        own=Decimal(1),
    )

    with pytest.raises(HTTPException) as refused:
        stays.undo_leaving(
            session,
            flat.rabbi,
            flat.maruf.id,
            first.id,
            StayMealsIn(meals=[ate]),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Meals can only be set on the days that come back, before today, in"
        " sessions that are on.",
    )
    assert his_meals(session, flat) == set()


def test_deactivating_from_a_past_day_removes_meals_and_requests_from_that_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has lived in "Our Flat" since 1 Nov 2026; today is 21 Nov;
          he has a lunch on 18, 19 and 22 Nov and a pending request for
          dinner on 20 Nov
    WHEN  the owner deactivates him from 19 Nov
    THEN  his lunches of 19 and 22 Nov are removed, each kept in history,
          and the request is declined; his lunch of 18 Nov stays
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    for day in (18, 19, 22):
        session.add(
            MealEntry(
                home_id=flat.home_id,
                membership_id=flat.maruf.id,
                meal_session_id=lunch,
                served_on=date(2026, 11, day),
                own=Decimal(1),
            )
        )
    request = MealChangeRequest(
        home_id=flat.home_id,
        membership_id=flat.maruf.id,
        meal_session_id=dinner,
        served_on=date(2026, 11, 20),
        own=Decimal(1),
        guests=Decimal(0),
        requested_at=clock(),
    )
    session.add(request)
    session.flush()

    accounts_service.deactivate(
        session, flat.rabbi, flat.maruf.id, DeactivateIn(on=date(2026, 11, 19)), clock()
    )

    assert his_meals(session, flat) == {(date(2026, 11, 18), "Lunch", 1, 0)}
    deleted = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEAL_ENTRY,
            ChangeLog.action == ChangeAction.DELETE,
        )
    ).all()
    assert len(deleted) == 2
    session.refresh(request)
    assert request.status == RequestStatus.DECLINED
