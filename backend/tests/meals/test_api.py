from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session, select

from app.modules.accounts import sessions
from app.modules.accounts.constants import SESSION_COOKIE
from app.modules.accounts.models import Person
from tests.accounts.test_api import maruf_body, sign_up_owner
from tests.conftest import MovableClock

# TEST_NOW is 21 Nov 2026, 4 pm in Dhaka.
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
    return next(each["id"] for each in today["sessions"] if each["kind"] == kind)


@pytest.mark.xfail(strict=True, reason="acceptance: a member logs today's meals")
def test_member_logs_todays_meals_and_sees_cook_for(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", where Rabbi (the owner) and Maruf live from today
    WHEN  Maruf sets his own lunch to 1 for today
    THEN  today's meals list Maruf with lunch 1, and lunch's Cook for is 1
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = add_maruf(client)
    log_in_as(client, session, redis_client, clock, "+8801812345678")
    lunch = session_id(client.get("/api/v1/meals/today").json()["data"], "lunch")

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
    ) == Decimal(1)
    assert today["my_membership_id"] == maruf_id
