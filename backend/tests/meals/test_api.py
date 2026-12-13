import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session, select

from app.modules.accounts import sessions
from app.modules.accounts.constants import SESSION_COOKIE
from app.modules.accounts.models import Membership, Person
from app.modules.homes.models import Home
from app.modules.meals import defaults, requests, service
from app.modules.meals.models import (
    Absence,
    AbsenceStatus,
    MealChangeRequest,
    MealDefault,
    MealSession,
    MealSessionDay,
)
from app.modules.meals.schemas import (
    ChangeRequestIn,
    ConfirmIn,
    MealDefaultIn,
    MealEntryIn,
    MyDefaultsIn,
)
from tests.accounts.test_api import maruf_body, member_of_old_fort, sign_up_owner
from tests.conftest import MovableClock
from tests.meals.conftest import TODAY as TODAY_DATE
from tests.meals.conftest import Flat

# Meals tests run at 10 am in Dhaka on 21 Nov 2026 (tests/meals/conftest.py).
TODAY = "2026-11-21"


def log_in_as(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    phone: str,
) -> None:
    """Log the client in as the person with ``phone`` (E.164)."""
    person = session.exec(select(Person).where(Person.phone == phone)).one()
    token = sessions.create_session(redis_client, person.id, clock())
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, token)


def add_maruf(client: TestClient) -> str:
    """The logged-in owner adds Maruf, living there from today; his membership id."""
    return client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]


def session_id(today: dict[str, Any], kind: str) -> str:
    """The id of a session in today's meals."""
    return next(each["id"] for each in today["sessions"] if each["name"] == kind)


def test_member_logs_todays_meals_and_sees_cook_for(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", where Rabbi (the owner) and Maruf live from today, with
          the starting default of 1 for lunch (B54)
    WHEN  Maruf sets his own lunch to 1 for today
    THEN  today's meals list Maruf with lunch 1, and lunch's Cook for is 2:
          his 1 and Rabbi's default 1
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = add_maruf(client)
    log_in_as(client, session, redis_client, clock, "+8801812345678")
    lunch = session_id(client.get("/api/v1/meals/today").json()["data"], "Lunch")

    saved = client.put(
        "/api/v1/meal-entries",
        json={
            "membership_id": maruf_id,
            "meal_session_id": lunch,
            "served_on": TODAY,
            "own": "1",
            "guests": "0",
        },
    )
    today = client.get("/api/v1/meals/today").json()["data"]

    assert saved.status_code == 200
    assert today["date"] == TODAY
    [maruf] = [each for each in today["members"] if each["name"] == "Maruf"]
    assert {meal["meal_session_id"]: Decimal(meal["own"]) for meal in maruf["meals"]}[
        lunch
    ] == Decimal(1)
    assert next(
        Decimal(each["cook_for"]) for each in today["sessions"] if each["id"] == lunch
    ) == Decimal(2)
    assert today["my_membership_id"] == maruf_id


def log_in_member(
    client: TestClient, redis_client: Redis, clock: MovableClock, member: Membership
) -> None:
    """Log the client in as ``member``."""
    token = sessions.create_session(redis_client, member.person_id, clock())
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, token)


def entry_body(
    flat: Flat, member: Membership, kind: str, **changes: Any
) -> dict[str, Any]:
    """The body of PUT /meal-entries: one own meal today, with changes."""
    return {
        "membership_id": str(member.id),
        "meal_session_id": str(flat.sessions[kind].id),
        "served_on": TODAY,
        "own": "1",
        "guests": "0",
    } | changes


def test_saving_meals_answers_with_the_entry_and_the_days_totals(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN today Rabbi has 1 lunch and Hijam 1 dinner; Maruf is logged in
    WHEN  he sets his lunch to 1 own meal and 1 guest
    THEN  it answers 200 with his entry, his 2 meals today, lunch's Cook for
          of 3 and the day's 4
    """
    for member, kind in (
        (flat.rabbi, "Lunch"),
        (flat.hijam, "Dinner"),
    ):
        service.save_meal_entry(
            session,
            member,
            MealEntryIn(
                membership_id=member.id,
                meal_session_id=flat.sessions[kind].id,
                served_on=TODAY_DATE,
                own=Decimal(1),
            ),
            clock(),
        )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Lunch", guests="1"),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert (data["membership_id"], data["served_on"]) == (str(flat.maruf.id), TODAY)
    assert [
        Decimal(data[field])
        for field in ("own", "guests", "member_total", "cook_for", "cook_for_total")
    ] == [Decimal(1), Decimal(1), Decimal(2), Decimal(3), Decimal(4)]


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"own": "2.3"}, id="own off half steps"),
        pytest.param({"own": "10.5"}, id="own over 10"),
        pytest.param({"own": "-0.5"}, id="own below 0"),
        pytest.param({"guests": "-1"}, id="guests below 0"),
        pytest.param({"guests": "0.3"}, id="guests off half steps"),
    ],
)
def test_saving_meals_answers_422_for_counts_off_their_steps(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    changes: dict[str, str],
) -> None:
    """
    GIVEN Maruf is logged in
    WHEN  he sends own meals below 0, above 10 or off half steps, or guest
          meals below 0 or off half steps
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Lunch", **changes),
    )

    assert response.status_code == 422


def test_saving_another_members_meals_answers_403_for_a_member(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf, a member, is logged in
    WHEN  he sets Hijam's lunch for today
    THEN  it answers 403: "You can change only your own meals."
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.hijam, "Lunch"),
    )

    assert (response.status_code, response.json()["message"]) == (
        403,
        "You can change only your own meals.",
    )


def test_todays_meals_answer_200_with_today_in_the_homes_time_zone(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN it's 1 am on 22 Nov 2026 in Dhaka (still 21 Nov in UTC); Maruf
          is logged in
    WHEN  he asks for today's meals
    THEN  it answers 200 with 22 Nov, Lunch and Dinner, and his own row
    """
    clock.now = datetime(2026, 11, 21, 19, 0, tzinfo=UTC)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/meals/today")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["date"] == "2026-11-22"
    assert [each["name"] for each in data["sessions"]] == ["Lunch", "Dinner"]
    assert data["my_membership_id"] == str(flat.maruf.id)


@pytest.mark.parametrize("whose", ["another home's", "nobody's"])
def test_saving_meals_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    whose: str,
) -> None:
    """
    GIVEN Maruf is logged in, and "Old Fort" is another home with its sessions
    WHEN  he sets his meals in Old Fort's lunch, or in a session id that
          doesn't exist
    THEN  it answers 404, and nothing about Old Fort is in the answer
    """
    old_fort = member_of_old_fort(session)
    service.add_meal_sessions(session, session.get_one(Home, old_fort.home_id))
    session.flush()
    other_lunch = session.exec(
        select(MealSession).where(
            MealSession.home_id == old_fort.home_id,
            MealSession.name == "Lunch",
        )
    ).one()
    session_id = other_lunch.id if whose == "another home's" else uuid.uuid7()
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Lunch", meal_session_id=str(session_id)),
    )

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Meal session not found.",
    )
    assert "Old Fort" not in response.text


def test_manager_changes_a_members_meals_on_the_grid(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager) is logged in; yesterday (20 Nov) has ended
    WHEN  he sets Maruf's lunch on 20 Nov to 1 own meal and 1 guest
    THEN  the save answers 200, and November's grid shows Maruf's "1+1"
          that day, a day total of 2, a Month of 2 in his lunch column, and
          2 in all
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    lunch = str(flat.sessions["Lunch"].id)

    saved = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Lunch", served_on="2026-11-20", guests="1"),
    )
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"})

    assert saved.status_code == 200
    assert grid.status_code == 200
    data = grid.json()["data"]
    [entry] = [
        each
        for each in data["entries"]
        if each["membership_id"] == str(flat.maruf.id)
        and each["served_on"] == "2026-11-20"
    ]
    assert (Decimal(entry["own"]), Decimal(entry["guests"])) == (1, 1)
    day_totals = {
        each["served_on"]: Decimal(each["total"]) for each in data["day_totals"]
    }
    assert day_totals["2026-11-20"] == 2
    columns = {
        (each["membership_id"], each["meal_session_id"]): Decimal(each["total"])
        for each in data["column_totals"]
    }
    assert columns[(str(flat.maruf.id), lunch)] == 2
    assert Decimal(data["total"]) == 2


@pytest.mark.parametrize(
    ("params", "month"),
    [({"month": "2026-11-01"}, "2026-11-01"), ({}, "2026-12-01")],
    ids=["November", "no month: this month"],
)
def test_meal_grid_answers_200_with_the_month(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    params: dict[str, str],
    month: str,
) -> None:
    """
    GIVEN Maruf (member) is logged in; it's 1 Dec 2026 in the home
    WHEN  he reads the meal grid for November, or with no month
    THEN  it answers 200 with that month, or this month
    """
    clock.advance(timedelta(days=10))
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/meals", params=params)

    assert response.status_code == 200
    assert response.json()["data"]["month"] == month


@pytest.mark.parametrize(
    "month",
    ["2026-12-01", "2026-10-01", "2026-11-15"],
    ids=["after this month", "before the first month", "not a 1st"],
)
def test_meal_grid_answers_400_for_a_month_not_offered(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    month: str,
) -> None:
    """
    GIVEN "Our Flat" starts in November 2026; it's 21 Nov 2026 there
    WHEN  Maruf asks for December 2026, October 2026, or 15 Nov 2026
    THEN  it answers 400: "Choose a month from November 2026 to November 2026."
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/meals", params={"month": month})

    assert (response.status_code, response.json()["message"]) == (
        400,
        "Choose a month from November 2026 to November 2026.",
    )


def test_meal_grid_answers_422_for_a_month_that_isnt_a_date(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he asks for the month "November"
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/meals", params={"month": "November"})

    assert response.status_code == 422


def test_saving_meals_answers_404_for_another_homes_member(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in; Karim is in "Old Fort"
    WHEN  he sets Karim's lunch today, in Old Fort's lunch
    THEN  it answers 404, and nothing about Karim or Old Fort is in the answer
    """
    karim = member_of_old_fort(session)
    service.add_meal_sessions(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort_lunch = session.exec(
        select(MealSession).where(
            MealSession.home_id == karim.home_id,
            MealSession.name == "Lunch",
        )
    ).one()
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.hijam, "Lunch")
        | {"membership_id": str(karim.id), "meal_session_id": str(old_fort_lunch.id)},
    )

    assert response.status_code == 404
    assert "Karim" not in response.text
    assert "Old Fort" not in response.text


def test_manager_confirms_a_session_and_its_meals_count(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager) is logged in; Maruf has 1 dinner today
    WHEN  Hijam sets 1 home guest at dinner today, then confirms dinner
    THEN  November's grid shows dinner today confirmed by Hijam with 1 home
          guest, Maruf's 1 billable meal, and the home's 1 billable meal
          (the home guest is not billable)
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    dinner = str(flat.sessions["Dinner"].id)
    client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Dinner"),
    )

    guests = client.put("/api/v1/meal-days", json=home_guests_body(flat))
    confirmed = client.post(
        "/api/v1/meal-days/confirm",
        json={"served_on": TODAY, "meal_session_ids": [dinner]},
    )
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"})

    assert (guests.status_code, confirmed.status_code) == (200, 200)
    data = grid.json()["data"]
    [day] = [
        each
        for each in data["days"]
        if each["meal_session_id"] == dinner and each["served_on"] == TODAY
    ]
    assert (day["home_guests"], day["confirmed_by"]) == (1, "Hijam Shusil")
    billable = {
        each["membership_id"]: Decimal(each["billable"]) for each in data["members"]
    }
    assert billable[str(flat.maruf.id)] == 1
    assert Decimal(data["billable_meals"]) == 1


def home_guests_body(
    flat: Flat, guests: float = 1, session_id: uuid.UUID | None = None
) -> dict[str, Any]:
    """The body of PUT /meal-days: home guests at dinner today, or in a session."""
    return {
        "served_on": TODAY,
        "sessions": [
            {
                "meal_session_id": str(session_id or flat.sessions["Dinner"].id),
                "home_guests": guests,
            }
        ],
    }


def test_setting_home_guests_answers_200_for_a_manager(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he sets 1 home guest at dinner today
    THEN  it answers 200 "Home guests saved" with the day's home guests
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put("/api/v1/meal-days", json=home_guests_body(flat))

    assert response.status_code == 200
    body = response.json()
    assert (body["success"], body["message"]) == (True, "Home guests saved")
    assert [day["home_guests"] for day in body["data"]] == [1]


def test_manager_sets_lunch_and_dinner_home_guests_in_one_request(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager) is logged in on 21 Nov, no home guests yet
    WHEN  he sets lunch 1 and dinner 2 in one request; then, with dinner
          turned off, lunch 2 and dinner 1
    THEN  the first answers 200 with lunch then dinner, the day's Cook for
          3 and the month's home guests 3; the second answers 400, and the
          grid still shows lunch 1
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    lunch = str(flat.sessions["Lunch"].id)
    dinner = str(flat.sessions["Dinner"].id)

    def guests(at_lunch: int, at_dinner: int) -> dict[str, Any]:
        return {
            "served_on": TODAY,
            "sessions": [
                {"meal_session_id": lunch, "home_guests": at_lunch},
                {"meal_session_id": dinner, "home_guests": at_dinner},
            ],
        }

    saved = client.put("/api/v1/meal-days", json=guests(1, 2))
    flat.sessions["Dinner"].is_on = False
    session.add(flat.sessions["Dinner"])
    session.flush()
    refused = client.put("/api/v1/meal-days", json=guests(2, 1))
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"})

    assert saved.status_code == 200
    days = saved.json()["data"]
    assert [(d["meal_session_id"], d["home_guests"]) for d in days] == [
        (lunch, 1),
        (dinner, 2),
    ]
    assert {(Decimal(d["cook_for_total"]), d["home_guests_total"]) for d in days} == {
        (Decimal(3), 3)
    }
    assert refused.status_code == 400
    [lunch_day] = [
        d
        for d in grid.json()["data"]["days"]
        if d["meal_session_id"] == lunch and d["served_on"] == TODAY
    ]
    assert lunch_day["home_guests"] == 1


def old_fort_session(session: Session, kind: str) -> MealSession:
    """A session of "Old Fort", another home (Karim's)."""
    karim = member_of_old_fort(session)
    service.add_meal_sessions(session, session.get_one(Home, karim.home_id))
    session.flush()
    return session.exec(
        select(MealSession).where(
            MealSession.home_id == karim.home_id, MealSession.name == kind
        )
    ).one()


def test_setting_home_guests_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in
    WHEN  he sets home guests at Old Fort's dinner today
    THEN  it answers 404, and Old Fort has no session day
    """
    old_fort_dinner = old_fort_session(session, "Dinner")
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(
        "/api/v1/meal-days",
        json=home_guests_body(flat, session_id=old_fort_dinner.id),
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    assert (
        session.exec(
            select(MealSessionDay).where(
                MealSessionDay.meal_session_id == old_fort_dinner.id
            )
        ).all()
        == []
    )


@pytest.mark.parametrize(
    "case",
    ["half a guest", "below 0", "no session", "a session twice"],
)
def test_setting_home_guests_answers_422_for_bad_sessions(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    case: str,
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he sets 1.5 or minus 1 home guests at dinner today, sends no
          session, or sends dinner twice
    THEN  it answers 422, and nothing is saved
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    dinner = home_guests_body(flat)["sessions"]
    body = {
        "half a guest": home_guests_body(flat, 1.5),
        "below 0": home_guests_body(flat, -1),
        "no session": home_guests_body(flat) | {"sessions": []},
        "a session twice": home_guests_body(flat) | {"sessions": dinner * 2},
    }[case]

    response = client.put("/api/v1/meal-days", json=body)

    assert response.status_code == 422
    assert response.json()["success"] is False


@pytest.mark.parametrize(
    ("kinds", "until", "status"),
    [
        (("Dinner",), None, 200),
        ((), None, 422),
        (("Dinner",), "2026-11-20", 422),
        (("Dinner",), "2026-12-01", 422),
    ],
    ids=["Dinner", "no sessions", "until before", "until next month"],
)
def test_confirming_answers_200_or_422_with_no_sessions(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    kinds: tuple[str, ...],
    until: str | None,
    status: int,
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he confirms dinner today, no session, or until a day before today or
          in the next month
    THEN  it answers 200 "Meals confirmed" with dinner confirmed by him, or 422
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/meal-days/confirm",
        json={
            "served_on": TODAY,
            "until": until,
            "meal_session_ids": [str(flat.sessions[kind].id) for kind in kinds],
        },
    )

    assert response.status_code == status
    if status == 200:
        body = response.json()
        assert body["message"] == "Meals confirmed"
        assert [day["confirmed_by"] for day in body["data"]["days"]] == ["Hijam Shusil"]


@pytest.mark.parametrize(
    ("method", "path"),
    [("PUT", "/api/v1/meal-days"), ("POST", "/api/v1/meal-days/confirm")],
    ids=["home guests", "confirm"],
)
def test_member_cant_set_home_guests_or_confirm(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
    path: str,
) -> None:
    """
    GIVEN Maruf, a member, is logged in
    WHEN  he sets home guests at dinner today, or confirms dinner today
    THEN  it answers 403 "Your role can't do this.", and dinner has no day
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    dinner_id = str(flat.sessions["Dinner"].id)

    response = client.request(
        method,
        path,
        json=home_guests_body(flat) | {"meal_session_ids": [dinner_id]},
    )

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Your role can't do this.",
    )
    assert session.exec(select(MealSessionDay)).all() == []


def test_confirming_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in
    WHEN  he confirms Old Fort's dinner today
    THEN  it answers 404, and Old Fort's dinner isn't confirmed
    """
    old_fort_dinner = old_fort_session(session, "Dinner")
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/meal-days/confirm",
        json={"served_on": TODAY, "meal_session_ids": [str(old_fort_dinner.id)]},
    )

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Meal session not found.",
    )
    assert "Old Fort" not in response.text
    assert (
        session.exec(
            select(MealSessionDay).where(
                MealSessionDay.meal_session_id == old_fort_dinner.id
            )
        ).all()
        == []
    )


def sessions_body(flat: Flat, **changes: dict[str, Any]) -> list[dict[str, Any]]:
    """The body of PUT /meal-sessions: Lunch and Dinner on at 1, Breakfast
    off at 0.5, closing at 07:00, 12:00 and 18:00, with changes by session
    (``lunch={...}``).
    """
    starting = {
        "breakfast": {"is_on": False, "weight": "0.5", "closes_at": "07:00"},
        "lunch": {"is_on": True, "weight": "1", "closes_at": "12:00"},
        "dinner": {"is_on": True, "weight": "1", "closes_at": "18:00"},
    }
    return [
        {"id": str(flat.sessions[name.capitalize()].id), "name": name.capitalize()}
        | fields
        | changes.get(name, {})
        for name, fields in starting.items()
    ]


def test_owner_turns_breakfast_on_at_half_a_meal(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Rabbi (owner) is logged in; Breakfast is off
    WHEN  he turns Breakfast on, counting as half a meal
    THEN  the meal sessions list Breakfast on at 0.5, and today's meals
          have a Breakfast session
    """
    log_in_member(client, redis_client, clock, flat.rabbi)

    saved = client.put(
        "/api/v1/meal-sessions",
        json=sessions_body(flat, breakfast={"is_on": True}),
    )
    listed = client.get("/api/v1/meal-sessions").json()["data"]
    today = client.get("/api/v1/meals/today").json()["data"]

    assert saved.status_code == 200
    assert [
        (each["name"], each["is_on"], Decimal(each["weight"])) for each in listed
    ] == [
        ("Breakfast", True, Decimal("0.5")),
        ("Lunch", True, Decimal(1)),
        ("Dinner", True, Decimal(1)),
    ]
    assert [each["name"] for each in today["sessions"]] == [
        "Breakfast",
        "Lunch",
        "Dinner",
    ]


def test_meal_sessions_answer_200_to_a_member(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf, a member, is logged in; Breakfast is off at half a meal,
          Lunch and Dinner on at 1
    WHEN  he asks for the meal sessions
    THEN  it answers 200 "Meal sessions" with Breakfast, Lunch and Dinner in
          that order, each on or off, with its weight this month and its
          closing time
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/meal-sessions")

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Meal sessions"
    assert body["data"] == [
        {
            "id": str(flat.sessions[kind].id),
            "name": kind,
            "is_on": is_on,
            "weight": weight,
            "closes_at": closes_at,
        }
        for kind, is_on, weight, closes_at in [
            ("Breakfast", False, "0.50", "07:00:00"),
            ("Lunch", True, "1.00", "12:00:00"),
            ("Dinner", True, "1.00", "18:00:00"),
        ]
    ]


@pytest.mark.parametrize(
    "body",
    [
        lambda flat: sessions_body(flat, breakfast={"weight": "0"}),
        lambda flat: sessions_body(flat, lunch={"weight": "-1"}),
        lambda flat: sessions_body(flat, dinner={"weight": "10.5"}),
        lambda flat: [*sessions_body(flat), sessions_body(flat)[2]],
    ],
    ids=["weight 0", "weight -1", "weight 10.5", "dinner twice"],
)
def test_saving_meal_sessions_answers_422_for_a_wrong_weight_or_set(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    body: Callable[[Flat], list[dict[str, Any]]],
) -> None:
    """
    GIVEN Rabbi (owner) is logged in
    WHEN  he saves the meal sessions with a weight of 0 or less or above 10,
          or one sent twice
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.put("/api/v1/meal-sessions", json=body(flat))

    assert response.status_code == 422


def test_a_member_cant_save_meal_sessions(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf (member) is logged in; Breakfast is off
    WHEN  he turns Breakfast on
    THEN  it answers 403 "Your role can't do this.", and Breakfast stays off
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        "/api/v1/meal-sessions", json=sessions_body(flat, breakfast={"is_on": True})
    )

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Your role can't do this.",
    )
    session.refresh(flat.sessions["Breakfast"])
    assert flat.sessions["Breakfast"].is_on is False


def test_saving_meal_sessions_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in
    WHEN  he saves the sessions with Old Fort's lunch in place of his own
    THEN  it answers 404, nothing about Old Fort is in the answer, and Old
          Fort's lunch keeps its name
    """
    old_fort_lunch = old_fort_session(session, "Lunch")
    log_in_member(client, redis_client, clock, flat.hijam)
    body = sessions_body(flat)
    body[1]["id"] = str(old_fort_lunch.id)

    response = client.put("/api/v1/meal-sessions", json=body)

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    session.refresh(old_fort_lunch)
    assert old_fort_lunch.name == "Lunch"


def test_removing_a_session_answers_200_with_the_sessions_left(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he removes Dinner
    THEN  it answers 200 "Meal session removed" with Breakfast and Lunch
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.delete(f"/api/v1/meal-sessions/{flat.sessions['Dinner'].id}")

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Meal session removed"
    assert [each["name"] for each in body["data"]] == ["Breakfast", "Lunch"]


def test_removing_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in
    WHEN  he removes Old Fort's lunch
    THEN  it answers 404, nothing about Old Fort is in the answer, and Old
          Fort's lunch is not removed
    """
    old_fort_lunch = old_fort_session(session, "Lunch")
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.delete(f"/api/v1/meal-sessions/{old_fort_lunch.id}")

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    session.refresh(old_fort_lunch)
    assert old_fort_lunch.removed_at is None


SNACK = {"name": "Evening snack", "weight": "0.5", "closes_at": "17:00"}


def test_adding_a_session_answers_201_with_the_sessions(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he adds "Evening snack" at half a meal, closing at 17:00
    THEN  it answers 201 "Meal session added" with Breakfast, Lunch, Dinner
          and the snack, in that order
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post("/api/v1/meal-sessions", json=SNACK)

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Meal session added"
    assert [
        (each["name"], each["is_on"], each["weight"], each["closes_at"])
        for each in body["data"]
    ] == [
        ("Breakfast", False, "0.50", "07:00:00"),
        ("Lunch", True, "1.00", "12:00:00"),
        ("Dinner", True, "1.00", "18:00:00"),
        ("Evening snack", True, "0.50", "17:00:00"),
    ]


@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_a_member_cant_add_or_remove_sessions(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he adds a session, or removes Lunch
    THEN  it answers 403 "Your role can't do this.", and the home still has
          its three sessions, none removed
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    path = "/api/v1/meal-sessions"
    if method == "DELETE":
        path = f"{path}/{flat.sessions['Lunch'].id}"

    response = client.request(method, path, json=SNACK)

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Your role can't do this.",
    )
    rows = session.exec(
        select(MealSession).where(MealSession.home_id == flat.home_id)
    ).all()
    assert [row.removed_at for row in rows] == [None, None, None]


@pytest.mark.parametrize(
    "changes",
    [{"name": "  "}, {"name": "x" * 31}, {"weight": "0"}],
    ids=["blank name", "31 characters", "weight 0"],
)
def test_adding_a_session_answers_422_for_values_it_cant_keep(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    changes: dict[str, str],
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he adds a session with a blank name, a name of 31 characters, or a
          weight of 0
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post("/api/v1/meal-sessions", json=SNACK | changes)

    assert response.status_code == 422


def test_manager_sets_lunch_to_close_at_noon_thirty(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Hijam (manager) is logged in; Lunch closes at 12:00
    WHEN  he saves the meal sessions with Lunch closing at 12:30
    THEN  it answers 200, and the meal sessions and today's meals both give
          Lunch's closing time as 12:30
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    saved = client.put(
        "/api/v1/meal-sessions", json=sessions_body(flat, lunch={"closes_at": "12:30"})
    )
    listed = client.get("/api/v1/meal-sessions").json()["data"]
    today = client.get("/api/v1/meals/today").json()["data"]

    assert saved.status_code == 200
    lunch = [each for each in listed if each["name"] == "Lunch"]
    assert lunch[0]["closes_at"] == "12:30:00"
    lunch_today = [each for each in today["sessions"] if each["name"] == "Lunch"]
    assert lunch_today[0]["closes_at"] == "12:30:00"


def test_member_logs_two_own_lunches(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf (member) is logged in; nobody has lunch today
    WHEN  he sets his own lunch to 2
    THEN  it answers 200 with own 2, and today's meals give his lunch own 2
          and lunch's Cook for 2
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    lunch = str(flat.sessions["Lunch"].id)

    saved = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Lunch", own="2"),
    )
    today = client.get("/api/v1/meals/today").json()["data"]

    assert saved.status_code == 200
    assert Decimal(saved.json()["data"]["own"]) == 2
    [maruf] = [each for each in today["members"] if each["name"] == "Maruf"]
    assert [
        Decimal(meal["own"])
        for meal in maruf["meals"]
        if meal["meal_session_id"] == lunch
    ] == [2]
    assert [
        Decimal(each["cook_for"]) for each in today["sessions"] if each["id"] == lunch
    ] == [2]


def test_manager_confirms_a_week_and_undoes_tonights_dinner(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Hijam (manager) is logged in at 10 am on 21 Nov; nothing is
          confirmed; Lunch and Dinner are on
    WHEN  he confirms 15 to 21 Nov, then undoes tonight's dinner
    THEN  both answer 200: the week's 14 lunches and dinners, then dinner
          waiting; today's meals give lunch confirmed by Hijam and dinner
          waiting
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    dinner = str(flat.sessions["Dinner"].id)

    confirmed = client.post(
        "/api/v1/meal-days/confirm",
        json={"served_on": "2026-11-15", "until": TODAY},
    )
    undone = client.post(
        "/api/v1/meal-days/undo-confirm",
        json={"meal_session_id": dinner, "served_on": TODAY},
    )
    today = client.get("/api/v1/meals/today").json()["data"]

    assert confirmed.status_code == 200
    assert len(confirmed.json()["data"]["days"]) == 14
    assert undone.status_code == 200
    assert [(each["name"], each["confirmed_by"]) for each in today["sessions"]] == [
        ("Lunch", "Hijam Shusil"),
        ("Dinner", None),
    ]


def undo_body(flat: Flat, kind: str) -> dict[str, Any]:
    """Undo a session's confirmation today."""
    return {"meal_session_id": str(flat.sessions[kind].id), "served_on": TODAY}


def test_undoing_answers_200_with_the_waiting_day_and_billable_meals(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf has 1 dinner today; Hijam (manager) confirmed dinner
    WHEN  Hijam undoes dinner
    THEN  it answers 200 "Confirmation undone" with dinner waiting, which he
          can no longer undo, and no billable meals in November
    """
    service.save_meal_entry(
        session,
        flat.maruf,
        MealEntryIn(
            membership_id=flat.maruf.id,
            meal_session_id=flat.sessions["Dinner"].id,
            served_on=TODAY_DATE,
            own=Decimal(1),
        ),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.hijam)
    client.post(
        "/api/v1/meal-days/confirm",
        json={
            "served_on": TODAY,
            "meal_session_ids": [str(flat.sessions["Dinner"].id)],
        },
    )

    response = client.post(
        "/api/v1/meal-days/undo-confirm", json=undo_body(flat, "Dinner")
    )

    body = response.json()
    assert (response.status_code, body["message"]) == (200, "Confirmation undone")
    [day] = body["data"]["days"]
    assert (day["confirmed_by"], day["can_undo"]) == (None, False)
    assert (body["data"]["billable"], Decimal(body["data"]["billable_meals"])) == (
        [],
        0,
    )


def test_undoing_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in
    WHEN  he undoes Old Fort's dinner today
    THEN  it answers 404, and nothing about Old Fort is in the answer
    """
    old_fort_dinner = old_fort_session(session, "Dinner")
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/meal-days/undo-confirm",
        json={"meal_session_id": str(old_fort_dinner.id), "served_on": TODAY},
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text


def test_undoing_answers_422_without_a_date(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he undoes dinner with no date
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/meal-days/undo-confirm",
        json={"meal_session_id": str(flat.sessions["Dinner"].id)},
    )

    assert (response.status_code, response.json()["success"]) == (422, False)


def test_member_cant_undo_a_confirmation(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager) confirmed dinner today; Maruf, a member, is logged in
    WHEN  Maruf undoes dinner
    THEN  it answers 403 "Your role can't do this.", and dinner stays
          confirmed by Hijam
    """
    service.confirm_days(
        session,
        flat.hijam,
        ConfirmIn(
            served_on=TODAY_DATE,
            meal_session_ids=[flat.sessions["Dinner"].id],
        ),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-days/undo-confirm", json=undo_body(flat, "Dinner")
    )

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Your role can't do this.",
    )
    [day] = session.exec(select(MealSessionDay)).all()
    assert day.confirmed_by == flat.hijam.id


def test_member_asks_to_change_a_locked_lunch_and_a_manager_approves(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf has 1 lunch today; at 12:30 pm lunch has closed for him
    WHEN  Maruf asks for 2 lunches and 1 guest, and Hijam (manager) approves
    THEN  the ask answers 201 pending, Hijam's list has it, the approval
          answers 200, and today's meals give Maruf lunch 2 + 1 guest and
          his request approved
    """
    lunch = flat.sessions["Lunch"].id
    service.save_meal_entry(
        session,
        flat.maruf,
        MealEntryIn(
            membership_id=flat.maruf.id,
            meal_session_id=lunch,
            served_on=TODAY_DATE,
            own=Decimal(1),
        ),
        clock(),
    )
    clock.advance(timedelta(hours=2, minutes=30))
    log_in_member(client, redis_client, clock, flat.maruf)

    asked = client.post(
        "/api/v1/meal-change-requests",
        json={
            "meal_session_id": str(lunch),
            "served_on": TODAY,
            "own": "2",
            "guests": "1",
        },
    )
    log_in_member(client, redis_client, clock, flat.hijam)
    listed = client.get("/api/v1/meal-change-requests").json()["data"]
    approved = client.post(
        f"/api/v1/meal-change-requests/{asked.json()['data']['id']}/approve"
    )
    log_in_member(client, redis_client, clock, flat.maruf)
    today = client.get("/api/v1/meals/today").json()["data"]

    assert asked.status_code == 201
    assert asked.json()["data"]["status"] == "pending"
    assert [each["name"] for each in listed] == ["Maruf"]
    assert approved.status_code == 200
    maruf = next(each for each in today["members"] if each["name"] == "Maruf")
    lunch_meals = maruf["meals"][0]
    assert (lunch_meals["own"], lunch_meals["guests"]) == ("2.0", "1.0")
    assert [each["my_request"] for each in today["sessions"]] == ["approved", None]


def ask_body(flat: Flat, **changes: Any) -> dict[str, Any]:
    """The body of POST /meal-change-requests: 2 lunches today, with changes."""
    body = {
        "meal_session_id": str(flat.sessions["Lunch"].id),
        "served_on": TODAY,
        "own": "2",
        "guests": "0",
    }
    return body | changes


def test_asking_answers_201_with_the_request(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN at 12:30 pm Maruf is logged in; his lunch has closed
    WHEN  he asks for 2 lunches
    THEN  it answers 201 "Request sent" with his pending request
    """
    clock.advance(timedelta(hours=2, minutes=30))
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post("/api/v1/meal-change-requests", json=ask_body(flat))

    body = response.json()
    assert (response.status_code, body["message"]) == (201, "Request sent")
    assert (body["data"]["name"], body["data"]["own"], body["data"]["status"]) == (
        "Maruf",
        "2.0",
        "pending",
    )


def test_asking_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN at 12:30 pm Maruf (a member of "Our Flat") is logged in
    WHEN  he asks to change Old Fort's lunch today
    THEN  it answers 404, and nothing about Old Fort is in the answer
    """
    old_fort_lunch = old_fort_session(session, "Lunch")
    clock.advance(timedelta(hours=2, minutes=30))
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-change-requests",
        json=ask_body(flat, meal_session_id=str(old_fort_lunch.id)),
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"own": "10.5"}, id="own over 10"),
        pytest.param({"served_on": None}, id="no date"),
    ],
)
def test_asking_answers_422_for_counts_out_of_steps(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN at 12:30 pm Maruf is logged in
    WHEN  he asks for 10.5 lunches, or for no date
    THEN  it answers 422
    """
    clock.advance(timedelta(hours=2, minutes=30))
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-change-requests", json=ask_body(flat, **changes)
    )

    assert (response.status_code, response.json()["success"]) == (422, False)


def asked_lunch(session: Session, flat: Flat, clock: MovableClock) -> str:
    """At 12:30 pm Maruf asks for 2 lunches today; the request's id."""
    clock.advance(timedelta(hours=2, minutes=30))
    asked = requests.ask_change(
        session,
        flat.maruf,
        ChangeRequestIn(
            meal_session_id=flat.sessions["Lunch"].id,
            served_on=TODAY_DATE,
            own=Decimal(2),
        ),
        clock(),
    )
    return str(asked.id)


def test_approving_answers_200_with_the_meal_totals(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN at 12:30 pm Maruf asked for 2 lunches; Hijam (manager) is logged in
    WHEN  Hijam approves
    THEN  it answers 200 "Request approved" with the approved request and
          the meal's new totals: Maruf's lunch 2, Cook for 2
    """
    request_id = asked_lunch(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(f"/api/v1/meal-change-requests/{request_id}/approve")

    body = response.json()
    assert (response.status_code, body["message"]) == (200, "Request approved")
    assert body["data"]["request"]["status"] == "approved"
    assert (body["data"]["entry"]["own"], body["data"]["entry"]["cook_for"]) == (
        "2.0",
        "2.0",
    )


def test_declining_answers_200_without_an_entry(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN at 12:30 pm Maruf asked for 2 lunches; Hijam (manager) is logged in
    WHEN  Hijam declines
    THEN  it answers 200 "Request declined" with the declined request and no
          entry
    """
    request_id = asked_lunch(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(f"/api/v1/meal-change-requests/{request_id}/decline")

    body = response.json()
    assert (response.status_code, body["message"]) == (200, "Request declined")
    assert (body["data"]["request"]["status"], body["data"]["entry"]) == (
        "declined",
        None,
    )


def test_listing_answers_200_with_open_requests(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN at 12:30 pm Maruf asked for 2 lunches; Hijam (manager) is logged in
    WHEN  Hijam lists the change requests
    THEN  it answers 200 with Maruf's request: what he asks and has now
    """
    asked_lunch(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.get("/api/v1/meal-change-requests")

    assert response.status_code == 200
    [listed] = response.json()["data"]
    assert set(listed) == {
        "id",
        "membership_id",
        "name",
        "meal_session_id",
        "session_name",
        "served_on",
        "own",
        "guests",
        "was_own",
        "was_guests",
        "status",
        "requested_at",
    }
    assert (listed["name"], listed["own"], listed["was_own"]) == ("Maruf", "2.0", "0")


@pytest.mark.parametrize("decision", ["approve", "decline"])
def test_member_cant_decide_a_request(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    decision: str,
) -> None:
    """
    GIVEN at 12:30 pm Maruf asked for 2 lunches; Maruf is logged in
    WHEN  he approves or declines his own request
    THEN  it answers 403 "Your role can't do this.", and it stays pending
    """
    request_id = asked_lunch(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(f"/api/v1/meal-change-requests/{request_id}/{decision}")

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Your role can't do this.",
    )
    assert session.get_one(MealChangeRequest, uuid.UUID(request_id)).status == (
        "pending"
    )


def old_fort_request(session: Session) -> MealChangeRequest:
    """Karim's pending ask for 2 lunches today in "Old Fort", another home."""
    lunch = old_fort_session(session, "Lunch")
    karim = session.exec(
        select(Membership).where(Membership.home_id == lunch.home_id)
    ).one()
    request = MealChangeRequest(
        home_id=lunch.home_id,
        membership_id=karim.id,
        meal_session_id=lunch.id,
        served_on=TODAY_DATE,
        own=Decimal(2),
        guests=Decimal(0),
        requested_at=datetime(2026, 11, 21, 6, 30, tzinfo=UTC),
    )
    session.add(request)
    session.flush()
    return request


def test_deciding_answers_404_for_another_homes_request(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Karim asked to change his lunch in "Old Fort"; Hijam (manager of
          "Our Flat") is logged in
    WHEN  Hijam approves Karim's request
    THEN  it answers 404, nothing about Old Fort is in the answer, and the
          request stays pending
    """
    karims = old_fort_request(session)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(f"/api/v1/meal-change-requests/{karims.id}/approve")

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    assert "Karim" not in response.text
    session.refresh(karims)
    assert karims.status == "pending"


def test_home_default_lunch_counts_until_a_member_sets_0(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov, where nobody has set lunch today
    WHEN  Hijam (manager) sets the home's default lunch to 1, then Maruf sets
          his lunch today to 0
    THEN  after the default, everyone has lunch 1 marked default and lunch's
          Cook for is 3; after Maruf's 0, his lunch is 0, not default, and
          Cook for is 2
    """
    lunch = str(flat.sessions["Lunch"].id)
    log_in_member(client, redis_client, clock, flat.hijam)

    saved = client.put(
        "/api/v1/meal-defaults/home", json=[{"meal_session_id": lunch, "own": "1"}]
    )
    with_default = client.get("/api/v1/meals/today").json()["data"]
    log_in_member(client, redis_client, clock, flat.maruf)
    client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Lunch", own="0"),
    )
    after_zero = client.get("/api/v1/meals/today").json()["data"]

    assert saved.status_code == 200
    assert [
        (each["name"], each["meals"][0]["own"], each["meals"][0]["is_default"])
        for each in with_default["members"]
    ] == [
        ("Hijam Shusil", "1.0", True),
        ("Maruf", "1.0", True),
        ("Rabbi Hasan", "1.0", True),
    ]
    assert with_default["sessions"][0]["cook_for"] == "3.0"
    maruf = next(each for each in after_zero["members"] if each["name"] == "Maruf")
    assert (maruf["meals"][0]["own"], maruf["meals"][0]["is_default"]) == ("0.0", False)
    assert after_zero["sessions"][0]["cook_for"] == "2.0"


def test_reading_defaults_answers_200_with_each_sessions_defaults(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN the home's default lunch is 1; Maruf's own default dinner is 2
    WHEN  Maruf reads the defaults
    THEN  it answers 200 with breakfast, lunch and dinner, each on or off,
          with the home's default and his own, and that he uses the home's
    """
    lunch = flat.sessions["Lunch"]
    session.add(
        MealDefault(home_id=flat.home_id, meal_session_id=lunch.id, own=Decimal(1))
    )
    defaults.save_my_defaults(
        session,
        flat.maruf,
        MyDefaultsIn(
            uses_home_default=True,
            defaults=[
                MealDefaultIn(
                    meal_session_id=flat.sessions["Dinner"].id,
                    own=Decimal(2),
                )
            ],
        ),
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/meal-defaults")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["uses_home_default"] is True
    assert [
        (
            each["name"],
            each["is_on"],
            Decimal(each["home"]),
            each["mine"] and Decimal(each["mine"]),
        )
        for each in data["sessions"]
    ] == [
        ("Breakfast", False, 0, None),
        ("Lunch", True, 1, None),
        ("Dinner", True, 0, 2),
    ]


def my_defaults_body(flat: Flat, **changes: Any) -> dict[str, Any]:
    """The body of PUT /meal-defaults/me: an own default lunch of 1, with changes."""
    lunch = {
        "meal_session_id": str(flat.sessions["Lunch"].id),
        "own": "1",
    }
    return {"uses_home_default": True, "defaults": [lunch | changes]}


def test_saving_my_defaults_answers_200_with_the_defaults(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf has no default meals
    WHEN  he saves an own default lunch of 1
    THEN  it answers 200 with lunch's own default 1 and the others none
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put("/api/v1/meal-defaults/me", json=my_defaults_body(flat))

    assert response.status_code == 200
    data = response.json()["data"]
    assert [
        (each["name"], each["mine"] and Decimal(each["mine"]))
        for each in data["sessions"]
    ] == [("Breakfast", None), ("Lunch", 1), ("Dinner", None)]


def test_saving_my_defaults_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf (a member of "Our Flat") is logged in
    WHEN  he saves an own default for Old Fort's lunch
    THEN  it answers 404, nothing about Old Fort is in the answer, and he has
          no default
    """
    old_fort_lunch = old_fort_session(session, "Lunch")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        "/api/v1/meal-defaults/me",
        json=my_defaults_body(flat, meal_session_id=str(old_fort_lunch.id)),
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    assert session.exec(select(MealDefault)).all() == []


@pytest.mark.parametrize("twice", [False, True], ids=["own over 10", "lunch twice"])
def test_saving_my_defaults_answers_422_for_counts_it_cant_keep(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    twice: bool,
) -> None:
    """
    GIVEN Maruf is logged in
    WHEN  he saves an own default lunch of 10.5, or lunch twice
    THEN  it answers 422, and he has no default
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    body = my_defaults_body(flat, own="1" if twice else "10.5")
    body["defaults"] *= 2 if twice else 1

    response = client.put("/api/v1/meal-defaults/me", json=body)

    assert response.status_code == 422
    assert session.exec(select(MealDefault)).all() == []


def home_defaults_body(flat: Flat, **changes: Any) -> list[dict[str, Any]]:
    """The body of PUT /meal-defaults/home: a default lunch of 1, with changes."""
    lunch = {
        "meal_session_id": str(flat.sessions["Lunch"].id),
        "own": "1",
    }
    return [lunch | changes]


def test_saving_the_homes_defaults_answers_200_with_the_defaults(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in; the home has no defaults
    WHEN  he sets the home's default lunch to 1
    THEN  it answers 200 with the home's lunch 1 and the others 0
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put("/api/v1/meal-defaults/home", json=home_defaults_body(flat))

    assert response.status_code == 200
    data = response.json()["data"]
    assert [(each["name"], Decimal(each["home"])) for each in data["sessions"]] == [
        ("Breakfast", 0),
        ("Lunch", 1),
        ("Dinner", 0),
    ]


def test_member_cant_set_the_homes_defaults(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf (a member, not a manager) is logged in
    WHEN  he sets the home's default lunch to 1
    THEN  it answers 403, and the home has no default
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put("/api/v1/meal-defaults/home", json=home_defaults_body(flat))

    assert response.status_code == 403
    assert session.exec(select(MealDefault)).all() == []


def test_saving_the_homes_defaults_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in
    WHEN  he sets a default for Old Fort's lunch
    THEN  it answers 404, nothing about Old Fort is in the answer, and no
          default is saved
    """
    old_fort_lunch = old_fort_session(session, "Lunch")
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(
        "/api/v1/meal-defaults/home",
        json=home_defaults_body(flat, meal_session_id=str(old_fort_lunch.id)),
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    assert session.exec(select(MealDefault)).all() == []


def test_saving_the_homes_defaults_answers_422_for_own_over_10(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in
    WHEN  he sets the home's default lunch to 10.5
    THEN  it answers 422, and no default is saved
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(
        "/api/v1/meal-defaults/home", json=home_defaults_body(flat, own="10.5")
    )

    assert response.status_code == 422
    assert session.exec(select(MealDefault)).all() == []


def test_manager_adds_an_evening_snack_at_half_a_meal(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov
    WHEN  Hijam (manager) adds "Evening snack" at half a meal, closing at
          17:00; Maruf sets the snack to 1 today; Hijam confirms it
    THEN  adding answers 201 with the snack last; today's meals list it last
          with Cook for 3 (Maruf's 1, and Rabbi's and Hijam's default 1,
          B54); Maruf's billable meals are 0.5
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    added = client.post(
        "/api/v1/meal-sessions",
        json={"name": "Evening snack", "weight": "0.5", "closes_at": "17:00"},
    )
    snack = added.json()["data"][-1]["id"]
    log_in_member(client, redis_client, clock, flat.maruf)
    client.put(
        "/api/v1/meal-entries",
        json={
            "membership_id": str(flat.maruf.id),
            "meal_session_id": snack,
            "served_on": TODAY,
            "own": "1",
            "guests": "0",
        },
    )
    today = client.get("/api/v1/meals/today").json()["data"]
    log_in_member(client, redis_client, clock, flat.hijam)
    client.post(
        "/api/v1/meal-days/confirm",
        json={"served_on": TODAY, "meal_session_ids": [snack]},
    )
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"})

    assert added.status_code == 201
    assert added.json()["data"][-1]["name"] == "Evening snack"
    assert (today["sessions"][-1]["name"], today["sessions"][-1]["cook_for"]) == (
        "Evening snack",
        "3.0",
    )
    billable = {
        each["membership_id"]: Decimal(each["billable"])
        for each in grid.json()["data"]["members"]
    }
    assert billable[str(flat.maruf.id)] == Decimal("0.5")


def marufs_meals(today: dict[str, Any]) -> list[tuple[str, bool]]:
    """Maruf's own meals and mark in each session a plan changed today."""
    return [(each["own"], each["sure"]) for each in today["members"][0]["meals"]]


def test_member_is_not_eating_today_then_eats_lunch_after_all(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov, with the home's default of 1 for
          lunch and dinner
    WHEN  Maruf says he is not eating today, then that he is eating lunch
          after all, then undoes dinner
    THEN  lunch and dinner read 0, marked; then lunch reads 1, marked; dinner
          goes back to 1, its default, unmarked; lunch and dinner Cook for
          are 3 each
    """
    lunch, dinner = (str(flat.sessions[name].id) for name in ("Lunch", "Dinner"))
    log_in_member(client, redis_client, clock, flat.hijam)
    client.put(
        "/api/v1/meal-defaults/home",
        json=[
            {"meal_session_id": lunch, "own": "1"},
            {"meal_session_id": dinner, "own": "1"},
        ],
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    not_eating = client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": TODAY,
            "eating": False,
            "sessions": [{"meal_session_id": lunch}, {"meal_session_id": dinner}],
        },
    )
    eating = client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": TODAY,
            "eating": True,
            "sessions": [{"meal_session_id": lunch}],
        },
    )
    undone = client.post(
        "/api/v1/meal-entries/undo",
        json={"served_on": TODAY, "meal_session_ids": [dinner]},
    )
    today = client.get("/api/v1/meals/today").json()["data"]

    assert not_eating.status_code == 200
    planned = not_eating.json()["data"]
    assert (planned["saved"], planned["skipped"]) == (2, [])
    assert marufs_meals(planned["today"]) == [("0.0", True), ("0.0", True)]
    assert marufs_meals(eating.json()["data"]["today"])[0] == ("1.0", True)
    assert undone.status_code == 200
    meal = undone.json()["data"]["today"]["members"][0]["meals"][0]
    assert (meal["own"], meal["sure"], meal["is_default"]) == ("1.0", False, True)
    assert [each["cook_for"] for each in today["sessions"]] == ["3.0", "3.0"]


def test_member_plans_not_eating_friday_to_sunday(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN it is Thu 26 Nov at 10:00 in Dhaka; Maruf is logged in
    WHEN  he plans not eating Fri 27 to Sun 29 Nov in lunch and dinner; then
          at 19:00 he plans eating from today to 30 Nov, lunch 2 and dinner
          his default; then he tries to plan to 1 Dec 2026
    THEN  the first saves 6, skips none, and the grid shows those 0, marked;
          the second skips today's lunch and dinner (closed) and saves 8, so
          27 Nov reads lunch 2 and dinner 1, marked; the third is refused:
          plans run from today to the end of next month
    """
    clock.now = datetime(2026, 11, 26, 4, 0, tzinfo=UTC)  # 10:00 in Dhaka
    lunch, dinner = (str(flat.sessions[name].id) for name in ("Lunch", "Dinner"))
    log_in_member(client, redis_client, clock, flat.maruf)

    away = client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": "2026-11-27",
            "until": "2026-11-29",
            "eating": False,
            "sessions": [{"meal_session_id": lunch}, {"meal_session_id": dinner}],
        },
    )
    away_grid = marufs_grid(client)
    clock.now = datetime(2026, 11, 26, 13, 0, tzinfo=UTC)  # 19:00 in Dhaka
    back = client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": "2026-11-26",
            "until": "2026-11-30",
            "eating": True,
            "sessions": [
                {"meal_session_id": lunch, "own": "2"},
                {"meal_session_id": dinner},
            ],
        },
    )
    back_grid = marufs_grid(client)
    too_far = client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": "2026-11-27",
            "until": "2026-12-01",
            "eating": False,
            "sessions": [{"meal_session_id": lunch}],
        },
    )

    assert away.status_code == 200
    assert (away.json()["data"]["saved"], away.json()["data"]["skipped"]) == (6, [])
    assert {
        day: away_grid[day] for day in ("2026-11-27", "2026-11-28", "2026-11-29")
    } == {
        day: [("0.0", True), ("0.0", True)]
        for day in ("2026-11-27", "2026-11-28", "2026-11-29")
    }
    assert back.status_code == 200
    planned = back.json()["data"]
    assert planned["saved"] == 8
    assert [(each["served_on"], each["reason"]) for each in planned["skipped"]] == [
        ("2026-11-26", "locked"),
        ("2026-11-26", "locked"),
    ]
    assert back_grid["2026-11-27"] == [("2.0", True), ("1.0", True)]
    assert too_far.status_code == 400
    assert too_far.json()["message"] == "Plan from today up to 30 Nov 2026."


def marufs_grid(client: TestClient) -> dict[str, list[tuple[str, bool]]]:
    """Maruf's own meals and mark per date in November's grid, lunch then dinner."""
    data = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]
    order = [each["id"] for each in data["sessions"]]
    days: dict[str, list[tuple[int, str, bool]]] = {}
    maruf = next(each for each in data["members"] if each["name"] == "Maruf")
    for each in data["entries"]:
        if each["membership_id"] == maruf["membership_id"]:
            days.setdefault(each["served_on"], []).append(
                (order.index(each["meal_session_id"]), each["own"], each["sure"])
            )
    return {
        day: [(own, sure) for _, own, sure in sorted(meals)]
        for day, meals in days.items()
    }


def plan_body(flat: Flat, *kinds: str, **changes: Any) -> dict[str, Any]:
    """The body of POST /meal-entries/plan: eating today in the sessions named."""
    return {
        "served_on": TODAY,
        "eating": True,
        "sessions": [{"meal_session_id": str(flat.sessions[k].id)} for k in kinds],
    } | changes


def test_planning_answers_200_with_todays_meals(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN at 10:00 Maruf is logged in and set nothing today
    WHEN  he says he is eating lunch
    THEN  it answers 200: 1 saved, none skipped, and today's meals with his
          lunch 1, marked
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post("/api/v1/meal-entries/plan", json=plan_body(flat, "Lunch"))

    assert response.status_code == 200
    planned = response.json()["data"]
    assert (planned["saved"], planned["skipped"]) == (1, [])
    assert marufs_meals(planned["today"])[0] == ("1.0", True)


@pytest.mark.parametrize(
    "dates",
    [
        {"served_on": "2026-11-25"},
        {"served_on": "2026-11-27", "until": "2026-12-01"},
    ],
    ids=["from yesterday", "until after this month"],
)
def test_planning_answers_400_out_of_range(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    dates: dict[str, str],
) -> None:
    """
    GIVEN it is 26 Nov at 10:00 in Dhaka; Maruf is logged in
    WHEN  he plans lunch from 25 Nov, or until 1 Dec 2026
    THEN  it answers 400: plans run from today to the end of this month
    """
    clock.now = datetime(2026, 11, 26, 4, 0, tzinfo=UTC)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-entries/plan", json=plan_body(flat, "Lunch", **dates)
    )

    assert response.status_code == 400
    assert response.json()["message"] == "Plan from today up to 30 Nov 2026."


def test_planning_answers_422_when_until_is_before_served_on(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf is logged in on 21 Nov
    WHEN  he plans lunch from 23 Nov until 22 Nov
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", served_on="2026-11-23", until="2026-11-22"),
    )

    assert response.status_code == 422


def test_planning_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN at 10:00 Maruf (a member of "Our Flat") is logged in
    WHEN  he says he is eating Old Fort's lunch today
    THEN  it answers 404, nothing is saved, and nothing about Old Fort is in
          the answer
    """
    old_fort_lunch = old_fort_session(session, "Lunch")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, sessions=[{"meal_session_id": str(old_fort_lunch.id)}]),
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    assert (
        service.entry_of(session, flat.maruf.id, old_fort_lunch.id, TODAY_DATE) is None
    )


@pytest.mark.parametrize(
    ("kinds", "changes"),
    [
        pytest.param((), {}, id="no session"),
        pytest.param(("Lunch", "Lunch"), {}, id="a session twice"),
        pytest.param(("Lunch",), {"eating": False, "own": "1"}, id="own not eating"),
        pytest.param(("Lunch",), {"own": "0"}, id="own 0 eating"),
    ],
)
def test_planning_answers_422_for_a_plan_it_cant_keep(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    kinds: tuple[str, ...],
    changes: dict[str, Any],
) -> None:
    """
    GIVEN at 10:00 Maruf is logged in
    WHEN  he plans no session, lunch twice, 1 own meal while not eating, or
          0 own meals while eating
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    body = plan_body(flat, *kinds, eating=changes.get("eating", True))
    if "own" in changes:
        body["sessions"][0]["own"] = changes["own"]

    response = client.post("/api/v1/meal-entries/plan", json=body)

    assert response.status_code == 422


def test_undoing_a_meal_answers_200_with_the_meal_and_totals(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN at 10:00 the home's default lunch is 1, and Maruf said he is not
          eating lunch
    WHEN  he undoes it
    THEN  it answers 200 with today's change: his lunch 1, the default,
          unmarked, and lunch's Cook for 3
    """
    lunch = str(flat.sessions["Lunch"].id)
    log_in_member(client, redis_client, clock, flat.hijam)
    client.put(
        "/api/v1/meal-defaults/home", json=[{"meal_session_id": lunch, "own": "1"}]
    )
    log_in_member(client, redis_client, clock, flat.maruf)
    client.post(
        "/api/v1/meal-entries/plan", json=plan_body(flat, "Lunch", eating=False)
    )

    response = client.post(
        "/api/v1/meal-entries/undo",
        json={"served_on": TODAY, "meal_session_ids": [lunch]},
    )

    assert response.status_code == 200
    change = response.json()["data"]["today"]
    meal = change["members"][0]["meals"][0]
    assert (meal["own"], meal["sure"], meal["is_default"]) == ("1.0", False, True)
    assert change["sessions"][0]["cook_for"] == "3.0"


def test_undoing_a_meal_answers_404_for_another_homes_session(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN at 10:00 Maruf (a member of "Our Flat") is logged in
    WHEN  he undoes Old Fort's lunch today
    THEN  it answers 404, and nothing about Old Fort is in the answer
    """
    old_fort_lunch = old_fort_session(session, "Lunch")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-entries/undo",
        json={"served_on": TODAY, "meal_session_ids": [str(old_fort_lunch.id)]},
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text


def undo_meals_body(flat: Flat, *kinds: str, **changes: Any) -> dict[str, Any]:
    """The body of POST /meal-entries/undo: today, in the sessions named."""
    return {
        "served_on": TODAY,
        "meal_session_ids": [str(flat.sessions[kind].id) for kind in kinds],
    } | changes


@pytest.mark.parametrize(
    "dates",
    [
        {"served_on": "2026-11-25"},
        {"served_on": "2026-11-27", "until": "2026-12-01"},
    ],
    ids=["from yesterday", "until after this month"],
)
def test_undoing_answers_400_out_of_range(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    dates: dict[str, str],
) -> None:
    """
    GIVEN it is 26 Nov at 10:00 in Dhaka; Maruf is logged in
    WHEN  he undoes lunch from 25 Nov, or until 1 Dec 2026
    THEN  it answers 400: undo runs from today to the end of this month
    """
    clock.now = datetime(2026, 11, 26, 4, 0, tzinfo=UTC)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-entries/undo", json=undo_meals_body(flat, "Lunch", **dates)
    )

    assert response.status_code == 400
    assert response.json()["message"] == "Plan from today up to 30 Nov 2026."


@pytest.mark.parametrize(
    ("kinds", "changes"),
    [
        pytest.param((), {}, id="no session"),
        pytest.param(("Lunch", "Lunch"), {}, id="a session twice"),
        pytest.param(("Lunch",), {"until": "2026-11-20"}, id="until before"),
        pytest.param(("Lunch",), {"served_on": None}, id="no date"),
    ],
)
def test_undoing_answers_422_for_an_undo_it_cant_read(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    kinds: tuple[str, ...],
    changes: dict[str, Any],
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf is logged in
    WHEN  he undoes no session, lunch twice, lunch until 20 Nov, or lunch
          with no date
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-entries/undo", json=undo_meals_body(flat, *kinds, **changes)
    )

    assert response.status_code == 422


def test_member_is_eating_all_today_then_undoes_it(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov, with the home's default of 1 for
          lunch and dinner, so Rabbi, Hijam and Maruf count 1 in each
    WHEN  Maruf says he is eating lunch and dinner, then undoes both in one
          request, then plans not eating on 23 Nov alone
    THEN  the plan answers 2 saved and, for today, only his lunch and dinner
          (1 each, marked), his total 2, Cook for 3 each and 6 for the day;
          the undo answers 2 saved, both 1, default, unmarked; the 23 Nov
          plan answers nothing for today
    """
    lunch, dinner = (str(flat.sessions[name].id) for name in ("Lunch", "Dinner"))
    log_in_member(client, redis_client, clock, flat.hijam)
    client.put(
        "/api/v1/meal-defaults/home",
        json=[
            {"meal_session_id": lunch, "own": "1"},
            {"meal_session_id": dinner, "own": "1"},
        ],
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    eating = client.post(
        "/api/v1/meal-entries/plan", json=plan_body(flat, "Lunch", "Dinner")
    )
    undone = client.post(
        "/api/v1/meal-entries/undo",
        json={"served_on": TODAY, "meal_session_ids": [lunch, dinner]},
    )
    later = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", served_on="2026-11-23", eating=False),
    )

    assert eating.status_code == 200
    planned = eating.json()["data"]
    assert planned["saved"] == 2
    change = planned["today"]
    assert [(m["own"], m["sure"]) for m in change["members"][0]["meals"]] == [
        ("1.0", True),
        ("1.0", True),
    ]
    assert Decimal(change["members"][0]["member_total"]) == 2
    assert [(s["id"], Decimal(s["cook_for"])) for s in change["sessions"]] == [
        (lunch, 3),
        (dinner, 3),
    ]
    assert Decimal(change["cook_for_total"]) == 6
    assert [each["membership_id"] for each in change["members"]] == [str(flat.maruf.id)]
    assert undone.status_code == 200
    back = undone.json()["data"]
    assert back["saved"] == 2
    assert [
        (m["own"], m["sure"], m["is_default"])
        for m in back["today"]["members"][0]["meals"]
    ] == [
        ("1.0", False, True),
        ("1.0", False, True),
    ]
    assert later.json()["data"]["today"] is None


def planned_runs(client: TestClient) -> list[tuple[Any, ...]]:
    """My planned runs, as `GET /meal-entries/planned` answers them."""
    runs = client.get("/api/v1/meal-entries/planned").json()["data"]
    return [
        (
            run["id"],
            run["served_on"],
            run["until"],
            run["eating"],
            [
                (each["meal_session_id"], Decimal(each["own"]))
                for each in run["sessions"]
            ],
        )
        for run in runs
    ]


def test_member_sees_and_clears_planned_days(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Thu 26 Nov at 10:00 in Dhaka, with the home's default of 1 for
          lunch and dinner
    WHEN  Maruf plans not eating 27 to 28 Nov in lunch and dinner, and eating
          29 to 30 Nov with lunch 2 and dinner at the default; then undoes
          lunch and dinner 27 to 28 Nov
    THEN  his planned days are two runs: not eating 27 to 28 Nov (lunch 0,
          dinner 0) and eating 29 to 30 Nov (lunch 2, dinner 1); after the
          undo, only the eating run
    """
    clock.now = datetime(2026, 11, 26, 4, 0, tzinfo=UTC)
    lunch, dinner = (str(flat.sessions[name].id) for name in ("Lunch", "Dinner"))
    log_in_member(client, redis_client, clock, flat.hijam)
    client.put(
        "/api/v1/meal-defaults/home",
        json=[
            {"meal_session_id": lunch, "own": "1"},
            {"meal_session_id": dinner, "own": "1"},
        ],
    )
    log_in_member(client, redis_client, clock, flat.maruf)
    client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(
            flat,
            "Lunch",
            "Dinner",
            served_on="2026-11-27",
            until="2026-11-28",
            eating=False,
        ),
    )
    client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": "2026-11-29",
            "until": "2026-11-30",
            "eating": True,
            "sessions": [
                {"meal_session_id": lunch, "own": "2"},
                {"meal_session_id": dinner},
            ],
        },
    )

    planned = planned_runs(client)
    client.post(
        "/api/v1/meal-entries/undo",
        json={
            "served_on": "2026-11-27",
            "until": "2026-11-28",
            "meal_session_ids": [lunch, dinner],
        },
    )
    after = planned_runs(client)

    eating = (
        f"{flat.maruf.id}:2026-11-29:eating",
        "2026-11-29",
        "2026-11-30",
        True,
        [(lunch, 2), (dinner, 1)],
    )
    assert planned == [
        (
            f"{flat.maruf.id}:2026-11-27:not-eating",
            "2026-11-27",
            "2026-11-28",
            False,
            [(lunch, 0), (dinner, 0)],
        ),
        eating,
    ]
    assert after == [eating]


def test_nothing_is_set_or_planned_after_this_month(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN it is Thu 26 Nov at 10:00 in Dhaka; "Our Flat" starts in November
    WHEN  the grid's months are read, and December asked for; Hijam saves
          Maruf's lunch on 1 Dec; Maruf plans lunch to 1 Dec, then to 30 Nov;
          and reads his planned days and today's meals
    THEN  the months are November only and December is 400; the save and the
          plan to 1 Dec are 400 up to 30 Nov; the plan to 30 Nov is 200; his
          planned days end on 30 Nov; today's meals have last_day 30 Nov
    """
    clock.now = datetime(2026, 11, 26, 4, 0, tzinfo=UTC)
    log_in_member(client, redis_client, clock, flat.hijam)
    months = client.get("/api/v1/meals").json()["data"]["months"]
    december = client.get("/api/v1/meals", params={"month": "2026-12-01"})
    saved = client.put(
        "/api/v1/meal-entries",
        json=entry_body(flat, flat.maruf, "Lunch", served_on="2026-12-01"),
    )
    log_in_member(client, redis_client, clock, flat.maruf)
    too_far = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", served_on="2026-11-29", until="2026-12-01"),
    )
    planned = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", served_on="2026-11-29", until="2026-11-30"),
    )
    runs = planned_runs(client)
    today = client.get("/api/v1/meals/today").json()["data"]

    assert months == ["2026-11-01"]
    assert december.status_code == 400
    assert (saved.status_code, saved.json()["message"]) == (
        400,
        "Meals can be set up to 30 Nov 2026.",
    )
    assert (too_far.status_code, too_far.json()["message"]) == (
        400,
        "Plan from today up to 30 Nov 2026.",
    )
    assert planned.status_code == 200
    assert [(run[1], run[2]) for run in runs] == [("2026-11-29", "2026-11-30")]
    assert today["last_day"] == "2026-11-30"


def test_member_changes_only_todays_meals_directly(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN it is Thu 26 Nov at 12:30 in Dhaka; lunch closed at 12:00; Maruf
          (member) is logged in
    WHEN  he saves today's dinner, today's lunch and tomorrow's lunch; reads
          November's grid; and plans tomorrow's lunch
    THEN  dinner saves; lunch is 400, closed; tomorrow is 400 "Plan later
          days with Plan days."; the grid opens 26 Nov alone to him, with
          Lunch closed today and Dinner not; the plan saves
    """
    clock.now = datetime(2026, 11, 26, 6, 30, tzinfo=UTC)
    today, tomorrow = "2026-11-26", "2026-11-27"
    log_in_member(client, redis_client, clock, flat.maruf)

    dinner, lunch, later = (
        client.put(
            "/api/v1/meal-entries",
            json=entry_body(flat, flat.maruf, kind, served_on=served_on),
        )
        for kind, served_on in (
            ("Dinner", today),
            ("Lunch", today),
            ("Lunch", tomorrow),
        )
    )
    grid = client.get("/api/v1/meals").json()["data"]
    planned = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", served_on=tomorrow),
    )

    assert dinner.status_code == 200
    assert (lunch.status_code, lunch.json()["message"]) == (
        400,
        "Lunch closed at 12:00 pm. Ask the owner or a manager to change it.",
    )
    assert (later.status_code, later.json()["message"]) == (
        400,
        "Plan later days with Plan days.",
    )
    assert {each["name"]: each["open_days"] for each in grid["members"]} == {
        "Hijam Shusil": [],
        "Maruf": [today],
        "Rabbi Hasan": [],
    }
    assert {each["name"]: each["closed_today"] for each in grid["sessions"]} == {
        "Lunch": True,
        "Dinner": False,
    }
    assert planned.status_code == 200


@pytest.mark.parametrize(
    ("whose", "status"),
    [(("rabbi",), 403), (("maruf", "rabbi"), 403), (("maruf",), 200)],
    ids=["Rabbi", "himself and Rabbi", "himself"],
)
def test_planning_for_another_member_answers_403_for_a_member(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    whose: tuple[str, ...],
    status: int,
) -> None:
    """
    GIVEN Maruf (member) is logged in on 21 Nov
    WHEN  he plans dinner naming Rabbi, himself and Rabbi, or himself
    THEN  it answers 403 when anyone but him is named; 200 for himself
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(
            flat,
            "Dinner",
            membership_ids=[str(getattr(flat, name).id) for name in whose],
        ),
    )

    assert response.status_code == status


def test_planning_answers_404_for_another_homes_member(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    session: Session,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in; Karim lives in
          "Old Fort"
    WHEN  Hijam plans dinner for Maruf and Karim
    THEN  it answers 404, and nothing is saved for Maruf
    """
    karim = member_of_old_fort(session)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(
            flat, "Dinner", membership_ids=[str(flat.maruf.id), str(karim.id)]
        ),
    )

    assert response.status_code == 404
    assert (
        service.entry_of(session, flat.maruf.id, flat.sessions["Dinner"].id, TODAY_DATE)
        is None
    )


def test_planning_answers_422_for_an_empty_or_repeated_member_list(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he plans dinner naming no member, or Maruf twice
    THEN  each answers 422
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    maruf = str(flat.maruf.id)

    statuses = [
        client.post(
            "/api/v1/meal-entries/plan",
            json=plan_body(flat, "Dinner", membership_ids=ids),
        ).status_code
        for ids in ([], [maruf, maruf])
    ]

    assert statuses == [422, 422]


def test_manager_plans_not_eating_for_chosen_members(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Thu 26 Nov at 10:00 in Dhaka; Hijam (manager) confirmed today's
          lunch
    WHEN  Hijam plans not eating 26 to 28 Nov in lunch and dinner for Maruf
          and Rabbi; then Maruf plans for Rabbi
    THEN  10 are saved and today's lunch is skipped for both as confirmed,
          with each member; today has both members' dinner 0 and totals,
          dinner's Cook for and the day's; Maruf's plan is 403
    """
    clock.now = datetime(2026, 11, 26, 4, 0, tzinfo=UTC)
    lunch, dinner = (str(flat.sessions[name].id) for name in ("Lunch", "Dinner"))
    chosen = [str(flat.maruf.id), str(flat.rabbi.id)]
    log_in_member(client, redis_client, clock, flat.hijam)
    client.post(
        "/api/v1/meal-days/confirm",
        json={"served_on": "2026-11-26", "meal_session_ids": [lunch]},
    )

    planned = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(
            flat,
            "Lunch",
            "Dinner",
            served_on="2026-11-26",
            until="2026-11-28",
            eating=False,
            membership_ids=chosen,
        ),
    )
    log_in_member(client, redis_client, clock, flat.maruf)
    for_rabbi = client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", membership_ids=[str(flat.rabbi.id)]),
    )

    assert planned.status_code == 200
    data = planned.json()["data"]
    assert data["saved"] == 10
    assert [
        (each["membership_id"], each["meal_session_id"], each["reason"])
        for each in data["skipped"]
    ] == [(member, lunch, "confirmed") for member in chosen]
    today = data["today"]
    assert sorted(
        (
            each["membership_id"],
            [(meal["meal_session_id"], meal["own"]) for meal in each["meals"]],
            each["member_total"],
        )
        for each in today["members"]
    ) == sorted((member, [(dinner, "0.0")], "0.0") for member in chosen)
    assert [each["id"] for each in today["sessions"]] == [dinner]
    assert "cook_for_total" in today
    assert for_rabbi.status_code == 403


def marufs_lunches(grid: dict[str, Any], flat: Flat) -> dict[str, tuple[str, bool]]:
    """Maruf's lunch cells in a grid answer: date → (own, is_default)."""
    lunch = str(flat.sessions["Lunch"].id)
    return {
        each["served_on"]: (each["own"], each["is_default"])
        for each in grid["entries"]
        if each["membership_id"] == str(flat.maruf.id)
        and each["meal_session_id"] == lunch
    }


def test_later_days_count_only_planned_meals(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN the home's default lunch is 1; it's 10:00 on 21 Nov
    WHEN  Maruf reads November's grid, plans eating lunch on 23 Nov, reads it
          again, and again the next day
    THEN  20 and 21 Nov lunch are 1 · default and 22 Nov has no entry; after
          the plan 23 Nov is 1, 22 Nov's day total 0 and 23 Nov's 1; on
          22 Nov its lunch is 1 · default
    """
    lunch = str(flat.sessions["Lunch"].id)
    log_in_member(client, redis_client, clock, flat.hijam)
    client.put(
        "/api/v1/meal-defaults/home", json=[{"meal_session_id": lunch, "own": "1"}]
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    before = client.get("/api/v1/meals").json()["data"]
    client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", served_on="2026-11-23"),
    )
    planned = client.get("/api/v1/meals").json()["data"]
    clock.advance(timedelta(days=1))
    log_in_member(client, redis_client, clock, flat.maruf)
    next_day = client.get("/api/v1/meals").json()["data"]

    cells = marufs_lunches(before, flat)
    assert cells["2026-11-20"] == cells["2026-11-21"] == ("1.0", True)
    assert "2026-11-22" not in cells
    assert marufs_lunches(planned, flat)["2026-11-23"] == ("1.0", False)
    totals = {
        each["served_on"]: Decimal(each["total"]) for each in planned["day_totals"]
    }
    assert (totals.get("2026-11-22", 0), totals["2026-11-23"]) == (0, 1)
    assert marufs_lunches(next_day, flat)["2026-11-22"] == ("1.0", True)


def test_plan_and_undo_answer_the_grid_change(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN the home's default lunch is 1 for its 3 members; it's 10:00 on
          21 Nov
    WHEN  Hijam (manager) plans Maruf eating 2 at lunch on 22-23 Nov, then
          Maruf undoes 23 Nov
    THEN  the plan's `month` is November with both cells 2, marked; 22 and
          23 Nov total 2; Maruf's lunch column 25; the month 67; the undo's
          has 23 Nov at 0, unmarked, not a default; 23 Nov total 0; his
          column 23; the month 65
    """
    lunch = str(flat.sessions["Lunch"].id)
    maruf = str(flat.maruf.id)
    log_in_member(client, redis_client, clock, flat.hijam)
    client.put(
        "/api/v1/meal-defaults/home", json=[{"meal_session_id": lunch, "own": "1"}]
    )

    planned = client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": "2026-11-22",
            "until": "2026-11-23",
            "eating": True,
            "sessions": [{"meal_session_id": lunch, "own": "2"}],
            "membership_ids": [maruf],
        },
    ).json()["data"]["month"]
    log_in_member(client, redis_client, clock, flat.maruf)
    undone = client.post(
        "/api/v1/meal-entries/undo",
        json={"served_on": "2026-11-23", "meal_session_ids": [lunch]},
    ).json()["data"]["month"]

    def cells(change: dict[str, Any]) -> list[tuple[str, Decimal, bool, bool]]:
        return sorted(
            (c["served_on"], Decimal(c["own"]), c["sure"], c["is_default"])
            for c in change["cells"]
            if c["membership_id"] == maruf and c["meal_session_id"] == lunch
        )

    def totals(change: dict[str, Any]) -> tuple[dict[str, Decimal], Decimal, Decimal]:
        days = {d["served_on"]: Decimal(d["total"]) for d in change["day_totals"]}
        [column] = [
            Decimal(c["total"])
            for c in change["column_totals"]
            if c["membership_id"] == maruf and c["meal_session_id"] == lunch
        ]
        return days, column, Decimal(change["total"])

    assert planned["month"] == "2026-11-01"
    assert cells(planned) == [
        ("2026-11-22", 2, True, False),
        ("2026-11-23", 2, True, False),
    ]
    assert totals(planned) == ({"2026-11-22": 2, "2026-11-23": 2}, 25, 67)
    assert cells(undone) == [("2026-11-23", 0, False, False)]
    assert totals(undone) == ({"2026-11-23": 0}, 23, 65)


def test_manager_sees_and_clears_a_members_plan(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN at 10:00 on 21 Nov Maruf planned not eating lunch 22-23 Nov and
          Hijam (manager) eating lunch 22 Nov
    WHEN  Hijam reads the planned days and undoes Maruf's run for him; Maruf
          reads his, then undoes Rabbi's lunch
    THEN  Hijam's list has both runs, each with its member and an id
          starting with it; the undo saved 2; Maruf's list is empty; his
          undo for Rabbi is refused (403)
    """
    lunch = str(flat.sessions["Lunch"].id)
    maruf, hijam = str(flat.maruf.id), str(flat.hijam.id)
    log_in_member(client, redis_client, clock, flat.maruf)
    client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(
            flat, "Lunch", served_on="2026-11-22", until="2026-11-23", eating=False
        ),
    )
    log_in_member(client, redis_client, clock, flat.hijam)
    client.post(
        "/api/v1/meal-entries/plan",
        json=plan_body(flat, "Lunch", served_on="2026-11-22"),
    )

    listed = client.get("/api/v1/meal-entries/planned").json()["data"]
    undone = client.post(
        "/api/v1/meal-entries/undo",
        json={
            "served_on": "2026-11-22",
            "until": "2026-11-23",
            "meal_session_ids": [lunch],
            "membership_ids": [maruf],
        },
    )
    log_in_member(client, redis_client, clock, flat.maruf)
    marufs = client.get("/api/v1/meal-entries/planned").json()["data"]
    for_rabbi = client.post(
        "/api/v1/meal-entries/undo",
        json={
            "served_on": "2026-11-22",
            "meal_session_ids": [lunch],
            "membership_ids": [str(flat.rabbi.id)],
        },
    )

    assert sorted((run["membership_id"], run["id"]) for run in listed) == sorted(
        [
            (hijam, f"{hijam}:2026-11-22:eating"),
            (maruf, f"{maruf}:2026-11-22:not-eating"),
        ]
    )
    assert undone.status_code == 200
    assert undone.json()["data"]["saved"] == 2
    assert marufs == []
    assert for_rabbi.status_code == 403


def test_undoing_answers_404_for_another_homes_member(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    session: Session,
    flat: Flat,
) -> None:
    """
    GIVEN Hijam (manager of "Our Flat") is logged in; Karim lives in
          "Old Fort"
    WHEN  Hijam undoes today's dinner for Karim
    THEN  it answers 404
    """
    karim = member_of_old_fort(session)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/meal-entries/undo",
        json={
            "served_on": TODAY,
            "meal_session_ids": [str(flat.sessions["Dinner"].id)],
            "membership_ids": [str(karim.id)],
        },
    )

    assert response.status_code == 404


@pytest.mark.parametrize("twice", [False, True], ids=["no member", "a member twice"])
def test_undoing_answers_422_for_a_bad_member_list(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    twice: bool,
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he undoes today's dinner naming no member, or Maruf twice
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    maruf = str(flat.maruf.id)

    response = client.post(
        "/api/v1/meal-entries/undo",
        json={
            "served_on": TODAY,
            "meal_session_ids": [str(flat.sessions["Dinner"].id)],
            "membership_ids": [maruf, maruf] if twice else [],
        },
    )

    assert response.status_code == 422


def test_large_answers_are_compressed(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf is logged in; his client accepts gzip
    WHEN  he reads November's meal grid (over 1 KB) and the health check
          (under 1 KB)
    THEN  the grid comes gzip-compressed; the health check comes as it is
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    accepts = {"Accept-Encoding": "gzip"}

    grid = client.get(
        "/api/v1/meals", params={"month": TODAY[:8] + "01"}, headers=accepts
    )
    health = client.get("/api/v1/health", headers=accepts)

    assert grid.status_code == 200
    assert grid.headers.get("content-encoding") == "gzip"
    assert health.headers.get("content-encoding") is None


def test_a_member_goes_away_and_their_meals_are_not_eating(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov: Rabbi, Hijam and Maruf eat the
          home's default lunch and dinner of 1; Maruf is logged in
    WHEN  he says he is away from today to 23 Nov, "Visiting family"
    THEN  it answers 201 with the away days; his I'm away list has them;
          today his lunch and dinner are 0, marked Not eating, he is away
          until 23 Nov, and lunch's Cook for is 2; changing his lunch is
          refused with "You're away on 21 Nov 2026."
    """
    for kind in ("Lunch", "Dinner"):
        session.add(
            MealDefault(
                home_id=flat.home_id,
                meal_session_id=flat.sessions[kind].id,
                own=Decimal(1),
            )
        )
    session.flush()
    log_in_member(client, redis_client, clock, flat.maruf)

    added = client.post(
        "/api/v1/away-days",
        json={"first_day": TODAY, "last_day": "2026-11-23", "note": "Visiting family"},
    )
    listed = client.get("/api/v1/away-days").json()["data"]
    today = client.get("/api/v1/meals/today").json()["data"]
    refused = client.put(
        "/api/v1/meal-entries", json=entry_body(flat, flat.maruf, "Lunch")
    )

    assert added.status_code == 201
    away = added.json()["data"]["away"]
    assert (away["first_day"], away["last_day"], away["note"], away["status"]) == (
        TODAY,
        "2026-11-23",
        "Visiting family",
        "approved",
    )
    assert [each["id"] for each in listed] == [away["id"]]
    [maruf] = [each for each in today["members"] if each["name"] == "Maruf"]
    assert maruf["away_until"] == "2026-11-23"
    assert [(Decimal(m["own"]), m["sure"]) for m in maruf["meals"]] == [
        (Decimal(0), True),
        (Decimal(0), True),
    ]
    lunch = str(flat.sessions["Lunch"].id)
    assert next(
        Decimal(each["cook_for"]) for each in today["sessions"] if each["id"] == lunch
    ) == Decimal(2)
    assert refused.status_code == 400
    assert refused.json()["message"] == (
        "You're away on 21 Nov 2026. Shorten your away days first."
    )


def away_row(
    session: Session,
    member: Membership,
    first: str,
    last: str,
    status: AbsenceStatus = AbsenceStatus.APPROVED,
) -> Absence:
    """Away days of ``member``, added by themselves, saved straight in the database."""
    row = Absence(
        home_id=member.home_id,
        membership_id=member.id,
        first_day=date.fromisoformat(first),
        last_day=date.fromisoformat(last),
        status=status,
        created_by=member.id,
    )
    session.add(row)
    session.flush()
    return row


def test_a_member_lists_their_own_away_days_latest_first(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's away days 2-3 Nov and 25-27 Nov, cancelled ones 10-12 Nov,
          and Hijam's 22 Nov; Maruf is logged in
    WHEN  he reads his away days
    THEN  he gets 25-27 Nov then 2-3 Nov, each added by Maruf
    """
    early = away_row(session, flat.maruf, "2026-11-02", "2026-11-03")
    late = away_row(session, flat.maruf, "2026-11-25", "2026-11-27")
    away_row(session, flat.maruf, "2026-11-10", "2026-11-12", AbsenceStatus.CANCELLED)
    away_row(session, flat.hijam, "2026-11-22", "2026-11-22")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/away-days")

    assert response.status_code == 200
    listed = response.json()["data"]
    assert [(each["id"], each["added_by"]) for each in listed] == [
        (str(late.id), "Maruf"),
        (str(early.id), "Maruf"),
    ]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("PATCH", "", {"note": "Back later"}),
        ("POST", "/cancel", None),
    ],
    ids=["change", "cancel"],
)
def test_cancelled_away_days_cant_change_or_cancel_again(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    """
    GIVEN Maruf's cancelled away days 23-24 Nov; Maruf is logged in
    WHEN  he changes or cancels them
    THEN  it answers 409 "These away days were already cancelled."
    """
    cancelled = away_row(
        session, flat.maruf, "2026-11-23", "2026-11-24", AbsenceStatus.CANCELLED
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.request(
        method, f"/api/v1/away-days/{cancelled.id}{path}", json=body
    )

    assert response.status_code == 409
    assert response.json()["message"] == "These away days were already cancelled."


def test_away_days_with_the_last_day_before_the_first_answer_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf is logged in
    WHEN  he adds away days from 23 Nov to 22 Nov
    THEN  it answers 422 and nothing is saved
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/away-days", json={"first_day": "2026-11-23", "last_day": "2026-11-22"}
    )

    assert response.status_code == 422
    assert session.exec(select(Absence)).all() == []


def test_changing_away_days_with_a_note_over_200_characters_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's away days 23-24 Nov; Maruf is logged in
    WHEN  he changes their note to 201 characters
    THEN  it answers 422
    """
    days = away_row(session, flat.maruf, "2026-11-23", "2026-11-24")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.patch(f"/api/v1/away-days/{days.id}", json={"note": "x" * 201})

    assert response.status_code == 422


@pytest.mark.parametrize("method", ["POST", "PATCH"])
@pytest.mark.parametrize(
    "guests",
    [["-1"], ["0.3"], ["1", "1"]],
    ids=["below 0", "not a half step", "a session twice"],
)
def test_away_days_with_bad_guest_meals_answer_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
    guests: list[str],
) -> None:
    """
    GIVEN Maruf's away days 23-24 Nov; Maruf is logged in
    WHEN  he adds 25-26 Nov, or changes 23-24 Nov, with dinner guest meals
          below 0, not in half steps, or dinner sent twice
    THEN  it answers 422
    """
    days = away_row(session, flat.maruf, "2026-11-23", "2026-11-24")
    dinner = str(flat.sessions["Dinner"].id)
    sent = [{"meal_session_id": dinner, "guests": count} for count in guests]
    log_in_member(client, redis_client, clock, flat.maruf)

    if method == "POST":
        response = client.post(
            "/api/v1/away-days",
            json={"first_day": "2026-11-25", "last_day": "2026-11-26", "guests": sent},
        )
    else:
        response = client.patch(f"/api/v1/away-days/{days.id}", json={"guests": sent})

    assert response.status_code == 422


@pytest.mark.parametrize("method", ["GET", "POST"], ids=["list", "add"])
def test_a_member_naming_another_member_for_away_days_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
) -> None:
    """
    GIVEN Maruf (a member) is logged in
    WHEN  he lists Hijam's away days, or adds some for Hijam
    THEN  it answers 403 and nothing is saved
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    hijam = str(flat.hijam.id)

    response = (
        client.get("/api/v1/away-days", params={"membership_id": hijam})
        if method == "GET"
        else client.post(
            "/api/v1/away-days",
            json={"membership_id": hijam, "first_day": TODAY, "last_day": TODAY},
        )
    )

    assert response.status_code == 403
    assert response.json()["message"] == (
        "Only the owner or a manager can see or change someone else's away days."
    )
    assert session.exec(select(Absence)).all() == []


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [("PATCH", "", {"note": "Back later"}), ("POST", "/cancel", None)],
    ids=["change", "cancel"],
)
def test_a_member_changing_another_members_away_days_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    """
    GIVEN Hijam's away days 23-24 Nov; Maruf (a member) is logged in
    WHEN  he changes or cancels them
    THEN  it answers 403; they stay as they were
    """
    hijams = away_row(session, flat.hijam, "2026-11-23", "2026-11-24")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.request(method, f"/api/v1/away-days/{hijams.id}{path}", json=body)

    assert response.status_code == 403
    session.refresh(hijams)
    assert (hijams.note, hijams.status) == (None, AbsenceStatus.APPROVED)


@pytest.mark.parametrize(
    "action", ["list", "add", "change", "cancel"], ids=lambda action: action
)
def test_another_homes_member_or_away_days_answer_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    action: str,
) -> None:
    """
    GIVEN Karim of "Old Fort" (another home) is away 23-24 Nov; Hijam
          (manager of "Our Flat") is logged in
    WHEN  he lists or adds Karim's away days, or changes or cancels them
    THEN  it answers 404; Karim's away days stay as they were, and no other
          is added
    """
    karim = member_of_old_fort(session)
    karims = away_row(session, karim, "2026-11-23", "2026-11-24")
    log_in_member(client, redis_client, clock, flat.hijam)
    url = f"/api/v1/away-days/{karims.id}"

    response = {
        "list": lambda: client.get(
            "/api/v1/away-days", params={"membership_id": str(karim.id)}
        ),
        "add": lambda: client.post(
            "/api/v1/away-days",
            json={
                "membership_id": str(karim.id),
                "first_day": TODAY,
                "last_day": TODAY,
            },
        ),
        "change": lambda: client.patch(url, json={"note": "Back later"}),
        "cancel": lambda: client.post(f"{url}/cancel"),
    }[action]()

    assert response.status_code == 404
    session.refresh(karims)
    assert (karims.note, karims.status) == (None, AbsenceStatus.APPROVED)
    assert session.exec(select(Absence)).all() == [karims]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [("PATCH", "", {"note": "Back later"}), ("POST", "/cancel", None)],
    ids=["change", "cancel"],
)
def test_unknown_away_days_answer_404(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    """
    GIVEN Maruf is logged in
    WHEN  he changes or cancels away days that don't exist
    THEN  it answers 404 "Away days not found."
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.request(
        method, f"/api/v1/away-days/{uuid.uuid7()}{path}", json=body
    )

    assert response.status_code == 404
    assert response.json()["message"] == "Away days not found."


def test_owner_adds_past_away_days_and_confirmed_meals_become_not_eating(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    session: Session,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov: Maruf eats the home's default lunch
          and dinner of 1; 18 Nov lunch is confirmed; Rabbi (owner) is
          logged in
    WHEN  he adds Maruf's away days 18-19 Nov
    THEN  it answers 201 with nothing skipped; November's grid shows Maruf
          0, marked Not eating, in every lunch and dinner on 18-19 Nov, the
          confirmed lunch included, and his billable meals are 0
    """
    for kind in ("Lunch", "Dinner"):
        session.add(
            MealDefault(
                home_id=flat.home_id,
                meal_session_id=flat.sessions[kind].id,
                own=Decimal(1),
            )
        )
    session.flush()
    log_in_member(client, redis_client, clock, flat.rabbi)
    lunch = str(flat.sessions["Lunch"].id)
    client.post(
        "/api/v1/meal-days/confirm",
        json={"served_on": "2026-11-18", "meal_session_ids": [lunch]},
    )

    added = client.post(
        "/api/v1/away-days",
        json={
            "membership_id": str(flat.maruf.id),
            "first_day": "2026-11-18",
            "last_day": "2026-11-19",
        },
    )
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]

    assert added.status_code == 201
    assert added.json()["data"]["skipped"] == []
    marufs = {
        (each["served_on"], each["meal_session_id"]): (
            Decimal(each["own"]),
            each["sure"],
        )
        for each in grid["entries"]
        if each["membership_id"] == str(flat.maruf.id)
        and each["served_on"] in ("2026-11-18", "2026-11-19")
    }
    assert marufs == {
        (day, str(flat.sessions[kind].id)): (Decimal(0), True)
        for day in ("2026-11-18", "2026-11-19")
        for kind in ("Lunch", "Dinner")
    }
    billable = {
        each["membership_id"]: Decimal(each["billable"]) for each in grid["members"]
    }
    assert billable[str(flat.maruf.id)] == 0


def test_a_manager_lists_a_members_away_days_latest_first(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's away days 2-3 Nov, added by Rabbi, and 25-27 Nov, added by
          Maruf; Hijam's 22 Nov; Hijam (manager) is logged in
    WHEN  Hijam reads Maruf's away days
    THEN  the list is 25-27 Nov added by Maruf, then 2-3 Nov added by Rabbi
    """
    early = away_row(session, flat.maruf, "2026-11-02", "2026-11-03")
    early.created_by = flat.rabbi.id
    late = away_row(session, flat.maruf, "2026-11-25", "2026-11-27")
    away_row(session, flat.hijam, "2026-11-22", "2026-11-22")
    session.flush()
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.get(
        "/api/v1/away-days", params={"membership_id": str(flat.maruf.id)}
    )

    assert response.status_code == 200
    listed = response.json()["data"]
    assert [(each["id"], each["added_by"]) for each in listed] == [
        (str(late.id), "Maruf"),
        (str(early.id), flat.rabbi.name),
    ]


@pytest.mark.parametrize(
    ("editor", "whose", "action", "status"),
    [
        ("hijam", "rabbi", "add", 201),
        ("hijam", "rabbi", "change", 200),
        ("hijam", "rabbi", "cancel", 200),
        ("rabbi", "hijam", "add", 201),
        ("rabbi", "hijam", "change", 200),
        ("rabbi", "hijam", "cancel", 200),
    ],
)
def test_the_owner_and_managers_manage_each_others_away_days(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    editor: str,
    whose: str,
    action: str,
    status: int,
) -> None:
    """
    GIVEN Rabbi (owner) and Hijam (manager); the other one's away days
          25-26 Nov, except when adding
    WHEN  one adds 22-23 Nov for the other, changes the note, or cancels them
    THEN  it answers 201 for the add and 200 for the change and the cancel
    """
    member: Membership = getattr(flat, whose)
    log_in_member(client, redis_client, clock, getattr(flat, editor))
    if action == "add":
        response = client.post(
            "/api/v1/away-days",
            json={
                "membership_id": str(member.id),
                "first_day": "2026-11-22",
                "last_day": "2026-11-23",
            },
        )
    else:
        row = away_row(session, member, "2026-11-25", "2026-11-26")
        if action == "change":
            response = client.patch(
                f"/api/v1/away-days/{row.id}", json={"note": "Back later"}
            )
        else:
            response = client.post(f"/api/v1/away-days/{row.id}/cancel")

    assert response.status_code == status


def test_a_member_asks_for_past_away_days_and_a_manager_approves(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    session: Session,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov: Maruf eats the home's default lunch
          and dinner of 1; 18 Nov lunch is confirmed
    WHEN  Maruf adds away days 18-19 Nov; Hijam (manager) reads the away
          requests and approves his
    THEN  the add answers 201, waiting, with no meal written; the approval
          answers 200, approved and decided by Hijam; November's grid shows
          Maruf 0, marked Not eating, in every lunch and dinner on 18-19
          Nov, the confirmed lunch included; no request is left
    """
    for kind in ("Lunch", "Dinner"):
        session.add(
            MealDefault(
                home_id=flat.home_id,
                meal_session_id=flat.sessions[kind].id,
                own=Decimal(1),
            )
        )
    session.flush()
    lunch = str(flat.sessions["Lunch"].id)
    log_in_member(client, redis_client, clock, flat.hijam)
    client.post(
        "/api/v1/meal-days/confirm",
        json={"served_on": "2026-11-18", "meal_session_ids": [lunch]},
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    asked = client.post(
        "/api/v1/away-days",
        json={"first_day": "2026-11-18", "last_day": "2026-11-19"},
    )
    log_in_member(client, redis_client, clock, flat.hijam)
    waiting = client.get("/api/v1/away-days/requests").json()["data"]
    away_id = asked.json()["data"]["away"]["id"]
    approved = client.post(f"/api/v1/away-days/{away_id}/approve")
    left = client.get("/api/v1/away-days/requests").json()["data"]
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]

    assert asked.status_code == 201
    assert asked.json()["data"]["away"]["status"] == "pending"
    assert [each["id"] for each in waiting] == [away_id]
    assert approved.status_code == 200
    assert approved.json()["data"]["away"]["status"] == "approved"
    assert left == []
    marufs = {
        (each["served_on"], each["meal_session_id"]): (
            Decimal(each["own"]),
            each["sure"],
        )
        for each in grid["entries"]
        if each["membership_id"] == str(flat.maruf.id)
        and each["served_on"] in ("2026-11-18", "2026-11-19")
    }
    assert marufs == {
        (day, str(flat.sessions[kind].id)): (Decimal(0), True)
        for day in ("2026-11-18", "2026-11-19")
        for kind in ("Lunch", "Dinner")
    }


def test_away_days_show_on_members_and_the_grid(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    session: Session,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov: Maruf eats the home's default lunch
          and dinner of 1
    WHEN  Hijam (manager) adds Maruf away 20-22 Nov with 1 guest meal at
          dinner; Rabbi reads the members and November's grid
    THEN  Maruf is away until 22 Nov and nobody else is; the grid lists his
          away days 20-22 Nov, and every dinner on those days is 0, marked
          Not eating, with 1 guest
    """
    for kind in ("Lunch", "Dinner"):
        session.add(
            MealDefault(
                home_id=flat.home_id,
                meal_session_id=flat.sessions[kind].id,
                own=Decimal(1),
            )
        )
    session.flush()
    dinner = str(flat.sessions["Dinner"].id)
    log_in_member(client, redis_client, clock, flat.hijam)

    added = client.post(
        "/api/v1/away-days",
        json={
            "membership_id": str(flat.maruf.id),
            "first_day": "2026-11-20",
            "last_day": "2026-11-22",
            "guests": [{"meal_session_id": dinner, "guests": "1"}],
        },
    )
    log_in_member(client, redis_client, clock, flat.rabbi)
    members = client.get("/api/v1/members").json()["data"]
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]

    assert added.status_code == 201
    assert {each["name"]: each["away_until"] for each in members} == {
        member.name: ("2026-11-22" if member is flat.maruf else None)
        for member in (flat.rabbi, flat.hijam, flat.maruf)
    }
    [marufs] = [m for m in grid["members"] if m["membership_id"] == str(flat.maruf.id)]
    assert [(a["first_day"], a["last_day"]) for a in marufs["away"]] == [
        ("2026-11-20", "2026-11-22")
    ]
    dinners = {
        each["served_on"]: (Decimal(each["own"]), each["sure"], Decimal(each["guests"]))
        for each in grid["entries"]
        if each["membership_id"] == str(flat.maruf.id)
        and each["meal_session_id"] == dinner
        and each["served_on"] in ("2026-11-20", "2026-11-21", "2026-11-22")
    }
    assert dinners == {
        day: (Decimal(0), True, Decimal(1))
        for day in ("2026-11-20", "2026-11-21", "2026-11-22")
    }


@pytest.mark.parametrize("viewer", ["maruf", "hijam"], ids=["a member", "a manager"])
def test_members_say_who_is_away_today_and_until_when(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    viewer: str,
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf away 20-22 Nov; Hijam's away days 21 Nov
          were cancelled; Rabbi's 21 Nov wait for an answer
    WHEN  Maruf (a member) or Hijam (a manager) reads the members
    THEN  Maruf is away until 22 Nov; Hijam and Rabbi aren't away
    """
    away_row(session, flat.maruf, "2026-11-20", "2026-11-22")
    away_row(session, flat.hijam, "2026-11-21", "2026-11-21", AbsenceStatus.CANCELLED)
    away_row(session, flat.rabbi, "2026-11-21", "2026-11-21", AbsenceStatus.PENDING)
    log_in_member(client, redis_client, clock, getattr(flat, viewer))

    members = client.get("/api/v1/members").json()["data"]

    assert {each["name"]: each["away_until"] for each in members} == {
        flat.maruf.name: "2026-11-22",
        flat.hijam.name: None,
        flat.rabbi.name: None,
    }


def test_the_grid_lists_each_members_away_days_in_its_month(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf away 30 Oct-2 Nov, 20-22 Nov and 1-3 Dec; his 10 Nov was
          cancelled, 12 Nov waits for an answer, 14 Nov was declined
    WHEN  Hijam reads November's grid
    THEN  Maruf's away days are 30 Oct-2 Nov and 20-22 Nov, each with its id;
          Hijam's are none
    """
    early = away_row(session, flat.maruf, "2026-10-30", "2026-11-02")
    late = away_row(session, flat.maruf, "2026-11-20", "2026-11-22")
    away_row(session, flat.maruf, "2026-12-01", "2026-12-03")
    for day, status in (
        ("2026-11-10", AbsenceStatus.CANCELLED),
        ("2026-11-12", AbsenceStatus.PENDING),
        ("2026-11-14", AbsenceStatus.DECLINED),
    ):
        away_row(session, flat.maruf, day, day, status)
    log_in_member(client, redis_client, clock, flat.hijam)

    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]

    away = {each["membership_id"]: each["away"] for each in grid["members"]}
    assert away[str(flat.maruf.id)] == [
        {"id": str(early.id), "first_day": "2026-10-30", "last_day": "2026-11-02"},
        {"id": str(late.id), "first_day": "2026-11-20", "last_day": "2026-11-22"},
    ]
    assert away[str(flat.hijam.id)] == []


def test_the_owner_and_managers_read_the_homes_away_requests_oldest_first(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's requests 18-19 Nov, asked at 09:00 on 21 Nov, and 15-16
          Nov, asked at 08:00; his approved, declined and cancelled away days;
          Karim's request in "Old Fort"; Hijam (manager) is logged in
    WHEN  Hijam reads the away requests
    THEN  he gets 15-16 Nov then 18-19 Nov, each added by Maruf
    """
    later = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.PENDING
    )
    later.created_at = datetime(2026, 11, 21, 3, tzinfo=UTC)
    earlier = away_row(
        session, flat.maruf, "2026-11-15", "2026-11-16", AbsenceStatus.PENDING
    )
    earlier.created_at = datetime(2026, 11, 21, 2, tzinfo=UTC)
    for status in (
        AbsenceStatus.APPROVED,
        AbsenceStatus.DECLINED,
        AbsenceStatus.CANCELLED,
    ):
        away_row(session, flat.maruf, "2026-11-10", "2026-11-11", status)
    karim = member_of_old_fort(session)
    away_row(session, karim, "2026-11-18", "2026-11-18", AbsenceStatus.PENDING)
    session.flush()
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.get("/api/v1/away-days/requests")

    assert response.status_code == 200
    listed = response.json()["data"]
    assert [(each["id"], each["added_by"]) for each in listed] == [
        (str(earlier.id), "Maruf"),
        (str(later.id), "Maruf"),
    ]


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "requests"), ("POST", "{id}/approve"), ("POST", "{id}/decline")],
    ids=["list", "approve", "decline"],
)
def test_a_member_cant_read_or_answer_away_requests(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    method: str,
    path: str,
) -> None:
    """
    GIVEN Maruf's request for away days 18-19 Nov; Maruf (a member) is
          logged in
    WHEN  he reads the away requests, or approves or declines his own
    THEN  it answers 403; the request still waits
    """
    asked = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.PENDING
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.request(method, f"/api/v1/away-days/{path.format(id=asked.id)}")

    assert response.status_code == 403
    session.refresh(asked)
    assert asked.status == AbsenceStatus.PENDING


@pytest.mark.parametrize("action", ["approve", "decline"])
@pytest.mark.parametrize("whose", ["another home", "unknown"])
def test_another_homes_or_unknown_away_requests_answer_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    action: str,
    whose: str,
) -> None:
    """
    GIVEN Karim of "Old Fort" (another home) asked for away days 18-19 Nov;
          Hijam (manager of "Our Flat") is logged in
    WHEN  he approves or declines Karim's request, or one that doesn't exist
    THEN  it answers 404 "Away days not found."; Karim's request still waits
    """
    karims = away_row(
        session,
        member_of_old_fort(session),
        "2026-11-18",
        "2026-11-19",
        AbsenceStatus.PENDING,
    )
    log_in_member(client, redis_client, clock, flat.hijam)
    away_id = karims.id if whose == "another home" else uuid.uuid7()

    response = client.post(f"/api/v1/away-days/{away_id}/{action}")

    assert response.status_code == 404
    assert response.json()["message"] == "Away days not found."
    session.refresh(karims)
    assert karims.status == AbsenceStatus.PENDING


@pytest.mark.parametrize("action", ["approve", "decline"])
def test_answering_an_away_request_by_an_id_that_isnt_a_uuid_answers_422(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    action: str,
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he approves or declines away request "abc"
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(f"/api/v1/away-days/abc/{action}")

    assert response.status_code == 422


@pytest.mark.xfail(
    strict=True,
    reason="acceptance: Home shows coming away days and my last planned day",
)
def test_today_lists_coming_away_days_and_my_last_planned_day(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov: Hijam adds Maruf away 20-22 Nov and
          himself 26-27 Nov; Maruf's 18 Nov waits as a request; Rabbi plans
          Not eating at lunch on 25 Nov
    WHEN  Rabbi reads today's meals
    THEN  `away` is Maruf 20-22 Nov then Hijam 26-27 Nov, each with its id,
          and Rabbi's last planned day is 25 Nov
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    marufs = client.post(
        "/api/v1/away-days",
        json={
            "membership_id": str(flat.maruf.id),
            "first_day": "2026-11-20",
            "last_day": "2026-11-22",
        },
    ).json()["data"]["away"]
    hijams = client.post(
        "/api/v1/away-days", json={"first_day": "2026-11-26", "last_day": "2026-11-27"}
    ).json()["data"]["away"]
    log_in_member(client, redis_client, clock, flat.maruf)
    client.post(
        "/api/v1/away-days", json={"first_day": "2026-11-18", "last_day": "2026-11-18"}
    )
    log_in_member(client, redis_client, clock, flat.rabbi)
    client.post(
        "/api/v1/meal-entries/plan",
        json={
            "served_on": "2026-11-25",
            "eating": False,
            "sessions": [{"meal_session_id": str(flat.sessions["Lunch"].id)}],
        },
    )

    today = client.get("/api/v1/meals/today").json()["data"]

    assert today["away"] == [
        {
            "id": marufs["id"],
            "membership_id": str(flat.maruf.id),
            "first_day": "2026-11-20",
            "last_day": "2026-11-22",
        },
        {
            "id": hijams["id"],
            "membership_id": str(flat.hijam.id),
            "first_day": "2026-11-26",
            "last_day": "2026-11-27",
        },
    ]
    assert today["my_planned_until"] == "2026-11-25"
