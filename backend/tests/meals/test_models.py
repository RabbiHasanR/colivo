from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.accounts.models import Membership, Person
from app.modules.homes.models import Home
from app.modules.meals.models import (
    Absence,
    AbsenceStatus,
    MealChangeRequest,
    MealDefault,
    MealEntry,
    MealSession,
    MealSessionDay,
    MealSessionWeight,
    RequestStatus,
)
from tests.meals.conftest import Flat


def our_flat(session: Session) -> Home:
    """Save "Our Flat" (first month November 2026)."""
    home = Home(code="OF-4827", name="Our Flat", first_month=date(2026, 11, 1))
    session.add(home)
    session.flush()
    return home


@pytest.mark.parametrize("removed", [False, True], ids=["both on", "first removed"])
def test_database_keeps_session_names_unique_ignoring_case(
    session: Session, removed: bool
) -> None:
    """
    GIVEN "Our Flat" has a session "Lunch", removed or not
    WHEN  a session "lunch" is saved for it, past the service
    THEN  the database refuses it while "Lunch" is not removed, and keeps it
          once "Lunch" is removed
    """
    home = our_flat(session)
    session.add(
        MealSession(
            home_id=home.id,
            name="Lunch",
            sort_order=1,
            is_on=not removed,
            closes_at=time(12),
            removed_at=datetime(2026, 11, 20, tzinfo=UTC) if removed else None,
        )
    )
    session.flush()

    session.add(
        MealSession(
            home_id=home.id, name="lunch", sort_order=2, is_on=True, closes_at=time(12)
        )
    )

    if removed:
        session.flush()
    else:
        with pytest.raises(IntegrityError):
            session.flush()


@pytest.mark.parametrize(
    "changes",
    [{"name": "   "}, {"name": "x" * 31}, {"sort_order": 0}],
    ids=["blank name", "31 characters", "order 0"],
)
def test_database_refuses_a_session_it_cant_keep(
    session: Session, changes: dict[str, Any]
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  a session with a blank name, a name of 31 characters or order 0 is
          saved, past the service
    THEN  the database refuses it
    """
    home = our_flat(session)
    fields: dict[str, Any] = {
        "home_id": home.id,
        "name": "Evening snack",
        "sort_order": 4,
        "is_on": True,
        "closes_at": time(17),
    }

    session.add(MealSession(**(fields | changes)))

    with pytest.raises(IntegrityError):
        session.flush()


def lunch_entry(session: Session, **changes: Any) -> MealEntry:
    """Maruf's lunch on 21 Nov 2026 in "Our Flat": 1 own meal, with changes."""
    home = our_flat(session)
    person = Person(phone="+8801812345678")
    session.add(person)
    session.flush()
    maruf = Membership(home_id=home.id, person_id=person.id, name="Maruf")
    lunch = MealSession(
        home_id=home.id, name="Lunch", sort_order=1, is_on=True, closes_at=time(12)
    )
    session.add_all([maruf, lunch])
    session.flush()
    fields: dict[str, Any] = {
        "home_id": home.id,
        "membership_id": maruf.id,
        "meal_session_id": lunch.id,
        "served_on": date(2026, 11, 21),
        "own": Decimal(1),
    }
    return MealEntry(**(fields | changes))


def test_database_allows_one_entry_per_member_date_and_session(
    session: Session,
) -> None:
    """
    GIVEN Maruf's lunch on 21 Nov 2026 is saved
    WHEN  a second lunch for him that day is saved, past the service
    THEN  the database refuses it
    """
    entry = lunch_entry(session)
    session.add(entry)
    session.flush()

    session.add(
        MealEntry(
            home_id=entry.home_id,
            membership_id=entry.membership_id,
            meal_session_id=entry.meal_session_id,
            served_on=entry.served_on,
            own=Decimal("0.5"),
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"guests": Decimal(-1)}, id="guests below 0"),
        pytest.param({"guests": Decimal("0.3")}, id="guests off half steps"),
    ],
)
def test_database_refuses_own_and_guests_off_their_steps(
    session: Session, changes: dict[str, Decimal]
) -> None:
    """
    GIVEN Maruf's lunch on 21 Nov 2026
    WHEN  it is saved with guest meals below 0 or off half steps, past the API
    THEN  the database refuses it
    """
    session.add(lunch_entry(session, **changes))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize("own", ["10.5", "2.3"], ids=["over 10", "off half steps"])
def test_the_database_refuses_own_meals_above_10_or_off_half_steps(
    session: Session, own: str
) -> None:
    """
    GIVEN Maruf's lunch on 21 Nov 2026
    WHEN  it is saved with 10.5 or 2.3 own meals, past the API
    THEN  the database refuses it
    """
    session.add(lunch_entry(session, own=Decimal(own)))

    with pytest.raises(IntegrityError):
        session.flush()


def lunch_weight(session: Session, **changes: Any) -> MealSessionWeight:
    """Lunch in "Our Flat" counting as 1 meal from 1 Nov 2026, with changes."""
    home = our_flat(session)
    lunch = MealSession(
        home_id=home.id, name="Lunch", sort_order=1, is_on=True, closes_at=time(12)
    )
    session.add(lunch)
    session.flush()
    fields: dict[str, Any] = {
        "home_id": home.id,
        "meal_session_id": lunch.id,
        "starts_on": date(2026, 11, 1),
        "weight": Decimal(1),
    }
    return MealSessionWeight(**(fields | changes))


@pytest.mark.parametrize("weight", ["0", "-1", "10.01"])
def test_the_database_refuses_a_weight_of_0_or_above_10(
    session: Session, weight: str
) -> None:
    """
    GIVEN lunch in "Our Flat"
    WHEN  its weight is saved as 0, below 0 or above 10, past the service
    THEN  the database refuses it
    """
    session.add(lunch_weight(session, weight=Decimal(weight)))

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_refuses_a_weight_that_starts_after_the_1st(
    session: Session,
) -> None:
    """
    GIVEN lunch in "Our Flat"
    WHEN  a weight starting on 15 Nov 2026 is saved, past the service
    THEN  the database refuses it: a weight covers whole months
    """
    session.add(lunch_weight(session, starts_on=date(2026, 11, 15)))

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_allows_one_weight_per_session_and_month(session: Session) -> None:
    """
    GIVEN lunch counts as 1 meal from 1 Nov 2026
    WHEN  a second weight for lunch from 1 Nov is saved, past the service
    THEN  the database refuses it
    """
    weight = lunch_weight(session)
    session.add(weight)
    session.flush()

    session.add(
        MealSessionWeight(
            home_id=weight.home_id,
            meal_session_id=weight.meal_session_id,
            starts_on=weight.starts_on,
            weight=Decimal("0.5"),
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


def dinner_day(session: Session, **changes: Any) -> MealSessionDay:
    """Dinner on 21 Nov 2026 in "Our Flat", with no home guests, with changes."""
    home = our_flat(session)
    dinner = MealSession(
        home_id=home.id, name="Dinner", sort_order=2, is_on=True, closes_at=time(18)
    )
    session.add(dinner)
    session.flush()
    fields: dict[str, Any] = {
        "home_id": home.id,
        "meal_session_id": dinner.id,
        "served_on": date(2026, 11, 21),
    }
    return MealSessionDay(**(fields | changes))


def test_database_allows_one_session_day_per_date(session: Session) -> None:
    """
    GIVEN dinner on 21 Nov 2026 has its day row
    WHEN  a second row for dinner that day is saved, past the service
    THEN  the database refuses it
    """
    day = dinner_day(session)
    session.add(day)
    session.flush()

    session.add(
        MealSessionDay(
            home_id=day.home_id,
            meal_session_id=day.meal_session_id,
            served_on=day.served_on,
            home_guests=1,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_refuses_negative_home_guests(session: Session) -> None:
    """
    GIVEN dinner on 21 Nov 2026 in "Our Flat"
    WHEN  it is saved with minus 1 home guests, past the API
    THEN  the database refuses it
    """
    session.add(dinner_day(session, home_guests=-1))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize("who", [True, False], ids=["who only", "when only"])
def test_database_keeps_who_and_when_confirmed_together(
    session: Session, who: bool
) -> None:
    """
    GIVEN dinner on 21 Nov 2026 in "Our Flat", and Hijam who lives there
    WHEN  it is saved with who confirmed it but not when, or when but not
          who, past the service
    THEN  the database refuses it
    """
    day = dinner_day(session)
    person = Person(phone="+8801911223344")
    session.add(person)
    session.flush()
    hijam = Membership(home_id=day.home_id, person_id=person.id, name="Hijam Shusil")
    session.add(hijam)
    session.flush()
    if who:
        day.confirmed_by = hijam.id
    else:
        day.confirmed_at = datetime(2026, 11, 21, 10, tzinfo=UTC)
    session.add(day)

    with pytest.raises(IntegrityError):
        session.flush()


def lunch_request(session: Session, **changes: Any) -> MealChangeRequest:
    """Maruf's pending ask for 2 lunches on 21 Nov 2026, with changes."""
    entry = lunch_entry(session)
    session.add(entry)
    session.flush()
    fields: dict[str, Any] = {
        "home_id": entry.home_id,
        "membership_id": entry.membership_id,
        "meal_session_id": entry.meal_session_id,
        "served_on": entry.served_on,
        "own": Decimal(2),
        "guests": Decimal(0),
        "requested_at": datetime(2026, 11, 21, 6, 30, tzinfo=UTC),
    }
    return MealChangeRequest(**(fields | changes))


def test_database_keeps_one_open_request_per_meal(session: Session) -> None:
    """
    GIVEN Maruf's ask to change lunch on 21 Nov 2026, and a declined one
          beside it
    WHEN  a second pending ask for that lunch is saved, past the service
    THEN  the database keeps the declined one but refuses the second pending
    """
    pending = lunch_request(session)
    declined = MealChangeRequest(
        **pending.model_dump(exclude={"id", "status", "decided_by", "decided_at"}),
        status=RequestStatus.DECLINED,
        decided_by=pending.membership_id,
        decided_at=pending.requested_at,
    )
    session.add_all([pending, declined])
    session.flush()

    session.add(
        MealChangeRequest(**pending.model_dump(exclude={"id", "own"}), own=Decimal(3))
    )

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"own": Decimal("10.5")}, id="own over 10"),
        pytest.param({"guests": Decimal("0.3")}, id="guests off half steps"),
        pytest.param({"status": "maybe"}, id="unknown status"),
        pytest.param({"status": RequestStatus.APPROVED}, id="approved, no decider"),
    ],
)
def test_database_refuses_a_request_it_cant_keep(
    session: Session, changes: dict[str, Any]
) -> None:
    """
    GIVEN Maruf's ask to change lunch on 21 Nov 2026
    WHEN  it is saved with own meals over 10, guests off half steps, an
          unknown status, or approved with nobody who decided, past the service
    THEN  the database refuses it
    """
    session.add(lunch_request(session, **changes))

    with pytest.raises(IntegrityError):
        session.flush()


def lunch_default(session: Session, **changes: Any) -> MealDefault:
    """Maruf's own default of 1 lunch in "Our Flat", with changes."""
    entry = lunch_entry(session)
    session.add(entry)
    session.flush()
    fields: dict[str, Any] = {
        "home_id": entry.home_id,
        "membership_id": entry.membership_id,
        "meal_session_id": entry.meal_session_id,
        "own": Decimal(1),
    }
    return MealDefault(**(fields | changes))


@pytest.mark.parametrize("whose", ["the home's", "Maruf's"])
def test_database_keeps_one_default_per_member_and_session(
    session: Session, whose: str
) -> None:
    """
    GIVEN the home's default lunch and Maruf's own default lunch
    WHEN  a second default lunch, the home's or Maruf's, is saved, past the
          service
    THEN  the database keeps the two but refuses the second of either
    """
    mine = lunch_default(session)
    homes = MealDefault(**mine.model_dump(exclude={"id", "membership_id"}))
    session.add_all([mine, homes])
    session.flush()
    second = homes if whose == "the home's" else mine

    session.add(MealDefault(**second.model_dump(exclude={"id", "own"}), own=Decimal(2)))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "own",
    [
        pytest.param(Decimal("10.5"), id="over 10"),
        pytest.param(Decimal(-1), id="below 0"),
        pytest.param(Decimal("0.3"), id="off half steps"),
    ],
)
def test_database_refuses_a_default_it_cant_keep(
    session: Session, own: Decimal
) -> None:
    """
    GIVEN Maruf's own default lunch
    WHEN  it is saved with own meals over 10, below 0 or off half steps, past
          the service
    THEN  the database refuses it
    """
    session.add(lunch_default(session, own=own))

    with pytest.raises(IntegrityError):
        session.flush()


def maruf_away(flat: Flat, **changes: Any) -> Absence:
    """Maruf's away days 21-23 Nov 2026, added by himself, with changes."""
    fields: dict[str, Any] = {
        "home_id": flat.home_id,
        "membership_id": flat.maruf.id,
        "first_day": date(2026, 11, 21),
        "last_day": date(2026, 11, 23),
        "created_by": flat.maruf.id,
    }
    return Absence(**(fields | changes))


def test_absence_last_day_not_before_first_day(session: Session, flat: Flat) -> None:
    """
    GIVEN away days from 21 Nov to 20 Nov
    WHEN  they are saved straight to the database
    THEN  the database refuses them
    """
    session.add(maruf_away(flat, last_day=date(2026, 11, 20)))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize("note", ["   ", "x" * 201], ids=["blank", "201 characters"])
def test_absence_note_check(session: Session, flat: Flat, note: str) -> None:
    """
    GIVEN away days with a blank note, or one of 201 characters
    WHEN  they are saved straight to the database
    THEN  the database refuses them
    """
    session.add(maruf_away(flat, note=note))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    ("status", "decided_at"),
    [
        (AbsenceStatus.DECLINED, None),
        (AbsenceStatus.PENDING, datetime(2026, 11, 21, 4, tzinfo=UTC)),
    ],
    ids=["who without when", "waiting but decided"],
)
def test_absence_decided_checks(
    session: Session, flat: Flat, status: AbsenceStatus, decided_at: datetime | None
) -> None:
    """
    GIVEN Maruf's away days decided by Hijam: declined with no time, or
          still waiting with one
    WHEN  they are saved straight to the database
    THEN  the database refuses them
    """
    session.add(
        maruf_away(flat, status=status, decided_by=flat.hijam.id, decided_at=decided_at)
    )

    with pytest.raises(IntegrityError):
        session.flush()
