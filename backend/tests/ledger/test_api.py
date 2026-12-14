import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session

from app.modules.meals import service as meals_service
from app.modules.meals.schemas import ConfirmIn, MealEntryIn
from tests.conftest import MovableClock, upload
from tests.meals.conftest import TODAY, Flat
from tests.meals.test_api import log_in_member


@pytest.mark.xfail(
    strict=True,
    reason="acceptance: a member's groceries, once confirmed, set the cost per meal",
)
def test_a_member_records_groceries_and_once_confirmed_they_set_the_cost_per_meal(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf and Hijam each ate 1 lunch today (21 Nov), confirmed: 2
          billable meals in November
    WHEN  Maruf records ৳300.50 of groceries he bought today (rice, oil)
          with a receipt, and Rabbi (owner) confirms it from the entries
          waiting for him
    THEN  November's cost per meal is ৳150.25: Maruf's and Hijam's lunch
          cost ৳150.25 each, Rabbi's nothing, ৳300.50 in all
    """
    for member in (flat.maruf, flat.hijam):
        meals_service.save_meal_entry(
            session,
            flat.rabbi,
            MealEntryIn(
                membership_id=member.id,
                meal_session_id=flat.sessions["Lunch"].id,
                served_on=TODAY,
                own=Decimal(1),
            ),
            clock(),
        )
    meals_service.confirm_days(
        session,
        flat.rabbi,
        ConfirmIn(served_on=TODAY, meal_session_ids=[flat.sessions["Lunch"].id]),
        clock(),
    )

    log_in_member(client, redis_client, clock, flat.maruf)
    saved = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "300.50",
            "items": "Rice, oil",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    )
    assert saved.status_code == 201, saved.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    [waiting] = client.get("/api/v1/entries/waiting").json()["data"]
    confirmed = client.post(f"/api/v1/entries/{waiting['id']}/confirm")
    assert confirmed.status_code == 200, confirmed.text

    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]

    assert grid["cost_per_meal"] == "150.25"
    assert {member["name"]: member["cost"] for member in grid["members"]} == {
        "Rabbi Hasan": "0.00",
        "Hijam Shusil": "150.25",
        "Maruf": "150.25",
    }
    assert (grid["groceries"], grid["cost_total"]) == ("300.50", "300.50")
