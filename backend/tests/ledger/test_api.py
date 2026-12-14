import uuid
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session, select

from app.modules.accounts.models import Membership
from app.modules.files.models import AttachmentPurpose
from app.modules.ledger.models import Entry
from app.modules.meals import service as meals_service
from app.modules.meals.schemas import ConfirmIn, MealEntryIn
from tests.accounts.test_api import member_of_old_fort
from tests.conftest import MovableClock, a_file, upload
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


def groceries_body(
    buyer: Membership, session: Session, **changes: Any
) -> dict[str, Any]:
    """৳450 of potatoes, onions and eggs bought today from the pocket, with
    a ready receipt ``buyer`` uploaded, and any field changed."""
    receipt = a_file(session, buyer, purpose=AttachmentPurpose.RECEIPT)
    return {
        "id": str(uuid.uuid7()),
        "occurred_on": TODAY.isoformat(),
        "amount": "450.00",
        "items": "Potatoes, onions, eggs",
        "receipt_id": str(receipt.id),
        "paid_from": "pocket",
    } | changes


def test_a_members_groceries_answer_201_waiting_and_his_to_withdraw(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he sends POST /api/v1/entries/groceries for ৳450 with his receipt
    THEN  it answers 201 "Groceries saved" with the waiting entry, which he
          can withdraw and not confirm
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/groceries", json=groceries_body(flat.maruf, session)
    )

    body = response.json()
    assert (response.status_code, body["message"]) == (201, "Groceries saved")
    entry = body["data"]
    assert (entry["status"], entry["amount"], entry["member"]["name"]) == (
        "waiting",
        "450.00",
        "Maruf",
    )
    assert (entry["can_withdraw"], entry["can_confirm"]) == (True, False)


def test_entries_waiting_for_me_answer_200_mine_to_confirm(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf sent ৳450 of groceries, waiting
    WHEN  Hijam (manager) sends GET /api/v1/entries/waiting
    THEN  it answers 200 with Maruf's entry, which Hijam can confirm
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    client.post("/api/v1/entries/groceries", json=groceries_body(flat.maruf, session))
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.get("/api/v1/entries/waiting")

    assert response.status_code == 200
    [entry] = response.json()["data"]
    assert (entry["member"]["name"], entry["can_confirm"]) == ("Maruf", True)


def test_a_member_reads_everyones_entries_of_the_month(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Rabbi (owner) recorded ৳300 of groceries today, and Hijam
          (manager) ৳120
    WHEN  Maruf (member) sends GET /api/v1/entries?month=2026-11-01
    THEN  it answers 200 with both, though neither is his, and ৳420 of
          confirmed groceries
    """
    for staff, amount in [(flat.rabbi, "300.00"), (flat.hijam, "120.00")]:
        log_in_member(client, redis_client, clock, staff)
        client.post(
            "/api/v1/entries/groceries",
            json=groceries_body(staff, session, amount=amount),
        )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries", params={"month": "2026-11-01"})

    assert response.status_code == 200
    listed = response.json()["data"]
    assert sorted(each["member"]["name"] for each in listed["entries"]) == [
        "Hijam Shusil",
        "Rabbi Hasan",
    ]
    assert listed["total"] == "420.00"


@pytest.mark.parametrize("month", ["2026-10-01", "2026-12-01"])
def test_entries_of_a_month_the_page_doesnt_offer_answer_400(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    month: str,
) -> None:
    """
    GIVEN "Our Flat" starts in November 2026; it's 21 Nov 2026
    WHEN  Maruf asks for October's or December's entries
    THEN  it answers 400 "Choose a month from November 2026 to November 2026."
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries", params={"month": month})

    assert (response.status_code, response.json()["message"]) == (
        400,
        "Choose a month from November 2026 to November 2026.",
    )


def test_another_homes_receipt_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Karim, in "Old Fort", uploaded a receipt
    WHEN  Maruf records groceries with Karim's receipt as his
    THEN  it answers 404 "File not found.", and nothing of Old Fort shows
    """
    karim = member_of_old_fort(session)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(
            flat.maruf,
            session,
            receipt_id=str(
                a_file(session, karim, purpose=AttachmentPurpose.RECEIPT).id
            ),
        ),
    )

    assert (response.status_code, response.json()["message"]) == (
        404,
        "File not found.",
    )
    assert "Karim" not in response.text


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "-1"},
        {"amount": "1.234"},
        {"items": ""},
        {"items": "   "},
        {"items": "x" * 201},
    ],
    ids=["৳0", "below ৳0", "3 decimals", "no items", "blank items", "201 characters"],
)
def test_bad_groceries_answer_422_and_save_nothing(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Maruf is logged in
    WHEN  he records groceries of ৳0, below ৳0 or with 3 decimals, or with
          items empty, blank or 201 characters long
    THEN  it answers 422, and nothing is saved
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/groceries", json=groceries_body(flat.maruf, session, **changes)
    )

    assert response.status_code == 422
    assert session.exec(select(Entry)).all() == []


def maruf_sends(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> str:
    """Maruf sends ৳450 of groceries, waiting; the entry's id."""
    log_in_member(client, redis_client, clock, flat.maruf)
    saved = client.post(
        "/api/v1/entries/groceries", json=groceries_body(flat.maruf, session)
    )
    return saved.json()["data"]["id"]


@pytest.mark.parametrize(
    "body",
    [{}, {"reason": "other", "note": "x" * 201}],
    ids=["no reason", "a 201-character note"],
)
def test_a_rejection_with_no_reason_or_a_long_note_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    body: dict[str, str],
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries wait
    WHEN  Rabbi (owner) rejects them with no reason, or a 201-character note
    THEN  it answers 422, and they still wait
    """
    entry_id = maruf_sends(client, session, redis_client, clock, flat)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(f"/api/v1/entries/{entry_id}/reject", json=body)

    assert response.status_code == 422
    assert session.get_one(Entry, uuid.UUID(entry_id)).status == "waiting"


def test_a_save_sent_again_answers_200_with_the_saved_entry(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf saved ৳450 of groceries (201), and the answer was lost
    WHEN  his phone sends the same POST /api/v1/entries/groceries again
    THEN  it answers 200 "Groceries saved" with the same entry
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    body = groceries_body(flat.maruf, session)
    first = client.post("/api/v1/entries/groceries", json=body)

    again = client.post("/api/v1/entries/groceries", json=body)

    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json()["message"] == "Groceries saved"
    assert again.json()["data"] == first.json()["data"]
