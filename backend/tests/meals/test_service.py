import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from redis import Redis
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, MembershipPeriod
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes.dates import months_offered
from app.modules.ledger import service as ledger
from app.modules.ledger.schemas import HandoverIn
from app.modules.meals import defaults, requests, service
from app.modules.meals.models import (
    AbsenceStatus,
    MealChangeRequest,
    MealDefault,
    MealEntry,
    MealSession,
    MealSessionDay,
    MealSessionWeight,
    RequestStatus,
)
from app.modules.meals.schemas import (
    ChangeRequestIn,
    ConfirmIn,
    HomeGuestsIn,
    HomeGuestsSessionIn,
    MealDayKeyIn,
    MealEntryIn,
    MealSessionIn,
    NewMealSessionIn,
)
from tests.accounts.test_service import sign_up_with_new_code
from tests.conftest import MovableClock, new_member
from tests.ledger.test_service import a_receipt, a_return, groceries, holding
from tests.meals.conftest import TODAY, Flat, Funds
from tests.meals.test_api import away_row, old_fort_request

DHAKA = ZoneInfo("Asia/Dhaka")


def sessions_of(session: Session, home_id: uuid.UUID) -> list[tuple[str, bool]]:
    """A home's meal sessions as (name, on), in the order of the day."""
    rows = session.exec(
        select(MealSession)
        .where(MealSession.home_id == home_id)
        .order_by(col(MealSession.sort_order))
    )
    return [(row.name, row.is_on) for row in rows]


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
        ("Breakfast", False),
        ("Lunch", True),
        ("Dinner", True),
    ]


def test_a_new_home_gets_weights_from_its_first_month(
    session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN nobody has signed up
    WHEN  Rabbi Hasan signs up and creates "Our Flat" (first month November)
    THEN  from 1 Nov breakfast counts as half a meal, lunch and dinner as 1
    """
    owner = sign_up_with_new_code(session, redis_client, clock)

    rows = session.exec(
        select(MealSession, MealSessionWeight)
        .join(MealSession, col(MealSession.id) == MealSessionWeight.meal_session_id)
        .where(MealSessionWeight.home_id == owner.home_id)
    ).all()
    weights = [(meal.name, row.starts_on, row.weight) for meal, row in rows]
    assert sorted(weights) == [
        ("Breakfast", date(2026, 11, 1), Decimal("0.5")),
        ("Dinner", date(2026, 11, 1), Decimal("1.0")),
        ("Lunch", date(2026, 11, 1), Decimal("1.0")),
    ]


def test_sign_up_gives_every_session_a_home_default_of_1(
    session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN nobody has signed up
    WHEN  Rabbi Hasan signs up and creates "Our Flat"
    THEN  Breakfast, Lunch and Dinner each have a home default of 1 plate
    """
    owner = sign_up_with_new_code(session, redis_client, clock)

    rows = session.exec(
        select(MealSession.name, col(MealDefault.membership_id), col(MealDefault.own))
        .join(MealSession, col(MealSession.id) == MealDefault.meal_session_id)
        .where(MealDefault.home_id == owner.home_id)
    ).all()
    assert sorted(rows) == [
        ("Breakfast", None, Decimal("1.0")),
        ("Dinner", None, Decimal("1.0")),
        ("Lunch", None, Decimal("1.0")),
    ]


def meals(
    flat: Flat,
    member: Membership,
    kind: str = "Lunch",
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
        meals(flat, flat.maruf, "Dinner", guests="1.5"),
        clock(),
    )

    assert (saved.own, saved.guests, saved.member_total) == (
        Decimal(1),
        Decimal("1.5"),
        Decimal("2.5"),
    )


def test_member_cant_change_a_past_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 21 Nov 2026 in "Our Flat"; Dinner closes at 6:00 pm
    WHEN  Maruf sets his dinner for 20 Nov
    THEN  it is refused (400): "Dinner closed at 6:00 pm. Ask the owner or a
          manager to change it."
    """
    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(
            session,
            flat.maruf,
            meals(flat, flat.maruf, "Dinner", served_on=date(2026, 11, 20)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Dinner closed at 6:00 pm. Ask the owner or a manager to change it.",
    )


def test_member_cant_change_lunch_once_it_closes(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Lunch closes at 12:00 pm; it is 12:00 pm on 21 Nov in Dhaka
    WHEN  Maruf sets his lunch for today
    THEN  it is refused (400): "Lunch closed at 12:00 pm. Ask the owner or a
          manager to change it."
    """
    clock.advance(timedelta(hours=2))

    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Lunch closed at 12:00 pm. Ask the owner or a manager to change it.",
    )


def test_closing_time_is_in_the_homes_time_zone(session: Session, flat: Flat) -> None:
    """
    GIVEN "Our Flat" is in Dhaka (UTC+6); Lunch closes at 12:00 pm
    WHEN  Maruf sets his lunch for 21 Nov at 06:30 UTC, 12:30 pm in Dhaka
    THEN  it is refused: lunch has closed where the home is
    """
    now = datetime.combine(TODAY, time(6, 30), tzinfo=UTC)

    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), now)

    assert refused.value.detail == (
        "Lunch closed at 12:00 pm. Ask the owner or a manager to change it."
    )


@pytest.mark.parametrize(
    ("served_on", "refusal"),
    [
        pytest.param(date(2026, 11, 30), None, id="last day of this month"),
        pytest.param(
            date(2026, 12, 1),
            "Meals can be set up to 30 Nov 2026.",
            id="next month",
        ),
    ],
)
def test_meals_are_set_up_to_the_end_of_this_month_and_no_later(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    served_on: date,
    refusal: str | None,
) -> None:
    """
    GIVEN it's 21 Nov 2026 in "Our Flat"
    WHEN  Hijam (manager) sets Maruf's lunch for 30 Nov 2026, or 1 Dec 2026
    THEN  30 Nov is saved; 1 Dec is refused (400): "Meals can be set up to
          30 Nov 2026."
    """
    refused: str | None = None
    try:
        service.save_meal_entry(
            session, flat.hijam, meals(flat, flat.maruf, served_on=served_on), clock()
        )
    except HTTPException as error:
        refused = error.detail

    assert refused == refusal


def test_member_cant_set_meals_for_a_later_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 21 Nov 2026 in "Our Flat"
    WHEN  Maruf sets his lunch for 22 Nov
    THEN  it is refused (400): "Plan later days with Plan days."
    """
    tomorrow = date(2026, 11, 22)

    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(
            session, flat.maruf, meals(flat, flat.maruf, served_on=tomorrow), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Plan later days with Plan days.",
    )


def test_a_members_past_day_still_says_the_session_closed(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 21 Nov 2026 in "Our Flat"
    WHEN  Maruf sets his lunch for 20 Nov
    THEN  it is refused (400): "Lunch closed at 12:00 pm. Ask the owner or a
          manager to change it."
    """
    yesterday = date(2026, 11, 20)

    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(
            session, flat.maruf, meals(flat, flat.maruf, served_on=yesterday), clock()
        )

    assert refused.value.detail == (
        "Lunch closed at 12:00 pm. Ask the owner or a manager to change it."
    )


def test_a_session_that_is_off_takes_no_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast is off in "Our Flat"
    WHEN  Maruf sets his breakfast for today
    THEN  it is refused (400): "Breakfast is off in this home."
    """
    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(
            session,
            flat.maruf,
            meals(flat, flat.maruf, "Breakfast"),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Breakfast is off in this home.",
    )


def test_todays_meals_lists_who_lives_here_today_with_their_totals_and_cook_for(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN today Rabbi has 1 lunch, Maruf 1 lunch and 1 guest, Hijam half a
          dinner; Karim left "Our Flat" on 10 Nov; Breakfast is off
    WHEN  Maruf asks for today's meals
    THEN  they list Hijam, Maruf and Rabbi (A to Z) with their lunch and
          dinner and their totals (0.5, 2, 1), lunch's Cook for of 3,
          dinner's 0.5 and the day's 3.5; no Breakfast, no Karim
    """
    karim = new_member(session, flat.home_id, "Karim", "+8801612345678")
    stay_of(session, karim).ends_on = date(2026, 11, 10)
    for data in (
        meals(flat, flat.rabbi),
        meals(flat, flat.maruf, guests="1"),
        meals(flat, flat.hijam, "Dinner", own="0.5"),
    ):
        service.save_meal_entry(session, member_of(flat, data), data, clock())

    today = service.todays_meals(session, flat.maruf, clock())

    lunch, dinner = (
        flat.sessions["Lunch"],
        flat.sessions["Dinner"],
    )
    assert today.date == TODAY
    assert [(each.name, each.cook_for) for each in today.sessions] == [
        ("Lunch", Decimal(3)),
        ("Dinner", Decimal("0.5")),
    ]
    assert today.cook_for_total == Decimal("3.5")
    assert [
        (
            member.name,
            [(meal.meal_session_id, meal.own, meal.guests) for meal in member.meals],
            member.total,
        )
        for member in today.members
    ] == [
        (
            "Hijam Shusil",
            [(lunch.id, 0, 0), (dinner.id, Decimal("0.5"), 0)],
            Decimal("0.5"),
        ),
        ("Maruf", [(lunch.id, 1, 1), (dinner.id, 0, 0)], Decimal(2)),
        ("Rabbi Hasan", [(lunch.id, 1, 0), (dinner.id, 0, 0)], Decimal(1)),
    ]
    assert today.my_membership_id == flat.maruf.id


def member_of(flat: Flat, data: MealEntryIn) -> Membership:
    """The member whose meals ``data`` sets, to save them as themselves."""
    return next(
        member
        for member in (flat.rabbi, flat.hijam, flat.maruf)
        if member.id == data.membership_id
    )


def stay_of(session: Session, member: Membership) -> MembershipPeriod:
    """A member's only stay."""
    return session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == member.id)
    ).one()


@pytest.mark.parametrize(
    ("starts_on", "ends_on", "served_on"),
    [
        pytest.param(date(2026, 11, 25), None, date(2026, 11, 24), id="before joining"),
        pytest.param(
            date(2026, 11, 1), date(2026, 11, 24), date(2026, 11, 24), id="from leaving"
        ),
        pytest.param(None, None, TODAY, id="no stay"),
    ],
)
def test_meals_only_on_a_day_the_member_lives_in_the_home(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    starts_on: date | None,
    ends_on: date | None,
    served_on: date,
) -> None:
    """
    GIVEN Maruf's stay in "Our Flat" starts on 25 Nov, or ends on 24 Nov (the
          first day he no longer lives there), or he has no stay at all
    WHEN  Hijam (manager) sets Maruf's lunch for a day outside it
    THEN  it is refused (400): "Maruf doesn't live in the home on <day>."
    """
    stay = stay_of(session, flat.maruf)
    if starts_on is None:
        session.delete(stay)
    else:
        stay.starts_on, stay.ends_on = starts_on, ends_on
    session.flush()

    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(
            session, flat.hijam, meals(flat, flat.maruf, served_on=served_on), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        f"Maruf doesn't live in the home on {served_on.day} {served_on:%b %Y}.",
    )


def test_todays_meals_has_no_row_of_mine_when_i_dont_live_here(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat" but doesn't live there (he has no stay)
    WHEN  he asks for today's meals
    THEN  he isn't among the members, and there is no row of his own
    """
    session.delete(stay_of(session, flat.rabbi))
    session.flush()

    today = service.todays_meals(session, flat.rabbi, clock())

    assert [member.name for member in today.members] == ["Hijam Shusil", "Maruf"]
    assert today.my_membership_id is None


def test_todays_meals_have_the_last_day_meals_can_be_set(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 21 Nov 2026 in "Our Flat"
    WHEN  Maruf asks for today's meals
    THEN  the last day meals can be set or planned is 30 Nov 2026
    """
    today = service.todays_meals(session, flat.maruf, clock())

    assert today.last_day == date(2026, 11, 30)


def test_every_meal_entry_change_is_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lives in "Our Flat"
    WHEN  he sets today's lunch to 1, then to half a meal and 1 guest
    THEN  the history has both changes, by him, with the old and new counts
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, own="0.5", guests="1"), clock()
    )

    entry = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).one()
    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
        .order_by(col(ChangeLog.id))
    ).all()
    assert [
        (row.entity_id, row.changed_by, row.action, row.old_values, row.new_values)
        for row in rows
    ] == [
        (
            entry.id,
            flat.maruf.id,
            ChangeAction.CREATE,
            None,
            {"own": "1.0", "guests": "0.0", "sure": False},
        ),
        (
            entry.id,
            flat.maruf.id,
            ChangeAction.UPDATE,
            {"own": "1.0", "guests": "0.0", "sure": False},
            {"own": "0.5", "guests": "1.0", "sure": False},
        ),
    ]


def test_months_offered_run_from_the_first_month_to_this_month() -> None:
    """
    GIVEN a home whose first month is October 2026; today is 21 Nov 2026
    WHEN  the grid's months are offered
    THEN  they are October and November 2026
    """
    assert months_offered(date(2026, 10, 1), TODAY) == [
        date(2026, 10, 1),
        date(2026, 11, 1),
    ]


def test_meal_month_has_each_members_meals_with_day_and_column_totals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN today (21 Nov) Rabbi has 1 lunch and Maruf 1 lunch with 1 guest;
          tomorrow Maruf has half a dinner, set by Hijam (manager)
    WHEN  Rabbi reads November's meal grid
    THEN  it has those three entries; a day total for every day of November
          (3 today, 0.5 tomorrow, 0 the rest); a Month total for every
          member's lunch and dinner; and 3.5 in all, without weights
    """
    lunch = flat.sessions["Lunch"].id
    dinner = flat.sessions["Dinner"].id
    tomorrow = date(2026, 11, 22)
    for member, data in (
        (flat.rabbi, meals(flat, flat.rabbi)),
        (flat.maruf, meals(flat, flat.maruf, guests="1")),
        (
            flat.hijam,
            meals(flat, flat.maruf, "Dinner", tomorrow, own="0.5"),
        ),
    ):
        service.save_meal_entry(session, member, data, clock())

    grid = service.meal_month(session, flat.rabbi, date(2026, 11, 1), clock())

    assert sorted(
        (e.membership_id, e.meal_session_id, e.served_on, e.own, e.guests)
        for e in grid.entries
    ) == sorted(
        [
            (flat.rabbi.id, lunch, TODAY, Decimal(1), Decimal(0)),
            (flat.maruf.id, lunch, TODAY, Decimal(1), Decimal(1)),
            (flat.maruf.id, dinner, tomorrow, Decimal("0.5"), Decimal(0)),
        ]
    )
    days = {each.served_on: each.total for each in grid.day_totals}
    assert len(days) == 30
    assert (days[TODAY], days[tomorrow], days[date(2026, 11, 1)]) == (
        Decimal(3),
        Decimal("0.5"),
        Decimal(0),
    )
    columns = {
        (each.membership_id, each.meal_session_id): each.total
        for each in grid.column_totals
    }
    assert columns == {
        (flat.hijam.id, lunch): Decimal(0),
        (flat.hijam.id, dinner): Decimal(0),
        (flat.maruf.id, lunch): Decimal(2),
        (flat.maruf.id, dinner): Decimal("0.5"),
        (flat.rabbi.id, lunch): Decimal(1),
        (flat.rabbi.id, dinner): Decimal(0),
    }
    assert grid.total == Decimal("3.5")


def test_saving_meals_answers_with_the_columns_and_months_totals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN in November Maruf has 1 lunch tomorrow (set by Hijam, a manager)
          and Rabbi 1 dinner today
    WHEN  Maruf sets today's lunch to 1 own meal and 1 guest
    THEN  the answer has his lunch column's Month total of 3, and the
          month's 4
    """
    tomorrow = date(2026, 11, 22)
    service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.maruf, served_on=tomorrow), clock()
    )
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, "Dinner"), clock()
    )

    saved = service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, guests="1"), clock()
    )

    assert (saved.column_total, saved.month_total) == (Decimal(3), Decimal(4))


def test_meal_month_has_who_lived_in_the_home_that_month(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN in "Our Flat" Hijam left at the end of November; Maruf leaves on
          10 Dec and comes back on 20 Dec; Shafin joins on 24 Dec and Tanvir
          in January
    WHEN  Rabbi reads December's grid on 1 Dec
    THEN  it has Maruf (once), Rabbi Hasan and Shafin, A to Z, and not Hijam
          or Tanvir
    """
    clock.advance(timedelta(days=10))
    stay_of(session, flat.hijam).ends_on = date(2026, 12, 1)
    stay_of(session, flat.maruf).ends_on = date(2026, 12, 10)
    session.add(
        MembershipPeriod(
            home_id=flat.home_id,
            membership_id=flat.maruf.id,
            starts_on=date(2026, 12, 20),
        )
    )
    for name, phone, joined_on in (
        ("Shafin", "+8801700000001", date(2026, 12, 24)),
        ("Tanvir", "+8801700000002", date(2027, 1, 1)),
    ):
        new_member(session, flat.home_id, name, phone, joined_on=joined_on)
    session.flush()

    grid = service.meal_month(session, flat.rabbi, date(2026, 12, 1), clock())

    assert [each.name for each in grid.members] == ["Maruf", "Rabbi Hasan", "Shafin"]


def test_meal_month_has_sessions_on_or_with_meals_that_month(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf had dinner today, then Dinner was turned off; Breakfast is
          off with no meals; Lunch is on
    WHEN  Rabbi reads November's grid
    THEN  it has Lunch (on) and Dinner (off, for its meals), not Breakfast
    """
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, "Dinner"), clock()
    )
    flat.sessions["Dinner"].is_on = False
    session.flush()

    grid = service.meal_month(session, flat.rabbi, date(2026, 11, 1), clock())

    assert [(each.name, each.is_on) for each in grid.sessions] == [
        ("Lunch", True),
        ("Dinner", False),
    ]


def test_manager_changes_a_members_meals_on_a_day_that_has_ended(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 21 Nov 2026 in "Our Flat"; Hijam is a manager
    WHEN  he sets Maruf's lunch on 1 Nov (a day that has ended) to 1
    THEN  it is saved as Maruf's
    """
    first = date(2026, 11, 1)

    saved = service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.maruf, served_on=first), clock()
    )

    assert (saved.membership_id, saved.served_on, saved.own) == (
        flat.maruf.id,
        first,
        Decimal(1),
    )


def test_owner_cant_set_meals_before_the_homes_first_month(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in November 2026; Rabbi is its owner
    WHEN  he sets Maruf's lunch on 31 Oct 2026
    THEN  it is refused (400): "Meals can be set from 1 Nov 2026."
    """
    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(
            session,
            flat.rabbi,
            meals(flat, flat.maruf, served_on=date(2026, 10, 31)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Meals can be set from 1 Nov 2026.",
    )


def test_an_owners_open_days_are_every_members_days_from_the_first_month(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 21 Nov 2026; Maruf's stay ends on 25 Nov; Hijam stays on
    WHEN  Rabbi (owner) reads November's grid
    THEN  Hijam's open days are 1 to 30 Nov, ended days included, and Maruf's
          1 to 24 Nov
    """
    stay_of(session, flat.maruf).ends_on = date(2026, 11, 25)
    session.flush()

    grid = service.meal_month(session, flat.rabbi, date(2026, 11, 1), clock())

    open_days = {each.name: each.open_days for each in grid.members}
    assert open_days["Hijam Shusil"] == [date(2026, 11, n) for n in range(1, 31)]
    assert open_days["Maruf"] == [date(2026, 11, n) for n in range(1, 25)]


def test_grid_sessions_say_which_have_closed_today_for_the_viewer(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 12:30 on 21 Nov 2026 in "Our Flat"; lunch closed at 12:00,
          dinner closes at 17:00
    WHEN  Maruf (member) and Hijam (manager) read November's grid
    THEN  Maruf sees Lunch closed today and Dinner not; Hijam sees neither
    """
    clock.now = datetime(2026, 11, 21, 6, 30, tzinfo=UTC)

    closed = {
        viewer.name: {
            each.name: each.closed_today
            for each in service.meal_month(
                session, viewer, date(2026, 11, 1), clock()
            ).sessions
        }
        for viewer in (flat.maruf, flat.hijam)
    }

    assert closed == {
        "Maruf": {"Lunch": True, "Dinner": False},
        "Hijam Shusil": {"Lunch": False, "Dinner": False},
    }


def test_a_members_open_days_are_their_own_today_only(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it's 21 Nov 2026 in "Our Flat"; Maruf is a member
    WHEN  he reads November's grid
    THEN  his only open day is 21 Nov, and nobody else's are open to him
    """
    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())

    open_days = {each.name: each.open_days for each in grid.members}
    assert open_days == {
        "Hijam Shusil": [],
        "Maruf": [TODAY],
        "Rabbi Hasan": [],
    }


def test_saving_meals_answers_the_grids_day_total_with_a_session_now_off(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 1 Nov Maruf had 1 dinner; Dinner has since been turned off
    WHEN  Hijam (manager) sets Maruf's lunch on 1 Nov to 1
    THEN  the answer's day total for the grid is 2: dinner's meal still counts
    """
    first = date(2026, 11, 1)
    session.add(
        MealEntry(
            home_id=flat.home_id,
            membership_id=flat.maruf.id,
            meal_session_id=flat.sessions["Dinner"].id,
            served_on=first,
            own=Decimal(1),
        )
    )
    flat.sessions["Dinner"].is_on = False
    session.flush()

    saved = service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.maruf, served_on=first), clock()
    )

    assert saved.day_total == Decimal(2)


def test_grid_members_have_the_days_they_lived_in_the_home(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's stay in "Our Flat" ends on 25 Nov
    WHEN  he reads November's grid
    THEN  he lived there 1 to 24 Nov, and Rabbi all of November, whoever asks
    """
    stay_of(session, flat.maruf).ends_on = date(2026, 11, 25)
    session.flush()

    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())

    lived = {each.name: each.lived_days for each in grid.members}
    assert lived["Maruf"] == [date(2026, 11, n) for n in range(1, 25)]
    assert lived["Rabbi Hasan"] == [date(2026, 11, n) for n in range(1, 31)]


def home_guests(
    flat: Flat,
    guests: int,
    kind: str = "Dinner",
    served_on: date = TODAY,
) -> HomeGuestsIn:
    """The home guests of one date and session."""
    return HomeGuestsIn(
        served_on=served_on,
        sessions=[
            HomeGuestsSessionIn(
                meal_session_id=flat.sessions[kind].id, home_guests=guests
            )
        ],
    )


def test_manager_sets_home_guests_and_they_count_in_cook_for(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN today Rabbi has 1 lunch and Maruf 1 dinner; on 20 Nov dinner had
          2 home guests
    WHEN  Hijam (manager) sets 1 home guest at dinner today
    THEN  the answer has 1 home guest, dinner's Cook for 2, the day's 3, the
          month's 3 home guests, not confirmed and not locked
    """
    service.save_meal_entry(session, flat.rabbi, meals(flat, flat.rabbi), clock())
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, "Dinner"), clock()
    )
    service.save_home_guests(
        session, flat.hijam, home_guests(flat, 2, served_on=date(2026, 11, 20)), clock()
    )

    [saved] = service.save_home_guests(
        session, flat.hijam, home_guests(flat, 1), clock()
    )

    assert (saved.home_guests, saved.cook_for, saved.cook_for_total) == (1, 2, 3)
    assert saved.home_guests_total == 3
    assert (saved.confirmed_by, saved.confirmed_at, saved.locked) == (
        None,
        None,
        False,
    )


def test_saving_home_guests_answers_the_days_home_guests(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN 2 home guests at lunch today, and 3 at dinner on 20 Nov
    WHEN  Hijam (manager) sets 1 home guest at dinner today
    THEN  the answer has today's 3 home guests in all sessions, and the
          month's 6
    """
    service.save_home_guests(
        session, flat.hijam, home_guests(flat, 2, "Lunch"), clock()
    )
    service.save_home_guests(
        session, flat.hijam, home_guests(flat, 3, served_on=date(2026, 11, 20)), clock()
    )

    [saved] = service.save_home_guests(
        session, flat.hijam, home_guests(flat, 1), clock()
    )

    assert (saved.day_home_guests, saved.home_guests_total) == (3, 6)


def test_manager_sets_home_guests_in_several_sessions_in_one_save(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN no home guests yet, and nobody's meals set on 21 Nov
    WHEN  Hijam (manager) sets lunch 1 and dinner 2 in one save
    THEN  both are saved, and the answer has lunch then dinner, each with
          the day's 3 home guests in Cook for and the month's 3
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    data = HomeGuestsIn(
        served_on=TODAY,
        sessions=[
            HomeGuestsSessionIn(meal_session_id=lunch, home_guests=1),
            HomeGuestsSessionIn(meal_session_id=dinner, home_guests=2),
        ],
    )
    before = service.todays_meals(session, flat.hijam, clock()).cook_for_total

    saved = service.save_home_guests(session, flat.hijam, data, clock())

    assert [(day.meal_session_id, day.home_guests) for day in saved] == [
        (lunch, 1),
        (dinner, 2),
    ]
    assert {
        (day.cook_for_total - before, day.day_home_guests, day.home_guests_total)
        for day in saved
    } == {(3, 3, 3)}


def test_a_refused_session_saves_no_home_guests(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN lunch has 1 home guest today; Breakfast is off
    WHEN  Hijam (manager) sets lunch 2 and breakfast 1 in one save
    THEN  it is refused (400), lunch still has 1, and no history is added
    """
    service.save_home_guests(
        session, flat.hijam, home_guests(flat, 1, "Lunch"), clock()
    )
    history_before = len(session.exec(select(ChangeLog)).all())
    data = HomeGuestsIn(
        served_on=TODAY,
        sessions=[
            HomeGuestsSessionIn(
                meal_session_id=flat.sessions["Lunch"].id, home_guests=2
            ),
            HomeGuestsSessionIn(
                meal_session_id=flat.sessions["Breakfast"].id, home_guests=1
            ),
        ],
    )

    with pytest.raises(HTTPException) as refused:
        service.save_home_guests(session, flat.hijam, data, clock())

    assert refused.value.status_code == 400
    lunch = service.todays_meals(session, flat.hijam, clock()).sessions
    assert [s.home_guests for s in lunch if s.id == flat.sessions["Lunch"].id] == [1]
    assert len(session.exec(select(ChangeLog)).all()) == history_before


def test_home_guest_changes_are_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN dinner today has no home guests
    WHEN  Hijam sets 2 home guests, then 1
    THEN  dinner today has one day row, and the history has both changes, by
          him, with the old and new home guests
    """
    service.save_home_guests(session, flat.hijam, home_guests(flat, 2), clock())
    service.save_home_guests(session, flat.hijam, home_guests(flat, 1), clock())

    day = session.exec(
        select(MealSessionDay).where(MealSessionDay.home_id == flat.home_id)
    ).one()
    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_SESSION_DAY)
        .order_by(col(ChangeLog.id))
    ).all()
    assert [
        (row.entity_id, row.changed_by, row.action, row.old_values, row.new_values)
        for row in rows
    ] == [
        (day.id, flat.hijam.id, ChangeAction.CREATE, None, {"home_guests": 2}),
        (
            day.id,
            flat.hijam.id,
            ChangeAction.UPDATE,
            {"home_guests": 2},
            {"home_guests": 1},
        ),
    ]


@pytest.mark.parametrize(
    ("kind", "served_on", "message"),
    [
        pytest.param(
            "Dinner",
            date(2026, 10, 31),
            "Meals can be set from 1 Nov 2026.",
            id="before the first month",
        ),
        pytest.param(
            "Dinner",
            date(2026, 12, 1),
            "Meals can be set up to 30 Nov 2026.",
            id="after this month",
        ),
        pytest.param(
            "Breakfast",
            TODAY,
            "Breakfast is off in this home.",
            id="session off",
        ),
    ],
)
def test_home_guests_refused_outside_the_meal_days_or_in_a_session_that_is_off(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    kind: str,
    served_on: date,
    message: str,
) -> None:
    """
    GIVEN "Our Flat" starts in November; it is 21 Nov; Breakfast is off
    WHEN  Hijam sets home guests before November, after November, or at
          breakfast
    THEN  it is refused (400) with the same message as for meals
    """
    with pytest.raises(HTTPException) as refused:
        service.save_home_guests(
            session, flat.hijam, home_guests(flat, 1, kind, served_on), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)


def test_todays_meals_count_home_guests_in_cook_for(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN today Maruf has 1 dinner, and dinner has 2 home guests
    WHEN  today's meals are read
    THEN  lunch has 0 home guests and Cook for 0; dinner 2 home guests and
          Cook for 3; the day's Cook for is 3 and its home guests 2
    """
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, "Dinner"), clock()
    )
    service.save_home_guests(session, flat.hijam, home_guests(flat, 2), clock())

    today = service.todays_meals(session, flat.maruf, clock())

    assert [
        (each.name, each.home_guests, each.cook_for) for each in today.sessions
    ] == [
        ("Lunch", 0, 0),
        ("Dinner", 2, 3),
    ]
    assert (today.cook_for_total, today.home_guests_total) == (3, 2)


def test_saving_meals_answers_cook_for_with_home_guests(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN dinner today has 2 home guests
    WHEN  Maruf sets his dinner today to 1
    THEN  the answer has dinner's Cook for 3, and the day's 3
    """
    service.save_home_guests(session, flat.hijam, home_guests(flat, 2), clock())

    saved = service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, "Dinner"), clock()
    )

    assert (saved.cook_for, saved.cook_for_total) == (3, 3)


def test_meal_month_has_each_days_home_guests_and_the_months_total(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN in November dinner had 2 home guests on 20 Nov, and lunch has 1
          today
    WHEN  Rabbi reads November's grid
    THEN  its days have those two, and the month has 3 home guests
    """
    service.save_home_guests(
        session, flat.hijam, home_guests(flat, 2, served_on=date(2026, 11, 20)), clock()
    )
    service.save_home_guests(
        session, flat.hijam, home_guests(flat, 1, "Lunch"), clock()
    )

    grid = service.meal_month(session, flat.rabbi, date(2026, 11, 1), clock())

    assert sorted(
        (day.served_on, day.meal_session_id, day.home_guests) for day in grid.days
    ) == [
        (date(2026, 11, 20), flat.sessions["Dinner"].id, 2),
        (TODAY, flat.sessions["Lunch"].id, 1),
    ]
    assert grid.home_guests_total == 3


def confirm(flat: Flat, *kinds: str, served_on: date = TODAY) -> ConfirmIn:
    """Sessions of one date to confirm."""
    return ConfirmIn(
        served_on=served_on, meal_session_ids=[flat.sessions[kind].id for kind in kinds]
    )


def test_manager_confirms_a_session_and_it_records_who_and_when(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN dinner today is waiting; it is 10 am in Dhaka
    WHEN  Hijam (manager) confirms dinner today
    THEN  it is confirmed by Hijam Shusil at 10 am Dhaka time (sent with the
          home's offset), and the history has the confirmation, by him
    """
    confirmed = service.confirm_days(
        session, flat.hijam, confirm(flat, "Dinner"), clock()
    )

    [day] = confirmed.days
    assert day.confirmed_by == "Hijam Shusil"
    # 10 am in Dhaka, written with the home's offset.
    assert str(day.confirmed_at) == "2026-11-21 10:00:00+06:00"
    [row] = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_SESSION_DAY)
    ).all()
    assert (row.changed_by, row.action, row.new_values) == (
        flat.hijam.id,
        ChangeAction.CREATE,
        {"confirmed_at": "2026-11-21T04:00:00+00:00"},
    )


def test_confirming_several_sessions_of_a_day_at_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN lunch and dinner today are waiting
    WHEN  Hijam confirms both at once ("Confirm today's meals")
    THEN  both are confirmed by him
    """
    confirmed = service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", "Dinner"),
        clock(),
    )

    assert [(day.meal_session_id, day.confirmed_by) for day in confirmed.days] == [
        (flat.sessions["Lunch"].id, "Hijam Shusil"),
        (flat.sessions["Dinner"].id, "Hijam Shusil"),
    ]


def test_todays_meals_show_each_sessions_confirmation(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam confirmed lunch today at 10 am; dinner is waiting
    WHEN  today's meals are read
    THEN  lunch is confirmed by Hijam Shusil at 10 am Dhaka time, and dinner
          by nobody
    """
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    today = service.todays_meals(session, flat.maruf, clock())

    assert [
        (each.name, each.confirmed_by, each.confirmed_at) for each in today.sessions
    ] == [
        ("Lunch", "Hijam Shusil", datetime(2026, 11, 21, 10, 0, tzinfo=DHAKA)),
        ("Dinner", None, None),
    ]


def test_meal_month_has_each_days_confirmation(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam confirmed dinner on 20 Nov, at 10 am on 21 Nov
    WHEN  Rabbi reads November's grid
    THEN  its day for dinner on 20 Nov is confirmed by Hijam Shusil at 10 am
          on 21 Nov, Dhaka time
    """
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Dinner", served_on=date(2026, 11, 20)),
        clock(),
    )

    grid = service.meal_month(session, flat.rabbi, date(2026, 11, 1), clock())

    [day] = grid.days
    assert (day.served_on, day.confirmed_by, day.confirmed_at) == (
        date(2026, 11, 20),
        "Hijam Shusil",
        datetime(2026, 11, 21, 10, 0, tzinfo=DHAKA),
    )


def test_a_session_cant_be_confirmed_before_its_date(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 21 Nov
    WHEN  Hijam confirms dinner tomorrow
    THEN  it is refused (400): "Dinner on 22 Nov 2026 can't be confirmed
          yet.", and nothing is saved
    """
    with pytest.raises(HTTPException) as refused:
        service.confirm_days(
            session,
            flat.hijam,
            confirm(flat, "Dinner", served_on=date(2026, 11, 22)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Dinner on 22 Nov 2026 can't be confirmed yet.",
    )
    assert session.exec(select(MealSessionDay)).all() == []


def test_confirming_again_keeps_the_first_confirmation(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam confirmed dinner today at 10 am
    WHEN  Rabbi confirms dinner today again, an hour later
    THEN  it stays confirmed by Hijam Shusil at 10 am, and the history has
          only the first confirmation
    """
    service.confirm_days(session, flat.hijam, confirm(flat, "Dinner"), clock())
    clock.advance(timedelta(hours=1))

    again = service.confirm_days(session, flat.rabbi, confirm(flat, "Dinner"), clock())

    [day] = again.days
    assert (day.confirmed_by, str(day.confirmed_at)) == (
        "Hijam Shusil",
        "2026-11-21 10:00:00+06:00",
    )
    rows = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_SESSION_DAY)
    ).all()
    assert [row.changed_by for row in rows] == [flat.hijam.id]


def test_member_cant_change_meals_in_a_confirmed_session(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam confirmed lunch today
    WHEN  Maruf sets his lunch today
    THEN  it is refused (400): "Lunch was confirmed by Hijam, so only the
          owner or a manager can change it now."
    """
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Lunch was confirmed by Hijam, so only the owner or a manager can "
        "change it now.",
    )


def test_manager_changes_meals_in_a_confirmed_session_and_billable_follows(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has 1 lunch today and Rabbi 1 dinner; lunch is confirmed,
          dinner waiting
    WHEN  Hijam (manager) sets Maruf's lunch today to 1 own meal and 1 guest
    THEN  it is saved and logged; the answer has Maruf's 2 billable meals in
          November, and the home's 2 (Rabbi's dinner isn't confirmed)
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, "Dinner"), clock()
    )
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    saved = service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.maruf, guests="1"), clock()
    )

    assert (saved.billable, saved.billable_meals) == (2, 2)
    last = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
        .order_by(col(ChangeLog.id).desc())
    ).first()
    assert last is not None
    assert (last.changed_by, last.new_values) == (
        flat.hijam.id,
        {"own": "1.0", "guests": "1.0", "sure": False},
    )


@pytest.mark.parametrize(
    ("who", "locked"), [("maruf", True), ("hijam", False)], ids=["member", "manager"]
)
def test_confirmed_sessions_are_locked_for_members_only(
    session: Session, flat: Flat, clock: MovableClock, who: str, locked: bool
) -> None:
    """
    GIVEN Hijam confirmed lunch today; dinner is waiting
    WHEN  Maruf (member) or Hijam (manager) reads today's meals and the grid
    THEN  lunch is locked for Maruf and not for Hijam; dinner for neither
    """
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())
    viewer = getattr(flat, who)

    today = service.todays_meals(session, viewer, clock())
    grid = service.meal_month(session, viewer, date(2026, 11, 1), clock())

    assert [(each.name, each.locked) for each in today.sessions] == [
        ("Lunch", locked),
        ("Dinner", False),
    ]
    assert [day.locked for day in grid.days] == [locked]


def test_billable_meals_count_confirmed_sessions_by_weight_without_home_guests(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN lunch counts as 0.5 a meal in November; today Maruf has 1 lunch
          and 1 guest, lunch confirmed; Rabbi has 1 dinner with 2 home
          guests, dinner confirmed; Hijam had 1 lunch yesterday, waiting
    WHEN  November's billable meals are counted
    THEN  Maruf has 1 ((1 + 1) x 0.5), Rabbi 1, and Hijam none
    """
    lunch_weight = session.exec(
        select(MealSessionWeight).where(
            MealSessionWeight.meal_session_id == flat.sessions["Lunch"].id
        )
    ).one()
    lunch_weight.weight = Decimal("0.5")
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, guests="1"), clock()
    )
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, "Dinner"), clock()
    )
    service.save_home_guests(session, flat.hijam, home_guests(flat, 2), clock())
    yesterday = TODAY - timedelta(days=1)
    service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.hijam, served_on=yesterday), clock()
    )
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", "Dinner"),
        clock(),
    )

    billable = service.billable_meals(session, flat.hijam.home_id, date(2026, 11, 1))

    assert billable == {flat.maruf.id: 1, flat.rabbi.id: 1}


@pytest.mark.parametrize(
    ("month", "weight"),
    [(date(2026, 11, 1), "1"), (date(2026, 12, 1), "0.5"), (date(2027, 3, 1), "0.5")],
    ids=["November", "December", "March"],
)
def test_a_months_weight_is_the_latest_that_has_started(
    month: date, weight: str
) -> None:
    """
    GIVEN lunch counts as 1 meal from November and 0.5 from December, and
          dinner as 2 from December
    WHEN  lunch's weight is asked for November, December or March
    THEN  it is 1, 0.5 and 0.5
    """
    home_id, lunch, dinner = uuid.uuid7(), uuid.uuid7(), uuid.uuid7()
    weights = [
        MealSessionWeight(
            home_id=home_id,
            meal_session_id=session_id,
            starts_on=starts_on,
            weight=Decimal(each),
        )
        for session_id, starts_on, each in [
            (lunch, date(2026, 11, 1), "1"),
            (dinner, date(2026, 12, 1), "2"),
            (lunch, date(2026, 12, 1), "0.5"),
        ]
    ]

    assert service.weight_for(weights, lunch, month) == Decimal(weight)


def test_meal_month_has_each_members_billable_meals_and_the_homes(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN today Maruf has 1 lunch and 1 guest, lunch confirmed; Rabbi has 1
          dinner, waiting
    WHEN  Hijam (manager) reads November's grid
    THEN  Maruf has 2 billable meals, everyone else 0, and the home 2
    """
    service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, guests="1"), clock()
    )
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, "Dinner"), clock()
    )
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    grid = service.meal_month(session, flat.hijam, date(2026, 11, 1), clock())

    assert {each.membership_id: each.billable for each in grid.members} == {
        flat.rabbi.id: 0,
        flat.hijam.id: 0,
        flat.maruf.id: 2,
    }
    assert grid.billable_meals == 2


def test_confirming_answers_the_months_billable_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN today Maruf has 1 lunch, and Rabbi 1 lunch and 1 guest
    WHEN  Hijam (manager) confirms lunch
    THEN  the answer has Maruf's 1 and Rabbi's 2 billable meals in November,
          and the home's 3
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.rabbi, guests="1"), clock()
    )

    confirmed = service.confirm_days(
        session, flat.hijam, confirm(flat, "Lunch"), clock()
    )

    assert {each.membership_id: each.billable for each in confirmed.billable} == {
        flat.maruf.id: 1,
        flat.rabbi.id: 2,
    }
    assert confirmed.billable_meals == 3


def test_cost_per_meal_matches_october_2026_to_the_paisa() -> None:
    """
    GIVEN October 2026: ৳10,430 of groceries; every session confirmed at
          weight 1, so Rabbi has 28 billable meals, Hijam 33 and Maruf 46
    WHEN  the cost per meal and each member's meal cost are worked out
    THEN  the cost per meal is ৳97.4766… (shown ৳97.48), and the members'
          meals cost ৳2,729.35, ৳3,216.73 and ৳4,483.93
    """
    cost = service.cost_per_meal(Decimal("10430.00"), Decimal(28 + 33 + 46))

    assert cost.quantize(Decimal("0.0001")) == Decimal("97.4766")
    assert cost.quantize(Decimal("0.01")) == Decimal("97.48")
    assert [service.meal_cost(Decimal(each), cost) for each in (28, 33, 46)] == [
        Decimal("2729.35"),
        Decimal("3216.73"),
        Decimal("4483.93"),
    ]


def test_cost_per_meal_is_0_with_no_billable_meals() -> None:
    """
    GIVEN ৳500 of groceries and no billable meals (home guests only)
    WHEN  the cost per meal is worked out
    THEN  it is 0
    """
    assert service.cost_per_meal(Decimal("500.00"), Decimal(0)) == 0


def test_meal_month_has_no_cost_per_meal_until_groceries(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has 1 lunch today, confirmed; no groceries are recorded yet
          (Phase 4)
    WHEN  Hijam (manager) reads November's grid
    THEN  it has no cost per meal, and the home's 1 billable meal
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    grid = service.meal_month(session, flat.hijam, date(2026, 11, 1), clock())

    assert (grid.cost_per_meal, grid.billable_meals) == (None, 1)


def test_meal_month_shows_the_cost_per_meal_from_the_months_confirmed_groceries(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf ate lunch and dinner today and Hijam lunch, all confirmed: 3
          billable meals; Rabbi (owner) recorded ৳500 of groceries
          (confirmed) and Maruf ৳999 (still waiting)
    WHEN  Rabbi reads November's grid
    THEN  its groceries are ৳500 and the cost per meal ৳500 ÷ 3 = ৳166.67;
          Maruf's 2 meals cost ৳333.33, Hijam's 1 ৳166.67, Rabbi's none
          ৳0.00, ৳500.00 in all
    """
    for member, kind in [
        (flat.maruf, "Lunch"),
        (flat.maruf, "Dinner"),
        (flat.hijam, "Lunch"),
    ]:
        service.save_meal_entry(session, flat.rabbi, meals(flat, member, kind), clock())
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch", "Dinner"), clock())
    ledger.record_groceries(
        session,
        flat.rabbi,
        groceries(a_receipt(session, flat.rabbi), amount=Decimal(500)),
        clock(),
    )
    ledger.record_groceries(
        session,
        flat.maruf,
        groceries(a_receipt(session, flat.maruf), amount=Decimal(999)),
        clock(),
    )

    grid = service.meal_month(session, flat.rabbi, date(2026, 11, 1), clock())

    assert (grid.groceries, grid.cost_per_meal) == (Decimal(500), Decimal("166.67"))
    assert {member.name: member.cost for member in grid.members} == {
        "Rabbi Hasan": Decimal("0.00"),
        "Hijam Shusil": Decimal("166.67"),
        "Maruf": Decimal("333.33"),
    }
    assert grid.cost_total == Decimal("500.00")


def test_meal_month_cost_per_meal_counts_groceries_less_their_returns(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf ate lunch and dinner today and Hijam lunch, all confirmed: 3
          billable meals; Rabbi (owner) recorded ৳500 of groceries and gave
          ৳200 of them back to the shop, both saved confirmed
    WHEN  Rabbi reads November's grid
    THEN  its groceries are ৳300 and the cost per meal ৳300 ÷ 3 = ৳100.00
    """
    for member, kind in [
        (flat.maruf, "Lunch"),
        (flat.maruf, "Dinner"),
        (flat.hijam, "Lunch"),
    ]:
        service.save_meal_entry(session, flat.rabbi, meals(flat, member, kind), clock())
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch", "Dinner"), clock())
    bought, _ = ledger.record_groceries(
        session,
        flat.rabbi,
        groceries(a_receipt(session, flat.rabbi), amount=Decimal(500)),
        clock(),
    )
    ledger.record_return(
        session, flat.rabbi, bought.id, a_return(session, flat.rabbi), clock()
    )

    grid = service.meal_month(session, flat.rabbi, date(2026, 11, 1), clock())

    assert (grid.groceries, grid.cost_per_meal) == (Decimal(300), Decimal("100.00"))


def sessions_in(flat: Flat, **changes: dict[str, object]) -> list[MealSessionIn]:
    """The meal sessions on Home rules: Lunch and Dinner on at 1, Breakfast
    off at 0.5, closing at 7:00, 12:00 and 18:00, with changes by session
    (``lunch={...}``).
    """
    starting = {
        "breakfast": {"is_on": False, "weight": Decimal("0.5"), "closes_at": time(7)},
        "lunch": {"is_on": True, "weight": Decimal(1), "closes_at": time(12)},
        "dinner": {"is_on": True, "weight": Decimal(1), "closes_at": time(18)},
    }
    return [
        MealSessionIn.model_validate(
            {"id": flat.sessions[name.capitalize()].id, "name": name.capitalize()}
            | fields
            | changes.get(name, {})
        )
        for name, fields in starting.items()
    ]


def evening_snack(**changes: object) -> NewMealSessionIn:
    """A new session: "Evening snack", half a meal, closing at 17:00."""
    fields = {"name": "Evening snack", "weight": Decimal("0.5"), "closes_at": time(17)}
    return NewMealSessionIn.model_validate(fields | changes)


def test_manager_adds_a_session_on_and_last(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast, Lunch and Dinner
    WHEN  Hijam (manager) adds "Evening snack" at half a meal, closing at 17:00
    THEN  the sessions list it last and on, at 0.5, closing at 17:00; it is
          4th in the day's order and counts as 0.5 from the home's first month
    """
    listed = service.add_meal_session(session, flat.hijam, evening_snack(), clock())

    snack = listed[-1]
    assert (snack.name, snack.is_on, snack.weight, snack.closes_at) == (
        "Evening snack",
        True,
        Decimal("0.5"),
        time(17),
    )
    row = session.get_one(MealSession, snack.id)
    weight = session.exec(
        select(MealSessionWeight).where(MealSessionWeight.meal_session_id == row.id)
    ).one()
    assert (row.sort_order, weight.starts_on) == (4, date(2026, 11, 1))


def test_adding_a_session_is_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast, Lunch and Dinner
    WHEN  Hijam (manager) adds "Evening snack" at half a meal, closing at 17:00
    THEN  the history has its creation by him, with its name, place, on,
          weight and closing time
    """
    listed = service.add_meal_session(session, flat.hijam, evening_snack(), clock())

    [row] = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_SESSION)
    ).all()
    assert (row.entity_id, row.changed_by, row.action, row.old_values) == (
        listed[-1].id,
        flat.hijam.id,
        ChangeAction.CREATE,
        None,
    )
    assert row.new_values == {
        "name": "Evening snack",
        "sort_order": 4,
        "is_on": True,
        "weight": "0.50",
        "closes_at": "17:00",
    }


def test_an_added_session_gets_a_home_default_of_1(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast, Lunch and Dinner
    WHEN  Hijam (manager) adds "Evening snack"
    THEN  the snack has a home default of 1 plate, and the history has its
          creation by Hijam
    """
    listed = service.add_meal_session(session, flat.hijam, evening_snack(), clock())

    snack = listed[-1].id
    [default] = session.exec(
        select(MealDefault).where(MealDefault.meal_session_id == snack)
    ).all()
    assert (default.membership_id, default.own) == (None, Decimal("1.0"))
    [row] = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_DEFAULT)
    ).all()
    assert (row.entity_id, row.changed_by, row.action, row.new_values) == (
        default.id,
        flat.hijam.id,
        ChangeAction.CREATE,
        {"own": "1.0"},
    )


def test_manager_renames_and_reorders_sessions(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast, Lunch and Dinner, in that order
    WHEN  Hijam (manager) saves them as Dinner, Breakfast, then Lunch renamed
          "Midday meal"
    THEN  the sessions are listed in that order with the new name, and the
          history keeps each one's old and new name and place
    """
    breakfast, lunch, dinner = sessions_in(flat)
    lunch.name = "Midday meal"

    listed = service.save_meal_sessions(
        session, flat.hijam, [dinner, breakfast, lunch], clock()
    )

    assert [each.name for each in listed] == ["Dinner", "Breakfast", "Midday meal"]
    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_SESSION)
        .order_by(col(ChangeLog.id))
    ).all()
    assert [
        (
            (row.old_values or {}).get("name"),
            (row.old_values or {}).get("sort_order"),
            (row.new_values or {}).get("name"),
            (row.new_values or {}).get("sort_order"),
        )
        for row in rows
    ] == [
        ("Dinner", 3, "Dinner", 1),
        ("Breakfast", 1, "Breakfast", 2),
        ("Lunch", 2, "Midday meal", 3),
    ]


def test_todays_meals_the_grid_and_defaults_follow_the_order(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast (off), Lunch and Dinner
    WHEN  Hijam (manager) moves Dinner first
    THEN  today's meals and the grid list Dinner before Lunch, and the
          defaults list Dinner, Breakfast, Lunch
    """
    breakfast, lunch, dinner = sessions_in(flat)
    service.save_meal_sessions(session, flat.hijam, [dinner, breakfast, lunch], clock())

    today = service.todays_meals(session, flat.maruf, clock())
    grid = service.meal_month(session, flat.maruf, date(2026, 11, 1), clock())
    read = defaults.read_defaults(session, flat.maruf)
    assert [each.name for each in today.sessions] == ["Dinner", "Lunch"]
    assert [each.name for each in grid.sessions] == ["Dinner", "Lunch"]
    assert [each.name for each in read.sessions] == ["Dinner", "Breakfast", "Lunch"]


@pytest.mark.parametrize("case", ["one left out", "a removed one sent"])
def test_saving_sessions_must_send_each_current_session_once(
    session: Session, flat: Flat, clock: MovableClock, case: str
) -> None:
    """
    GIVEN Breakfast, Lunch and Dinner
    WHEN  Hijam (manager) saves them with Dinner left out, or with Breakfast
          after it was removed
    THEN  it is refused (400): "The meal sessions changed. Reload the page."
    """
    sent = sessions_in(flat)
    if case == "one left out":
        sent = sent[:2]
    else:
        flat.sessions["Breakfast"].removed_at = clock()
        session.add(flat.sessions["Breakfast"])
        session.flush()

    with pytest.raises(HTTPException) as refused:
        service.save_meal_sessions(session, flat.hijam, sent, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "The meal sessions changed. Reload the page.",
    )


@pytest.mark.parametrize("case", ["add lunch", "rename Dinner LUNCH"])
def test_two_sessions_cant_share_a_name(
    session: Session, flat: Flat, clock: MovableClock, case: str
) -> None:
    """
    GIVEN Breakfast, Lunch and Dinner
    WHEN  Hijam (manager) adds a session called "lunch", or renames Dinner
          "LUNCH"
    THEN  it is refused (409): "There's already a session called Lunch."
    """
    breakfast, lunch, dinner = sessions_in(flat)
    dinner.name = "LUNCH"

    with pytest.raises(HTTPException) as refused:
        if case == "add lunch":
            service.add_meal_session(
                session, flat.hijam, evening_snack(name="lunch"), clock()
            )
        else:
            service.save_meal_sessions(
                session, flat.hijam, [breakfast, lunch, dinner], clock()
            )

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "There's already a session called Lunch.",
    )


def test_manager_removes_a_session_from_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast (off), Lunch and Dinner
    WHEN  Hijam (manager) removes Dinner
    THEN  the sessions are Breakfast and Lunch; today's meals have Lunch
          only; Maruf setting his dinner today is refused (400): "Dinner is
          off in this home."
    """
    listed = service.remove_meal_session(
        session, flat.hijam, flat.sessions["Dinner"].id, clock()
    )

    assert [each.name for each in listed] == ["Breakfast", "Lunch"]
    today = service.todays_meals(session, flat.maruf, clock())
    assert [each.name for each in today.sessions] == ["Lunch"]
    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(
            session, flat.maruf, meals(flat, flat.maruf, "Dinner"), clock()
        )
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Dinner is off in this home.",
    )


def test_a_removed_sessions_past_meals_stay_in_the_grid_and_billable(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf had dinner on 20 Nov, confirmed
    WHEN  Hijam (manager) removes Dinner on 21 Nov
    THEN  November's grid still has Dinner, with Maruf's dinner on 20 Nov,
          and his billable meals are 1
    """
    yesterday = date(2026, 11, 20)
    service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.maruf, "Dinner", yesterday), clock()
    )
    service.confirm_days(
        session, flat.hijam, confirm(flat, "Dinner", served_on=yesterday), clock()
    )

    service.remove_meal_session(
        session, flat.hijam, flat.sessions["Dinner"].id, clock()
    )

    grid = service.meal_month(session, flat.hijam, date(2026, 11, 1), clock())
    assert [each.name for each in grid.sessions] == ["Lunch", "Dinner"]
    assert [
        (each.served_on, each.own)
        for each in grid.entries
        if each.meal_session_id == flat.sessions["Dinner"].id
    ] == [(yesterday, 1)]
    billable = {each.membership_id: each.billable for each in grid.members}
    assert billable[flat.maruf.id] == 1


def test_a_removed_sessions_name_can_be_used_again(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Dinner was removed
    WHEN  Hijam (manager) adds a session called "Dinner"
    THEN  the sessions are Breakfast, Lunch and the new Dinner, on
    """
    service.remove_meal_session(
        session, flat.hijam, flat.sessions["Dinner"].id, clock()
    )

    listed = service.add_meal_session(
        session, flat.hijam, evening_snack(name="Dinner"), clock()
    )

    assert [(each.name, each.is_on) for each in listed] == [
        ("Breakfast", False),
        ("Lunch", True),
        ("Dinner", True),
    ]
    assert listed[-1].id != flat.sessions["Dinner"].id


def test_the_last_session_on_cant_be_removed(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Lunch is the only session on; Breakfast and Dinner are off
    WHEN  Hijam (manager) removes Breakfast, then Lunch
    THEN  Breakfast goes; removing Lunch is refused (400): "Keep at least
          one meal session on.", and Lunch stays
    """
    service.save_meal_sessions(
        session, flat.hijam, sessions_in(flat, dinner={"is_on": False}), clock()
    )

    left = service.remove_meal_session(
        session, flat.hijam, flat.sessions["Breakfast"].id, clock()
    )
    with pytest.raises(HTTPException) as refused:
        service.remove_meal_session(
            session, flat.hijam, flat.sessions["Lunch"].id, clock()
        )

    assert [each.name for each in left] == ["Lunch", "Dinner"]
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Keep at least one meal session on.",
    )
    listed = service.list_meal_sessions(session, flat.hijam, clock())
    assert [each.name for each in listed] == ["Lunch", "Dinner"]


def test_removing_a_session_is_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Dinner is on at 1, closing at 18:00
    WHEN  Hijam (manager) removes it
    THEN  the history has its removal by him, with its last name, place, on,
          weight and closing time
    """
    dinner = flat.sessions["Dinner"]

    service.remove_meal_session(session, flat.hijam, dinner.id, clock())

    [row] = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_SESSION)
    ).all()
    assert (row.entity_id, row.changed_by, row.action, row.new_values) == (
        dinner.id,
        flat.hijam.id,
        ChangeAction.DELETE,
        None,
    )
    assert row.old_values == {
        "name": "Dinner",
        "sort_order": 3,
        "is_on": True,
        "weight": "1.00",
        "closes_at": "18:00",
    }


def test_owner_turns_a_session_off_and_it_leaves_todays_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Lunch and Dinner are on
    WHEN  Rabbi (owner) turns Dinner off
    THEN  today's meals list Lunch only
    """
    service.save_meal_sessions(
        session, flat.rabbi, sessions_in(flat, dinner={"is_on": False}), clock()
    )

    today = service.todays_meals(session, flat.rabbi, clock())
    assert [each.name for each in today.sessions] == ["Lunch"]


@pytest.mark.parametrize(
    "served_on", [TODAY, date(2026, 11, 20)], ids=["today", "yesterday"]
)
def test_a_session_that_is_off_cant_be_confirmed(
    session: Session, flat: Flat, clock: MovableClock, served_on: date
) -> None:
    """
    GIVEN Rabbi (owner) turned Dinner off
    WHEN  Hijam (manager) confirms Dinner today, or yesterday
    THEN  it is refused (400): "Dinner is off in this home.", and nothing
          is confirmed
    """
    service.save_meal_sessions(
        session, flat.rabbi, sessions_in(flat, dinner={"is_on": False}), clock()
    )

    with pytest.raises(HTTPException) as refused:
        service.confirm_days(
            session,
            flat.hijam,
            confirm(flat, "Dinner", served_on=served_on),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Dinner is off in this home.",
    )
    assert session.exec(select(MealSessionDay)).all() == []


def test_at_least_one_meal_session_stays_on(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast is off, Lunch and Dinner on
    WHEN  Rabbi (owner) turns Lunch and Dinner off
    THEN  it is refused (400): "Keep at least one meal session on.", and
          Lunch and Dinner stay on
    """
    with pytest.raises(HTTPException) as refused:
        service.save_meal_sessions(
            session,
            flat.rabbi,
            sessions_in(flat, lunch={"is_on": False}, dinner={"is_on": False}),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Keep at least one meal session on.",
    )
    session.expire_all()
    assert sessions_of(session, flat.home_id) == [
        ("Breakfast", False),
        ("Lunch", True),
        ("Dinner", True),
    ]


def test_a_weight_change_applies_to_this_month_and_earlier_months_keep_theirs(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast is on at half a meal; on 21 Nov Maruf had 1 breakfast,
          confirmed; on 1 Dec Rabbi (owner) makes breakfast count as 1 meal
    WHEN  Maruf has 1 breakfast on 1 Dec (entered by Hijam, as breakfast
          has closed by then), confirmed
    THEN  he has 1 billable meal in December and still 0.5 in November
    """
    breakfast = "Breakfast"
    service.save_meal_sessions(
        session, flat.rabbi, sessions_in(flat, breakfast={"is_on": True}), clock()
    )
    service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.maruf, breakfast), clock()
    )
    service.confirm_days(session, flat.hijam, confirm(flat, breakfast), clock())
    clock.advance(timedelta(days=10))
    first_of_december = date(2026, 12, 1)
    service.save_meal_sessions(
        session,
        flat.rabbi,
        sessions_in(flat, breakfast={"is_on": True, "weight": Decimal(1)}),
        clock(),
    )

    service.save_meal_entry(
        session,
        flat.hijam,
        meals(flat, flat.maruf, breakfast, served_on=first_of_december),
        clock(),
    )
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, breakfast, served_on=first_of_december),
        clock(),
    )

    assert service.billable_meals(session, flat.home_id, first_of_december) == {
        flat.maruf.id: 1
    }
    assert service.billable_meals(session, flat.home_id, date(2026, 11, 1)) == {
        flat.maruf.id: Decimal("0.5")
    }


def test_changing_a_weight_again_in_the_month_updates_its_row(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast counts as half a meal from 1 Nov (the home's first month)
    WHEN  Rabbi (owner) makes it count as 1 meal in November
    THEN  breakfast has one row from 1 Nov, counting 1
    """
    service.save_meal_sessions(
        session,
        flat.rabbi,
        sessions_in(flat, breakfast={"weight": Decimal(1)}),
        clock(),
    )

    rows = session.exec(
        select(MealSessionWeight).where(
            MealSessionWeight.meal_session_id == flat.sessions["Breakfast"].id
        )
    ).all()
    assert [(row.starts_on, row.weight) for row in rows] == [
        (date(2026, 11, 1), Decimal(1))
    ]


def test_meal_session_changes_are_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast is off at half a meal, Lunch and Dinner on at 1
    WHEN  Rabbi (owner) turns Breakfast on at 1 meal, and Dinner off
    THEN  the history has a change for Breakfast and one for Dinner, by him,
          with the old and new name, place, on/off, weight and closing time;
          Lunch has none
    """
    service.save_meal_sessions(
        session,
        flat.rabbi,
        sessions_in(
            flat,
            breakfast={"is_on": True, "weight": Decimal(1)},
            dinner={"is_on": False},
        ),
        clock(),
    )

    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_SESSION)
        .order_by(col(ChangeLog.id))
    ).all()
    assert [
        (row.entity_id, row.changed_by, row.action, row.old_values, row.new_values)
        for row in rows
    ] == [
        (
            flat.sessions["Breakfast"].id,
            flat.rabbi.id,
            ChangeAction.UPDATE,
            {
                "name": "Breakfast",
                "sort_order": 1,
                "is_on": False,
                "weight": "0.50",
                "closes_at": "07:00",
            },
            {
                "name": "Breakfast",
                "sort_order": 1,
                "is_on": True,
                "weight": "1.00",
                "closes_at": "07:00",
            },
        ),
        (
            flat.sessions["Dinner"].id,
            flat.rabbi.id,
            ChangeAction.UPDATE,
            {
                "name": "Dinner",
                "sort_order": 3,
                "is_on": True,
                "weight": "1.00",
                "closes_at": "18:00",
            },
            {
                "name": "Dinner",
                "sort_order": 3,
                "is_on": False,
                "weight": "1.00",
                "closes_at": "18:00",
            },
        ),
    ]


def test_breakfast_can_count_as_three_quarters_of_a_meal(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Breakfast counts as half a meal
    WHEN  Hijam (manager) makes it count as 0.75 of a meal
    THEN  the meal sessions list Breakfast at 0.75, not rounded
    """
    service.save_meal_sessions(
        session, flat.hijam, sessions_in(flat, breakfast={"weight": "0.75"}), clock()
    )

    listed = service.list_meal_sessions(session, flat.maruf, clock())

    breakfast = listed[0]
    assert (breakfast.name, breakfast.weight) == ("Breakfast", Decimal("0.75"))


def test_a_new_home_gets_closing_times(
    session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN nobody has signed up
    WHEN  Rabbi Hasan signs up and creates "Our Flat"
    THEN  Breakfast closes at 7:00, Lunch at 12:00 and Dinner at 18:00
    """
    owner = sign_up_with_new_code(session, redis_client, clock)

    rows = session.exec(
        select(MealSession).where(MealSession.home_id == owner.home_id)
    ).all()
    assert sorted((row.closes_at, row.name) for row in rows) == [
        (time(7), "Breakfast"),
        (time(12), "Lunch"),
        (time(18), "Dinner"),
    ]


def test_a_closing_time_change_shows_in_todays_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Lunch closes at 12:00
    WHEN  Hijam (manager) makes it close at 12:30
    THEN  today's meals give Lunch's closing time as 12:30
    """
    service.save_meal_sessions(
        session,
        flat.hijam,
        sessions_in(flat, lunch={"closes_at": time(12, 30)}),
        clock(),
    )

    today = service.todays_meals(session, flat.maruf, clock())

    assert [(each.name, each.closes_at) for each in today.sessions] == [
        ("Lunch", time(12, 30)),
        ("Dinner", time(18)),
    ]


def test_member_logs_two_and_a_half_own_dinners(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN nobody has dinner today
    WHEN  Maruf sets his dinner to 2.5 own meals and 1 guest
    THEN  his total today and dinner's Cook for are both 3.5
    """
    saved = service.save_meal_entry(
        session,
        flat.maruf,
        meals(flat, flat.maruf, "Dinner", own="2.5", guests="1"),
        clock(),
    )

    assert (saved.own, saved.member_total, saved.cook_for) == (
        Decimal("2.5"),
        Decimal("3.5"),
        Decimal("3.5"),
    )


def test_todays_meals_lock_a_closed_session_for_members_only(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 12:30 pm on 21 Nov; Lunch has closed, Dinner hasn't; nothing
          is confirmed
    WHEN  Maruf (member) and Hijam (manager) ask for today's meals
    THEN  lunch is locked for Maruf and dinner isn't; nothing is locked for
          Hijam
    """
    clock.advance(timedelta(hours=2, minutes=30))

    marufs = service.todays_meals(session, flat.maruf, clock())
    hijams = service.todays_meals(session, flat.hijam, clock())

    assert [(each.name, each.locked) for each in marufs.sessions] == [
        ("Lunch", True),
        ("Dinner", False),
    ]
    assert [each.locked for each in hijams.sessions] == [False, False]


def test_manager_confirms_every_session_on_for_a_range(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Lunch and Dinner are on, Breakfast off; nothing is confirmed
    WHEN  Hijam (manager) confirms 15 to 17 Nov, naming no session
    THEN  lunch and dinner of each of those dates are confirmed by him, and
          breakfast isn't
    """
    confirmed = service.confirm_days(
        session,
        flat.hijam,
        ConfirmIn(served_on=date(2026, 11, 15), until=date(2026, 11, 17)),
        clock(),
    )

    kinds = {each.id: each.name for each in flat.sessions.values()}
    assert sorted(
        (day.served_on.day, kinds[day.meal_session_id], day.confirmed_by)
        for day in confirmed.days
    ) == [
        (day, kind, "Hijam Shusil")
        for day in (15, 16, 17)
        for kind in ("Dinner", "Lunch")
    ]


def test_confirming_a_range_keeps_earlier_confirmations(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) confirmed lunch on 16 Nov
    WHEN  Hijam (manager) confirms 15 to 17 Nov
    THEN  lunch on 16 Nov is still confirmed by Rabbi; the rest by Hijam
    """
    lunch = flat.sessions["Lunch"]
    service.confirm_days(
        session,
        flat.rabbi,
        confirm(flat, "Lunch", served_on=date(2026, 11, 16)),
        clock(),
    )

    confirmed = service.confirm_days(
        session,
        flat.hijam,
        ConfirmIn(served_on=date(2026, 11, 15), until=date(2026, 11, 17)),
        clock(),
    )

    by = {
        (day.served_on.day, day.meal_session_id == lunch.id): day.confirmed_by
        for day in confirmed.days
    }
    assert by.pop((16, True)) == "Rabbi Hasan"
    assert set(by.values()) == {"Hijam Shusil"}


def test_a_range_past_today_is_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 21 Nov; nothing is confirmed
    WHEN  Hijam (manager) confirms 20 to 22 Nov
    THEN  it is refused (400): "Lunch on 22 Nov 2026 can't be confirmed yet.",
          and nothing is confirmed
    """
    with pytest.raises(HTTPException) as refused:
        service.confirm_days(
            session,
            flat.hijam,
            ConfirmIn(served_on=date(2026, 11, 20), until=date(2026, 11, 22)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Lunch on 22 Nov 2026 can't be confirmed yet.",
    )
    assert session.exec(select(MealSessionDay)).all() == []


def test_manager_undoes_lunch_before_it_closes(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has 1 lunch today; Hijam (manager) confirmed lunch at 10 am
    WHEN  Hijam undoes lunch, still at 10 am (lunch closes at 12:00)
    THEN  lunch is waiting again, Maruf's lunch is no longer billable, and the
          history has the confirmation and then the undo, both by Hijam
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    lunch = flat.sessions["Lunch"]
    service.confirm_days(session, flat.hijam, confirm(flat, lunch.name), clock())

    undone = service.undo_confirm(
        session,
        flat.hijam,
        MealDayKeyIn(meal_session_id=lunch.id, served_on=TODAY),
        clock(),
    )

    [day] = undone.days
    assert (day.confirmed_by, day.confirmed_at) == (None, None)
    assert (undone.billable, undone.billable_meals) == ([], 0)
    rows = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_SESSION_DAY)
    ).all()
    assert [
        (row.changed_by, row.action, row.old_values, row.new_values) for row in rows
    ] == [
        (
            flat.hijam.id,
            ChangeAction.CREATE,
            None,
            {"confirmed_at": "2026-11-21T04:00:00+00:00"},
        ),
        (
            flat.hijam.id,
            ChangeAction.UPDATE,
            {"confirmed_at": "2026-11-21T04:00:00+00:00"},
            {"confirmed_at": None},
        ),
    ]


def test_undo_is_refused_once_the_session_closes(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam (manager) confirmed lunch today at 10 am; lunch closes at 12:00
    WHEN  he undoes it at 12:00
    THEN  it is refused (400): "Lunch closed at 12:00 pm, so its confirmation
          stays.", and lunch is still confirmed
    """
    lunch = flat.sessions["Lunch"]
    service.confirm_days(session, flat.hijam, confirm(flat, lunch.name), clock())
    clock.advance(timedelta(hours=2))

    with pytest.raises(HTTPException) as refused:
        service.undo_confirm(
            session,
            flat.hijam,
            MealDayKeyIn(meal_session_id=lunch.id, served_on=TODAY),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Lunch closed at 12:00 pm, so its confirmation stays.",
    )
    [day] = session.exec(select(MealSessionDay)).all()
    assert day.confirmed_by == flat.hijam.id


def test_a_member_changes_an_undone_session_again(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam (manager) confirmed lunch today, then undid it; lunch is open
          until 12:00 and it is 10 am
    WHEN  Maruf sets 2 lunches today
    THEN  they are saved
    """
    lunch = flat.sessions["Lunch"]
    service.confirm_days(session, flat.hijam, confirm(flat, lunch.name), clock())
    service.undo_confirm(
        session,
        flat.hijam,
        MealDayKeyIn(meal_session_id=lunch.id, served_on=TODAY),
        clock(),
    )

    saved = service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, own="2"), clock()
    )

    assert saved.own == 2


def test_todays_meals_offer_undo_only_before_closing(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam (manager) confirmed lunch today at 10 am; dinner is waiting;
          lunch closes at 12:00
    WHEN  today's meals are read by Hijam and Maruf at 10 am, and by Hijam at
          12:00
    THEN  only Hijam at 10 am may undo, and only lunch
    """
    lunch = flat.sessions["Lunch"]
    service.confirm_days(session, flat.hijam, confirm(flat, lunch.name), clock())

    def undoable(member: Membership) -> list[tuple[str, bool]]:
        today = service.todays_meals(session, member, clock())
        return [(each.name, each.can_undo) for each in today.sessions]

    at_ten = (undoable(flat.hijam), undoable(flat.maruf))
    clock.advance(timedelta(hours=2))

    assert (*at_ten, undoable(flat.hijam)) == (
        [("Lunch", True), ("Dinner", False)],
        [("Lunch", False), ("Dinner", False)],
        [("Lunch", False), ("Dinner", False)],
    )


# Lunch has closed for members at 12:30 pm in Dhaka (B36).
AFTER_LUNCH = datetime.combine(TODAY, time(6, 30), tzinfo=UTC)


def ask(
    flat: Flat,
    kind: str = "Lunch",
    own: str = "2",
    guests: str = "1",
) -> ChangeRequestIn:
    """A change to ask for today's meals in a session."""
    return ChangeRequestIn(
        meal_session_id=flat.sessions[kind].id,
        served_on=TODAY,
        own=Decimal(own),
        guests=Decimal(guests),
    )


def test_member_asks_to_change_a_closed_lunch(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has 1 lunch today; at 12:30 pm lunch has closed for him
    WHEN  he asks for 2 lunches and 1 guest
    THEN  his request is pending with those counts and the ones he has now,
          and the history has it, by him
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())

    asked = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)

    assert (asked.name, asked.session_name, asked.status) == (
        "Maruf",
        "Lunch",
        "pending",
    )
    assert (asked.own, asked.guests, asked.was_own, asked.was_guests) == (2, 1, 1, 0)
    rows = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_CHANGE_REQUEST)
    ).all()
    assert [(row.changed_by, row.action, row.new_values) for row in rows] == [
        (
            flat.maruf.id,
            ChangeAction.CREATE,
            {"own": "2.0", "guests": "1.0", "status": "pending"},
        )
    ]


def test_member_asks_to_change_an_earlier_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 10 am on 21 Nov; Maruf had 1 lunch yesterday, 20 Nov
    WHEN  he asks for 2 lunches and 1 guest on 20 Nov
    THEN  his request for 20 Nov is pending, with the 1 lunch he has now
    """
    yesterday = TODAY - timedelta(days=1)
    session.add(
        MealEntry(
            home_id=flat.home_id,
            membership_id=flat.maruf.id,
            meal_session_id=flat.sessions["Lunch"].id,
            served_on=yesterday,
            own=Decimal(1),
            guests=Decimal(0),
        )
    )
    session.flush()
    data = ask(flat).model_copy(update={"served_on": yesterday})

    asked = requests.ask_change(session, flat.maruf, data, clock())

    assert (asked.served_on, asked.status, asked.was_own) == (
        yesterday,
        "pending",
        1,
    )


def test_asking_while_the_meal_is_open_is_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 10 am: Maruf's lunch is open (it closes at 12:00)
    WHEN  he asks to change it
    THEN  it is refused (400): "Lunch is still open, so change it yourself."
    """
    with pytest.raises(HTTPException) as refused:
        requests.ask_change(session, flat.maruf, ask(flat), clock())

    assert refused.value.status_code == 400
    assert refused.value.detail == "Lunch is still open, so change it yourself."


def test_member_asks_to_change_a_confirmed_lunch(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 10 am; Hijam (manager) confirmed lunch, so it is locked for
          Maruf before it closes at 12:00
    WHEN  Maruf asks to change his lunch
    THEN  his request is pending
    """
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    asked = requests.ask_change(session, flat.maruf, ask(flat), clock())

    assert asked.status == "pending"


def test_a_second_open_request_for_one_meal_is_refused(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN at 12:30 pm Maruf asked to change his lunch; nobody has decided
    WHEN  he asks again
    THEN  it is refused (400): "You already asked to change Lunch on 21 Nov
          2026. Wait for the owner or a manager."
    """
    requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)

    with pytest.raises(HTTPException) as refused:
        requests.ask_change(session, flat.maruf, ask(flat, own="3"), AFTER_LUNCH)

    assert refused.value.status_code == 400
    assert refused.value.detail == (
        "You already asked to change Lunch on 21 Nov 2026. "
        "Wait for the owner or a manager."
    )


def test_member_asks_again_after_a_decline(session: Session, flat: Flat) -> None:
    """
    GIVEN at 12:30 pm Maruf asked to change his lunch, and it was declined
    WHEN  he asks again
    THEN  his new request is pending
    """
    first = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)
    hijam_id = flat.hijam.id
    declined = session.get_one(MealChangeRequest, first.id)
    declined.status = RequestStatus.DECLINED
    declined.decided_by, declined.decided_at = hijam_id, AFTER_LUNCH
    session.flush()

    again = requests.ask_change(session, flat.maruf, ask(flat, own="3"), AFTER_LUNCH)

    assert (again.status, again.own) == ("pending", 3)


def test_member_asks_again_after_an_approval(session: Session, flat: Flat) -> None:
    """
    GIVEN at 12:30 pm Maruf asked for 2 lunches, and Hijam approved it
    WHEN  he asks again, for 3
    THEN  his new request is pending
    """
    first = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)
    requests.decide_request(
        session, flat.hijam, first.id, approve=True, now=AFTER_LUNCH
    )

    again = requests.ask_change(session, flat.maruf, ask(flat, own="3"), AFTER_LUNCH)

    assert (again.status, again.own) == ("pending", 3)


def test_todays_meals_show_my_open_request(session: Session, flat: Flat) -> None:
    """
    GIVEN at 12:30 pm Maruf asked to change his lunch
    WHEN  Maruf and Rabbi (owner) see today's meals
    THEN  Maruf's lunch has his request pending and his dinner none; Rabbi
          sees none, as he asked for nothing
    """
    requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)

    marufs = service.todays_meals(session, flat.maruf, AFTER_LUNCH)
    rabbis = service.todays_meals(session, flat.rabbi, AFTER_LUNCH)

    assert [each.my_request for each in marufs.sessions] == ["pending", None]
    assert [each.my_request for each in rabbis.sessions] == [None, None]


def test_manager_approves_and_the_meal_changes(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf set 1 lunch today, confirmed by Hijam (manager) at 10 am;
          at 12:30 pm Maruf asks for 2 lunches and 1 guest
    WHEN  Hijam approves
    THEN  the request is approved; Maruf's lunch is 2 + 1, his billable
          meals follow (3), and the history has his entry's change and the
          approval, both by Hijam
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())
    asked = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)

    decided = requests.decide_request(
        session, flat.hijam, asked.id, approve=True, now=AFTER_LUNCH
    )

    assert decided.request.status == "approved"
    assert decided.entry is not None
    assert (decided.entry.own, decided.entry.guests, decided.entry.billable) == (
        2,
        1,
        3,
    )
    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.changed_by == flat.hijam.id)
        .where(
            col(ChangeLog.entity).in_(
                [ChangeEntity.MEAL_ENTRY, ChangeEntity.MEAL_CHANGE_REQUEST]
            )
        )
    ).all()
    assert sorted((row.entity, row.new_values) for row in rows) == [
        (
            ChangeEntity.MEAL_CHANGE_REQUEST,
            {"own": "2.0", "guests": "1.0", "status": "approved"},
        ),
        (ChangeEntity.MEAL_ENTRY, {"own": "2.0", "guests": "1.0", "sure": False}),
    ]


def test_manager_declines_and_the_meal_stays(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf set 1 lunch today at 10 am; at 12:30 pm he asks for 2
    WHEN  Hijam (manager) declines
    THEN  the request is declined by Hijam, no meal totals come back, and
          Maruf's lunch stays 1
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    asked = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)

    decided = requests.decide_request(
        session, flat.hijam, asked.id, approve=False, now=AFTER_LUNCH
    )

    assert (decided.request.status, decided.entry) == ("declined", None)
    assert decided.request.was_own == 1
    assert session.get_one(MealChangeRequest, asked.id).decided_by == flat.hijam.id


def test_a_decided_request_cant_be_decided_again(session: Session, flat: Flat) -> None:
    """
    GIVEN at 12:30 pm Maruf asked for 2 lunches, and Hijam (manager) approved
    WHEN  Rabbi (owner) declines it
    THEN  it is refused (400): "This request was already approved.", and it
          stays approved by Hijam
    """
    asked = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)
    requests.decide_request(
        session, flat.hijam, asked.id, approve=True, now=AFTER_LUNCH
    )

    with pytest.raises(HTTPException) as refused:
        requests.decide_request(
            session, flat.rabbi, asked.id, approve=False, now=AFTER_LUNCH
        )

    assert refused.value.status_code == 400
    assert refused.value.detail == "This request was already approved."
    kept = session.get_one(MealChangeRequest, asked.id)
    assert (kept.status, kept.decided_by) == ("approved", flat.hijam.id)


def test_a_refused_approval_leaves_the_request_open(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf set 1 lunch today at 10 am; at 12:30 pm he asks for 2; then
          lunch is turned off, so it takes no meals
    WHEN  Hijam (manager) approves, and the refused request ends
    THEN  it is refused (400), the request is still pending, and Maruf's
          lunch is still 1: the decision and the meal are one transaction
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    asked = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)
    flat.sessions["Lunch"].is_on = False
    session.commit()

    with pytest.raises(HTTPException) as refused:
        requests.decide_request(
            session, flat.hijam, asked.id, approve=True, now=AFTER_LUNCH
        )
    session.rollback()

    assert refused.value.status_code == 400
    assert session.get_one(MealChangeRequest, asked.id).status == "pending"
    entry = service.entry_of(session, flat.maruf.id, flat.sessions["Lunch"].id, TODAY)
    assert entry is not None
    assert entry.own == 1


def test_staff_see_every_open_request_and_a_member_only_theirs(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN at 12:30 pm Maruf and Sumi (members) each asked to change lunch;
          an earlier ask by Maruf was declined
    WHEN  Hijam (manager) and Maruf list the open requests
    THEN  Hijam sees Maruf's and Sumi's lunch asks; Maruf sees only his own;
          the declined one is in neither
    """
    sumi = new_member(session, flat.home_id, "Sumi", "+8801711000111")
    declined = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)
    requests.decide_request(
        session, flat.hijam, declined.id, approve=False, now=AFTER_LUNCH
    )
    requests.ask_change(session, flat.maruf, ask(flat, own="3"), AFTER_LUNCH)
    requests.ask_change(session, sumi, ask(flat), AFTER_LUNCH)

    hijams = requests.pending_requests(session, flat.hijam, AFTER_LUNCH)
    marufs = requests.pending_requests(session, flat.maruf, AFTER_LUNCH)

    assert sorted((each.name, each.own) for each in hijams) == [
        ("Maruf", 3),
        ("Sumi", 2),
    ]
    assert [(each.name, each.own) for each in marufs] == [("Maruf", 3)]


def test_todays_meals_show_my_latest_answer(session: Session, flat: Flat) -> None:
    """
    GIVEN at 12:30 pm Maruf's lunch ask was approved; then he asked again
          and that one was declined
    WHEN  Maruf sees today's meals, after the approval and after the decline
    THEN  his lunch shows "approved", then "declined"
    """
    first = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)
    requests.decide_request(
        session, flat.hijam, first.id, approve=True, now=AFTER_LUNCH
    )
    after_approval = service.todays_meals(session, flat.maruf, AFTER_LUNCH)
    second = requests.ask_change(
        session, flat.maruf, ask(flat, own="3"), AFTER_LUNCH + timedelta(minutes=1)
    )
    requests.decide_request(
        session, flat.hijam, second.id, approve=False, now=AFTER_LUNCH
    )

    after_decline = service.todays_meals(session, flat.maruf, AFTER_LUNCH)

    assert after_approval.sessions[0].my_request == "approved"
    assert after_decline.sessions[0].my_request == "declined"


def test_another_homes_requests_are_never_listed(session: Session, flat: Flat) -> None:
    """
    GIVEN Karim asked to change his lunch in "Old Fort", another home
    WHEN  Hijam (manager of "Our Flat") lists the open requests
    THEN  the list is empty
    """
    old_fort_request(session)

    listed = requests.pending_requests(session, flat.hijam, AFTER_LUNCH)

    assert listed == []


@pytest.mark.parametrize(
    ("served_on", "lunch_on", "refusal"),
    [
        pytest.param(TODAY, False, "Lunch is off in this home.", id="session off"),
        pytest.param(
            date(2026, 10, 31),
            True,
            "Maruf doesn't live in the home on 31 Oct 2026.",
            id="before his stay",
        ),
    ],
)
def test_asking_for_a_meal_that_cant_be_had_is_refused(
    session: Session, flat: Flat, served_on: date, lunch_on: bool, refusal: str
) -> None:
    """
    GIVEN Maruf lives in "Our Flat" from 1 Nov 2026; it is 12:30 pm
    WHEN  he asks to change lunch while it is off, or lunch on 31 Oct
    THEN  it is refused (400) with why, as saving would be
    """
    flat.sessions["Lunch"].is_on = lunch_on
    session.flush()
    data = ask(flat).model_copy(update={"served_on": served_on})

    with pytest.raises(HTTPException) as refused:
        requests.ask_change(session, flat.maruf, data, AFTER_LUNCH)

    assert (refused.value.status_code, refused.value.detail) == (400, refusal)


def test_member_ticks_im_eating_and_unticks_it(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10 am Maruf has 1 lunch today, confirmed by nobody yet
    WHEN  he ticks "✓ I'm eating" on it, then unticks it
    THEN  the answers say sure, then not; the history has both; his
          billable meals don't change
    """
    saved = service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf), clock()
    )
    ticked = service.save_meal_entry(
        session,
        flat.maruf,
        meals(flat, flat.maruf).model_copy(update={"sure": True}),
        clock(),
    )
    unticked = service.save_meal_entry(
        session,
        flat.maruf,
        meals(flat, flat.maruf).model_copy(update={"sure": False}),
        clock(),
    )

    assert (ticked.sure, unticked.sure) == (True, False)
    assert saved.billable == ticked.billable == unticked.billable
    rows = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
    ).all()
    assert [row.new_values for row in rows] == [
        {"own": "1.0", "guests": "0.0", "sure": False},
        {"own": "1.0", "guests": "0.0", "sure": True},
        {"own": "1.0", "guests": "0.0", "sure": False},
    ]


def test_a_save_without_sure_keeps_the_tick(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10 am Maruf ticked "✓ I'm eating" on his 1 lunch
    WHEN  Hijam (manager) changes Maruf's lunch to 2 from the grid, which
          sends no tick
    THEN  the lunch is 2 and still ticked
    """
    service.save_meal_entry(
        session,
        flat.maruf,
        meals(flat, flat.maruf).model_copy(update={"sure": True}),
        clock(),
    )

    changed = service.save_meal_entry(
        session, flat.hijam, meals(flat, flat.maruf, own="2"), clock()
    )

    assert (changed.own, changed.sure) == (2, True)


def test_todays_meals_show_who_is_eating(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10 am Maruf ticked "✓ I'm eating" on his lunch; Hijam has 1
          lunch, not ticked
    WHEN  Rabbi (owner) sees today's meals
    THEN  Maruf's lunch is ticked; Hijam's lunch and everyone's dinner are not
    """
    service.save_meal_entry(
        session,
        flat.maruf,
        meals(flat, flat.maruf).model_copy(update={"sure": True}),
        clock(),
    )
    service.save_meal_entry(session, flat.hijam, meals(flat, flat.hijam), clock())

    today = service.todays_meals(session, flat.rabbi, clock())

    assert {
        member.name: [count.sure for count in member.meals] for member in today.members
    } == {
        "Hijam Shusil": [False, False],
        "Maruf": [True, False],
        "Rabbi Hasan": [False, False],
    }


def lunch_default(session: Session, flat: Flat) -> None:
    """The home's default lunch of 1, for everyone."""
    session.add(
        MealDefault(
            home_id=flat.home_id,
            meal_session_id=flat.sessions["Lunch"].id,
            own=Decimal(1),
        )
    )
    session.flush()


def test_no_default_counts_on_an_away_day(session: Session, flat: Flat) -> None:
    """
    GIVEN the home's default lunch of 1; Maruf away 20-22 Nov, with no meal
          written (as for a session turned on while he is away)
    WHEN  the meals of 19-21 Nov are counted on 21 Nov
    THEN  Maruf's default counts on 19 Nov only; Rabbi's on all three days
    """
    lunch_default(session, flat)
    away_row(session, flat.maruf, "2026-11-20", "2026-11-22")

    found = service.meals_between(
        session, flat.home_id, date(2026, 11, 19), date(2026, 11, 22), TODAY
    )

    assert sorted(
        m.served_on.day for m in found if m.membership_id == flat.maruf.id
    ) == [19]
    assert sorted(
        m.served_on.day for m in found if m.membership_id == flat.rabbi.id
    ) == [
        19,
        20,
        21,
    ]


def test_confirming_writes_no_default_on_an_away_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch of 1; Maruf away today, with no meal
          written (as for a session turned on while he is away)
    WHEN  Hijam confirms today's lunch
    THEN  Rabbi's and Hijam's defaults are written as their meals; nothing
          is written for Maruf
    """
    lunch_default(session, flat)
    away_row(session, flat.maruf, "2026-11-21", "2026-11-23")

    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    written = session.exec(
        select(MealEntry.membership_id).where(MealEntry.served_on == TODAY)
    ).all()
    assert sorted(written) == sorted([flat.rabbi.id, flat.hijam.id])


def test_todays_meals_give_away_until_for_those_away_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov, Maruf is away 19-24 Nov and Hijam from 23 Nov
    WHEN  Rabbi reads today's meals
    THEN  Maruf is away until 24 Nov; Hijam and Rabbi aren't away
    """
    away_row(session, flat.maruf, "2026-11-19", "2026-11-24")
    away_row(session, flat.hijam, "2026-11-23", "2026-11-25")

    today = service.todays_meals(session, flat.rabbi, clock())

    assert {each.name: each.away_until for each in today.members} == {
        "Hijam Shusil": None,
        "Maruf": date(2026, 11, 24),
        "Rabbi Hasan": None,
    }


def test_todays_meals_list_away_days_from_today_to_the_month_end(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov: Maruf is away 20-22 Nov, Hijam 26 Nov-2 Dec, Sadia was
          away 10-15 Nov, Karim will be 1-3 Dec; Maruf's 28 Nov were
          cancelled and his 25 Nov wait as a request
    WHEN  Rabbi reads today's meals
    THEN  `away` lists Hijam's and Maruf's, earliest first, each with its id;
          the others are left out
    """
    sadia = new_member(session, flat.home_id, "Sadia", "+8801711000001")
    karim = new_member(session, flat.home_id, "Karim", "+8801711000002")
    hijams = away_row(session, flat.hijam, "2026-11-26", "2026-12-02")
    marufs = away_row(session, flat.maruf, "2026-11-20", "2026-11-22")
    away_row(session, sadia, "2026-11-10", "2026-11-15")
    away_row(session, karim, "2026-12-01", "2026-12-03")
    away_row(session, flat.maruf, "2026-11-28", "2026-11-28", AbsenceStatus.CANCELLED)
    away_row(session, flat.maruf, "2026-11-25", "2026-11-25", AbsenceStatus.PENDING)

    today = service.todays_meals(session, flat.rabbi, clock())

    assert [
        (each.id, each.membership_id, each.first_day, each.last_day)
        for each in today.away
    ] == [
        (marufs.id, flat.maruf.id, date(2026, 11, 20), date(2026, 11, 22)),
        (hijams.id, flat.hijam.id, date(2026, 11, 26), date(2026, 12, 2)),
    ]


def test_todays_meals_leave_out_away_days_of_members_not_living_here_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov, Lina moves in on 25 Nov and is away 27-28 Nov
    WHEN  Rabbi reads today's meals
    THEN  her away days aren't listed: she doesn't live here today
    """
    lina = new_member(
        session, flat.home_id, "Lina", "+8801711000003", joined_on=date(2026, 11, 25)
    )
    away_row(session, lina, "2026-11-27", "2026-11-28")

    today = service.todays_meals(session, flat.rabbi, clock())

    assert today.away == []


def answer(
    session: Session,
    flat: Flat,
    member: Membership,
    kind: str,
    day: str,
    clock: MovableClock,
    own: str = "1",
    sure: bool | None = True,
) -> None:
    """``member`` answers ``kind`` on ``day``: eating 1, or Not eating with own 0."""
    service.put_entry(
        session,
        member,
        member,
        flat.sessions[kind].id,
        date.fromisoformat(day),
        own=Decimal(own),
        sure=sure,
        now=clock(),
    )
    session.flush()


def test_my_planned_until_is_my_last_answered_day_after_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov, Rabbi answered eating today, Not eating at lunch on
          24 Nov and eating at dinner on 26 Nov
    WHEN  Rabbi reads today's meals
    THEN  his last planned day is 26 Nov
    """
    answer(session, flat, flat.rabbi, "Lunch", "2026-11-21", clock)
    answer(session, flat, flat.rabbi, "Lunch", "2026-11-24", clock, own="0")
    answer(session, flat, flat.rabbi, "Dinner", "2026-11-26", clock)

    today = service.todays_meals(session, flat.rabbi, clock())

    assert today.my_planned_until == date(2026, 11, 26)


@pytest.mark.parametrize(
    "given",
    [
        lambda session, flat, clock: (
            answer(session, flat, flat.rabbi, "Lunch", "2026-11-24", clock, own="0"),
            away_row(session, flat.rabbi, "2026-11-24", "2026-11-25"),
        ),
        lambda session, flat, clock: answer(
            session, flat, flat.rabbi, "Breakfast", "2026-11-24", clock
        ),
        lambda session, flat, clock: answer(
            session, flat, flat.rabbi, "Lunch", "2026-11-24", clock, own="2", sure=None
        ),
        lambda session, flat, clock: answer(
            session, flat, flat.maruf, "Lunch", "2026-11-24", clock
        ),
        lambda session, flat, clock: None,
    ],
    ids=[
        "on my away days",
        "in an off session",
        "saved, not answered",
        "another member's",
        "nothing",
    ],
)
def test_my_planned_until_counts_my_answers_in_sessions_on_off_my_away_days(
    session: Session, flat: Flat, clock: MovableClock, given: object
) -> None:
    """
    GIVEN on 21 Nov, the only meal after today is Rabbi's on his away days,
          or in Breakfast (off), or saved as 2 without an answer, or
          Maruf's; or there is none
    WHEN  Rabbi reads today's meals
    THEN  he has no planned day
    """
    given(session, flat, clock)  # type: ignore[operator]

    today = service.todays_meals(session, flat.rabbi, clock())

    assert today.my_planned_until is None


def test_my_planned_until_is_null_for_someone_not_living_here_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN on 21 Nov, Lina moves in on 25 Nov and answered eating on 26 Nov
    WHEN  Lina reads today's meals
    THEN  she has no planned day: she doesn't live here today
    """
    lina = new_member(
        session, flat.home_id, "Lina", "+8801711000003", joined_on=date(2026, 11, 25)
    )
    answer(session, flat, lina, "Lunch", "2026-11-26", clock)

    today = service.todays_meals(session, lina, clock())

    assert today.my_planned_until is None


@pytest.mark.parametrize(
    ("own", "sure"),
    [("2", None), ("1", True), ("0", True)],
    ids=["a count", "I'm eating", "not eating"],
)
def test_a_member_cant_change_their_own_meals_on_an_away_day(
    session: Session, flat: Flat, clock: MovableClock, own: str, sure: bool | None
) -> None:
    """
    GIVEN Maruf is away 21-22 Nov; it is 10:00 on 21 Nov
    WHEN  he sets today's lunch to 2, or says ✓ I'm eating, or ✗
    THEN  it is refused with 400 "You're away on 21 Nov 2026. Shorten your
          away days first."; nothing is saved
    """
    away_row(session, flat.maruf, "2026-11-21", "2026-11-22")
    data = meals(flat, flat.maruf, own=own).model_copy(update={"sure": sure})

    with pytest.raises(HTTPException) as refused:
        service.save_meal_entry(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "You're away on 21 Nov 2026. Shorten your away days first.",
    )
    assert (
        service.entry_of(session, flat.maruf.id, flat.sessions["Lunch"].id, TODAY)
        is None
    )


def test_the_owner_still_changes_an_away_members_meal(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf is away 21-22 Nov; it is 10:00 on 21 Nov
    WHEN  Rabbi (owner) sets Maruf's lunch today to 1
    THEN  it is saved
    """
    away_row(session, flat.maruf, "2026-11-21", "2026-11-22")

    saved = service.save_meal_entry(
        session, flat.rabbi, meals(flat, flat.maruf), clock()
    )

    assert saved.own == Decimal(1)


def test_a_member_can_still_ask_to_change_on_an_away_day(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN Maruf is away 21-22 Nov; lunch closed at noon on 21 Nov
    WHEN  at 12:30 he asks to change today's lunch to 2 and 1 guest
    THEN  the request is saved, waiting for the owner or a manager
    """
    away_row(session, flat.maruf, "2026-11-21", "2026-11-22")

    asked = requests.ask_change(session, flat.maruf, ask(flat), AFTER_LUNCH)

    assert asked.status == RequestStatus.PENDING


def test_a_member_away_asks_to_change_an_open_meal(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf is away 21-22 Nov; it is 10 am, lunch is still open
    WHEN  he asks to change today's lunch to 2 and 1 guest
    THEN  the request is saved, waiting for the owner or a manager
    """
    away_row(session, flat.maruf, "2026-11-21", "2026-11-22")

    asked = requests.ask_change(session, flat.maruf, ask(flat), clock())

    assert asked.status == RequestStatus.PENDING


def test_todays_meals_never_carry_a_note(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf is away 21-22 Nov, "Visiting family"
    WHEN  Hijam reads today's meals
    THEN  they say Maruf is away until 22 Nov; the note is nowhere in them
    """
    days = away_row(session, flat.maruf, "2026-11-21", "2026-11-22")
    days.note = "Visiting family"
    session.flush()

    today = service.todays_meals(session, flat.hijam, clock())

    assert "Visiting family" not in today.model_dump_json()
    assert {each.name: each.away_until for each in today.members}["Maruf"] == date(
        2026, 11, 22
    )


def test_home_summary_shows_the_home_fund_the_cost_per_meal_and_groceries(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳200 of the home fund and Hijam ৳100; Maruf ate lunch
          and dinner today and Hijam lunch, confirmed: 3 billable meals;
          Rabbi bought ৳500 of groceries
    WHEN  Maruf reads the home's summary
    THEN  the home fund is ৳300, held by Hijam ৳100 and Rabbi ৳200;
          groceries are ৳500 over 3 meals, ৳500 ÷ 3 = ৳166.67 a meal
    """
    for holder, amount in ((flat.rabbi, "200"), (flat.hijam, "100")):
        holding(session, funds, holder, amount, clock)
        moved = HandoverIn.model_validate(
            {
                "id": uuid.uuid7(),
                "fund_id": funds.grocery.id,
                "to_fund_id": funds.home.id,
                "holder_id": holder.id,
                "from": "held",
                "occurred_on": TODAY,
                "amount": amount,
            }
        )
        ledger.record_handover(session, holder, moved, clock())
    for member, kind in [
        (flat.maruf, "Lunch"),
        (flat.maruf, "Dinner"),
        (flat.hijam, "Lunch"),
    ]:
        service.save_meal_entry(session, flat.rabbi, meals(flat, member, kind), clock())
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch", "Dinner"), clock())
    bought = groceries(a_receipt(session, flat.rabbi), amount=Decimal(500))
    ledger.record_groceries(session, flat.rabbi, bought, clock())

    summary = service.home_summary(session, flat.maruf, clock())

    assert summary.home_fund.total == Decimal("300.00")
    assert [(each.name, each.cash) for each in summary.home_fund.holders] == [
        ("Hijam Shusil", Decimal("100.00")),
        ("Rabbi Hasan", Decimal("200.00")),
    ]
    assert (summary.groceries, summary.billable_meals, summary.cost_per_meal) == (
        Decimal("500.00"),
        3,
        Decimal("166.67"),
    )


def test_home_summary_has_no_cost_per_meal_until_groceries(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has 1 lunch today, confirmed; no groceries are recorded
    WHEN  he reads the home's summary
    THEN  it has no cost per meal, 1 billable meal and ৳0 of groceries
    """
    service.save_meal_entry(session, flat.maruf, meals(flat, flat.maruf), clock())
    service.confirm_days(session, flat.hijam, confirm(flat, "Lunch"), clock())

    summary = service.home_summary(session, flat.maruf, clock())

    assert (summary.cost_per_meal, summary.billable_meals, summary.groceries) == (
        None,
        1,
        0,
    )
