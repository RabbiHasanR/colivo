import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session, select

from app.modules.accounts.constants import HOME_HEADER
from app.modules.accounts.models import Membership, MembershipPeriod, Role
from app.modules.bills.models import Bill, BillCategory, BillClass
from app.modules.contacts.models import Contact, ContactDocument, HomeContactKind
from app.modules.files.models import AttachmentPurpose
from app.modules.homes.models import Home
from app.modules.ledger import service as ledger
from app.modules.ledger.models import Entry, Fund, FundKeeper, FundKind, RejectReason
from app.modules.ledger.schemas import (
    BillEditIn,
    BillIn,
    BillPaymentIn,
    BillRemoveIn,
    ConfirmEntryIn,
    FundInCorrectionIn,
    FundInIn,
    GiveIn,
    GroceryIn,
    HandoverIn,
    RejectIn,
    SavedEntryOut,
)
from app.modules.meals import service as meals_service
from app.modules.meals.schemas import ConfirmIn, MealEntryIn
from tests.accounts.test_api import maruf_body, member_of_old_fort, sign_up_owner
from tests.conftest import MovableClock, a_file, new_member, upload
from tests.ledger.conftest import Funds, a_category, a_contact
from tests.ledger.test_service import (
    a_receipt,
    a_refund,
    cooks_bill,
    give,
    groceries,
    holding,
    holds_home_fund,
    household,
    marufs_confirmed,
    money_in,
    shusil_keeps_the_home_fund,
    toward,
)
from tests.meals.conftest import TODAY, Flat
from tests.meals.test_api import log_in_member


def confirm(client: TestClient, entry_id: str) -> httpx2.Response:
    """Confirm the entry as whoever is logged in sees it now."""
    seen = client.get(f"/api/v1/entries/{entry_id}").json()["data"]
    return client.post(
        f"/api/v1/entries/{entry_id}/confirm", json={"updated_at": seen["updated_at"]}
    )


def test_a_member_records_groceries_and_once_confirmed_they_set_the_cost_per_meal(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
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
    confirmed = confirm(client, waiting["id"])
    assert confirmed.status_code == 200, confirmed.text

    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]

    assert grid["cost_per_meal"] == "150.25"
    assert {member["name"]: member["cost"] for member in grid["members"]} == {
        "Rabbi Hasan": "0.00",
        "Hijam Shusil": "150.25",
        "Maruf": "150.25",
    }
    assert (grid["groceries"], grid["cost_total"]) == ("300.50", "300.50")


def test_saving_confirmed_groceries_answers_the_months_new_total(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf recorded ৳300 of groceries today (21 Nov), still waiting
    WHEN  Rabbi (owner) records ৳500 of groceries today, saved confirmed,
          then confirms Maruf's
    THEN  his save answers November's confirmed total ৳500, and the
          confirm answers ৳800
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    marufs = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "300.00",
            "items": "Rice",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    ).json()["data"]
    log_in_member(client, redis_client, clock, flat.rabbi)

    saved = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "500.00",
            "items": "Fish, eggs",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    )
    confirmed = confirm(client, marufs["id"])

    assert saved.status_code == 201, saved.text
    assert saved.json()["data"]["spent"]["groceries"] == "500.00"
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["data"]["spent"]["groceries"] == "800.00"


def test_groceries_saved_as_priced_items_count_their_sum(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN nothing is recorded in November
    WHEN  Maruf records groceries bought today as three items, Rice ৳300,
          Oil ৳180.50 and Chicken ৳420, and Rabbi (owner) confirms them
    THEN  the entry's amount is ৳900.50 with the three items in order, and
          November's confirmed groceries are ৳900.50
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    saved = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "lines": [
                {"name": "Rice", "price": "300"},
                {"name": "Oil", "price": "180.50"},
                {"name": "Chicken", "price": "420"},
            ],
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    )
    assert saved.status_code == 201, saved.text
    log_in_member(client, redis_client, clock, flat.rabbi)

    confirmed = confirm(client, saved.json()["data"]["id"])

    assert confirmed.status_code == 200, confirmed.text
    entry = confirmed.json()["data"]
    assert (entry["amount"], entry["note"]) == ("900.50", None)
    assert entry["lines"] == [
        {"name": "Rice", "price": "300.00"},
        {"name": "Oil", "price": "180.50"},
        {"name": "Chicken", "price": "420.00"},
    ]
    assert entry["spent"]["groceries"] == "900.50"


def test_a_waiting_entry_is_edited_then_deleted_and_its_history_keeps_both(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf recorded ৳450 of groceries today (21 Nov), "Rice, oil",
          still waiting
    WHEN  he edits them into two items, Rice ৳300 and Oil ৳200, because of
          a "typo", then deletes them as entered twice
    THEN  November's entries no longer list them, and reading the entry
          answers it deleted, ৳500 with its two items, its history latest
          first: Deleted, Edited (amount ৳450 → ৳500, the items written
          out → priced) and Created, all by Maruf
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    receipt_id = upload(client, "receipt")
    entry_id = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "450.00",
            "items": "Rice, oil",
            "receipt_id": receipt_id,
            "paid_from": "pocket",
        },
    ).json()["data"]["id"]

    edited = client.put(
        f"/api/v1/entries/{entry_id}",
        json={
            "kind": "grocery",
            "occurred_on": TODAY.isoformat(),
            "lines": [
                {"name": "Rice", "price": "300"},
                {"name": "Oil", "price": "200"},
            ],
            "receipt_id": receipt_id,
            "paid_from": "pocket",
            "reason": "typo",
        },
    )
    deleted = client.post(
        f"/api/v1/entries/{entry_id}/delete",
        json={"reason": "entered_twice"},
    )
    november = client.get("/api/v1/entries", params={"month": "2026-11-01"})
    read = client.get(f"/api/v1/entries/{entry_id}")

    assert edited.status_code == 200, edited.text
    assert deleted.status_code == 200, deleted.text
    assert november.json()["data"]["entries"] == []
    entry = read.json()["data"]
    assert (entry["status"], entry["amount"], entry["delete_reason"]) == (
        "deleted",
        "500.00",
        "entered_twice",
    )
    assert entry["lines"] == [
        {"name": "Rice", "price": "300.00"},
        {"name": "Oil", "price": "200.00"},
    ]
    history = [
        (row["by"], row["action"], row["changes"], row["reason"], row["note"])
        for row in entry["history"]
    ]
    assert history == [
        ("Maruf", "deleted", [], "entered_twice", None),
        (
            "Maruf",
            "edited",
            [
                {"field": "amount", "old": "450.00", "new": "500.00"},
                {"field": "items", "old": "Rice, oil", "new": None},
                {
                    "field": "lines",
                    "old": [],
                    "new": [
                        {"name": "Rice", "price": "300.00"},
                        {"name": "Oil", "price": "200.00"},
                    ],
                },
            ],
            None,
            "typo",
        ),
        ("Maruf", "created", [], None, None),
    ]


def test_any_member_reads_an_entry_with_its_history(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    clean_storage: str,
) -> None:
    """
    GIVEN Rabbi (owner) recorded ৳500 of groceries today, saved confirmed
    WHEN  Maruf (member) opens the entry
    THEN  it answers 200 with the entry and its history, Created by Rabbi;
          Maruf may neither edit nor delete it
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    entry_id = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "500.00",
            "items": "Fish, eggs",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    ).json()["data"]["id"]
    log_in_member(client, redis_client, clock, flat.maruf)

    read = client.get(f"/api/v1/entries/{entry_id}")

    assert read.status_code == 200, read.text
    entry = read.json()["data"]
    assert (entry["id"], entry["status"]) == (entry_id, "confirmed")
    assert [(row["by"], row["action"]) for row in entry["history"]] == [
        ("Rabbi Hasan", "created")
    ]
    assert (entry["can_edit"], entry["can_delete"]) == (False, False)


def test_an_edit_answers_200_still_waiting_with_history_and_spendable(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  he edits them to ৳400
    THEN  it answers 200: still waiting, ৳400, its history Edited then
          Created, and what he can spend on it (nothing shared)
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    body = {
        "occurred_on": TODAY.isoformat(),
        "amount": "450.00",
        "items": "Rice, oil",
        "receipt_id": upload(client, "receipt"),
        "paid_from": "pocket",
    }
    entry_id = client.post(
        "/api/v1/entries/groceries", json=body | {"id": str(uuid.uuid7())}
    ).json()["data"]["id"]

    edited = client.put(
        f"/api/v1/entries/{entry_id}", json=body | {"kind": "grocery", "amount": "400"}
    )

    assert edited.status_code == 200, edited.text
    entry = edited.json()["data"]
    assert (entry["status"], entry["amount"]) == ("waiting", "400.00")
    assert [row["action"] for row in entry["history"]] == ["edited", "created"]
    assert entry["spendable"]["cash"] == []


def test_an_edit_with_both_written_out_and_priced_items_answers_422(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  he edits them sending an amount with items and priced items too
    THEN  it answers 422 and they stay ৳450
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    body = {
        "occurred_on": TODAY.isoformat(),
        "amount": "450.00",
        "items": "Rice, oil",
        "receipt_id": upload(client, "receipt"),
        "paid_from": "pocket",
    }
    entry_id = client.post(
        "/api/v1/entries/groceries", json=body | {"id": str(uuid.uuid7())}
    ).json()["data"]["id"]

    edited = client.put(
        f"/api/v1/entries/{entry_id}",
        json=body | {"kind": "grocery", "lines": [{"name": "Rice", "price": "300"}]},
    )

    assert edited.status_code == 422, edited.text
    read = client.get(f"/api/v1/entries/{entry_id}").json()["data"]
    assert read["amount"] == "450.00"


def test_a_delete_answers_200_with_the_months_total_and_history(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Rabbi (owner) recorded ৳500 of groceries today, saved confirmed
    WHEN  he deletes them: wrong date, "It was October"
    THEN  it answers 200: deleted with that reason and note, November's
          confirmed groceries ৳0, its history Deleted then Created
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    entry_id = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "500.00",
            "items": "Fish, eggs",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    ).json()["data"]["id"]

    deleted = client.post(
        f"/api/v1/entries/{entry_id}/delete",
        json={"reason": "wrong_date", "note": "It was October"},
    )

    assert deleted.status_code == 200, deleted.text
    entry = deleted.json()["data"]
    assert (entry["status"], entry["delete_reason"], entry["delete_note"]) == (
        "deleted",
        "wrong_date",
        "It was October",
    )
    assert entry["spent"]["groceries"] == "0.00"
    assert [row["action"] for row in entry["history"]] == ["deleted", "created"]


@pytest.mark.parametrize(
    "body", [{}, {"reason": "other", "note": "x" * 201}], ids=["no reason", "long note"]
)
def test_a_bad_delete_answers_422_and_deletes_nothing(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
    body: dict[str, Any],
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  he deletes them with no reason, or a note of 201 characters
    THEN  it answers 422, and they still wait
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    entry_id = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "450.00",
            "items": "Rice, oil",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    ).json()["data"]["id"]

    deleted = client.post(f"/api/v1/entries/{entry_id}/delete", json=body)

    assert deleted.status_code == 422, deleted.text
    read = client.get(f"/api/v1/entries/{entry_id}").json()["data"]
    assert read["status"] == "waiting"


def test_the_owner_chooses_the_grocery_fund_keepers(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi signs up "Our Flat" and adds Maruf as a member
    WHEN  he makes Maruf a keeper of the grocery fund
    THEN  Maruf sees both funds: himself keeping the grocery fund, nobody
          keeping the home fund
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]
    funds = client.get("/api/v1/funds").json()["data"]
    grocery = next(fund for fund in funds if fund["kind"] == "grocery")

    kept = client.put(
        f"/api/v1/funds/{grocery['id']}/keepers", json={"membership_ids": [maruf_id]}
    )

    assert kept.status_code == 200, kept.text
    log_in_member(
        client, redis_client, clock, session.get_one(Membership, uuid.UUID(maruf_id))
    )
    seen = client.get("/api/v1/funds").json()["data"]
    assert [(fund["kind"], fund["keepers"]) for fund in seen] == [
        ("grocery", [{"id": maruf_id, "name": "Maruf"}]),
        ("home", []),
    ]


def test_money_put_in_is_confirmed_by_its_holder_who_then_spends_it_on_groceries(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf keeps Our Flat's grocery fund, and Shusil lives there too
    WHEN  Shusil puts ৳2,000 in, naming Maruf as the one who got it; Maruf
          confirms it from the entries waiting for him, then records ৳450
          of groceries bought today, paid from the grocery fund
    THEN  the grocery fund holds ৳1,550, all with Maruf; this month ৳2,000
          was put in, credited to Shusil, and ৳450 spent
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=flat.maruf.id,
            started_on=TODAY,
        )
    )
    session.flush()

    log_in_member(client, redis_client, clock, shusil)
    put_in = client.post(
        "/api/v1/entries/fund-in",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "holder_id": str(flat.maruf.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "2000.00",
            "receipt_id": upload(client, "receipt"),
        },
    )
    assert put_in.status_code == 201, put_in.text
    log_in_member(client, redis_client, clock, flat.maruf)
    [waiting] = client.get("/api/v1/entries/waiting").json()["data"]
    confirmed = confirm(client, waiting["id"])
    assert confirmed.status_code == 200, confirmed.text
    spent = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "450.00",
            "items": "Potatoes, onions, eggs",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "held",
            "fund_id": str(funds.grocery.id),
        },
    )
    assert spent.status_code == 201, spent.text

    [grocery, _] = client.get("/api/v1/funds").json()["data"]
    moves = client.get("/api/v1/entries/moves").json()["data"]

    assert grocery["total"] == "1550.00"
    assert [(holder["name"], holder["cash"]) for holder in grocery["holders"]] == [
        ("Maruf", "1550.00"),
        ("Hijam Shusil", "0.00"),
        ("Rabbi Hasan", "0.00"),
    ]
    assert [entry["member"]["name"] for entry in moves["entries"]] == ["Shusil"]
    [came_to, _] = moves["totals"]
    assert (came_to["put_in"], came_to["spent"]) == ("2000.00", "450.00")


def test_a_holder_gives_money_the_shopper_spends_it_and_hands_the_rest_back(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Shusil keeps Our Flat's grocery fund and holds ৳2,000 of it
    WHEN  Shusil gives Maruf ৳500 for groceries; Maruf confirms it from the
          entries waiting for him, records ৳420 of groceries paid from it
          and hands the ৳80 left back to Shusil, who confirms it
    THEN  the grocery fund holds ৳1,580, all with Shusil; Maruf, with nothing
          left, has none of it
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=shusil.id,
            started_on=TODAY,
        )
    )
    receipt = a_file(session, shusil, purpose=AttachmentPurpose.RECEIPT)
    ledger.record_fund_in(
        session,
        shusil,
        FundInIn(
            id=uuid.uuid7(),
            fund_id=funds.grocery.id,
            occurred_on=TODAY,
            amount=Decimal(2000),
            receipt_id=receipt.id,
        ),
        clock(),
    )

    log_in_member(client, redis_client, clock, shusil)
    given = client.post(
        "/api/v1/entries/give",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "member_id": str(flat.maruf.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "500.00",
        },
    )
    assert given.status_code == 201, given.text
    log_in_member(client, redis_client, clock, flat.maruf)
    [to_maruf] = client.get("/api/v1/entries/waiting").json()["data"]
    received = confirm(client, to_maruf["id"])
    assert received.status_code == 200, received.text
    spent = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "420.00",
            "items": "Rice, dal",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "given",
            "fund_id": str(funds.grocery.id),
        },
    )
    assert spent.status_code == 201, spent.text
    handed = client.post(
        "/api/v1/entries/handover",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "holder_id": str(shusil.id),
            "from": "given",
            "occurred_on": TODAY.isoformat(),
            "amount": "80.00",
        },
    )
    assert handed.status_code == 201, handed.text
    log_in_member(client, redis_client, clock, shusil)
    [waiting] = client.get("/api/v1/entries/waiting").json()["data"]
    confirmed = confirm(client, waiting["id"])
    assert confirmed.status_code == 200, confirmed.text

    [grocery, _] = client.get("/api/v1/funds").json()["data"]

    assert grocery["total"] == "1580.00"
    assert [(holder["name"], holder["cash"]) for holder in grocery["holders"]] == [
        ("Shusil", "1580.00"),
        ("Hijam Shusil", "0.00"),
        ("Rabbi Hasan", "0.00"),
    ]
    assert grocery["with_shoppers"] == []


def test_cash_is_handed_over_and_a_holder_is_removed_only_after(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Shusil keeps Our Flat's grocery fund and holds ৳2,000 of it
    WHEN  the owner tries to take Shusil's keeping away; Shusil hands the
          ৳2,000 to the owner, who confirms it, moves ৳300 of it to the home
          fund for himself, spends ৳200 of that on groceries, and then takes
          Shusil's keeping away again
    THEN  the first try is refused with what Shusil still holds; the second
          works; the grocery fund holds ৳1,700 and the home fund ৳100, all
          with the owner
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=shusil.id,
            started_on=TODAY,
        )
    )
    receipt = a_file(session, shusil, purpose=AttachmentPurpose.RECEIPT)
    ledger.record_fund_in(
        session,
        shusil,
        FundInIn(
            id=uuid.uuid7(),
            fund_id=funds.grocery.id,
            occurred_on=TODAY,
            amount=Decimal(2000),
            receipt_id=receipt.id,
        ),
        clock(),
    )
    keepers = f"/api/v1/funds/{funds.grocery.id}/keepers"

    log_in_member(client, redis_client, clock, flat.rabbi)
    refused = client.put(keepers, json={"membership_ids": []})
    log_in_member(client, redis_client, clock, shusil)
    handed = client.post(
        "/api/v1/entries/handover",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "holder_id": str(flat.rabbi.id),
            "from": "held",
            "occurred_on": TODAY.isoformat(),
            "amount": "2000.00",
        },
    )
    assert handed.status_code == 201, handed.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirmed = confirm(client, handed.json()["data"]["id"])
    assert confirmed.status_code == 200, confirmed.text
    moved = client.post(
        "/api/v1/entries/handover",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "to_fund_id": str(funds.home.id),
            "holder_id": str(flat.rabbi.id),
            "from": "held",
            "occurred_on": TODAY.isoformat(),
            "amount": "300.00",
        },
    )
    assert moved.status_code == 201, moved.text
    spent = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "occurred_on": TODAY.isoformat(),
            "amount": "200.00",
            "items": "Oil, salt",
            "receipt_id": str(
                a_file(session, flat.rabbi, purpose=AttachmentPurpose.RECEIPT).id
            ),
            "paid_from": "held",
            "fund_id": str(funds.home.id),
        },
    )
    assert spent.status_code == 201, spent.text
    removed = client.put(keepers, json={"membership_ids": []})

    assert (refused.status_code, refused.json()["message"]) == (
        400,
        "Shusil still holds ৳2,000. They hand it over first.",
    )
    assert removed.status_code == 200, removed.text
    grocery, home = client.get("/api/v1/funds").json()["data"]
    assert (grocery["total"], home["total"]) == ("1700.00", "100.00")
    assert [(each["name"], each["cash"]) for each in home["holders"]] == [
        ("Hijam Shusil", "0.00"),
        ("Rabbi Hasan", "100.00"),
    ]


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
    THEN  it answers 200 with both, though neither is his; the month's cards
          say ৳420 of confirmed groceries
    """
    for staff, amount in [(flat.rabbi, "300.00"), (flat.hijam, "120.00")]:
        log_in_member(client, redis_client, clock, staff)
        client.post(
            "/api/v1/entries/groceries",
            json=groceries_body(staff, session, amount=amount),
        )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries", params={"month": "2026-11-01"})
    cards = client.get("/api/v1/entries/summary", params={"month": "2026-11-01"})

    assert response.status_code == 200
    listed = response.json()["data"]
    assert sorted(each["member"]["name"] for each in listed["entries"]) == [
        "Hijam Shusil",
        "Rabbi Hasan",
    ]
    assert cards.json()["data"]["spent"]["groceries"] == "420.00"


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


ONLY_ITEMS = {"amount": None, "items": None}


@pytest.mark.parametrize(
    "changes",
    [
        {"lines": [{"name": "Rice", "price": "300"}]},
        ONLY_ITEMS,
        ONLY_ITEMS | {"lines": []},
        ONLY_ITEMS | {"lines": [{"name": "Rice"}]},
        ONLY_ITEMS | {"lines": [{"name": "Rice", "price": "0"}]},
        ONLY_ITEMS | {"lines": [{"name": "  ", "price": "300"}]},
        ONLY_ITEMS | {"lines": [{"name": "Rice", "price": "1"}] * 51},
    ],
    ids=[
        "both forms",
        "neither",
        "no items",
        "an item without a price",
        "a price of 0",
        "a blank name",
        "51 items",
    ],
)
def test_bad_priced_items_answer_422_and_save_nothing(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Maruf is logged in
    WHEN  he records groceries with both an amount and priced items, with
          neither, with no items, or with an item without a price, priced
          ৳0, with a blank name, or 51 of them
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


def test_a_member_records_groceries_another_member_bought_answers_201_waiting(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he records groceries Hijam bought, from Hijam's pocket
    THEN  it answers 201 with them waiting for the owner or a manager,
          Hijam's
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(flat.maruf, session, member_id=str(flat.hijam.id)),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (entry["status"], entry["member"]["name"]) == ("waiting", "Hijam Shusil")


@pytest.mark.parametrize(
    ("action", "body"),
    [
        ("confirm", {"updated_at": "2026-11-21T06:00:00Z"}),
        ("reject", {"reason": "other"}),
    ],
)
def test_a_member_confirming_or_rejecting_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    action: str,
    body: dict[str, str] | None,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries wait; Nila is a member too
    WHEN  Nila confirms or rejects them
    THEN  it answers 403 "Only the owner or a manager confirms this.", and
          they still wait
    """
    entry_id = maruf_sends(client, session, redis_client, clock, flat)
    nila = new_member(session, flat.home_id, "Nila", "+8801512345678")
    log_in_member(client, redis_client, clock, nila)

    response = client.post(f"/api/v1/entries/{entry_id}/{action}", json=body)

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Only the owner or a manager confirms this.",
    )
    assert session.get_one(Entry, uuid.UUID(entry_id)).status == "waiting"


def test_withdrawing_anothers_entry_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries wait
    WHEN  Rabbi (owner) withdraws them
    THEN  it answers 403 "Only its sender withdraws an entry.", and they
          still wait
    """
    entry_id = maruf_sends(client, session, redis_client, clock, flat)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(f"/api/v1/entries/{entry_id}/withdraw")

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Only its sender withdraws an entry.",
    )
    assert session.get_one(Entry, uuid.UUID(entry_id)).status == "waiting"


@pytest.mark.parametrize(
    ("who", "action", "body"),
    [
        ("rabbi", "confirm", {"updated_at": "2026-11-21T06:00:00Z"}),
        ("rabbi", "reject", {"reason": "other"}),
        ("maruf", "withdraw", None),
    ],
)
def test_deciding_an_entry_no_longer_waiting_answers_409(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    who: str,
    action: str,
    body: dict[str, str] | None,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries, already confirmed by Rabbi (owner)
    WHEN  Rabbi confirms or rejects them, or Maruf withdraws them
    THEN  it answers 409 "This entry is already confirmed.", and it stays
          confirmed
    """
    entry_id = maruf_sends(client, session, redis_client, clock, flat)
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirm(client, entry_id)
    log_in_member(client, redis_client, clock, getattr(flat, who))

    response = client.post(f"/api/v1/entries/{entry_id}/{action}", json=body)

    assert (response.status_code, response.json()["message"]) == (
        409,
        "This entry is already confirmed.",
    )
    assert session.get_one(Entry, uuid.UUID(entry_id)).status == "confirmed"


@pytest.mark.parametrize(
    ("whose", "action", "body"),
    [
        ("another home's", "confirm", {"updated_at": "2026-11-21T06:00:00Z"}),
        ("another home's", "reject", {"reason": "other"}),
        ("another home's", "withdraw", None),
        ("nobody's", "confirm", {"updated_at": "2026-11-21T06:00:00Z"}),
    ],
)
def test_another_homes_entry_answers_404_and_is_never_listed(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    whose: str,
    action: str,
    body: dict[str, str] | None,
) -> None:
    """
    GIVEN Karim, in "Old Fort", sent groceries, waiting
    WHEN  Rabbi (owner of "Our Flat") confirms, rejects or withdraws them, or
          an entry id that doesn't exist
    THEN  it answers 404 "Entry not found.", Karim's still wait, and they are
          in neither Rabbi's month nor his waiting list
    """
    karim = member_of_old_fort(session)
    karims, _ = ledger.record_groceries(
        session,
        karim,
        GroceryIn(**groceries_body(karim, session)),
        clock(),
    )
    entry_id = karims.id if whose == "another home's" else uuid.uuid7()
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(f"/api/v1/entries/{entry_id}/{action}", json=body)

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Entry not found.",
    )
    assert session.get_one(Entry, karims.id).status == "waiting"
    assert client.get("/api/v1/entries").json()["data"]["entries"] == []
    assert client.get("/api/v1/entries/waiting").json()["data"] == []


@pytest.mark.parametrize("whose", ["another home's", "nobody's"])
@pytest.mark.parametrize("action", ["read", "edit", "delete"])
def test_reading_editing_or_deleting_another_homes_entry_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    whose: str,
    action: str,
) -> None:
    """
    GIVEN Karim, in "Old Fort", sent groceries, waiting
    WHEN  Rabbi (owner of "Our Flat") reads, edits or deletes them, or an
          entry id that doesn't exist
    THEN  it answers 404 "Entry not found.", and Karim's still wait, ৳450
    """
    karim = member_of_old_fort(session)
    body = groceries_body(karim, session)
    karims, _ = ledger.record_groceries(session, karim, GroceryIn(**body), clock())
    entry_id = karims.id if whose == "another home's" else uuid.uuid7()
    log_in_member(client, redis_client, clock, flat.rabbi)
    path = f"/api/v1/entries/{entry_id}"
    edit = {key: value for key, value in body.items() if key != "id"}

    response = {
        "read": lambda: client.get(path),
        "edit": lambda: client.put(
            path, json=edit | {"kind": "grocery", "amount": "1.00"}
        ),
        "delete": lambda: client.post(f"{path}/delete", json={"reason": "other"}),
    }[action]()

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Entry not found.",
    )
    saved = session.get_one(Entry, karims.id)
    assert (saved.status, saved.amount) == ("waiting", Decimal("450.00"))


def test_another_homes_member_as_bought_by_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Karim is a member of "Old Fort"
    WHEN  Rabbi (owner of "Our Flat") records groceries bought by Karim
    THEN  it answers 404 "Member not found.", and nothing is saved
    """
    karim = member_of_old_fort(session)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(flat.rabbi, session, member_id=str(karim.id)),
    )

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Member not found.",
    )
    assert session.exec(select(Entry)).all() == []


def keepers_of(fund: dict[str, Any]) -> dict[str, Any]:
    """A fund as answered, with only its id, kind and keepers."""
    return {key: fund[key] for key in ("id", "kind", "keepers")}


@pytest.mark.parametrize("who", ["rabbi", "hijam", "maruf"])
def test_funds_answer_both_funds_grocery_first_with_their_keepers_to_everyone(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    who: str,
) -> None:
    """
    GIVEN Maruf keeps Our Flat's home fund
    WHEN  the owner, a manager or a member reads the funds
    THEN  both funds are answered, grocery first, with their keepers
    """
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.home.id,
            membership_id=flat.maruf.id,
            started_on=TODAY,
        )
    )
    session.flush()
    log_in_member(client, redis_client, clock, getattr(flat, who))

    response = client.get("/api/v1/funds")

    assert response.status_code == 200, response.text
    assert [keepers_of(fund) for fund in response.json()["data"]] == [
        {"id": str(funds.grocery.id), "kind": "grocery", "keepers": []},
        {
            "id": str(funds.home.id),
            "kind": "home",
            "keepers": [{"id": str(flat.maruf.id), "name": "Maruf"}],
        },
    ]


def test_setting_keepers_answers_the_fund_with_its_keepers_a_to_z(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) is logged in
    WHEN  he makes Maruf and Hijam keepers of the grocery fund
    THEN  the answer is the grocery fund with Hijam, then Maruf
    """
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.put(
        f"/api/v1/funds/{funds.grocery.id}/keepers",
        json={"membership_ids": [str(flat.maruf.id), str(flat.hijam.id)]},
    )

    assert response.status_code == 200, response.text
    assert keepers_of(response.json()["data"]) == {
        "id": str(funds.grocery.id),
        "kind": "grocery",
        "keepers": [
            {"id": str(flat.hijam.id), "name": "Hijam Shusil"},
            {"id": str(flat.maruf.id), "name": "Maruf"},
        ],
    }


def test_a_manager_sets_keepers(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Hijam (manager) is logged in
    WHEN  he makes Maruf a keeper of the grocery fund
    THEN  the answer is the grocery fund with Maruf keeping it
    """
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(
        f"/api/v1/funds/{funds.grocery.id}/keepers",
        json={"membership_ids": [str(flat.maruf.id)]},
    )

    assert response.status_code == 200, response.text
    assert keepers_of(response.json()["data"])["keepers"] == [
        {"id": str(flat.maruf.id), "name": "Maruf"}
    ]


def test_a_member_setting_keepers_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he makes himself a keeper of the grocery fund
    THEN  it answers 403, and nobody keeps it
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        f"/api/v1/funds/{funds.grocery.id}/keepers",
        json={"membership_ids": [str(flat.maruf.id)]},
    )

    assert response.status_code == 403
    assert session.exec(select(FundKeeper)).all() == []


@pytest.mark.parametrize(
    ("other_homes", "message"),
    [("fund", "Fund not found."), ("member", "Member not found.")],
)
def test_another_homes_fund_or_member_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    other_homes: str,
    message: str,
) -> None:
    """
    GIVEN Karim is a member of "Old Fort", which has its own funds
    WHEN  Rabbi (owner of "Our Flat") sets the keepers of Old Fort's grocery
          fund, or makes Karim a keeper of Our Flat's
    THEN  it answers 404, and nobody keeps any fund
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    [old_fort_fund, _] = ledger.home_funds(session, karim)
    fund_id, member = (
        (old_fort_fund.id, flat.maruf)
        if other_homes == "fund"
        else (funds.grocery.id, karim)
    )
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.put(
        f"/api/v1/funds/{fund_id}/keepers",
        json={"membership_ids": [str(member.id)]},
    )

    assert (response.status_code, response.json()["message"]) == (404, message)
    assert session.exec(select(FundKeeper)).all() == []


def test_keepers_without_membership_ids_answer_422(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) is logged in
    WHEN  he sets the grocery fund's keepers without a list
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.put(f"/api/v1/funds/{funds.grocery.id}/keepers", json={})

    assert response.status_code == 422


def fund_in_body(
    giver: Membership,
    session: Session,
    funds: Funds,
    holder: Membership,
    **changes: Any,
) -> dict[str, Any]:
    """৳2,000 put in the grocery fund today, received by ``holder``, with a ready
    receipt ``giver`` uploaded, and any field changed."""
    receipt = a_file(session, giver, purpose=AttachmentPurpose.RECEIPT)
    return {
        "id": str(uuid.uuid7()),
        "fund_id": str(funds.grocery.id),
        "holder_id": str(holder.id),
        "occurred_on": TODAY.isoformat(),
        "amount": "2000.00",
        "receipt_id": str(receipt.id),
    } | changes


def test_a_member_pays_rent_to_a_home_fund_holder_who_confirms_it(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) and Hijam (manager), who holds the home fund
    WHEN  Maruf reports ৳3,887.50 of rent he paid Hijam today by bKash
          (TrxID 8K2Q91), and Hijam confirms it
    THEN  the payment is confirmed as Rent by bKash, Hijam holds ৳3,887.50
          of the home fund, and Maruf's I paid this month is ৳3,887.50
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    sent = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.maruf,
            session,
            funds,
            flat.hijam,
            fund_id=str(funds.home.id),
            amount="3887.50",
            paid_for="rent",
            method="bkash",
            transaction_ref="8K2Q91",
        ),
    )
    assert sent.status_code == 201, sent.text
    entry_id = sent.json()["data"]["id"]

    log_in_member(client, redis_client, clock, flat.hijam)
    confirmed = confirm(client, entry_id)

    assert confirmed.status_code == 200, confirmed.text
    entry = confirmed.json()["data"]
    assert (entry["status"], entry["paid_for"], entry["method"]) == (
        "confirmed",
        "rent",
        "bkash",
    )
    [_, home_fund] = client.get("/api/v1/funds").json()["data"]
    assert {each["name"]: each["cash"] for each in home_fund["holders"]}[
        "Hijam Shusil"
    ] == "3887.50"
    log_in_member(client, redis_client, clock, flat.maruf)
    summary = client.get("/api/v1/home/summary").json()["data"]
    assert summary["i_paid"]["total"] == "3887.50"


def test_rent_paid_into_the_home_fund_answers_201_with_its_purpose_and_method(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he sends POST /api/v1/entries/fund-in for rent he paid Hijam into
          the home fund, by bKash, TrxID 8K2Q91
    THEN  it answers 201 with the waiting entry: home fund, Rent, bKash,
          TrxID 8K2Q91
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.maruf,
            session,
            funds,
            flat.hijam,
            fund_id=str(funds.home.id),
            paid_for="rent",
            method="bkash",
            transaction_ref="8K2Q91",
        ),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (entry["status"], entry["fund"]["kind"]) == ("waiting", "home")
    assert (entry["paid_for"], entry["method"], entry["transaction_ref"]) == (
        "rent",
        "bkash",
        "8K2Q91",
    )


@pytest.mark.parametrize(
    "changes",
    [
        {
            "fund": "home",
            "paid_for": "rent",
            "method": "bkash",
            "transaction_ref": "8" * 41,
        },
        {"fund": "grocery", "transaction_ref": "8K2Q91"},
    ],
    ids=["a 41-character transaction ID", "a transaction ID without a method"],
)
def test_a_bad_transaction_id_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    changes: dict[str, str],
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he reports money paid to Hijam with a transaction ID of 41
          characters, or with a transaction ID but no method
    THEN  it answers 422, and nothing is saved
    """
    fund = funds.home if changes.pop("fund") == "home" else funds.grocery
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.maruf, session, funds, flat.hijam, fund_id=str(fund.id), **changes
        ),
    )

    assert response.status_code == 422, response.text
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize("other_homes", ["fund", "holder"])
def test_rent_paid_to_another_homes_fund_or_holder_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    other_homes: str,
) -> None:
    """
    GIVEN Karim is a member of "Old Fort", which has its own home fund
    WHEN  Maruf reports rent paid into Old Fort's home fund, or to Karim
    THEN  it answers 404, Karim's name is never shown, and nothing is saved
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort_home = session.exec(
        select(Fund).where(Fund.home_id == karim.home_id, Fund.kind == FundKind.HOME)
    ).one()
    changes = {
        "fund": {"fund_id": str(old_fort_home.id), "holder_id": str(flat.hijam.id)},
        "holder": {"fund_id": str(funds.home.id), "holder_id": str(karim.id)},
    }[other_homes]
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.maruf,
            session,
            funds,
            flat.hijam,
            paid_for="rent",
            method="cash",
            **changes,
        ),
    )

    assert response.status_code == 404
    assert "Karim" not in response.text
    assert session.exec(select(Entry)).all() == []


def test_the_owner_records_rent_for_a_member_received_by_himself_saved_confirmed(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner), who holds the home fund, is logged in
    WHEN  he records ৳3,887.50 rent Maruf paid him in cash
    THEN  it answers 201, saved confirmed and credited to Maruf
    """
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.rabbi,
            session,
            funds,
            flat.rabbi,
            fund_id=str(funds.home.id),
            member_id=str(flat.maruf.id),
            amount="3887.50",
            paid_for="rent",
            method="cash",
        ),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (entry["status"], entry["member"]["name"], entry["paid_for"]) == (
        "confirmed",
        "Maruf",
        "rent",
    )


def hijams_rent(
    session: Session, funds: Funds, flat: Flat, clock: MovableClock
) -> SavedEntryOut:
    """Hijam's ৳3,887.50 rent he paid Rabbi by bKash, waiting for Rabbi."""
    body = fund_in_body(
        flat.hijam,
        session,
        funds,
        flat.rabbi,
        fund_id=str(funds.home.id),
        amount="3887.50",
        paid_for="rent",
        method="bkash",
    )
    saved, _ = ledger.record_fund_in(session, flat.hijam, FundInIn(**body), clock())
    return saved


def rent_edit_body(
    entry: SavedEntryOut, holder: Membership, **changes: Any
) -> dict[str, Any]:
    """``entry`` edited into ৳4,000 of rent paid today by Nagad, received by
    ``holder``, with its receipt, and any field changed."""
    return {
        "kind": "fund_in",
        "occurred_on": TODAY.isoformat(),
        "amount": "4000.00",
        "paid_for": "rent",
        "method": "nagad",
        "holder_id": str(holder.id),
        "receipt_id": str(entry.receipt_id),
    } | changes


def test_a_rejected_payment_is_fixed_and_sent_again(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Hijam's ৳3,887.50 rent he paid Rabbi, which Rabbi rejected as
          "Amount doesn't match"
    WHEN  Hijam sends it again as ৳4,000 with a new receipt, and Rabbi
          confirms it
    THEN  sending it again answers 200, waiting; once confirmed Rabbi holds
          ৳4,000 of the home fund, and its history reads created, rejected
          (amount doesn't match), sent again, confirmed
    """
    rent = hijams_rent(session, funds, flat, clock)
    log_in_member(client, redis_client, clock, flat.rabbi)
    rejected = client.post(
        f"/api/v1/entries/{rent.id}/reject", json={"reason": "amount_mismatch"}
    )
    assert rejected.status_code == 200, rejected.text
    log_in_member(client, redis_client, clock, flat.hijam)
    receipt = a_file(session, flat.hijam, purpose=AttachmentPurpose.RECEIPT)

    sent = client.put(
        f"/api/v1/entries/{rent.id}",
        json=rent_edit_body(rent, flat.rabbi, receipt_id=str(receipt.id)),
    )
    assert sent.status_code == 200, sent.text
    assert sent.json()["data"]["status"] == "waiting"
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirmed = confirm(client, str(rent.id))

    assert confirmed.status_code == 200, confirmed.text
    [_, home_fund] = client.get("/api/v1/funds").json()["data"]
    assert {each["name"]: each["cash"] for each in home_fund["holders"]}[
        "Rabbi Hasan"
    ] == "4000.00"
    history = client.get(f"/api/v1/entries/{rent.id}").json()["data"]["history"]
    assert [(row["action"], row.get("reason")) for row in history] == [
        ("confirmed", None),
        ("sent_again", None),
        ("rejected", "amount_mismatch"),
        ("created", None),
    ]


@pytest.mark.parametrize(
    ("whose", "status", "message"),
    [
        ("Hijam's", 403, "Only its sender, the owner or a manager edits an entry."),
        ("another home's", 404, "Entry not found."),
    ],
)
def test_a_member_editing_anothers_payment_answers_403_and_another_homes_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    whose: str,
    status: int,
    message: str,
) -> None:
    """
    GIVEN Hijam's ৳3,887.50 rent he paid Rabbi waits; Karim, in "Old Fort",
          sent groceries, waiting
    WHEN  Maruf (member) edits Hijam's payment, or Karim's entry, as rent
    THEN  it answers 403 for Hijam's and 404 for Karim's, and Hijam's is
          still ৳3,887.50
    """
    karim = member_of_old_fort(session)
    body = groceries_body(karim, session)
    karims, _ = ledger.record_groceries(session, karim, GroceryIn(**body), clock())
    hijams = hijams_rent(session, funds, flat, clock)
    entry = hijams if whose == "Hijam's" else karims
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        f"/api/v1/entries/{entry.id}", json=rent_edit_body(entry, flat.rabbi)
    )

    assert (response.status_code, response.json()["message"]) == (status, message)
    assert session.get_one(Entry, hijams.id).amount == Decimal("3887.50")


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("a confirmed payment", "This entry is already confirmed."),
        ("groceries", "This entry isn't a payment."),
    ],
)
def test_editing_a_confirmed_payment_or_groceries_as_a_payment_answers_409(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Hijam's ৳3,887.50 rent he paid Rabbi, which Rabbi confirmed; or
          Hijam's groceries, waiting
    WHEN  Hijam edits it as rent of ৳4,000
    THEN  it answers 409 with that message, and nothing changes
    """
    if case == "a confirmed payment":
        entry = hijams_rent(session, funds, flat, clock)
        ledger.confirm_entry(
            session,
            flat.rabbi,
            entry.id,
            ConfirmEntryIn(updated_at=entry.updated_at),
            clock(),
        )
    else:
        body = groceries_body(flat.hijam, session)
        entry, _ = ledger.record_groceries(
            session, flat.hijam, GroceryIn(**body), clock()
        )
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(
        f"/api/v1/entries/{entry.id}", json=rent_edit_body(entry, flat.rabbi)
    )

    assert (response.status_code, response.json()["message"]) == (409, message)
    assert session.get_one(Entry, entry.id).amount == entry.amount


def test_a_payment_edit_with_an_unknown_method_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Hijam's ৳3,887.50 rent he paid Rabbi waits
    WHEN  Hijam edits it to say it was paid by "cheque"
    THEN  it answers 422, and it is still ৳3,887.50 by bKash
    """
    entry = hijams_rent(session, funds, flat, clock)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(
        f"/api/v1/entries/{entry.id}",
        json=rent_edit_body(entry, flat.rabbi, method="cheque"),
    )

    assert response.status_code == 422
    saved = session.get_one(Entry, entry.id)
    assert (saved.amount, saved.method) == (Decimal("3887.50"), "bkash")


def test_a_members_money_put_in_answers_201_waiting_and_his_to_withdraw(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he sends POST /api/v1/entries/fund-in for ৳2,000 he gave Hijam
    THEN  it answers 201 "Money put in saved" with the waiting entry, in the
          grocery fund, received by Hijam, which Maruf can withdraw
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(flat.maruf, session, funds, flat.hijam),
    )

    body = response.json()
    assert (response.status_code, body["message"]) == (201, "Money put in saved")
    entry = body["data"]
    assert (entry["kind"], entry["status"], entry["fund"]["kind"]) == (
        "fund_in",
        "waiting",
        "grocery",
    )
    assert entry["holder"] == {"id": str(flat.hijam.id), "name": "Hijam Shusil"}
    assert (entry["can_withdraw"], entry["can_confirm"]) == (True, False)


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "-1"},
        {"amount": "1.234"},
        {"receipt_id": None},
        {"note": "Eid cleaning", "paid_for": "rent", "method": "cash"},
        {"note": "Eid cleaning"},
    ],
    ids=[
        "৳0",
        "below ৳0",
        "3 decimals",
        "no receipt",
        "words with rent",
        "words for the grocery fund",
    ],
)
def test_bad_money_put_in_answers_422_and_saves_nothing(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Maruf is logged in
    WHEN  he records money put in of ৳0, below ৳0 or with 3 decimals, with
          no receipt, or with his own words for rent or the grocery fund
    THEN  it answers 422, and nothing is saved
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(flat.maruf, session, funds, flat.hijam, **changes),
    )

    assert response.status_code == 422
    assert session.exec(select(Entry)).all() == []


def test_money_put_in_sent_again_answers_200_and_is_saved_once(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf saved ৳2,000 he put in the grocery fund (201), and the answer
          was lost
    WHEN  his phone sends the same POST /api/v1/entries/fund-in again
    THEN  it answers 200 with the same entry, and one entry is saved
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    body = fund_in_body(flat.maruf, session, funds, flat.hijam)
    first = client.post("/api/v1/entries/fund-in", json=body)

    again = client.post("/api/v1/entries/fund-in", json=body)

    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json()["data"] == first.json()["data"]
    assert len(session.exec(select(Entry)).all()) == 1


@pytest.mark.parametrize(
    ("other_homes", "message"),
    [
        ("fund", "Fund not found."),
        ("holder", "Member not found."),
        ("giver", "Member not found."),
        ("receipt", "File not found."),
    ],
)
def test_money_put_in_naming_another_homes_fund_member_or_receipt_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    other_homes: str,
    message: str,
) -> None:
    """
    GIVEN Karim is a member of "Old Fort", which has its own funds
    WHEN  Hijam (manager of "Our Flat") records money put in Old Fort's
          grocery fund, received by Karim, given by Karim, or with Karim's
          receipt
    THEN  it answers 404, Karim's name is never shown, and nothing is saved
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort_grocery = session.exec(
        select(Fund).where(Fund.home_id == karim.home_id, Fund.kind == FundKind.GROCERY)
    ).one()
    changes = {
        "fund": {"fund_id": str(old_fort_grocery.id)},
        "holder": {"holder_id": str(karim.id)},
        "giver": {"member_id": str(karim.id)},
        "receipt": {
            "receipt_id": str(
                a_file(session, karim, purpose=AttachmentPurpose.RECEIPT).id
            )
        },
    }[other_homes]
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(flat.hijam, session, funds, flat.hijam, **changes),
    )

    assert (response.status_code, response.json()["message"]) == (404, message)
    assert "Karim" not in response.text
    assert session.exec(select(Entry)).all() == []


def test_a_member_records_another_members_money_put_in_waiting_for_them_first(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) is logged in; Babu lives in Our Flat too
    WHEN  he records Babu's money put in the grocery fund, which Hijam got
    THEN  it answers 201: Babu's money, waiting for them to confirm first,
          and Maruf can withdraw it
    """
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.maruf, session, funds, flat.hijam, member_id=str(babu.id)
        ),
    )

    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert (data["status"], data["waiting_for"]["name"], data["can_withdraw"]) == (
        "waiting",
        "Babu",
        True,
    )


def test_rejecting_money_put_in_for_someone_else_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf put ৳2,000 in, naming Hijam (manager) as the one who got it
    WHEN  Rabbi (owner) sends POST /api/v1/entries/{id}/reject, "not received"
    THEN  it answers 403, and it still waits for Hijam
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    sent = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(flat.maruf, session, funds, flat.hijam),
    ).json()["data"]
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        f"/api/v1/entries/{sent['id']}/reject", json={"reason": "not_received"}
    )

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Only Hijam Shusil, who got the money, confirms this.",
    )
    assert session.get_one(Entry, uuid.UUID(sent["id"])).status == "waiting"


def test_groceries_from_the_fund_answer_201_with_the_funds_share(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it
    WHEN  he sends POST /api/v1/entries/groceries for ৳450 paid from the
          grocery fund
    THEN  it answers 201 with the entry: ৳450 from the grocery fund cash he
          holds, ৳0 from his pocket
    """
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=flat.maruf.id,
            started_on=TODAY,
        )
    )
    ledger.record_fund_in(
        session,
        flat.maruf,
        FundInIn(**fund_in_body(flat.maruf, session, funds, flat.maruf)),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(
            flat.maruf, session, paid_from="held", fund_id=str(funds.grocery.id)
        ),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (
        entry["fund"]["kind"],
        entry["shared_from"],
        entry["shared_part"],
        entry["pocket_part"],
    ) == ("grocery", "held", "450.00", "0.00")


@pytest.mark.parametrize(
    "changes",
    [
        {"paid_from": "held", "with_pocket": True, "shared_part": "450.01"},
        {"paid_from": "held", "with_pocket": True, "shared_part": "-1"},
        {"paid_from": "pocket", "with_pocket": True, "shared_part": "100"},
        {"paid_from": "held", "shared_part": "100"},
    ],
    ids=[
        "above the total",
        "below ৳0",
        "from the pocket alone",
        "from the fund alone",
    ],
)
def test_a_bad_fund_part_answers_422_and_saves_nothing(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Rabbi (owner) is logged in
    WHEN  he records ৳450 of groceries with a fund part above the total,
          below ৳0, or sent without paying from the fund and his pocket
    THEN  it answers 422, and nothing is saved
    """
    named = changes["paid_from"] == "held"
    fund = {"fund_id": str(funds.grocery.id)} if named else {}
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(flat.rabbi, session, **changes, **fund),
    )

    assert response.status_code == 422, response.text
    assert session.exec(select(Entry)).all() == []


def test_the_funds_answer_the_cash_held_and_the_moves_the_money_put_in(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) put ৳700 of his own in the grocery fund today
    WHEN  Maruf sends GET /api/v1/funds, and November's moves
    THEN  the grocery fund answers ৳700 held, all by Rabbi, and not running
          low; the moves ৳700 put in and nothing spent
    """
    ledger.record_fund_in(
        session,
        flat.rabbi,
        FundInIn(**fund_in_body(flat.rabbi, session, funds, flat.rabbi, amount="700")),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/funds")

    assert response.status_code == 200, response.text
    grocery = response.json()["data"][0]
    assert grocery["total"] == "700.00"
    assert [
        (each["name"], each["role"], each["cash"]) for each in grocery["holders"]
    ] == [
        ("Hijam Shusil", "manager", "0.00"),
        ("Rabbi Hasan", "owner", "700.00"),
    ]
    assert grocery["running_low"] is False
    moves = client.get("/api/v1/entries/moves", params={"month": "2026-11-01"})
    [came_to, _] = moves.json()["data"]["totals"]
    assert (came_to["put_in"], came_to["spent"]) == ("700.00", "0.00")


def maruf_holds_2000(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """Maruf keeps the grocery fund and holds ৳2,000 of it, put in himself."""
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=flat.maruf.id,
            started_on=TODAY,
        )
    )
    ledger.record_fund_in(
        session,
        flat.maruf,
        FundInIn(**fund_in_body(flat.maruf, session, funds, flat.maruf)),
        clock(),
    )


def give_body(funds: Funds, shopper: Membership, **changes: Any) -> dict[str, Any]:
    """৳500 of the grocery fund given to ``shopper`` today, with any field changed."""
    return {
        "id": str(uuid.uuid7()),
        "fund_id": str(funds.grocery.id),
        "member_id": str(shopper.id),
        "occurred_on": TODAY.isoformat(),
        "amount": "500.00",
    } | changes


def give_confirmed(
    session: Session, giver: Membership, data: GiveIn, now: datetime
) -> None:
    """``giver`` gives the money and its shopper confirms it."""
    ledger.record_give(session, giver, data, now)
    shopper = session.get_one(Membership, data.member_id)
    given = ledger.read_entry(session, shopper, data.id)
    seen = ConfirmEntryIn(updated_at=given.updated_at)
    ledger.confirm_entry(session, shopper, data.id, seen, now)


def test_a_keepers_give_answers_201_waiting(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it
    WHEN  he sends POST /api/v1/entries/give for ৳500 to Hijam
    THEN  it answers 201 "Money given" with the give waiting for Hijam, the
          shopper; Maruf, the giver, can withdraw it
    """
    maruf_holds_2000(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post("/api/v1/entries/give", json=give_body(funds, flat.hijam))

    body = response.json()
    assert (response.status_code, body["message"]) == (201, "Money given")
    entry = body["data"]
    assert (entry["kind"], entry["status"], entry["fund"]["kind"]) == (
        "give",
        "waiting",
        "grocery",
    )
    assert entry["member"] == {"id": str(flat.hijam.id), "name": "Hijam Shusil"}
    assert entry["holder"] == {"id": str(flat.maruf.id), "name": "Maruf"}
    assert (entry["can_confirm"], entry["can_withdraw"]) == (False, True)


def test_a_give_sent_again_answers_200_and_is_saved_once(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf holds ৳2,000 of the grocery fund and gave Hijam ৳500
    WHEN  the same give is sent again, as on a slow connection
    THEN  it answers 200 with the saved give; Maruf holds ৳1,500
    """
    maruf_holds_2000(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.maruf)
    body = give_body(funds, flat.hijam)
    client.post("/api/v1/entries/give", json=body)

    response = client.post("/api/v1/entries/give", json=body)

    assert response.status_code == 200, response.text
    assert response.json()["data"]["id"] == body["id"]
    assert ledger.held_cash(session, funds.grocery.id, flat.maruf.id) == Decimal(1500)


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "-1"},
        {"amount": "1.234"},
        {"bill_id": str(uuid.uuid7()), "note": "Plumber"},
        {"note": "Plumber", "new_bill": {"name": "Plumber", "bill_class": "other"}},
    ],
    ids=["৳0", "below ৳0", "3 decimals", "a bill and words", "words and a new bill"],
)
def test_a_bad_give_answers_422_and_saves_nothing(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Maruf holds ৳2,000 of the grocery fund
    WHEN  he gives Hijam ৳0, below ৳0 or an amount with 3 decimals, or says
          two things it is for: a bill, his own words or a new bill
    THEN  it answers 422, and nothing is given
    """
    maruf_holds_2000(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/give", json=give_body(funds, flat.hijam, **changes)
    )

    assert response.status_code == 422
    assert ledger.held_cash(session, funds.grocery.id, flat.maruf.id) == Decimal(2000)


@pytest.mark.parametrize(
    ("other_homes", "message"),
    [("fund", "Fund not found."), ("shopper", "Member not found.")],
)
def test_a_give_from_another_homes_fund_or_to_its_member_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    other_homes: str,
    message: str,
) -> None:
    """
    GIVEN Karim is a member of "Old Fort", which has its own funds; Maruf
          holds ৳2,000 of Our Flat's grocery fund
    WHEN  Maruf gives ৳500 from Old Fort's grocery fund, or to Karim
    THEN  it answers 404, Karim's name is never shown, and nothing is given
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort_grocery = session.exec(
        select(Fund).where(Fund.home_id == karim.home_id, Fund.kind == FundKind.GROCERY)
    ).one()
    maruf_holds_2000(session, clock, flat, funds)
    changes = {
        "fund": {"fund_id": str(old_fort_grocery.id)},
        "shopper": {"member_id": str(karim.id)},
    }[other_homes]
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/give", json=give_body(funds, flat.hijam, **changes)
    )

    assert (response.status_code, response.json()["message"]) == (404, message)
    assert "Karim" not in response.text
    assert ledger.held_cash(session, funds.grocery.id, flat.maruf.id) == Decimal(2000)


def test_groceries_from_money_given_answer_201_with_its_share(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf holds ৳2,000 of the grocery fund and gave Hijam ৳500
    WHEN  Hijam sends POST /api/v1/entries/groceries for ৳450 paid from the
          money given
    THEN  it answers 201 with the entry: ৳450 from the money given in the
          grocery fund, ৳0 from her pocket
    """
    maruf_holds_2000(session, clock, flat, funds)
    give_confirmed(session, flat.maruf, GiveIn(**give_body(funds, flat.hijam)), clock())
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(
            flat.hijam, session, paid_from="given", fund_id=str(funds.grocery.id)
        ),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (
        entry["fund"]["kind"],
        entry["shared_from"],
        entry["shared_part"],
        entry["pocket_part"],
    ) == ("grocery", "given", "450.00", "0.00")


def hand_back_body(funds: Funds, holder: Membership, **changes: Any) -> dict[str, Any]:
    """৳80 of money given handed back to ``holder`` today, with any field changed."""
    return {
        "id": str(uuid.uuid7()),
        "fund_id": str(funds.grocery.id),
        "holder_id": str(holder.id),
        "from": "given",
        "occurred_on": TODAY.isoformat(),
        "amount": "80.00",
    } | changes


def maruf_gave_hijam_500(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """Maruf keeps the grocery fund, held ৳2,000 and gave Hijam ৳500 of it."""
    maruf_holds_2000(session, clock, flat, funds)
    give_confirmed(session, flat.maruf, GiveIn(**give_body(funds, flat.hijam)), clock())


def test_a_hand_back_answers_201_waiting_for_its_holder(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf gave Hijam ৳500 for groceries
    WHEN  Hijam sends POST /api/v1/entries/handover to hand ৳80 back to Maruf
    THEN  it answers 201 "Money handed back" with the hand-back waiting for
          Maruf, from the money given, which Hijam can withdraw
    """
    maruf_gave_hijam_500(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/entries/handover", json=hand_back_body(funds, flat.maruf)
    )

    body = response.json()
    assert (response.status_code, body["message"]) == (201, "Money handed back")
    entry = body["data"]
    assert (entry["kind"], entry["status"], entry["shared_from"]) == (
        "handover",
        "waiting",
        "given",
    )
    assert entry["holder"] == {"id": str(flat.maruf.id), "name": "Maruf"}
    assert (entry["can_withdraw"], entry["can_confirm"]) == (True, False)


@pytest.mark.parametrize(
    "changes",
    [{"amount": "0"}, {"amount": "-1"}, {"amount": "1.234"}],
    ids=["৳0", "below ৳0", "3 decimals"],
)
def test_a_bad_hand_back_answers_422_and_saves_nothing(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Maruf gave Hijam ৳500 for groceries
    WHEN  Hijam hands ৳0, below ৳0 or an amount with 3 decimals back
    THEN  it answers 422, and nothing is handed back
    """
    maruf_gave_hijam_500(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/entries/handover", json=hand_back_body(funds, flat.maruf, **changes)
    )

    assert response.status_code == 422
    assert ledger.given_cash(session, funds.grocery.id, flat.hijam.id) == 500


def test_a_hand_back_sent_again_answers_200_and_is_saved_once(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf gave Hijam ৳500, and she handed ৳80 back to him
    WHEN  the same hand-back is sent again, as on a slow connection
    THEN  it answers 200 with the saved hand-back; she can still spend ৳420
    """
    maruf_gave_hijam_500(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.hijam)
    body = hand_back_body(funds, flat.maruf)
    client.post("/api/v1/entries/handover", json=body)

    response = client.post("/api/v1/entries/handover", json=body)

    assert response.status_code == 200, response.text
    assert response.json()["data"]["id"] == body["id"]
    assert ledger.given_cash(session, funds.grocery.id, flat.hijam.id) == 420


@pytest.mark.parametrize(
    ("other_homes", "message"),
    [("fund", "Fund not found."), ("holder", "Member not found.")],
)
def test_a_hand_back_to_another_homes_fund_or_holder_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    other_homes: str,
    message: str,
) -> None:
    """
    GIVEN Karim is a member of "Old Fort", which has its own funds; Maruf
          gave Hijam ৳500 of Our Flat's grocery fund
    WHEN  Hijam hands ৳80 back to Old Fort's grocery fund, or to Karim
    THEN  it answers 404, Karim's name is never shown, and nothing is handed
          back
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort_grocery = session.exec(
        select(Fund).where(Fund.home_id == karim.home_id, Fund.kind == FundKind.GROCERY)
    ).one()
    maruf_gave_hijam_500(session, clock, flat, funds)
    changes = {
        "fund": {"fund_id": str(old_fort_grocery.id)},
        "holder": {"holder_id": str(karim.id)},
    }[other_homes]
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        "/api/v1/entries/handover", json=hand_back_body(funds, flat.maruf, **changes)
    )

    assert (response.status_code, response.json()["message"]) == (404, message)
    assert "Karim" not in response.text
    assert ledger.given_cash(session, funds.grocery.id, flat.hijam.id) == 500


def handover_body(fund: Fund, holder: Membership, **changes: Any) -> dict[str, Any]:
    """৳1,000 of the fund's cash held, handed to ``holder`` today, with changes."""
    return {
        "id": str(uuid.uuid7()),
        "fund_id": str(fund.id),
        "holder_id": str(holder.id),
        "from": "held",
        "occurred_on": TODAY.isoformat(),
        "amount": "1000.00",
    } | changes


def test_a_handover_answers_201_waiting_for_its_receiver(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it
    WHEN  Maruf sends POST /api/v1/entries/handover to hand ৳1,000 of it to
          Rabbi, with a photo
    THEN  it answers 201 "Cash handed over" with the handover waiting for
          Rabbi, from the cash held, in no other fund, with the photo, which
          Maruf can withdraw
    """
    maruf_holds_2000(session, clock, flat, funds)
    photo = a_file(session, flat.maruf, purpose=AttachmentPurpose.RECEIPT)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/handover",
        json=handover_body(funds.grocery, flat.rabbi, receipt_id=str(photo.id)),
    )

    body = response.json()
    assert (response.status_code, body["message"]) == (201, "Cash handed over")
    entry = body["data"]
    assert (
        entry["kind"],
        entry["status"],
        entry["shared_from"],
        entry["fund"]["kind"],
        entry["to_fund"],
        entry["receipt_id"],
    ) == ("handover", "waiting", "held", "grocery", None, str(photo.id))
    assert entry["holder"] == {"id": str(flat.rabbi.id), "name": "Rabbi Hasan"}
    assert (entry["can_withdraw"], entry["can_confirm"]) == (True, False)


def test_a_handover_sent_again_answers_200_once_and_409_with_other_details(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf holds ৳2,000 of the grocery fund and handed ৳1,000 to Rabbi
    WHEN  his phone sends the same handover again, then its id with ৳900
    THEN  the first answers 200 with the saved handover, the second 409;
          there is one handover
    """
    maruf_holds_2000(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.maruf)
    body = handover_body(funds.grocery, flat.rabbi)
    first = client.post("/api/v1/entries/handover", json=body)

    again = client.post("/api/v1/entries/handover", json=body)
    other = client.post("/api/v1/entries/handover", json=body | {"amount": "900.00"})

    assert (again.status_code, again.json()["data"]) == (200, first.json()["data"])
    assert other.status_code == 409
    handed = session.exec(select(Entry).where(Entry.kind == "handover"))
    assert len(handed.all()) == 1


@pytest.mark.parametrize("case", ["money given", "the same fund"])
def test_a_move_between_funds_of_money_given_or_to_the_same_fund_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    case: str,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it
    WHEN  Hijam moves money given into the home fund, or Maruf moves cash
          from the grocery fund into the grocery fund
    THEN  it answers 422, and nothing is handed over
    """
    maruf_holds_2000(session, clock, flat, funds)
    sender = flat.hijam if case == "money given" else flat.maruf
    to_fund = funds.home if case == "money given" else funds.grocery
    log_in_member(client, redis_client, clock, sender)

    response = client.post(
        "/api/v1/entries/handover",
        json=handover_body(
            funds.grocery,
            flat.rabbi,
            to_fund_id=str(to_fund.id),
            **({"from": "given"} if case == "money given" else {}),
        ),
    )

    assert response.status_code == 422
    assert session.exec(select(Entry).where(Entry.kind == "handover")).all() == []


@pytest.mark.parametrize("who", ["a keeper", "a member"])
def test_a_move_between_funds_by_a_keeper_or_member_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    who: str,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it; Shusil is a
          member
    WHEN  Maruf, or Shusil, moves ৳1,000 of it into the home fund to Rabbi
    THEN  it answers 403 "Only the owner or a manager moves cash between the
          funds.", and nothing is handed over
    """
    maruf_holds_2000(session, clock, flat, funds)
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    log_in_member(
        client, redis_client, clock, flat.maruf if who == "a keeper" else shusil
    )

    response = client.post(
        "/api/v1/entries/handover",
        json=handover_body(funds.grocery, flat.rabbi, to_fund_id=str(funds.home.id)),
    )

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Only the owner or a manager moves cash between the funds.",
    )
    assert session.exec(select(Entry).where(Entry.kind == "handover")).all() == []


def test_the_owner_moving_cash_to_himself_answers_201_confirmed(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund
    WHEN  he sends POST /api/v1/entries/handover to move ৳300 into the home
          fund, to himself
    THEN  it answers 201 with the move confirmed, from the grocery fund to
          the home fund, with nothing left to decide
    """
    ledger.record_fund_in(
        session,
        flat.rabbi,
        FundInIn(**fund_in_body(flat.rabbi, session, funds, flat.rabbi)),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/handover",
        json=handover_body(
            funds.grocery,
            flat.rabbi,
            to_fund_id=str(funds.home.id),
            amount="300.00",
        ),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (entry["status"], entry["fund"]["kind"], entry["to_fund"]["kind"]) == (
        "confirmed",
        "grocery",
        "home",
    )
    assert (entry["can_confirm"], entry["can_withdraw"]) == (False, False)


@pytest.mark.parametrize(
    ("other_homes", "message"),
    [
        ("fund", "Fund not found."),
        ("to_fund", "Fund not found."),
        ("holder", "Member not found."),
    ],
)
def test_a_handover_naming_another_homes_fund_or_holder_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    other_homes: str,
    message: str,
) -> None:
    """
    GIVEN Karim is a member of "Old Fort", which has its own funds; Rabbi
          (owner) holds ৳2,000 of Our Flat's grocery fund
    WHEN  Rabbi hands ৳1,000 from Old Fort's grocery fund, moves it into Old
          Fort's home fund, or hands it to Karim
    THEN  it answers 404, Karim's name is never shown, and nothing is handed
          over
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort = {
        fund.kind: fund
        for fund in session.exec(select(Fund).where(Fund.home_id == karim.home_id))
    }
    ledger.record_fund_in(
        session,
        flat.rabbi,
        FundInIn(**fund_in_body(flat.rabbi, session, funds, flat.rabbi)),
        clock(),
    )
    changes = {
        "fund": {"fund_id": str(old_fort[FundKind.GROCERY].id)},
        "to_fund": {"to_fund_id": str(old_fort[FundKind.HOME].id)},
        "holder": {"holder_id": str(karim.id)},
    }[other_homes]
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/handover",
        json=handover_body(funds.grocery, flat.hijam, **changes),
    )

    assert (response.status_code, response.json()["message"]) == (404, message)
    assert "Karim" not in response.text
    assert session.exec(select(Entry).where(Entry.kind == "handover")).all() == []


def test_taking_the_manager_role_from_someone_who_still_holds_answers_400(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Hijam (manager) holds ৳2,000 of the grocery fund
    WHEN  Rabbi (owner) makes him a member; then Hijam hands it all to Rabbi,
          who confirms it, and Rabbi makes him a member again
    THEN  the first answers 400 "Hijam Shusil still holds ৳2,000. They hand
          it over first." and he stays a manager; the second answers 200
    """
    ledger.record_fund_in(
        session,
        flat.hijam,
        FundInIn(**fund_in_body(flat.hijam, session, funds, flat.hijam)),
        clock(),
    )
    role = f"/api/v1/members/{flat.hijam.id}/role"
    log_in_member(client, redis_client, clock, flat.rabbi)

    refused = client.put(role, json={"role": "member"})

    assert (refused.status_code, refused.json()["message"]) == (
        400,
        "Hijam Shusil still holds ৳2,000. They hand it over first.",
    )
    assert session.get_one(Membership, flat.hijam.id).role == "manager"
    log_in_member(client, redis_client, clock, flat.hijam)
    handed = client.post(
        "/api/v1/entries/handover",
        json=handover_body(funds.grocery, flat.rabbi, amount="2000.00"),
    )
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirm(client, handed.json()["data"]["id"])
    assert client.put(role, json={"role": "member"}).status_code == 200


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("a keeper's cash", "Maruf still holds ৳2,000. They hand it over first."),
        (
            "a shopper's money given",
            "Shusil still holds ৳500. They hand it over first.",
        ),
    ],
    ids=["a keeper's cash", "a shopper's money given"],
)
def test_deactivating_someone_who_still_holds_answers_400(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it; or he gave
          Shusil ৳500 for groceries
    WHEN  Hijam (manager) deactivates Maruf, or Shusil, from today
    THEN  it answers 400 with how much they hold and to hand it over first;
          they stay active
    """
    maruf_holds_2000(session, clock, flat, funds)
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    if case == "a shopper's money given":
        give_confirmed(session, flat.maruf, GiveIn(**give_body(funds, shusil)), clock())
    member = flat.maruf if case == "a keeper's cash" else shusil
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        f"/api/v1/members/{member.id}/deactivate", json={"on": TODAY.isoformat()}
    )

    assert (response.status_code, response.json()["message"]) == (400, message)
    assert session.get_one(Membership, member.id).status == "active"


def test_deactivating_a_member_with_money_given_waiting_answers_400(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and gave Shusil ৳500, waiting for her
    WHEN  Hijam (manager) deactivates Shusil from today
    THEN  it answers 400 with the ৳500, and she stays active
    """
    maruf_holds_2000(session, clock, flat, funds)
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    data = GiveIn(**give_body(funds, shusil))
    ledger.record_give(session, flat.maruf, data, clock())
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(
        f"/api/v1/members/{shusil.id}/deactivate", json={"on": TODAY.isoformat()}
    )

    assert (response.status_code, response.json()["message"]) == (
        400,
        "Shusil still holds ৳500. They hand it over first.",
    )
    assert session.get_one(Membership, shusil.id).status == "active"


def test_members_answer_what_each_still_holds(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it
    WHEN  Hijam (manager) sends GET /api/v1/members
    THEN  Maruf still holds ৳2,000; Rabbi and Hijam ৳0
    """
    maruf_holds_2000(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.get("/api/v1/members")

    assert {each["name"]: each["still_holds"] for each in response.json()["data"]} == {
        "Rabbi Hasan": "0.00",
        "Hijam Shusil": "0.00",
        "Maruf": "2000.00",
    }


def test_groceries_from_the_home_fund_answer_201_from_the_home_fund(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) moved ৳300 of the grocery fund into the home fund,
          to himself
    WHEN  he sends POST /api/v1/entries/groceries for ৳200 paid from the
          home fund
    THEN  it answers 201 with the groceries confirmed, all of it from the
          home fund's cash he holds
    """
    ledger.record_fund_in(
        session,
        flat.rabbi,
        FundInIn(**fund_in_body(flat.rabbi, session, funds, flat.rabbi)),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.rabbi)
    client.post(
        "/api/v1/entries/handover",
        json=handover_body(
            funds.grocery, flat.rabbi, to_fund_id=str(funds.home.id), amount="300.00"
        ),
    )

    response = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(
            flat.rabbi,
            session,
            amount="200.00",
            paid_from="held",
            fund_id=str(funds.home.id),
        ),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (entry["status"], entry["fund"]["kind"], entry["shared_from"]) == (
        "confirmed",
        "home",
        "held",
    )
    assert entry["shared_part"] == "200.00"


def test_funds_answer_each_holders_cash_locked_and_handing_to(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund, holds ৳2,000 of it and hands ৳1,000
          to Rabbi, waiting
    WHEN  Hijam sends GET /api/v1/funds
    THEN  Maruf holds ৳2,000, ৳1,000 locked, can spend ৳1,000 and is handing
          to Rabbi; Rabbi holds nothing yet
    """
    maruf_holds_2000(session, clock, flat, funds)
    ledger.record_handover(
        session,
        flat.maruf,
        HandoverIn.model_validate(handover_body(funds.grocery, flat.rabbi)),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.get("/api/v1/funds")

    grocery = response.json()["data"][0]
    holders = {each["name"]: each for each in grocery["holders"]}
    assert {
        key: holders["Maruf"][key]
        for key in ("cash", "locked", "can_spend", "handing_to")
    } == {
        "cash": "2000.00",
        "locked": "1000.00",
        "can_spend": "1000.00",
        "handing_to": [{"id": str(flat.rabbi.id), "name": "Rabbi Hasan"}],
    }
    assert (holders["Rabbi Hasan"]["cash"], grocery["total"]) == ("0.00", "2000.00")


def test_my_rejected_and_deleted_entries_are_my_updates(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf recorded two groceries today (21 Nov): ৳450 and ৳300
    WHEN  Hijam rejects the ৳450 as "Receipt not clear" with a note, and the
          next day Rabbi deletes the ৳300 as a wrong amount
    THEN  Maruf's updates are the ৳300 deleted by Rabbi, then the ৳450
          rejected by Hijam, with their reasons and the note
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    sent = [
        client.post(
            "/api/v1/entries/groceries",
            json={
                "id": str(uuid.uuid7()),
                "occurred_on": TODAY.isoformat(),
                "amount": amount,
                "items": "Rice",
                "receipt_id": upload(client, "receipt"),
                "paid_from": "pocket",
            },
        ).json()["data"]["id"]
        for amount in ("450.00", "300.00")
    ]
    log_in_member(client, redis_client, clock, flat.hijam)
    client.post(
        f"/api/v1/entries/{sent[0]}/reject",
        json={"reason": "receipt_unclear", "note": "The total is cut off"},
    )
    clock.advance(timedelta(days=1))
    log_in_member(client, redis_client, clock, flat.rabbi)
    client.post(f"/api/v1/entries/{sent[1]}/delete", json={"reason": "wrong_amount"})

    log_in_member(client, redis_client, clock, flat.maruf)
    response = client.get("/api/v1/entries/updates")

    assert response.status_code == 200, response.text
    updates = [
        (
            row["id"],
            row["status"],
            row["decided_by"],
            row["reject_reason"] or row["delete_reason"],
            row["reject_note"] or row["delete_note"],
        )
        for row in response.json()["data"]
    ]
    assert updates == [
        (sent[1], "deleted", "Rabbi Hasan", "wrong_amount", None),
        (
            sent[0],
            "rejected",
            "Hijam Shusil",
            "receipt_unclear",
            "The total is cut off",
        ),
    ]


def test_what_others_recorded_for_me_is_on_my_updates_and_in_what_i_paid(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Shusil keeps Our Flat's grocery fund
    WHEN  Rabbi records ৳450 of groceries Maruf bought; the next day Shusil
          records ৳1,000 Maruf gave her; Maruf puts ৳200 in to Rabbi, still
          waiting; then Maruf reads his updates and his home's summary
    THEN  his updates are Shusil's money put in, then Rabbi's groceries,
          without his own ৳200; he paid ৳1,450: ৳1,000 to the fund and ৳450
          from his pocket, with ৳200 waiting
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=shusil.id,
            started_on=TODAY,
        )
    )
    session.flush()
    log_in_member(client, redis_client, clock, flat.rabbi)
    groceries = client.post(
        "/api/v1/entries/groceries",
        json={
            "id": str(uuid.uuid7()),
            "member_id": str(flat.maruf.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "450.00",
            "items": "Rice",
            "receipt_id": upload(client, "receipt"),
            "paid_from": "pocket",
        },
    )
    assert groceries.status_code == 201, groceries.text
    clock.advance(timedelta(days=1))
    log_in_member(client, redis_client, clock, shusil)
    got = client.post(
        "/api/v1/entries/fund-in",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "member_id": str(flat.maruf.id),
            "holder_id": str(shusil.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "1000.00",
            "receipt_id": upload(client, "receipt"),
        },
    )
    assert got.status_code == 201, got.text
    log_in_member(client, redis_client, clock, flat.maruf)
    mine = client.post(
        "/api/v1/entries/fund-in",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "holder_id": str(flat.rabbi.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "200.00",
            "receipt_id": upload(client, "receipt"),
        },
    )
    assert mine.status_code == 201, mine.text

    updates = client.get("/api/v1/entries/updates")
    summary = client.get("/api/v1/home/summary")

    assert updates.status_code == 200, updates.text
    assert [
        (row["id"], row["kind"], row["status"], row["created_by"])
        for row in updates.json()["data"]
    ] == [
        (got.json()["data"]["id"], "fund_in", "confirmed", "Shusil"),
        (groceries.json()["data"]["id"], "grocery", "confirmed", "Rabbi Hasan"),
    ]
    assert summary.json()["data"]["i_paid"] == {
        "total": "1450.00",
        "fund": "1000.00",
        "pocket": "450.00",
        "waiting": "200.00",
    }


def test_my_entries_in_another_home_are_never_this_homes_updates(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Rabbi also lives in "Old Fort", where Karim (a manager) rejected
          his groceries
    WHEN  Rabbi reads his updates in "Our Flat", then in "Old Fort"
    THEN  Our Flat's are empty; Old Fort's list the rejected groceries
    """
    karim = member_of_old_fort(session)
    karim.role = Role.MANAGER
    rabbi = Membership(
        home_id=karim.home_id, person_id=flat.rabbi.person_id, name="Rabbi Hasan"
    )
    session.add(rabbi)
    session.flush()
    session.add(
        MembershipPeriod(home_id=karim.home_id, membership_id=rabbi.id, starts_on=TODAY)
    )
    entry, _ = ledger.record_groceries(
        session, rabbi, GroceryIn(**groceries_body(rabbi, session)), clock()
    )
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    ledger.reject_entry(session, karim, entry.id, reason, clock())
    log_in_member(client, redis_client, clock, flat.rabbi)

    in_our_flat = client.get(
        "/api/v1/entries/updates", headers={HOME_HEADER: str(flat.home_id)}
    )
    in_old_fort = client.get(
        "/api/v1/entries/updates", headers={HOME_HEADER: str(karim.home_id)}
    )

    assert in_our_flat.status_code == 200, in_our_flat.text
    assert in_our_flat.json()["data"] == []
    assert [row["id"] for row in in_old_fort.json()["data"]] == [str(entry.id)]


def test_what_is_recorded_for_me_in_another_home_is_never_this_homes(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi also lives in "Old Fort", where Karim (a manager) recorded
          groceries Rabbi bought, and ৳1,000 Rabbi gave him for the grocery
          fund
    WHEN  Rabbi reads his updates and the summary in "Our Flat", then in
          "Old Fort"
    THEN  Our Flat has no updates and he paid ৳0 there; Old Fort's updates
          have both entries, and he paid ৳1,450 there
    """
    karim = member_of_old_fort(session)
    karim.role = Role.MANAGER
    rabbi = Membership(
        home_id=karim.home_id, person_id=flat.rabbi.person_id, name="Rabbi Hasan"
    )
    session.add(rabbi)
    session.flush()
    session.add(
        MembershipPeriod(home_id=karim.home_id, membership_id=rabbi.id, starts_on=TODAY)
    )
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    grocery_fund = ledger.fund_by_kind(session, karim.home_id, FundKind.GROCERY)
    body = groceries_body(karim, session, member_id=str(rabbi.id))
    bought, _ = ledger.record_groceries(session, karim, GroceryIn(**body), clock())
    receipt = a_file(session, karim, purpose=AttachmentPurpose.RECEIPT)
    got, _ = ledger.record_fund_in(
        session,
        karim,
        FundInIn(
            id=uuid.uuid7(),
            fund_id=grocery_fund.id,
            member_id=rabbi.id,
            holder_id=karim.id,
            occurred_on=TODAY,
            amount=Decimal("1000.00"),
            receipt_id=receipt.id,
        ),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.rabbi)

    def read(path: str, home_id: uuid.UUID) -> dict[str, Any]:
        response = client.get(path, headers={HOME_HEADER: str(home_id)})
        assert response.status_code == 200, response.text
        return response.json()

    our_updates = read("/api/v1/entries/updates", flat.home_id)["data"]
    our_summary = read("/api/v1/home/summary", flat.home_id)["data"]
    old_fort_updates = read("/api/v1/entries/updates", karim.home_id)["data"]
    old_fort_summary = read("/api/v1/home/summary", karim.home_id)["data"]

    assert (our_updates, our_summary["i_paid"]["total"]) == ([], "0.00")
    assert {row["id"] for row in old_fort_updates} == {str(bought.id), str(got.id)}
    assert old_fort_summary["i_paid"]["total"] == "1450.00"


def test_a_manager_chooses_a_keeper_who_confirms_money_put_in_for_another_member(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Hijam (manager), Maruf and Babu (members) and Shusil live in Our
          Flat; nobody keeps the grocery fund
    WHEN  Hijam makes Shusil the grocery fund's keeper; Maruf records ৳500
          of Babu's money that Shusil got; Babu confirms it, then Shusil
    THEN  the grocery fund's holders start with Shusil, who holds ৳500, and
          its money put in is Babu's ৳500, confirmed
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    log_in_member(client, redis_client, clock, flat.hijam)

    kept = client.put(
        f"/api/v1/funds/{funds.grocery.id}/keepers",
        json={"membership_ids": [str(shusil.id)]},
    )
    assert kept.status_code == 200, kept.text
    log_in_member(client, redis_client, clock, flat.maruf)
    put_in = client.post(
        "/api/v1/entries/fund-in",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "member_id": str(babu.id),
            "holder_id": str(shusil.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "500.00",
            "receipt_id": upload(client, "receipt"),
        },
    )
    assert put_in.status_code == 201, put_in.text
    log_in_member(client, redis_client, clock, babu)
    babus = confirm(client, put_in.json()["data"]["id"])
    assert babus.status_code == 200, babus.text
    log_in_member(client, redis_client, clock, shusil)
    confirmed = confirm(client, put_in.json()["data"]["id"])
    [grocery, _] = client.get("/api/v1/funds").json()["data"]
    moves = client.get("/api/v1/entries/moves").json()["data"]["entries"]

    assert confirmed.status_code == 200, confirmed.text
    assert (grocery["holders"][0]["name"], grocery["holders"][0]["cash"]) == (
        "Shusil",
        "500.00",
    )
    assert [(row["member"]["name"], row["amount"], row["status"]) for row in moves] == [
        ("Babu", "500.00", "confirmed")
    ]


def test_home_summary_adds_my_money_put_in_and_my_pocket(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf put ৳2,000 in the grocery fund to Rabbi (owner), who
          confirmed it and gave him ৳800 of it for groceries
    WHEN  Maruf records ৳1,240 of groceries, ৳800 from the money given and
          the rest from his pocket; Rabbi confirms them; Maruf reads his
          home's summary
    THEN  he paid ৳2,440: ৳2,000 to the fund and ৳440 from his pocket, with
          nothing waiting; the ৳800 he spent from the fund isn't added again
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    put_in = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(flat.maruf, session, funds, flat.rabbi),
    )
    assert put_in.status_code == 201, put_in.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    got = confirm(client, put_in.json()["data"]["id"])
    assert got.status_code == 200, got.text
    given = client.post(
        "/api/v1/entries/give", json=give_body(funds, flat.maruf, amount="800.00")
    )
    assert given.status_code == 201, given.text

    log_in_member(client, redis_client, clock, flat.maruf)
    confirm(client, given.json()["data"]["id"])
    bought = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(
            flat.maruf,
            session,
            amount="1240.00",
            paid_from="given",
            fund_id=str(funds.grocery.id),
            with_pocket=True,
        ),
    )
    assert bought.status_code == 201, bought.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirmed = confirm(client, bought.json()["data"]["id"])
    assert confirmed.status_code == 200, confirmed.text
    log_in_member(client, redis_client, clock, flat.maruf)
    summary = client.get("/api/v1/home/summary")

    assert summary.status_code == 200, summary.text
    assert summary.json()["data"]["i_paid"] == {
        "total": "2440.00",
        "fund": "2000.00",
        "pocket": "440.00",
        "waiting": "0.00",
    }


def test_giving_money_answers_the_funds_as_they_are_now(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳2,000 of it
    WHEN  he gives Hijam ৳500 for groceries
    THEN  the answer has the grocery fund as it is now: he holds ৳2,000, ৳500
          of it locked until Hijam confirms; read apart, he can spend
          ৳1,500, and the others nothing
    """
    maruf_holds_2000(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.maruf)

    given = client.post("/api/v1/entries/give", json=give_body(funds, flat.hijam))
    spendable = client.get("/api/v1/entries/spendable")

    assert given.status_code == 201, given.text
    entry = given.json()["data"]
    [grocery] = entry["funds"]
    assert grocery["kind"] == "grocery"
    [maruf] = [each for each in grocery["holders"] if each["name"] == "Maruf"]
    assert (maruf["cash"], maruf["locked"]) == ("2000.00", "500.00")
    assert grocery["with_shoppers"] == []
    marufs = {"fund_id": str(funds.grocery.id), "held": "1500.00", "given": "0.00"}
    assert spendable.json()["data"]["members"] == [
        {"id": str(flat.hijam.id), "name": "Hijam Shusil", "cash": []},
        {"id": str(flat.maruf.id), "name": "Maruf", "cash": [marufs]},
        {"id": str(flat.rabbi.id), "name": "Rabbi Hasan", "cash": []},
    ]


def test_cash_held_in_another_home_is_never_in_this_homes_spendable(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Karim (manager of "Old Fort") holds ৳1,000 of Old Fort's grocery
          fund, and Maruf ৳2,000 of Our Flat's
    WHEN  Maruf reads what each member of Our Flat can spend
    THEN  only its own members are listed, and only his ৳2,000 can be spent
    """
    karim = member_of_old_fort(session)
    karim.role = Role.MANAGER
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort_fund = ledger.fund_by_kind(session, karim.home_id, FundKind.GROCERY)
    receipt = a_file(session, karim, purpose=AttachmentPurpose.RECEIPT)
    put_in = FundInIn(
        id=uuid.uuid7(),
        fund_id=old_fort_fund.id,
        holder_id=karim.id,
        occurred_on=TODAY,
        amount=Decimal("1000.00"),
        receipt_id=receipt.id,
    )
    ledger.record_fund_in(session, karim, put_in, clock())
    maruf_holds_2000(session, clock, flat, funds)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries/spendable")

    assert response.status_code == 200, response.text
    marufs = {"fund_id": str(funds.grocery.id), "held": "2000.00", "given": "0.00"}
    assert [
        (each["name"], each["cash"]) for each in response.json()["data"]["members"]
    ] == [("Hijam Shusil", []), ("Maruf", [marufs]), ("Rabbi Hasan", [])]


def test_a_member_then_the_holder_confirm_money_someone_else_put_in(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Shusil keeps Our Flat's grocery fund
    WHEN  Hijam (manager) records ৳1,000 of Maruf's money that Shusil got;
          Shusil tries to confirm it; Maruf confirms it, then Shusil does
    THEN  her first try is refused; after Maruf it waits for her, still in
          nobody's cash; then she holds the ৳1,000, credited to Maruf
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=shusil.id,
            started_on=TODAY,
        )
    )
    session.flush()
    log_in_member(client, redis_client, clock, flat.hijam)
    put_in = client.post(
        "/api/v1/entries/fund-in",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "member_id": str(flat.maruf.id),
            "holder_id": str(shusil.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "1000.00",
            "receipt_id": upload(client, "receipt"),
        },
    )
    assert put_in.status_code == 201, put_in.text
    entry_id = put_in.json()["data"]["id"]

    log_in_member(client, redis_client, clock, shusil)
    too_early = confirm(client, entry_id)
    log_in_member(client, redis_client, clock, flat.maruf)
    marufs = confirm(client, entry_id)
    log_in_member(client, redis_client, clock, shusil)
    [before, _] = client.get("/api/v1/funds").json()["data"]
    shusils = confirm(client, entry_id)
    [after, _] = client.get("/api/v1/funds").json()["data"]
    moves = client.get("/api/v1/entries/moves").json()["data"]["entries"]

    assert too_early.status_code == 403, too_early.text
    assert marufs.status_code == 200, marufs.text
    assert marufs.json()["data"]["status"] == "waiting"
    assert marufs.json()["data"]["waiting_for"] == {
        "id": str(shusil.id),
        "name": "Shusil",
    }
    assert (before["total"], shusils.status_code) == ("0.00", 200)
    assert (after["holders"][0]["name"], after["holders"][0]["cash"]) == (
        "Shusil",
        "1000.00",
    )
    assert [(row["member"]["name"], row["status"]) for row in moves] == [
        ("Maruf", "confirmed")
    ]


def test_money_put_in_says_who_added_it_their_role_and_when(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    clean_storage: str,
) -> None:
    """
    GIVEN Shusil keeps Our Flat's grocery fund; Hijam (manager) recorded
          ৳1,000 of Maruf's money that Shusil got
    WHEN  Maruf opens that money put in
    THEN  it says Hijam, a manager, added it, and when
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=shusil.id,
            started_on=TODAY,
        )
    )
    session.flush()
    log_in_member(client, redis_client, clock, flat.hijam)
    saved = client.post(
        "/api/v1/entries/fund-in",
        json={
            "id": str(uuid.uuid7()),
            "fund_id": str(funds.grocery.id),
            "member_id": str(flat.maruf.id),
            "holder_id": str(shusil.id),
            "occurred_on": TODAY.isoformat(),
            "amount": "1000.00",
            "receipt_id": upload(client, "receipt"),
        },
    )
    assert saved.status_code == 201, saved.text
    log_in_member(client, redis_client, clock, flat.maruf)

    put_in = client.get(f"/api/v1/entries/{saved.json()['data']['id']}").json()["data"]

    added_at = session.get_one(Entry, uuid.UUID(put_in["id"])).created_at
    assert (put_in["created_by"], put_in["created_by_role"]) == (
        "Hijam Shusil",
        "manager",
    )
    assert datetime.fromisoformat(put_in["created_at"]) == added_at


def test_groceries_edited_after_the_manager_saw_them_are_not_confirmed(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi's (owner) Needs you shows Maruf's ৳450 of groceries, and Maruf
          then edits them to ৳5,000
    WHEN  Rabbi confirms what he saw, then looks again and confirms
    THEN  the first is 409 and they still wait, uncounted; the second
          confirms the ৳5,000 he now sees
    """
    entry_id = maruf_sends(client, session, redis_client, clock, flat)
    log_in_member(client, redis_client, clock, flat.rabbi)
    [seen] = client.get("/api/v1/entries/waiting").json()["data"]
    log_in_member(client, redis_client, clock, flat.maruf)
    edited = client.put(
        f"/api/v1/entries/{entry_id}",
        json={
            "kind": "grocery",
            "occurred_on": seen["occurred_on"],
            "amount": "5000.00",
            "items": seen["note"],
            "receipt_id": seen["receipt_id"],
            "paid_from": "pocket",
        },
    )
    assert edited.status_code == 200, edited.text
    log_in_member(client, redis_client, clock, flat.rabbi)

    refused = client.post(
        f"/api/v1/entries/{entry_id}/confirm", json={"updated_at": seen["updated_at"]}
    )
    [now_seen] = client.get("/api/v1/entries/waiting").json()["data"]
    confirmed = client.post(
        f"/api/v1/entries/{entry_id}/confirm",
        json={"updated_at": now_seen["updated_at"]},
    )

    assert (refused.status_code, refused.json()["message"]) == (
        409,
        "This entry was edited after you opened it. Check it, then confirm.",
    )
    assert (now_seen["amount"], now_seen["status"]) == ("5000.00", "waiting")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["data"]["spent"]["groceries"] == "5000.00"


def test_confirming_without_the_version_seen_is_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries wait
    WHEN  Rabbi (owner) confirms them without saying which version he saw
    THEN  it answers 422, and they still wait
    """
    entry_id = maruf_sends(client, session, redis_client, clock, flat)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(f"/api/v1/entries/{entry_id}/confirm", json={})

    assert response.status_code == 422
    assert session.get_one(Entry, uuid.UUID(entry_id)).status == "waiting"


# Bills and Bills to pay (Phase 5, group 3).


def a_bill_category(
    client: TestClient, name: str = "Cook", bill_class: str = "postpaid"
) -> str:
    """Add a bill category as the logged-in owner or manager; its id."""
    response = client.post(
        "/api/v1/bill-categories", json={"name": name, "bill_class": bill_class}
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["id"]


def bill_body(category_id: str, **changes: Any) -> dict[str, Any]:
    """Cook's ৳2,500 for November, due 30 Nov, "November salary", with changes."""
    return {
        "id": str(uuid.uuid7()),
        "bill_category_id": category_id,
        "month": "2026-11-01",
        "amount": "2500.00",
        "due_on": "2026-11-30",
        "note": "November salary",
    } | changes


def bill_paid_body(
    payer: Membership, session: Session, **changes: Any
) -> dict[str, Any]:
    """A bill ``payer`` paid today from their pocket, with a ready receipt they
    uploaded, and any field changed."""
    receipt = a_file(session, payer, purpose=AttachmentPurpose.RECEIPT)
    return {
        "id": str(uuid.uuid7()),
        "occurred_on": TODAY.isoformat(),
        "amount": "2500.00",
        "receipt_id": str(receipt.id),
        "paid_from": "pocket",
    } | changes


def test_a_bill_added_unpaid_is_marked_paid_from_the_home_fund(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Hijam (manager) holds ৳6,670 of the home fund, his own rent
    WHEN  Rabbi (owner) adds the cook's ৳2,500 for November, not paid yet,
          and Hijam marks it paid in full from the cash he holds
    THEN  the bill is Paid with nothing left; Bills to pay listed it before
          and no longer does, and its page shows Hijam's ৳2,500
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    held = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.hijam,
            session,
            funds,
            flat.hijam,
            fund_id=str(funds.home.id),
            amount="6670.00",
            paid_for="rent",
            method="cash",
        ),
    )
    assert held.status_code == 201, held.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    cook = a_bill_category(client)
    added = client.post("/api/v1/bills", json=bill_body(cook))
    assert added.status_code == 201, added.text
    bill_id = added.json()["data"]["id"]
    before = client.get("/api/v1/bills/to-pay", params={"month": "2026-11-01"})
    assert [line["amount"] for line in before.json()["data"]["lines"]] == ["2500.00"]

    log_in_member(client, redis_client, clock, flat.hijam)
    paid = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.hijam,
            session,
            bill_id=bill_id,
            paid_from="held",
            fund_id=str(funds.home.id),
        ),
    )

    assert paid.status_code == 201, paid.text
    assert paid.json()["data"]["status"] == "confirmed"
    bill = client.get(f"/api/v1/bills/{bill_id}").json()["data"]
    assert (bill["status"], bill["paid"], bill["left"]) == ("paid", "2500.00", "0.00")
    assert [(each["member"]["name"], each["amount"]) for each in bill["payments"]] == [
        ("Hijam Shusil", "2500.00")
    ]
    to_pay = client.get("/api/v1/bills/to-pay", params={"month": "2026-11-01"})
    assert to_pay.json()["data"]["lines"] == []


def test_a_bill_added_answers_201_and_the_same_save_again_200(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Rabbi (owner) is logged in and Our Flat pays a cook
    WHEN  he sends POST /api/v1/bills for the cook's ৳2,500, then sends the
          same save again
    THEN  the first answers 201 with the bill, Not paid; the second 200 with
          the same bill, and only one bill is saved
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = bill_body(a_bill_category(client))

    first = client.post("/api/v1/bills", json=body)
    again = client.post("/api/v1/bills", json=body)

    assert first.status_code == 201, first.text
    assert again.status_code == 200, again.text
    bill = first.json()["data"]
    assert (bill["id"], bill["status"], bill["left"]) == (
        body["id"],
        "not_paid",
        "2500.00",
    )
    assert again.json()["data"]["id"] == body["id"]
    assert len(session.exec(select(Bill)).all()) == 1


def test_a_bill_id_saved_with_other_values_is_409(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Rabbi (owner) added the cook's ৳2,500 for November
    WHEN  he sends POST /api/v1/bills with the same id and ৳3,000
    THEN  it answers 409: that id is saved with other details
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = bill_body(a_bill_category(client))
    client.post("/api/v1/bills", json=body)

    response = client.post("/api/v1/bills", json=body | {"amount": "3000.00"})

    assert response.status_code == 409, response.text


def test_a_bill_of_another_homes_category_is_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Old Fort, another home, pays its own cook
    WHEN  Rabbi (owner of Our Flat) sends POST /api/v1/bills naming Old
          Fort's Cook
    THEN  it answers 404 and no bill is saved
    """
    theirs = a_category(session, member_of_old_fort(session).home_id)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post("/api/v1/bills", json=bill_body(str(theirs.id)))

    assert response.status_code == 404, response.text
    assert session.exec(select(Bill)).all() == []


def test_a_bill_paid_from_the_home_fund_answers_201_with_its_bill(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Hijam (manager) holds ৳6,670 of the home fund; Our Flat's Internet
          bill is paid to Link3
    WHEN  he sends POST /api/v1/entries/bills for the ৳1,050 internet top-up
          he paid today from that cash
    THEN  it answers 201: confirmed, Internet, paid to Link3; and he holds
          ৳5,620 of the home fund now
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.hijam,
            session,
            funds,
            flat.hijam,
            fund_id=str(funds.home.id),
            amount="6670.00",
            paid_for="rent",
            method="cash",
        ),
    )
    link3 = a_contact(session, flat.home_id, "Link3", HomeContactKind.INTERNET)
    internet = a_category(
        session,
        flat.home_id,
        "Internet",
        BillClass.PREPAID,
        paid_to_contact_id=link3.id,
    )

    response = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.hijam,
            session,
            paid_from="held",
            fund_id=str(funds.home.id),
            amount="1050.00",
            bill_category_id=str(internet.id),
            note="November top-up",
        ),
    )

    assert response.status_code == 201, response.text
    entry = response.json()["data"]
    assert (
        entry["status"],
        entry["bill_category"]["name"],
        entry["paid_to"]["name"],
    ) == (
        "confirmed",
        "Internet",
        "Link3",
    )
    [_, home_fund] = client.get("/api/v1/funds").json()["data"]
    assert home_fund["kind"] == "home"
    assert {each["name"]: each["cash"] for each in home_fund["holders"]}[
        "Hijam Shusil"
    ] == "5620.00"


@pytest.mark.parametrize(
    "theirs", ["bill_category_id", "member_id", "paid_to_contact_id", "receipt_id"]
)
def test_a_bill_paid_naming_another_homes_records_is_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    theirs: str,
) -> None:
    """
    GIVEN Karim lives in Old Fort, another home, with its own Internet bill,
          its own internet provider and a receipt he uploaded
    WHEN  Rabbi (owner of Our Flat) sends POST /api/v1/entries/bills naming
          one of them
    THEN  it answers 404 and nothing is saved
    """
    karim = member_of_old_fort(session)
    old_fort = {
        "bill_category_id": a_category(session, karim.home_id, "Internet").id,
        "member_id": karim.id,
        "paid_to_contact_id": a_contact(session, karim.home_id, "Their ISP").id,
        "receipt_id": a_file(session, karim, purpose=AttachmentPurpose.RECEIPT).id,
    }
    ours = a_category(session, flat.home_id, "Internet", BillClass.PREPAID)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.rabbi,
            session,
            amount="1050.00",
            bill_category_id=str(ours.id),
            note="November top-up",
            paid_from="pocket",
        )
        | {theirs: str(old_fort[theirs])},
    )

    assert response.status_code == 404, response.text
    assert session.exec(select(Entry)).all() == []


def test_a_fund_keepers_bill_payment_is_confirmed_by_the_owner_not_by_them(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Shusil keeps the home fund and paid ৳1,000 of the cook's bill from
          the cash he holds: it waits
    WHEN  Shusil confirms it, then Rabbi (owner) does
    THEN  Shusil's answers 403 and Rabbi's 200, confirmed
    """
    shusil = shusil_keeps_the_home_fund(session, flat, funds, clock)
    bill_id = cooks_bill(session, flat, clock)
    entry, _ = ledger.record_bill_payment(
        session, shusil, toward(session, shusil, bill_id, "1000"), clock()
    )

    log_in_member(client, redis_client, clock, shusil)
    by_shusil = confirm(client, str(entry.id))
    log_in_member(client, redis_client, clock, flat.rabbi)
    by_rabbi = confirm(client, str(entry.id))

    assert by_shusil.status_code == 403, by_shusil.text
    assert by_rabbi.status_code == 200, by_rabbi.text
    assert by_rabbi.json()["data"]["status"] == "confirmed"


@pytest.mark.parametrize(
    ("case", "status"), [("removed", 409), ("another home's", 404), ("৳0", 422)]
)
def test_changing_a_removed_or_another_homes_bill_or_to_zero_is_refused(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    case: str,
    status: int,
) -> None:
    """
    GIVEN the cook's ৳2,500 for November; Old Fort, another home, has a bill
          too
    WHEN  Rabbi sends PUT /api/v1/bills/{id} for the cook's bill once it was
          removed, for Old Fort's bill, or with ৳0
    THEN  it answers 409, 404 or 422, and the bill is unchanged
    """
    bill_id = cooks_bill(session, flat, clock)
    if case == "removed":
        ledger.remove_bill(session, flat.rabbi, bill_id, BillRemoveIn(), clock())
    if case == "another home's":
        karim = member_of_old_fort(session)
        theirs = Bill(
            home_id=karim.home_id,
            bill_category_id=a_category(session, karim.home_id).id,
            month=date(2026, 11, 1),
            amount=Decimal(2500),
            created_by=karim.id,
        )
        session.add(theirs)
        session.flush()
        bill_id = theirs.id
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.put(
        f"/api/v1/bills/{bill_id}",
        json={"amount": "0.00" if case == "৳0" else "2800.00"},
    )

    assert response.status_code == status, response.text
    session.expire_all()
    assert session.get_one(Bill, bill_id).amount == Decimal("2500.00")


def test_a_bills_page_answers_its_payments_and_history_and_404_for_another_home(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi added the cook's ৳2,500, changed it to ৳2,800 for the Eid
          bonus, and paid ৳1,000 of it from the home fund cash he holds
    WHEN  he sends GET /api/v1/bills/{id}, then for a bill of Old Fort
    THEN  the first answers the bill with its payment and its history,
          latest first: changed ৳2,500 → ৳2,800 with why, then added; the
          second answers 404
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    ledger.edit_bill(
        session,
        flat.rabbi,
        bill_id,
        BillEditIn(
            amount=Decimal(2800),
            due_on=date(2026, 11, 30),
            note="November salary",
            reason="Eid bonus",
        ),
        clock(),
    )
    paid, _ = ledger.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1000"), clock()
    )
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.get(f"/api/v1/bills/{bill_id}")
    theirs = client.get(f"/api/v1/bills/{uuid.uuid7()}")

    assert response.status_code == 200, response.text
    bill = response.json()["data"]
    assert (bill["amount"], bill["left"]) == ("2800.00", "1800.00")
    assert [each["id"] for each in bill["payments"]] == [str(paid.id)]
    assert [
        (row["action"], row["changes"], row["note"]) for row in bill["history"]
    ] == [
        (
            "edited",
            [{"field": "amount", "old": "2500.00", "new": "2800.00"}],
            "Eid bonus",
        ),
        ("created", [], None),
    ]
    assert theirs.status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"amount": "0.00"},
        {"month": "2026-11-15"},
        {"note": "x" * 201},
        {"bill_category_id": None},
        {"new_bill": {"name": "Water filter", "bill_class": "postpaid"}},
    ],
    ids=["৳0", "not a 1st", "long note", "of no bill", "of ours and a new one"],
)
def test_a_bill_of_zero_a_month_not_a_first_or_not_of_one_bill_is_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    change: dict[str, Any],
) -> None:
    """
    GIVEN Rabbi (owner) is logged in and Our Flat pays a cook
    WHEN  he sends POST /api/v1/bills with ৳0, the month as 15 Nov, a note
          of 201 characters, no bill, or both the cook and a new bill
    THEN  it answers 422 and no bill is saved
    """
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/bills", json=bill_body(a_bill_category(client)) | change
    )

    assert response.status_code == 422, response.text
    assert session.exec(select(Bill)).all() == []


@pytest.mark.parametrize(
    "wrong",
    [
        "both",
        "neither",
        "items of an owed bill",
        "items and an amount",
        "items and a note",
        "owed and new",
        "ours and new",
        "new rent",
    ],
)
def test_a_bill_paid_that_cant_be_read_one_way_is_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    wrong: str,
) -> None:
    """
    GIVEN Rabbi (owner) added the cook's bill; Our Flat pays for internet
    WHEN  he sends POST /api/v1/entries/bills naming both the cook's bill and
          the Internet category, or neither; or priced items for the cook's
          bill, with an amount too, or with a note too; or a new bill with
          either of them, or one of class rent
    THEN  it answers 422 and nothing is saved
    """
    cook = {"bill_id": str(cooks_bill(session, flat, clock))}
    internet = a_category(session, flat.home_id, "Internet", BillClass.PREPAID)
    on_the_spot = {"bill_category_id": str(internet.id)}
    items = {"lines": [{"name": "Router", "price": "900.00"}]}
    new = {"new_bill": {"name": "Water filter", "bill_class": "postpaid"}}
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = bill_paid_body(flat.rabbi, session, paid_from="pocket")
    if wrong.startswith("items") and wrong != "items and an amount":
        del body["amount"]
    body |= {
        "both": cook | on_the_spot,
        "neither": {},
        "items of an owed bill": cook | items,
        "items and an amount": on_the_spot | items,
        "items and a note": on_the_spot | items | {"note": "Router"},
        "owed and new": cook | new,
        "ours and new": on_the_spot | new,
        "new rent": {"new_bill": {"name": "Garage", "bill_class": "rent"}},
    }[wrong]

    response = client.post("/api/v1/entries/bills", json=body)

    assert response.status_code == 422, response.text
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize(
    "action", ["add", "change", "remove", "pay"], ids=["add", "change", "remove", "pay"]
)
def test_a_member_adding_changing_removing_or_paying_a_bill_is_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    action: str,
) -> None:
    """
    GIVEN the cook's ৳2,500 bill; Maruf is a member and keeps no fund
    WHEN  he adds a bill, changes or removes the cook's, or records a bill
          Hijam paid from his pocket
    THEN  it answers 403 and nothing changes (members record only the bills
          they paid themselves, B24)
    """
    bill_id = cooks_bill(session, flat, clock)
    cook_id = session.get_one(Bill, bill_id).bill_category_id
    log_in_member(client, redis_client, clock, flat.maruf)
    requests = {
        "add": lambda: client.post("/api/v1/bills", json=bill_body(str(cook_id))),
        "change": lambda: client.put(
            f"/api/v1/bills/{bill_id}", json={"amount": "2800.00"}
        ),
        "remove": lambda: client.post(f"/api/v1/bills/{bill_id}/remove", json={}),
        "pay": lambda: client.post(
            "/api/v1/entries/bills",
            json=bill_paid_body(
                flat.maruf,
                session,
                member_id=str(flat.hijam.id),
                bill_id=str(bill_id),
                paid_from="pocket",
            ),
        ),
    }

    response = requests[action]()

    assert response.status_code == 403, response.text
    assert session.exec(select(Entry)).all() == []
    assert len(session.exec(select(Bill)).all()) == 1


def test_bills_to_pay_of_a_month_not_offered_is_400(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Our Flat starts in November 2026
    WHEN  Maruf (member) sends GET /api/v1/bills/to-pay for October
    THEN  it answers 400
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    october = client.get("/api/v1/bills/to-pay", params={"month": "2026-10-01"})

    assert october.status_code == 400, october.text


def test_a_bill_paid_is_listed_with_its_category_and_bill_and_its_page_says_paid_to(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi paid ৳1,000 of the cook's November bill, paid to Rahima
          Begum, from the home fund cash he holds
    WHEN  Maruf (member) sends GET /api/v1/entries for November, then for
          the bill paid
    THEN  it is listed with its category (Cook, Postpaid) and its bill
          (November, "November salary"); its own answer names Rahima Begum
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    ledger.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1000"), clock()
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries", params={"month": "2026-11-01"})

    [paid] = [
        each for each in response.json()["data"]["entries"] if each["kind"] == "bill"
    ]
    assert (paid["bill_category"]["name"], paid["bill_category"]["bill_class"]) == (
        "Cook",
        "postpaid",
    )
    assert paid["bill"] == {
        "id": str(bill_id),
        "name": "Cook",
        "month": "2026-11-01",
        "due_on": "2026-11-30",
        "note": "November salary",
    }
    page = client.get(f"/api/v1/entries/{paid['id']}").json()["data"]
    assert page["paid_to"]["name"] == "Rahima Begum"


def test_bills_to_pay_answers_200_with_its_parts_and_never_another_homes_bills(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN the cook's ৳2,500 for November; Old Fort, another home, owes its
          own ৳900 bill for November
    WHEN  Rabbi (owner) sends GET /api/v1/bills/to-pay for November
    THEN  it answers 200 with every part, the cook's bill alone in its
          lines, and Mark paid his (he holds the home fund)
    """
    cooks_bill(session, flat, clock)
    karim = member_of_old_fort(session)
    session.add(
        Bill(
            home_id=karim.home_id,
            bill_category_id=a_category(session, karim.home_id).id,
            month=date(2026, 11, 1),
            amount=Decimal(900),
            created_by=karim.id,
        )
    )
    session.flush()
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.get("/api/v1/bills/to-pay", params={"month": "2026-11-01"})

    assert response.status_code == 200, response.text
    answer = response.json()["data"]
    assert set(answer) == {
        "month",
        "months",
        "lines",
        "earlier",
        "total",
        "free_to_spend",
        "short_by",
        "can_pay",
    }
    assert [line["amount"] for line in answer["lines"]] == ["2500.00"]
    assert answer["can_pay"] is True


def test_home_summary_carries_this_months_total_to_pay(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN the cook's ৳2,500 for November, ৳1,000 of it paid from the home
          fund
    WHEN  Maruf (member) sends GET /api/v1/home/summary on 21 Nov
    THEN  its bills to pay is ৳1,500
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    ledger.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1000"), clock()
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/home/summary")

    assert response.status_code == 200, response.text
    assert response.json()["data"]["bills_to_pay"] == "1500.00"


def test_money_given_for_a_bill_answers_201_waiting_with_the_bill(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳3,000 of the home fund and added the cook's
          ৳2,500 for November, due 30 Nov
    WHEN  he sends POST /api/v1/entries/give for ৳1,500 of the home fund to
          Maruf, naming the cook's bill
    THEN  it answers 201 with the give waiting for Maruf, naming the bill:
          Cook, November, due 30 Nov
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/give",
        json=give_body(
            funds,
            flat.maruf,
            fund_id=str(funds.home.id),
            amount="1500.00",
            bill_id=str(bill_id),
        ),
    )

    assert response.status_code == 201, response.text
    given = response.json()["data"]
    assert (given["status"], given["waiting_for"]["name"]) == ("waiting", "Maruf")
    assert given["bill"] == {
        "id": str(bill_id),
        "name": "Cook",
        "month": "2026-11-01",
        "due_on": "2026-11-30",
        "note": "November salary",
    }


def test_money_given_for_another_homes_bill_is_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳3,000 of the home fund; Old Fort owes its
          cook ৳2,500 for November
    WHEN  he sends POST /api/v1/entries/give for ৳1,500 of the home fund to
          Maruf, naming Old Fort's bill
    THEN  it answers 404 "Bill not found.", and nothing is given
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    karim = member_of_old_fort(session)
    their_cook = a_category(session, karim.home_id)
    theirs, _ = ledger.add_bill(
        session,
        karim,
        BillIn(
            id=uuid.uuid7(),
            bill_category_id=their_cook.id,
            month=date(2026, 11, 1),
            amount=Decimal(2500),
        ),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/give",
        json=give_body(
            funds,
            flat.maruf,
            fund_id=str(funds.home.id),
            amount="1500.00",
            bill_id=str(theirs.id),
        ),
    )

    assert response.status_code == 404, response.text
    assert response.json()["message"] == "Bill not found."
    gives = select(Entry).where(Entry.kind == "give")
    assert session.exec(gives).all() == []


def test_a_members_bill_paid_from_money_given_answers_201_waiting(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's ৳2,500,
          which Maruf confirmed
    WHEN  Maruf sends POST /api/v1/entries/bills for ৳1,000 toward it from
          the money given
    THEN  it answers 201 with the bill paid waiting for the owner or a
          manager, ৳1,000 from home fund money given
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    give_confirmed(
        session,
        flat.rabbi,
        GiveIn(
            id=uuid.uuid7(),
            fund_id=funds.home.id,
            member_id=flat.maruf.id,
            occurred_on=TODAY,
            amount=Decimal(1500),
            bill_id=bill_id,
        ),
        clock(),
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.maruf,
            session,
            bill_id=str(bill_id),
            amount="1000.00",
            paid_from="given",
            fund_id=str(funds.home.id),
        ),
    )

    assert response.status_code == 201, response.text
    paid = response.json()["data"]
    assert (paid["status"], paid["waiting_for"]) == ("waiting", None)
    assert (paid["fund"]["kind"], paid["shared_from"], paid["shared_part"]) == (
        "home",
        "given",
        "1000.00",
    )


def test_money_given_for_a_bill_pays_it_with_the_pocket_for_the_rest(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the home fund and added the cook's
          ৳1,600 for November
    WHEN  he gives Maruf ৳1,500 for it, Maruf confirms it and records ৳1,600
          paid toward it from the money given and his pocket, and Rabbi
          confirms that
    THEN  the payment's pocket part is ৳100; the cook's bill is Paid with
          nothing left, and Maruf has ৳0 of home fund money left
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    held = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.rabbi,
            session,
            funds,
            flat.rabbi,
            fund_id=str(funds.home.id),
            paid_for="rent",
            method="cash",
        ),
    )
    assert held.status_code == 201, held.text
    cook = a_bill_category(client)
    added = client.post("/api/v1/bills", json=bill_body(cook, amount="1600.00"))
    assert added.status_code == 201, added.text
    bill_id = added.json()["data"]["id"]
    given = client.post(
        "/api/v1/entries/give",
        json=give_body(
            funds,
            flat.maruf,
            fund_id=str(funds.home.id),
            amount="1500.00",
            bill_id=bill_id,
        ),
    )
    assert given.status_code == 201, given.text
    log_in_member(client, redis_client, clock, flat.maruf)
    assert confirm(client, given.json()["data"]["id"]).status_code == 200

    paid = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.maruf,
            session,
            bill_id=bill_id,
            amount="1600.00",
            paid_from="given",
            fund_id=str(funds.home.id),
            with_pocket=True,
        ),
    )
    assert paid.status_code == 201, paid.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirmed = confirm(client, paid.json()["data"]["id"])

    assert confirmed.status_code == 200, confirmed.text
    entry = confirmed.json()["data"]
    assert (entry["status"], entry["pocket_part"]) == ("confirmed", "100.00")
    bill = client.get(f"/api/v1/bills/{bill_id}").json()["data"]
    assert (bill["status"], bill["left"]) == ("paid", "0.00")
    home = next(
        fund
        for fund in client.get("/api/v1/funds").json()["data"]
        if fund["kind"] == "home"
    )
    assert home["with_shoppers"] == []


def test_a_bill_paid_edit_answers_200_still_waiting_with_its_history(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf's ৳1,000 paid toward the cook's bill from his pocket waits
    WHEN  he sends PUT /api/v1/entries/{id} with it as a bill paid of ৳1,200
    THEN  it answers 200 with it still waiting at ৳1,200, and its history
          reads edited, created
    """
    bill_id = cooks_bill(session, flat, clock)
    body = bill_paid_body(
        flat.maruf, session, bill_id=str(bill_id), amount="1000.00", paid_from="pocket"
    )
    saved, _ = ledger.record_bill_payment(
        session, flat.maruf, BillPaymentIn(**body), clock()
    )
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.put(
        f"/api/v1/entries/{saved.id}",
        json={
            "kind": "bill",
            "occurred_on": TODAY.isoformat(),
            "amount": "1200.00",
            "paid_from": "pocket",
            "receipt_id": body["receipt_id"],
        },
    )

    assert response.status_code == 200, response.text
    entry = response.json()["data"]
    assert (entry["status"], entry["amount"]) == ("waiting", "1200.00")
    assert [row["action"] for row in entry["history"]] == ["edited", "created"]


# Return or exchange (Phase 5, group 6).


def return_body(
    returner: Membership, session: Session, **changes: Any
) -> dict[str, Any]:
    """A return today of ``returned`` ৳800, nothing taken, Not needed, with a
    ready slip ``returner`` uploaded, and any field changed."""
    slip = a_file(session, returner, purpose=AttachmentPurpose.RECEIPT)
    return {
        "id": str(uuid.uuid7()),
        "occurred_on": TODAY.isoformat(),
        "returned": "800.00",
        "taken": "0.00",
        "reason": "not_needed",
        "receipt_id": str(slip.id),
    } | changes


def test_a_return_with_an_exchange_lowers_the_entry_and_the_pocket_part(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) paid ৳800 for wire on the spot, a Household bill:
          ৳300 of home fund money Rabbi (owner) gave him and ৳500 from his
          pocket; Rabbi confirmed it
    WHEN  Maruf returns ৳800 of wire and takes a ৳350 plug instead, and
          Rabbi confirms the return
    THEN  the return waits with ৳450 back; once confirmed the wire shows
          ৳450 back and counts ৳350 in what November spent, Maruf's I paid
          pocket is ৳50, and his money given left is still ৳0
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    held = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.rabbi,
            session,
            funds,
            flat.rabbi,
            fund_id=str(funds.home.id),
            paid_for="rent",
            method="cash",
        ),
    )
    assert held.status_code == 201, held.text
    cook = a_bill_category(client)
    household = a_bill_category(client, "Household", "other")
    added = client.post("/api/v1/bills", json=bill_body(cook, amount="1600.00"))
    assert added.status_code == 201, added.text
    given = client.post(
        "/api/v1/entries/give",
        json=give_body(
            funds,
            flat.maruf,
            fund_id=str(funds.home.id),
            amount="300.00",
            bill_id=added.json()["data"]["id"],
        ),
    )
    assert given.status_code == 201, given.text
    log_in_member(client, redis_client, clock, flat.maruf)
    assert confirm(client, given.json()["data"]["id"]).status_code == 200
    wire = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.maruf,
            session,
            bill_category_id=household,
            note="Wire, 10 m",
            amount="800.00",
            paid_from="given",
            fund_id=str(funds.home.id),
            with_pocket=True,
        ),
    )
    assert wire.status_code == 201, wire.text
    wire_id = wire.json()["data"]["id"]
    log_in_member(client, redis_client, clock, flat.rabbi)
    assert confirm(client, wire_id).status_code == 200
    log_in_member(client, redis_client, clock, flat.maruf)
    plug_receipt = a_file(session, flat.maruf, purpose=AttachmentPurpose.RECEIPT)

    returned = client.post(
        f"/api/v1/entries/{wire_id}/returns",
        json=return_body(
            flat.maruf,
            session,
            taken="350.00",
            note="Plug, 2-pin",
            taken_receipt_id=str(plug_receipt.id),
            reason="wrong_item",
        ),
    )
    assert returned.status_code == 201, returned.text
    assert (returned.json()["data"]["status"], returned.json()["data"]["amount"]) == (
        "waiting",
        "450.00",
    )
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirmed = confirm(client, returned.json()["data"]["id"])

    assert confirmed.status_code == 200, confirmed.text
    entry = client.get(f"/api/v1/entries/{wire_id}").json()["data"]
    assert entry["money_back"] == "450.00"
    november = client.get("/api/v1/entries/summary", params={"month": "2026-11-01"})
    assert november.json()["data"]["spent"]["bills"] == "350.00"
    log_in_member(client, redis_client, clock, flat.maruf)
    summary = client.get("/api/v1/home/summary").json()["data"]
    assert summary["i_paid"]["pocket"] == "50.00"
    home = next(
        fund
        for fund in client.get("/api/v1/funds").json()["data"]
        if fund["kind"] == "home"
    )
    assert home["with_shoppers"] == []


def marufs_wire(session: Session, flat: Flat, clock: MovableClock) -> uuid.UUID:
    """Maruf's ৳800 of wire today from his pocket, confirmed by Rabbi; its id."""
    body = groceries_body(flat.maruf, session, amount="800.00", items="Wire, 10 m")
    wire, _ = ledger.record_groceries(session, flat.maruf, GroceryIn(**body), clock())
    seen = ConfirmEntryIn(updated_at=wire.updated_at)
    ledger.confirm_entry(session, flat.rabbi, wire.id, seen, clock())
    return wire.id


def test_a_return_answers_201_with_its_fields_and_200_sent_again(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire
    WHEN  he returns ৳800 of it for a ৳350 plug, then sends the same again
    THEN  the first answers 201, waiting, with ৳450 back and what was
          returned, taken and why; the second 200 with the same return
    """
    wire_id = marufs_wire(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.maruf)
    plugs = a_file(session, flat.maruf, purpose=AttachmentPurpose.RECEIPT)
    body = return_body(
        flat.maruf,
        session,
        taken="350.00",
        note="Plug, 2-pin",
        taken_receipt_id=str(plugs.id),
        reason="wrong_item",
    )

    first = client.post(f"/api/v1/entries/{wire_id}/returns", json=body)
    again = client.post(f"/api/v1/entries/{wire_id}/returns", json=body)

    assert first.status_code == 201, first.text
    saved = first.json()["data"]
    assert {
        key: saved[key]
        for key in (
            "kind",
            "status",
            "original_id",
            "amount",
            "returned",
            "taken",
            "note",
            "taken_receipt_id",
            "return_reason",
        )
    } == {
        "kind": "return",
        "status": "waiting",
        "original_id": str(wire_id),
        "amount": "450.00",
        "returned": "800.00",
        "taken": "350.00",
        "note": "Plug, 2-pin",
        "taken_receipt_id": str(plugs.id),
        "return_reason": "wrong_item",
    }
    assert (again.status_code, again.json()["data"]["id"]) == (200, saved["id"])


@pytest.mark.parametrize("whose", ["entry", "receipt"])
def test_a_return_of_another_homes_entry_or_with_its_receipt_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    whose: str,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire; Karim, in "Old Fort", has
          groceries and a receipt
    WHEN  Maruf returns Karim's groceries, or his own wire with Karim's
          receipt as the slip
    THEN  it answers 404 and nothing is saved
    """
    karim = member_of_old_fort(session)
    body = groceries_body(karim, session)
    karims, _ = ledger.record_groceries(session, karim, GroceryIn(**body), clock())
    wire_id = marufs_wire(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.maruf)
    sent = return_body(flat.maruf, session, returned="400.00")
    if whose == "receipt":
        karims_file = a_file(session, karim, purpose=AttachmentPurpose.RECEIPT)
        sent["receipt_id"] = str(karims_file.id)
    entry_id = karims.id if whose == "entry" else wire_id

    response = client.post(f"/api/v1/entries/{entry_id}/returns", json=sent)

    assert response.status_code == 404, response.text
    assert session.get(Entry, uuid.UUID(sent["id"])) is None


def test_a_return_taking_something_without_its_receipt_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire
    WHEN  he returns it for a ৳350 plug without saying what or its receipt
    THEN  it answers 422 and nothing is saved
    """
    wire_id = marufs_wire(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.maruf)
    sent = return_body(flat.maruf, session, taken="350.00")

    response = client.post(f"/api/v1/entries/{wire_id}/returns", json=sent)

    assert response.status_code == 422, response.text
    assert session.get(Entry, uuid.UUID(sent["id"])) is None


# Corrections (Phase 5, group 7).


def test_a_members_correction_counts_only_once_confirmed(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) bought ৳340 of eggs and bread from his pocket, and
          Rabbi (owner) confirmed them
    WHEN  Maruf sends a correction to ৳430 with a new receipt, "Receipt says
          430", and Rabbi confirms it
    THEN  until then November counts ৳340 and lists the entry with a ৳430
          correction pending; once confirmed it counts ৳430, lists only the
          new version, and the old one names it as its replacement
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    bought = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(flat.maruf, session, amount="340.00", items="Eggs, bread"),
    )
    entry_id = bought.json()["data"]["id"]
    log_in_member(client, redis_client, clock, flat.rabbi)
    assert confirm(client, entry_id).status_code == 200
    log_in_member(client, redis_client, clock, flat.maruf)
    receipt = a_file(session, flat.maruf, purpose=AttachmentPurpose.RECEIPT)
    month = {"month": "2026-11-01"}

    sent = client.post(
        f"/api/v1/entries/{entry_id}/corrections",
        json={
            "id": str(uuid.uuid7()),
            "kind": "grocery",
            "occurred_on": TODAY.isoformat(),
            "amount": "430.00",
            "items": "Eggs, bread",
            "receipt_id": str(receipt.id),
            "paid_from": "pocket",
            "reason": "Receipt says 430",
        },
    )
    assert sent.status_code == 201, sent.text
    correction_id = sent.json()["data"]["id"]
    before = client.get("/api/v1/entries", params=month).json()["data"]
    spent_before = client.get("/api/v1/entries/summary", params=month).json()["data"]
    log_in_member(client, redis_client, clock, flat.rabbi)
    assert confirm(client, correction_id).status_code == 200
    after = client.get("/api/v1/entries", params=month).json()["data"]
    spent_after = client.get("/api/v1/entries/summary", params=month).json()["data"]
    old = client.get(f"/api/v1/entries/{entry_id}").json()["data"]

    assert spent_before["spent"]["groceries"] == "340.00"
    assert [(each["id"], each["pending_correction"]) for each in before["entries"]] == [
        (entry_id, {"id": correction_id, "amount": "430.00"})
    ]
    assert spent_after["spent"]["groceries"] == "430.00"
    assert [each["id"] for each in after["entries"]] == [correction_id]
    assert (old["status"], old["replaced_by"]) == ("replaced", correction_id)


def correction_body(
    sender: Membership, session: Session, **changes: str
) -> dict[str, str]:
    """Groceries corrected to ৳430 of eggs and bread today from the pocket,
    with a new receipt ``sender`` uploaded, "Receipt says 430", with changes."""
    receipt = a_file(session, sender, purpose=AttachmentPurpose.RECEIPT)
    body = {
        "id": str(uuid.uuid7()),
        "kind": "grocery",
        "occurred_on": TODAY.isoformat(),
        "amount": "430.00",
        "items": "Eggs, bread",
        "receipt_id": str(receipt.id),
        "paid_from": "pocket",
        "reason": "Receipt says 430",
    }
    return body | changes


@pytest.mark.parametrize("whose", ["entry", "receipt"])
def test_a_correction_of_another_homes_entry_or_with_its_receipt_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    whose: str,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire; Karim, in "Old Fort", has
          groceries and a receipt
    WHEN  Maruf corrects Karim's groceries, or his own wire with Karim's
          receipt
    THEN  it answers 404 and nothing is saved
    """
    karim = member_of_old_fort(session)
    body = groceries_body(karim, session)
    karims, _ = ledger.record_groceries(session, karim, GroceryIn(**body), clock())
    wire_id = marufs_wire(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.maruf)
    sent = correction_body(flat.maruf, session)
    if whose == "receipt":
        karims_file = a_file(session, karim, purpose=AttachmentPurpose.RECEIPT)
        sent["receipt_id"] = str(karims_file.id)
    entry_id = karims.id if whose == "entry" else wire_id

    response = client.post(f"/api/v1/entries/{entry_id}/corrections", json=sent)

    assert response.status_code == 404, response.text
    assert session.get(Entry, uuid.UUID(sent["id"])) is None


def test_a_correction_with_no_reason_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire
    WHEN  he sends a correction of it without saying why
    THEN  it answers 422 and nothing is saved
    """
    wire_id = marufs_wire(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.maruf)
    sent = correction_body(flat.maruf, session)
    del sent["reason"]

    response = client.post(f"/api/v1/entries/{wire_id}/corrections", json=sent)

    assert response.status_code == 422, response.text
    assert session.get(Entry, uuid.UUID(sent["id"])) is None


def refund_body(
    session: Session, payer: Membership, member: Membership, **changes: Any
) -> dict[str, Any]:
    """৳2,000 of the home fund refunded to ``member`` today by bKash, with a
    ready receipt ``payer`` uploaded, and any field changed."""
    receipt = a_file(session, payer, purpose=AttachmentPurpose.RECEIPT)
    home_fund = session.exec(
        select(Fund).where(Fund.home_id == payer.home_id, Fund.kind == FundKind.HOME)
    ).first()
    return {
        "id": str(uuid.uuid7()),
        # A home without its funds yet has no home fund to name.
        "fund_id": str(home_fund.id if home_fund else uuid.uuid7()),
        "member_id": str(member.id),
        "occurred_on": TODAY.isoformat(),
        "amount": "2000.00",
        "method": "bkash",
        "receipt_id": str(receipt.id),
    } | changes


def test_a_refund_counts_once_the_member_confirms_it(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳5,000 of the home fund
    WHEN  he refunds Hijam (manager) ৳2,000 by bKash, and Hijam finds it
          waiting for him and confirms it
    THEN  while it waits Rabbi can spend ৳3,000 and the fund's total is still
          ৳5,000; once confirmed the total is ৳3,000
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)

    def home_fund() -> dict[str, Any]:
        return client.get("/api/v1/funds").json()["data"][1]

    log_in_member(client, redis_client, clock, flat.rabbi)
    sent = client.post(
        "/api/v1/entries/refund", json=refund_body(session, flat.rabbi, flat.hijam)
    )
    assert sent.status_code == 201, sent.text
    waiting = home_fund()
    can_spend = {each["name"]: each["can_spend"] for each in waiting["holders"]}
    assert (can_spend["Rabbi Hasan"], waiting["total"]) == ("3000.00", "5000.00")

    log_in_member(client, redis_client, clock, flat.hijam)
    [mine] = client.get("/api/v1/entries/waiting").json()["data"]
    assert (mine["kind"], mine["can_confirm"]) == ("refund", True)
    confirmed = confirm(client, mine["id"])

    assert confirmed.status_code == 200, confirmed.text
    assert home_fund()["total"] == "3000.00"


def test_a_manager_refunds_a_member_from_the_grocery_fund(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Hijam (manager) holds ৳3,000 of the grocery fund and ৳5,000 of the
          home fund
    WHEN  he refunds Maruf ৳1,000 of the grocery fund, and Maruf confirms it
    THEN  the grocery fund goes to ৳2,000 and the home fund stays at ৳5,000;
          the month's moves say the grocery fund refunded ৳1,000
    """
    holding(session, funds, flat.hijam, "3000", clock)
    holds_home_fund(session, funds, flat.hijam, "5000", clock)
    body = refund_body(
        session,
        flat.hijam,
        flat.maruf,
        fund_id=str(funds.grocery.id),
        amount="1000.00",
    )

    log_in_member(client, redis_client, clock, flat.hijam)
    sent = client.post("/api/v1/entries/refund", json=body)
    assert sent.status_code == 201, sent.text
    log_in_member(client, redis_client, clock, flat.maruf)
    confirmed = confirm(client, body["id"])

    assert confirmed.status_code == 200, confirmed.text
    cash = client.get("/api/v1/funds").json()["data"]
    assert [(fund["kind"], fund["total"]) for fund in cash] == [
        ("grocery", "2000.00"),
        ("home", "5000.00"),
    ]
    moves = client.get("/api/v1/entries/moves").json()["data"]
    assert [fund["refunded"] for fund in moves["totals"]] == ["1000.00", "0.00"]


def test_a_refund_with_no_method_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Rabbi (owner) is logged in
    WHEN  he sends POST /api/v1/entries/refund without how it was paid
    THEN  it answers 422 about the method, and nothing is saved
    """
    body = refund_body(session, flat.rabbi, flat.hijam)
    del body["method"]
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post("/api/v1/entries/refund", json=body)

    assert response.status_code == 422, response.text
    assert response.json()["errors"] == ["body.method: Field required"]
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize("other_homes", ["member", "receipt"])
def test_a_refund_naming_another_homes_member_or_receipt_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    other_homes: str,
) -> None:
    """
    GIVEN Rabbi (owner of "Our Flat") holds ৳5,000 of its home fund; Karim is
          a member of "Old Fort"
    WHEN  Rabbi refunds Karim, or refunds Hijam with Karim's receipt
    THEN  it answers 404, Karim's name is never shown, and no refund is saved
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    karim = member_of_old_fort(session)
    body = refund_body(session, flat.rabbi, flat.hijam)
    if other_homes == "member":
        body["member_id"] = str(karim.id)
    else:
        receipt = a_file(session, karim, purpose=AttachmentPurpose.RECEIPT)
        body["receipt_id"] = str(receipt.id)
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post("/api/v1/entries/refund", json=body)

    assert response.status_code == 404, response.text
    assert "Karim" not in response.text
    assert session.get(Entry, uuid.UUID(body["id"])) is None


def test_a_refund_from_another_homes_fund_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner of "Our Flat") holds ৳5,000 of its home fund; "Old
          Fort" has its own funds
    WHEN  he refunds Hijam from Old Fort's home fund
    THEN  it answers 404 "Fund not found.", and no refund is saved
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    [_, old_forts] = ledger.home_funds(session, karim)
    body = refund_body(session, flat.rabbi, flat.hijam, fund_id=str(old_forts.id))
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post("/api/v1/entries/refund", json=body)

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Fund not found.",
    )
    assert session.get(Entry, uuid.UUID(body["id"])) is None


@pytest.mark.parametrize("money", ["paid", "given"])
@pytest.mark.parametrize("keeper", [False, True], ids=["member", "fund keeper"])
def test_a_member_or_fund_keeper_cant_save_a_new_bill(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    keeper: bool,
    money: str,
) -> None:
    """
    GIVEN Maruf is a member, or keeps the home fund too
    WHEN  he sends POST /api/v1/entries/bills for a "Water filter" he paid,
          or POST /api/v1/entries/give for one Hijam will pay, saving it to
          our bills
    THEN  it answers 403, and neither the bill nor the entry is saved
    """
    if keeper:
        session.add(
            FundKeeper(
                home_id=flat.home_id,
                fund_id=funds.home.id,
                membership_id=flat.maruf.id,
                started_on=TODAY,
            )
        )
    log_in_member(client, redis_client, clock, flat.maruf)
    new_bill = {"name": "Water filter", "bill_class": "postpaid"}
    if money == "paid":
        path = "/api/v1/entries/bills"
        body = bill_paid_body(
            flat.maruf, session, paid_from="pocket", new_bill=new_bill
        )
    else:
        path = "/api/v1/entries/give"
        body = give_body(
            funds, flat.hijam, fund_id=str(funds.home.id), new_bill=new_bill
        )

    response = client.post(path, json=body)

    assert response.status_code == 403, response.text
    assert response.json()["message"] == (
        "Only the owner or a manager saves a new bill to our bills."
    )
    assert session.exec(select(BillCategory)).all() == []
    assert session.exec(select(Entry)).all() == []


def test_a_bill_not_in_our_bills_is_paid_and_saved_to_them_in_one_request(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Our Flat's bills have no water filter
    WHEN  Rabbi (owner) pays ৳1,200 for one from his pocket and saves it to
          our bills as Postpaid, in one request, then sends it again
    THEN  it answers 201, confirmed, then 200; our bills list one Water
          filter, Postpaid; November has one entry, ৳1,200 spent on bills
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = bill_paid_body(
        flat.rabbi,
        session,
        amount="1200.00",
        paid_from="pocket",
        new_bill={"name": "Water filter", "bill_class": "postpaid"},
    )

    saved = client.post("/api/v1/entries/bills", json=body)
    again = client.post("/api/v1/entries/bills", json=body)

    assert (saved.status_code, again.status_code) == (201, 200), saved.text
    paid = saved.json()["data"]
    assert (paid["status"], paid["bill_category"]["name"]) == (
        "confirmed",
        "Water filter",
    )
    ours = client.get("/api/v1/bill-categories").json()["data"]
    assert [each["bill_class"] for each in ours if each["name"] == "Water filter"] == [
        "postpaid"
    ]
    november = client.get("/api/v1/entries", params={"month": "2026-11-01"})
    cards = client.get("/api/v1/entries/summary", params={"month": "2026-11-01"})
    assert [each["id"] for each in november.json()["data"]["entries"]] == [body["id"]]
    assert cards.json()["data"]["spent"] == {
        "total": "1200.00",
        "groceries": "0.00",
        "bills": "1200.00",
    }


# Funds in one place (Phase 5, group 11).


def test_money_given_for_a_one_off_bill_pays_its_real_price_with_pocket_for_the_rest(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the home fund, and a plumber isn't in
          Our Flat's bills
    WHEN  he gives Maruf ৳800 for "Plumber", Maruf confirms it and records the
          plumber's ৳1,000 from the money given and his pocket, and Rabbi
          confirms that
    THEN  the payment's pocket part is ৳200, the money given still says
          "Plumber", Maruf has ৳0 of home fund money left, and To pay never
          listed the plumber
    """
    holds_home_fund(session, funds, flat.rabbi, "2000", clock)
    home_things = household(session, flat).id
    november = {"month": "2026-11-01"}
    log_in_member(client, redis_client, clock, flat.rabbi)
    given = client.post(
        "/api/v1/entries/give",
        json=give_body(
            funds,
            flat.maruf,
            fund_id=str(funds.home.id),
            amount="800.00",
            note="Plumber",
        ),
    )
    assert given.status_code == 201, given.text
    log_in_member(client, redis_client, clock, flat.maruf)
    give_id = given.json()["data"]["id"]
    assert confirm(client, give_id).status_code == 200
    before = client.get("/api/v1/bills/to-pay", params=november).json()["data"]

    paid = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.maruf,
            session,
            bill_category_id=str(home_things),
            note="Plumber",
            amount="1000.00",
            paid_from="given",
            fund_id=str(funds.home.id),
            with_pocket=True,
        ),
    )
    assert paid.status_code == 201, paid.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirmed = confirm(client, paid.json()["data"]["id"])

    assert confirmed.status_code == 200, confirmed.text
    entry = confirmed.json()["data"]
    assert (entry["status"], entry["bill_name"], entry["pocket_part"]) == (
        "confirmed",
        "Plumber",
        "200.00",
    )
    money_given = client.get(f"/api/v1/entries/{give_id}").json()["data"]
    assert money_given["bill_name"] == "Plumber"
    home = next(
        fund
        for fund in client.get("/api/v1/funds").json()["data"]
        if fund["kind"] == "home"
    )
    assert home["with_shoppers"] == []
    after = client.get("/api/v1/bills/to-pay", params=november).json()["data"]
    assert (before["lines"], after["lines"]) == ([], [])


# Each page reads only what it shows (Phase 5, group 12).


def test_expenses_and_funds_each_get_only_their_own_money(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN in November Rabbi (owner) put ৳3,000 in the home fund, bought ৳800
          of groceries from his pocket and added the cook's ৳2,500, not paid
          yet
    WHEN  Maruf (member) reads November's entries, its cards, then its moves
    THEN  the entries are only the groceries; the cards say ৳800 spent and 1
          bill of ৳2,500 still to pay; the moves are only the ৳3,000
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    cooks_bill(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.rabbi)
    bought = client.post(
        "/api/v1/entries/groceries",
        json=groceries_body(flat.rabbi, session, amount="800.00"),
    )
    assert bought.status_code == 201, bought.text
    log_in_member(client, redis_client, clock, flat.maruf)
    november = {"month": "2026-11-01"}

    entries = client.get("/api/v1/entries", params=november)
    cards = client.get("/api/v1/entries/summary", params=november).json()["data"]
    moves = client.get("/api/v1/entries/moves", params=november)

    assert (entries.status_code, moves.status_code) == (200, 200), moves.text
    expenses = entries.json()["data"]
    assert [(each["kind"], each["amount"]) for each in expenses["entries"]] == [
        ("grocery", "800.00")
    ]
    assert cards["spent"]["total"] == "800.00"
    assert cards["to_pay"] == {"total": "2500.00", "count": 1}
    moved = moves.json()["data"]
    assert moved["month"] == "2026-11-01"
    assert [(each["kind"], each["amount"]) for each in moved["entries"]] == [
        ("fund_in", "3000.00")
    ]


def test_moves_of_a_month_not_offered_answer_400(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN "Our Flat" starts in November 2026; it's 21 Nov 2026
    WHEN  Maruf asks for October's moves
    THEN  it answers 400 "Choose a month from November 2026 to November 2026."
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries/moves", params={"month": "2026-10-01"})

    assert (response.status_code, response.json()["message"]) == (
        400,
        "Choose a month from November 2026 to November 2026.",
    )


def test_moves_never_list_another_homes_money(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Karim (manager of "Old Fort") put ৳1,000 in Old Fort's grocery fund,
          and Rabbi ৳3,000 in Our Flat's home fund
    WHEN  Maruf (member of Our Flat) reads the month's moves
    THEN  they are only Rabbi's
    """
    karim = member_of_old_fort(session)
    karim.role = Role.MANAGER
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_fort_fund = ledger.fund_by_kind(session, karim.home_id, FundKind.GROCERY)
    receipt = a_file(session, karim, purpose=AttachmentPurpose.RECEIPT)
    put_in = FundInIn(
        id=uuid.uuid7(),
        fund_id=old_fort_fund.id,
        holder_id=karim.id,
        occurred_on=TODAY,
        amount=Decimal("1000.00"),
        receipt_id=receipt.id,
    )
    ledger.record_fund_in(session, karim, put_in, clock())
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries/moves")

    assert response.status_code == 200, response.text
    assert [each["member"]["name"] for each in response.json()["data"]["entries"]] == [
        "Rabbi Hasan"
    ]


ROW_FIELDS = {
    "id",
    "kind",
    "occurred_on",
    "amount",
    "pocket_part",
    "shared_from",
    "fund",
    "to_fund",
    "member",
    "holder",
    "note",
    "lines",
    "status",
    "created_by",
    "updated_at",
    "reject_reason",
    "reject_note",
    "paid_for",
    "bill_category",
    "bill_name",
    "bill",
    "original_id",
    "money_back",
    "waiting_for",
    "can_confirm",
    "can_withdraw",
    "pending_correction",
    "split",
}


def test_a_months_lists_send_only_what_their_rows_need(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN in November Rabbi (owner) put ৳3,000 in the home fund, and paid
          ৳1,000 of the cook's bill from it
    WHEN  he reads the month's entries, its cards, then its moves
    THEN  each entry has only a row's fields: no history, receipt, returns or
          decision; the entries come with no totals, and no answer lists the
          months to choose from
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    ledger.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1000"), clock()
    )
    log_in_member(client, redis_client, clock, flat.rabbi)

    expenses = client.get("/api/v1/entries").json()["data"]
    cards = client.get("/api/v1/entries/summary").json()["data"]
    moves = client.get("/api/v1/entries/moves").json()["data"]

    [paid], [put_in] = expenses["entries"], moves["entries"]
    assert (set(paid), set(put_in)) == (ROW_FIELDS, ROW_FIELDS)
    assert set(expenses) == {"month", "entries", "next_cursor", "spent"}
    assert set(cards) == {"month", "spent", "to_pay", "payers", "funds"}
    assert set(moves) == {"month", "entries", "next_cursor", "people", "totals"}


# A long month comes in pages (Phase 5, group 14).


def test_a_long_month_comes_in_pages_and_its_cards_apart(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN November has 31 confirmed groceries of ৳100: Maruf's on the 1st,
          the oldest, and 30 of Rabbi's (owner) today
    WHEN  Rabbi reads the month, then the page after it; and the month's cards;
          and the entries again for Maruf only
    THEN  he gets his 30 and a cursor, then Maruf's and none; ৳3,100 spent;
          then Maruf's alone at once, with ৳100
    """
    marufs, _ = ledger.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf),
            occurred_on=date(2026, 11, 1),
            amount=Decimal(100),
        ),
        clock(),
    )
    for _ in range(30):
        data = groceries(a_receipt(session, flat.rabbi), amount=Decimal(100))
        ledger.record_groceries(session, flat.rabbi, data, clock())
    log_in_member(client, redis_client, clock, flat.rabbi)
    assert confirm(client, str(marufs.id)).status_code == 200

    first = client.get("/api/v1/entries").json()["data"]
    cursor = {"cursor": first["next_cursor"]}
    second = client.get("/api/v1/entries", params=cursor).json()["data"]
    cards = client.get("/api/v1/entries/summary").json()["data"]
    only_maruf = {"member_id": str(flat.maruf.id)}
    marufs_rows = client.get("/api/v1/entries", params=only_maruf).json()["data"]

    assert {each["member"]["name"] for each in first["entries"]} == {"Rabbi Hasan"}
    assert len(first["entries"]) == 30
    assert [each["id"] for each in second["entries"]] == [str(marufs.id)]
    assert second["next_cursor"] is None
    assert cards["spent"]["total"] == "3100.00"
    assert [each["id"] for each in marufs_rows["entries"]] == [str(marufs.id)]
    assert marufs_rows["spent"]["total"] == "100.00"


@pytest.mark.parametrize("cursor", ["", "nonsense", "MjAyNi0xMS0yMXx4fHk=", "৳"])
def test_a_cursor_that_isnt_ours_answers_400(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    cursor: str,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he asks for the page after a cursor the server never made
    THEN  it answers 400 "Can't read more from here. Open the page again."
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries", params={"cursor": cursor})

    assert (response.status_code, response.json()["message"]) == (
        400,
        "Can't read more from here. Open the page again.",
    )


def test_another_homes_member_keeps_no_expense(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Karim (manager of "Old Fort") bought groceries there, and Rabbi
          ৳450 of them in Our Flat
    WHEN  Maruf (member of Our Flat) filters November by Karim
    THEN  no expense is listed, and they come to ৳0
    """
    karim = member_of_old_fort(session)
    karim.role = Role.MANAGER
    session.flush()
    for buyer in (karim, flat.rabbi):
        data = groceries(a_receipt(session, buyer))
        ledger.record_groceries(session, buyer, data, clock())
    log_in_member(client, redis_client, clock, flat.maruf)
    only_karim = {"member_id": str(karim.id)}

    rows = client.get("/api/v1/entries", params=only_karim)

    assert rows.status_code == 200, rows.text
    assert rows.json()["data"]["entries"] == []
    assert rows.json()["data"]["spent"]["total"] == "0.00"


def test_expenses_are_asked_for_by_type_paid_from_and_status(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Rabbi (owner) bought groceries and Maruf's wait, all from the pocket
    WHEN  Maruf asks for groceries paid from the pocket that wait, for money
          put in, then for deleted ones
    THEN  he gets his own, then 422 twice: neither is in the list
    """
    for buyer in (flat.rabbi, flat.maruf):
        data = groceries(a_receipt(session, buyer))
        ledger.record_groceries(session, buyer, data, clock())
    log_in_member(client, redis_client, clock, flat.maruf)
    asked = {"kind": "grocery", "source": "pocket", "status": "waiting"}

    kept = client.get("/api/v1/entries", params=asked)
    moved = client.get("/api/v1/entries", params=asked | {"kind": "fund_in"})
    deleted = client.get("/api/v1/entries", params=asked | {"status": "deleted"})

    names = [each["member"]["name"] for each in kept.json()["data"]["entries"]]
    assert names == ["Maruf"]
    assert (moved.status_code, deleted.status_code) == (422, 422)


# Add expense reads and sends only what it needs (Phase 5, group 15).


def test_a_saved_bill_answers_what_is_still_to_pay_and_no_funds(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Our Flat owes the cook ৳2,500, and Rabbi (owner) holds ৳3,000 of the
          home fund
    WHEN  he reads who can pay, then sends ৳1,000 of the cook's bill paid from
          that cash
    THEN  everyone is listed by name, him with ৳3,000; the bill's answer says
          November spent ৳1,000 on bills and still has 1 to pay, ৳1,500, and
          has no funds
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    cook = cooks_bill(session, flat, clock)
    log_in_member(client, redis_client, clock, flat.rabbi)

    who_can_pay = client.get("/api/v1/entries/spendable")
    paid = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.rabbi,
            session,
            amount="1000.00",
            bill_id=str(cook),
            paid_from="held",
            fund_id=str(funds.home.id),
        ),
    )

    assert who_can_pay.status_code == 200, who_can_pay.text
    rabbis = {"fund_id": str(funds.home.id), "held": "3000.00", "given": "0.00"}
    assert [
        (each["name"], each["cash"]) for each in who_can_pay.json()["data"]["members"]
    ] == [("Hijam Shusil", []), ("Maruf", []), ("Rabbi Hasan", [rabbis])]
    assert paid.status_code == 201, paid.text
    answer = paid.json()["data"]
    assert answer["spent"]["bills"] == "1000.00"
    assert answer["to_pay"] == {"total": "1500.00", "count": 1}
    assert answer["funds"] is None


# Paid to on every expense (Phase 5, group 16).


def test_groceries_paid_to_someone_new_put_them_in_contacts(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Karim Store isn't among Our Flat's contacts
    WHEN  Rabbi (owner) records ৳450 of groceries paid to someone new, Karim
          Store, 01911-223344, and the same save is sent again
    THEN  the entry is paid to Karim Store; Contacts has them once, as Other,
          with that phone
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = groceries(a_receipt(session, flat.rabbi)).model_dump(
        mode="json", exclude_unset=True
    ) | {"new_paid_to": {"name": "Karim Store", "phone": "01911223344"}}

    saved = client.post("/api/v1/entries/groceries", json=body)
    again = client.post("/api/v1/entries/groceries", json=body)

    assert (saved.status_code, again.status_code) == (201, 200), saved.text
    assert saved.json()["data"]["paid_to"]["name"] == "Karim Store"
    contacts = client.get("/api/v1/contacts").json()["data"]
    assert [
        (each["name"], each["kind"], [method["shown"] for method in each["methods"]])
        for each in contacts
    ] == [("Karim Store", "other", ["01911-223344"])]


def test_groceries_paid_to_another_homes_contact_answer_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Old Fort, another home, has a shop among its contacts
    WHEN  Maruf (member of Our Flat) records groceries paid to that shop
    THEN  it answers 404 and nothing is saved
    """
    theirs = a_contact(session, member_of_old_fort(session).home_id, "Their shop")
    log_in_member(client, redis_client, clock, flat.maruf)
    body = groceries(a_receipt(session, flat.maruf)).model_dump(
        mode="json", exclude_unset=True
    ) | {"paid_to_contact_id": str(theirs.id)}

    response = client.post("/api/v1/entries/groceries", json=body)

    assert response.status_code == 404, response.text
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize(
    "save", ["groceries", "a bill paid", "an edit", "a correction"]
)
def test_someone_new_from_a_member_answers_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    save: str,
) -> None:
    """
    GIVEN Maruf, a member, keeps both funds, and has groceries waiting and
          groceries confirmed
    WHEN  he saves groceries, a bill paid, an edit or a correction paid to
          someone new
    THEN  it answers 403 and Contacts has no one new
    """
    for fund in (funds.grocery, funds.home):
        session.add(
            FundKeeper(
                home_id=flat.home_id,
                fund_id=fund.id,
                membership_id=flat.maruf.id,
                started_on=TODAY,
            )
        )
    waiting, _ = ledger.record_groceries(
        session, flat.maruf, groceries(a_receipt(session, flat.maruf)), clock()
    )
    confirmed_id = marufs_confirmed(session, flat, clock)
    internet = a_category(session, flat.home_id, "Internet", BillClass.PREPAID)
    log_in_member(client, redis_client, clock, flat.maruf)
    entries = "/api/v1/entries"
    method, path, body = {
        "groceries": (
            "POST",
            f"{entries}/groceries",
            groceries_body(flat.maruf, session),
        ),
        "a bill paid": (
            "POST",
            f"{entries}/bills",
            bill_paid_body(
                flat.maruf,
                session,
                bill_category_id=str(internet.id),
                note="November top-up",
                paid_from="pocket",
            ),
        ),
        "an edit": (
            "PUT",
            f"{entries}/{waiting.id}",
            correction_body(flat.maruf, session),
        ),
        "a correction": (
            "POST",
            f"{entries}/{confirmed_id}/corrections",
            correction_body(flat.maruf, session),
        ),
    }[save]

    response = client.request(
        method, path, json=body | {"new_paid_to": {"name": "Karim Store"}}
    )

    assert response.status_code == 403, response.text
    assert (
        response.json()["message"]
        == "Only the owner or a manager adds someone new to Contacts."
    )
    assert session.exec(select(Contact)).all() == []


@pytest.mark.parametrize(
    ("sent", "error"),
    [
        (
            {"new_paid_to": {"name": "Karim Store"}, "paid_to_contact_id": True},
            "body: Value error, Send a contact or someone new, not both.",
        ),
        (
            {"new_paid_to": {"name": "Karim Store", "phone": "12"}},
            "body.new_paid_to.phone: Value error, Enter a phone number.",
        ),
    ],
    ids=["a contact and someone new", "a bad phone"],
)
def test_someone_new_who_cant_be_saved_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    sent: dict[str, Any],
    error: str,
) -> None:
    """
    GIVEN Karim Store is one of Our Flat's contacts
    WHEN  Rabbi (owner) records groceries paid to that contact and to someone
          new, or to someone new whose phone isn't one
    THEN  it answers 422, saying which
    """
    karim = a_contact(session, flat.home_id, "Karim Store")
    if "paid_to_contact_id" in sent:
        sent = sent | {"paid_to_contact_id": str(karim.id)}
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(
        "/api/v1/entries/groceries", json=groceries_body(flat.rabbi, session) | sent
    )

    assert response.status_code == 422, response.text
    assert response.json()["errors"] == [error]


def test_a_bill_owed_to_another_homes_contact_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Old Fort, another home, has a cook among its contacts
    WHEN  Rabbi (owner of Our Flat) adds a bill not paid yet, owed to them
    THEN  it answers 404 and nothing is saved
    """
    theirs = a_contact(session, member_of_old_fort(session).home_id, "Their cook")
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = bill_body(a_bill_category(client)) | {"paid_to_contact_id": str(theirs.id)}

    response = client.post("/api/v1/bills", json=body)

    assert response.status_code == 404, response.text
    assert session.exec(select(Bill)).all() == []


# Funds' list comes in pages (Phase 5, group 17).


def test_a_long_month_of_moves_comes_in_pages(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN in November Rabbi (owner) got 31 times ৳100 for the grocery fund:
          once from Maruf on the 1st, the oldest, and 30 times his own today
    WHEN  Rabbi reads the month's moves, then the page after them; and the
          moves again for Maruf only
    THEN  he gets his 30 and a cursor, then Maruf's and none; then Maruf's
          alone at once
    """
    put_in = [(flat.maruf, date(2026, 11, 1)), *[(flat.rabbi, TODAY)] * 30]
    for giver, day in put_in:
        data = FundInIn(
            id=uuid.uuid7(),
            fund_id=funds.grocery.id,
            member_id=giver.id,
            occurred_on=day,
            amount=Decimal(100),
            receipt_id=a_receipt(session, flat.rabbi).id,
        )
        ledger.record_fund_in(session, flat.rabbi, data, clock())
    log_in_member(client, redis_client, clock, flat.rabbi)

    def givers(moves: dict[str, Any]) -> list[str]:
        return [each["member"]["id"] for each in moves["entries"]]

    first = client.get("/api/v1/entries/moves").json()["data"]
    cursor = {"cursor": first["next_cursor"]}
    second = client.get("/api/v1/entries/moves", params=cursor).json()["data"]
    only_maruf = {"member_id": str(flat.maruf.id)}
    marufs = client.get("/api/v1/entries/moves", params=only_maruf).json()["data"]

    assert givers(first) == [str(flat.rabbi.id)] * 30
    assert (givers(second), second["next_cursor"]) == ([str(flat.maruf.id)], None)
    assert (givers(marufs), marufs["next_cursor"]) == ([str(flat.maruf.id)], None)


def test_a_moves_cursor_that_isnt_ours_answers_400(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he asks for the moves after a cursor the server never made
    THEN  it answers 400 "Can't read more from here. Open the page again."
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries/moves", params={"cursor": "nonsense"})

    assert (response.status_code, response.json()["message"]) == (
        400,
        "Can't read more from here. Open the page again.",
    )


def test_moves_are_asked_for_by_fund(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) put ৳3,000 in the home fund
    WHEN  Maruf asks for the home fund's moves, the grocery fund's, then
          those of "savings", which is no fund's id
    THEN  he gets the ৳3,000, nothing, then 422
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    log_in_member(client, redis_client, clock, flat.maruf)

    home, grocery, savings = (
        client.get("/api/v1/entries/moves", params={"fund": fund})
        for fund in (str(funds.home.id), str(funds.grocery.id), "savings")
    )

    assert [each["amount"] for each in home.json()["data"]["entries"]] == ["3000.00"]
    assert grocery.json()["data"]["entries"] == []
    assert savings.status_code == 422


def test_another_homes_member_keeps_no_move(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) put ৳3,000 in Our Flat's home fund; Karim lives in
          "Old Fort"
    WHEN  Maruf (member of Our Flat) filters November's moves by Karim
    THEN  none is listed, and Karim isn't named
    """
    karim = member_of_old_fort(session)
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries/moves", params={"member_id": str(karim.id)})

    assert response.status_code == 200, response.text
    moves = response.json()["data"]
    assert moves["entries"] == []
    assert [each["name"] for each in moves["people"]] == ["Rabbi Hasan"]


# Expenses asks for less, and stays fast (Phase 5, group 18).


def test_add_expenses_choices_are_names_only_and_a_filter_says_what_it_comes_to(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Rahima, the cook, has a phone and a document, and the Cook bill is
          usually paid to her; Maruf spent ৳450 on groceries and Hijam ৳620
    WHEN  Rabbi (owner) reads Add expense's choices, November's expenses, then
          Maruf's only
    THEN  the choices are Rahima's name and kind, and Cook with its usual payee,
          and nothing more; Maruf's say they come to ৳450, the month's nothing
    """
    rahima = a_contact(session, flat.rabbi.home_id, phone="+8801911223344")
    paper = a_file(session, flat.rabbi, purpose=AttachmentPurpose.CONTACT_DOCUMENT)
    session.add(
        ContactDocument(
            home_id=flat.rabbi.home_id, contact_id=rahima.id, attachment_id=paper.id
        )
    )
    cook = a_category(session, flat.rabbi.home_id, paid_to_contact_id=rahima.id)
    log_in_member(client, redis_client, clock, flat.rabbi)
    for buyer, amount in ((flat.maruf, "450"), (flat.hijam, "620")):
        data = groceries(a_receipt(session, buyer), amount=Decimal(amount))
        ledger.record_groceries(session, buyer, data, clock())
        confirm(client, str(data.id))

    choices = client.get("/api/v1/entries/choices")
    month = client.get("/api/v1/entries").json()["data"]
    only_maruf = {"member_id": str(flat.maruf.id)}
    marufs = client.get("/api/v1/entries", params=only_maruf).json()["data"]

    assert choices.status_code == 200, choices.text
    payee = {"id": str(rahima.id), "name": "Rahima Begum", "kind": "cook"}
    assert choices.json()["data"] == {
        "payees": [payee],
        "bills": [
            {"id": str(cook.id), "name": "Cook", "starting": None, "paid_to": payee}
        ],
    }
    assert month["spent"] is None
    assert marufs["spent"] == {
        "total": "450.00",
        "groceries": "450.00",
        "bills": "0.00",
    }


def test_the_choices_are_only_our_homes(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Rahima cooks for Our Flat, which has the Cook bill; "Old Fort" has
          its own cook, Salma, and an Internet bill
    WHEN  Maruf (member of Our Flat) reads Add expense's choices
    THEN  they are Rahima and Cook only
    """
    karim = member_of_old_fort(session)
    a_contact(session, flat.maruf.home_id)
    a_category(session, flat.maruf.home_id)
    a_contact(session, karim.home_id, "Salma")
    a_category(session, karim.home_id, "Internet")
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries/choices")

    assert response.status_code == 200, response.text
    choices = response.json()["data"]
    assert [each["name"] for each in choices["payees"]] == ["Rahima Begum"]
    assert [each["name"] for each in choices["bills"]] == ["Cook"]


# Funds asks for less (Phase 5, group 19).


def test_funds_say_the_cash_now_and_the_moves_say_what_the_month_came_to(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026. Rabbi (owner) put ৳2,000 in the
          grocery fund on 31 October and ৳1,000 in November; he gave Maruf ৳500
          of it, who spent ৳300; and he refunded Hijam ৳2,000 of the home
          fund's ৳5,000
    WHEN  Maruf reads the funds, then November's moves, those Hijam paid or
          got, and October's
    THEN  the funds say who has the cash now, ৳2,700 and ৳3,000, with ৳200 left
          with Maruf, and nothing of a month; the moves say what each fund took
          in, spent and refunded in their month, whoever is chosen
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    october = money_in(
        a_receipt(session, flat.rabbi),
        funds,
        flat.rabbi,
        occurred_on=date(2026, 10, 31),
    )
    ledger.record_fund_in(session, flat.rabbi, october, clock())
    holding(session, funds, flat.rabbi, "1000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    bought = groceries(
        a_receipt(session, flat.maruf),
        amount=Decimal(300),
        paid_from="given",
        fund_id=funds.grocery.id,
    )
    ledger.record_groceries(session, flat.maruf, bought, clock())
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    refund = a_refund(session, flat.rabbi, flat.hijam)
    ledger.record_refund(session, flat.rabbi, refund, clock())
    log_in_member(client, redis_client, clock, flat.hijam)
    confirm(client, str(refund.id))
    log_in_member(client, redis_client, clock, flat.maruf)

    def moves(**asked: str) -> dict[str, Any]:
        return client.get("/api/v1/entries/moves", params=asked).json()["data"]

    now = client.get("/api/v1/funds")
    november = moves()
    hijams = moves(member_id=str(flat.hijam.id))
    octobers = moves(month="2026-10-01")

    assert now.status_code == 200, now.text

    def holder(who: Membership, role: str, cash: str) -> dict[str, Any]:
        return {
            "id": str(who.id),
            "name": who.name,
            "role": role,
            "cash": cash,
            "locked": "0.00",
            "can_spend": cash,
            "handing_to": [],
        }

    assert now.json()["data"] == [
        {
            "id": str(funds.grocery.id),
            "kind": "grocery",
            "name": "Grocery fund",
            "keepers": [],
            "total": "2700.00",
            "with_shoppers_total": "200.00",
            "running_low": False,
            "holders": [
                holder(flat.hijam, "manager", "0.00"),
                holder(flat.rabbi, "owner", "2500.00"),
            ],
            "with_shoppers": [
                {
                    "id": str(flat.maruf.id),
                    "name": "Maruf",
                    "bill": None,
                    "given_for": None,
                    "not_spent": False,
                    "left": "200.00",
                    "handing_back": "0.00",
                    "can_spend": "200.00",
                }
            ],
            "waiting": [],
        },
        {
            "id": str(funds.home.id),
            "kind": "home",
            "name": "Home fund",
            "keepers": [],
            "total": "3000.00",
            "with_shoppers_total": "0.00",
            "running_low": False,
            "holders": [
                holder(flat.hijam, "manager", "0.00"),
                holder(flat.rabbi, "owner", "3000.00"),
            ],
            "with_shoppers": [],
            "waiting": [],
        },
    ]

    def came_to(fund: Fund, put_in: str, spent: str, refunded: str) -> dict[str, str]:
        return {
            "fund_id": str(fund.id),
            "put_in": put_in,
            "spent": spent,
            "refunded": refunded,
            "moved": "0.00",
        }

    in_november = [
        came_to(funds.grocery, "1000.00", "300.00", "0.00"),
        came_to(funds.home, "5000.00", "0.00", "2000.00"),
    ]
    assert november["totals"] == in_november
    assert hijams["totals"] == in_november
    assert octobers["totals"] == [
        came_to(funds.grocery, "2000.00", "0.00", "0.00"),
        came_to(funds.home, "0.00", "0.00", "0.00"),
    ]


def test_a_member_reads_a_funds_in_and_out(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) put ৳2,000 in the grocery fund today and gave Maruf
          ৳500 of it, all still with him
    WHEN  Maruf sends GET /api/v1/funds/{id}/in-out for it
    THEN  it answers 200 with the two rows, and only what they show
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get(f"/api/v1/funds/{funds.grocery.id}/in-out")

    assert response.status_code == 200, response.text
    put_in, given = response.json()["data"]
    assert put_in == {
        "id": put_in["id"],
        "occurred_on": "2026-11-21",
        "kind": "put_in",
        "what": None,
        "who": "Rabbi Hasan",
        "amount": "2000.00",
        "left": None,
    }
    assert given == {
        "id": str(flat.maruf.id),
        "occurred_on": "2026-11-21",
        "kind": "given",
        "what": None,
        "who": "Maruf",
        "amount": "0.00",
        "left": "500.00",
    }


def test_another_homes_fund_has_no_in_and_out(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN "Old Fort" has its own funds
    WHEN  Maruf (member of "Our Flat") asks for its grocery fund's in and out
    THEN  it answers 404
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    theirs = ledger.fund_by_kind(session, karim.home_id, FundKind.GROCERY)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get(f"/api/v1/funds/{theirs.id}/in-out")

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Fund not found.",
    )


def test_the_in_and_out_of_an_id_that_isnt_one_answers_422(
    client: TestClient, redis_client: Redis, clock: MovableClock, flat: Flat
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he asks for the in and out of the fund "grocery"
    THEN  it answers 422
    """
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/funds/grocery/in-out")

    assert response.status_code == 422, response.text


def test_a_waiting_correction_in_the_funds_says_the_amount_it_replaces(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf put ৳1,000 in the grocery fund, which Rabbi (owner) confirmed,
          and corrects it to ৳1,200
    WHEN  Rabbi reads the funds
    THEN  the correction waits there with a row's fields, and the ৳1,000 it
          replaces, for "৳1,000 → ৳1,200"
    """
    put_in = money_in(
        a_receipt(session, flat.maruf), funds, flat.rabbi, amount=Decimal(1000)
    )
    ledger.record_fund_in(session, flat.maruf, put_in, clock())
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirm(client, str(put_in.id))
    correction = FundInCorrectionIn(
        id=uuid.uuid7(),
        kind="fund_in",
        occurred_on=TODAY,
        amount=Decimal(1200),
        receipt_id=a_receipt(session, flat.maruf).id,
        holder_id=flat.rabbi.id,
        reason="Gave 1,200",
    )
    ledger.record_correction(session, flat.maruf, put_in.id, correction, clock())

    [grocery, _] = client.get("/api/v1/funds").json()["data"]

    [waiting] = grocery["waiting"]
    assert set(waiting) == ROW_FIELDS | {"previous_amount"}
    assert (waiting["amount"], waiting["previous_amount"]) == ("1200.00", "1000.00")


# New funds (Phase 5, group 21).


def new_fund_body(
    session: Session, giver: Membership, holder: Membership, **changes: Any
) -> dict[str, Any]:
    """৳2,000 ``giver`` put in a new fund, "New sofa", in cash today, received by
    ``holder``, with a ready receipt and any field changed."""
    receipt = a_file(session, giver, purpose=AttachmentPurpose.RECEIPT)
    return {
        "id": str(uuid.uuid7()),
        "new_fund": {"name": "New sofa"},
        "holder_id": str(holder.id),
        "occurred_on": TODAY.isoformat(),
        "amount": "2000.00",
        "method": "cash",
        "receipt_id": str(receipt.id),
    } | changes


def a_new_fund(session: Session, flat: Flat, name: str = "New sofa") -> Fund:
    """Our Flat's fund called ``name``, with ৳0, saved straight in the database."""
    fund = Fund(home_id=flat.home_id, kind=FundKind.CUSTOM, name=name)
    session.add(fund)
    session.flush()
    return fund


def test_a_new_fund_is_made_with_its_money_moved_and_closed(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) puts ৳2,000 in and makes "New sofa" with it; Maruf
          (member) puts ৳500 in it, and Rabbi confirms it
    WHEN  Rabbi moves the ৳2,500 to the home fund and closes New sofa
    THEN  the funds are the grocery fund and the home fund, with ৳2,500, and
          the moves still name New sofa
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    made = client.post(
        "/api/v1/entries/fund-in",
        json=new_fund_body(session, flat.rabbi, flat.rabbi),
    )
    assert made.status_code == 201, made.text
    sofa = made.json()["data"]["fund"]
    assert (sofa["kind"], sofa["name"]) == ("custom", "New sofa")
    log_in_member(client, redis_client, clock, flat.maruf)
    body = new_fund_body(session, flat.maruf, flat.rabbi, amount="500.00")
    del body["new_fund"]
    marufs = client.post("/api/v1/entries/fund-in", json=body | {"fund_id": sofa["id"]})
    assert marufs.json()["data"]["status"] == "waiting", marufs.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirm(client, body["id"])

    moved = client.post(
        "/api/v1/entries/handover",
        json=handover_body(
            funds.grocery,
            flat.rabbi,
            fund_id=sofa["id"],
            to_fund_id=str(funds.home.id),
            amount="2500.00",
        ),
    )
    closed = client.post(f"/api/v1/funds/{sofa['id']}/close")

    assert moved.status_code == 201, moved.text
    assert closed.status_code == 200, closed.text
    now = client.get("/api/v1/funds").json()["data"]
    assert [(each["name"], each["total"]) for each in now] == [
        ("Grocery fund", "0.00"),
        ("Home fund", "2500.00"),
    ]
    moves = client.get("/api/v1/entries/moves").json()["data"]["entries"]
    assert [each["fund"]["name"] for each in moves] == ["New sofa"] * 3


@pytest.mark.parametrize(
    ("path", "names"),
    [
        ("fund-in", ["fund_id", "new_fund"]),
        ("fund-in", []),
        ("handover", ["to_fund_id", "new_fund"]),
    ],
    ids=["put in two", "put in none", "moved into two"],
)
def test_money_goes_into_one_fund_or_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    path: str,
    names: list[str],
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the home fund
    WHEN  he puts money in both a fund and a new one, or in neither, or moves
          cash into both
    THEN  it answers 422, and nothing more is saved
    """
    holds_home_fund(session, funds, flat.rabbi, "2000", clock)
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = (
        new_fund_body(session, flat.rabbi, flat.rabbi)
        if path == "fund-in"
        else handover_body(funds.home, flat.rabbi, amount="500.00")
    )
    body.pop("new_fund", None)
    into = {
        "fund_id": str(funds.grocery.id),
        "to_fund_id": str(funds.grocery.id),
        "new_fund": {"name": "New sofa"},
    }

    response = client.post(
        f"/api/v1/entries/{path}", json=body | {name: into[name] for name in names}
    )

    assert response.status_code == 422, response.text
    assert len(session.exec(select(Entry)).all()) == 1
    assert len(session.exec(select(Fund)).all()) == 2


@pytest.mark.parametrize("keeper", [False, True], ids=["a member", "a keeper"])
@pytest.mark.parametrize("change", ["put in", "handed over", "renamed", "closed"])
def test_only_the_owner_or_a_manager_makes_and_changes_a_fund(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    change: str,
    keeper: bool,
) -> None:
    """
    GIVEN Maruf is a member, or keeps the home fund and "Eid" too
    WHEN  he makes a new fund with money put in or handed over, or renames or
          closes Eid
    THEN  it answers 403, and nothing is saved
    """
    eid = a_new_fund(session, flat, "Eid")
    if keeper:
        for fund in (funds.home, eid):
            session.add(
                FundKeeper(
                    home_id=flat.home_id,
                    fund_id=fund.id,
                    membership_id=flat.maruf.id,
                    started_on=TODAY,
                )
            )
        session.flush()
    log_in_member(client, redis_client, clock, flat.maruf)
    new_fund = {"name": "New sofa"}

    if change == "put in":
        body = new_fund_body(session, flat.maruf, flat.rabbi)
        response = client.post("/api/v1/entries/fund-in", json=body)
    elif change == "handed over":
        body = handover_body(funds.home, flat.rabbi, new_fund=new_fund)
        response = client.post("/api/v1/entries/handover", json=body)
    elif change == "renamed":
        response = client.put(f"/api/v1/funds/{eid.id}", json=new_fund)
    else:
        response = client.post(f"/api/v1/funds/{eid.id}/close")

    assert response.status_code == 403, response.text
    if change in ("put in", "handed over"):
        assert response.json()["message"] == (
            "Only the owner or a manager makes a new fund."
        )
    assert session.exec(select(Entry)).all() == []
    [new] = session.exec(select(Fund).where(Fund.kind == FundKind.CUSTOM)).all()
    assert (new.name, new.closed_at) == ("Eid", None)


@pytest.mark.parametrize("name", ["  ", "x" * 41], ids=["blank", "41 characters"])
def test_a_funds_name_of_no_or_41_characters_answers_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    name: str,
) -> None:
    """
    GIVEN Our Flat's fund "New sofa"
    WHEN  Hijam (manager) renames it to spaces, or to 41 characters
    THEN  it answers 422, and it keeps its name
    """
    sofa = a_new_fund(session, flat)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.put(f"/api/v1/funds/{sofa.id}", json={"name": name})

    assert response.status_code == 422, response.text
    session.refresh(sofa)
    assert sofa.name == "New sofa"


def test_funds_list_the_new_ones_last_a_to_z(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Our Flat made "New sofa", then "eid", then "Fridge"
    WHEN  Maruf (member) reads the funds
    THEN  the grocery fund and the home fund come first, then the new ones A
          to Z in any letter case, each with its name
    """
    for name in ("New sofa", "eid", "Fridge"):
        a_new_fund(session, flat, name)
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/funds")

    assert [each["name"] for each in response.json()["data"]] == [
        "Grocery fund",
        "Home fund",
        "eid",
        "Fridge",
        "New sofa",
    ]


def test_a_new_funds_moves_are_asked_for_by_its_id(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) put ৳5,000 in the home fund, moved ৳3,000 of it to a
          new fund and ৳500 of that back; Karim lives in "Old Fort", which has
          its own home fund
    WHEN  Maruf asks for the moves of New sofa, then of Old Fort's home fund
    THEN  he gets the ৳500 out and the ৳3,000 in; then none
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    sofa = a_new_fund(session, flat)
    for amount, fund, to_fund in (
        ("3000", funds.home, sofa),
        ("500", sofa, funds.home),
    ):
        body = handover_body(
            fund, flat.rabbi, to_fund_id=str(to_fund.id), amount=amount
        )
        handed = HandoverIn.model_validate(body)
        ledger.record_handover(session, flat.rabbi, handed, clock())
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    old_forts = ledger.fund_by_kind(session, karim.home_id, FundKind.HOME)
    log_in_member(client, redis_client, clock, flat.maruf)

    sofas, others = (
        client.get("/api/v1/entries/moves", params={"fund": str(fund.id)})
        for fund in (sofa, old_forts)
    )

    amounts = [each["amount"] for each in sofas.json()["data"]["entries"]]
    assert sorted(amounts) == ["3000.00", "500.00"]
    assert others.json()["data"]["entries"] == []


@pytest.mark.parametrize("change", ["renamed", "closed"])
@pytest.mark.parametrize(
    ("which", "status"), [("grocery", 400), ("home", 400), ("another home's", 404)]
)
def test_the_starting_funds_and_another_homes_stay_as_they_are(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    which: str,
    status: int,
    change: str,
) -> None:
    """
    GIVEN "Old Fort" has a fund called "Roof"
    WHEN  Rabbi (owner of Our Flat) renames or closes his grocery fund, his
          home fund or Old Fort's Roof
    THEN  his own answer 400, saying why, and Old Fort's 404
    """
    karim = member_of_old_fort(session)
    roof = Fund(home_id=karim.home_id, kind=FundKind.CUSTOM, name="Roof")
    session.add(roof)
    session.flush()
    chosen = {"grocery": funds.grocery, "home": funds.home}.get(which, roof)
    log_in_member(client, redis_client, clock, flat.rabbi)

    path = f"/api/v1/funds/{chosen.id}"
    response = (
        client.put(path, json={"name": "Ours"})
        if change == "renamed"
        else client.post(f"{path}/close")
    )

    message = {
        400: "The grocery fund and the home fund can't be renamed or closed.",
        404: "Fund not found.",
    }[status]
    assert (response.status_code, response.json()["message"]) == (status, message)


def test_a_closed_fund_leaves_the_funds(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN "New sofa", which has ৳0
    WHEN  Hijam (manager) sends POST /api/v1/funds/{id}/close
    THEN  it answers 200 "Fund closed" with the fund, and GET /funds has only
          the grocery fund and the home fund
    """
    sofa = a_new_fund(session, flat)
    log_in_member(client, redis_client, clock, flat.hijam)

    response = client.post(f"/api/v1/funds/{sofa.id}/close")

    body = response.json()
    assert (response.status_code, body["message"]) == (200, "Fund closed")
    assert body["data"]["id"] == str(sofa.id)
    left = client.get("/api/v1/funds").json()["data"]
    assert [each["kind"] for each in left] == ["grocery", "home"]


# Money from any fund (Phase 5, group 23).


def test_money_given_from_a_new_fund_pays_a_bill(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of New sofa and owes the cook ৳700; he
          gives Maruf (member) ৳500 of it for curtains
    WHEN  Maruf confirms it and pays the cook's ৳700 with it and his pocket,
          and Rabbi confirms that
    THEN  the bill is paid, ৳500 from New sofa and ৳200 from Maruf's pocket;
          New sofa has ৳1,500, none of it with Maruf
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    made = client.post(
        "/api/v1/entries/fund-in", json=new_fund_body(session, flat.rabbi, flat.rabbi)
    )
    sofa_id = made.json()["data"]["fund"]["id"]
    cook = a_bill_category(client)
    added = client.post("/api/v1/bills", json=bill_body(cook, amount="700.00"))
    bill_id = added.json()["data"]["id"]
    given = client.post(
        "/api/v1/entries/give",
        json=give_body(funds, flat.maruf, fund_id=sofa_id, note="Curtains"),
    )
    assert given.status_code == 201, given.text
    log_in_member(client, redis_client, clock, flat.maruf)
    assert confirm(client, given.json()["data"]["id"]).status_code == 200

    paid = client.post(
        "/api/v1/entries/bills",
        json=bill_paid_body(
            flat.maruf,
            session,
            bill_id=bill_id,
            amount="700.00",
            paid_from="given",
            fund_id=sofa_id,
            with_pocket=True,
        ),
    )
    assert paid.status_code == 201, paid.text
    log_in_member(client, redis_client, clock, flat.rabbi)
    confirmed = confirm(client, paid.json()["data"]["id"])

    entry = confirmed.json()["data"]
    assert (entry["status"], entry["shared_part"], entry["pocket_part"]) == (
        "confirmed",
        "500.00",
        "200.00",
    )
    assert (entry["shared_from"], entry["fund"]["name"]) == ("given", "New sofa")
    bill = client.get(f"/api/v1/bills/{bill_id}").json()["data"]
    assert (bill["status"], bill["left"]) == ("paid", "0.00")
    [sofa] = [
        f for f in client.get("/api/v1/funds").json()["data"] if f["id"] == sofa_id
    ]
    assert (sofa["total"], sofa["with_shoppers"]) == ("1500.00", [])


@pytest.mark.parametrize("paid_from", ["held", "given", "pocket"])
def test_a_funds_money_names_its_fund_and_the_pocket_none_or_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    paid_from: str,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund
    WHEN  he records groceries paid from cash held or money given with no
          fund, or from his pocket with the grocery fund
    THEN  it answers 422, and nothing is saved
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    log_in_member(client, redis_client, clock, flat.rabbi)
    named = {"fund_id": str(funds.grocery.id)} if paid_from == "pocket" else {}
    body = groceries_body(flat.rabbi, session, paid_from=paid_from, **named)

    response = client.post("/api/v1/entries/groceries", json=body)

    assert response.status_code == 422, response.text
    assert session.get(Entry, uuid.UUID(body["id"])) is None


@pytest.mark.parametrize("path", ["give", "groceries", "bills"])
def test_another_homes_fund_gives_and_pays_nothing_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    path: str,
) -> None:
    """
    GIVEN "Old Fort" has its own funds
    WHEN  Rabbi (owner of "Our Flat") gives money, or pays groceries or a
          bill, from Old Fort's grocery fund
    THEN  it answers 404 "Fund not found.", and nothing is saved
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    theirs = ledger.fund_by_kind(session, karim.home_id, FundKind.GROCERY)
    paid = {"paid_from": "held", "fund_id": str(theirs.id)}
    internet = a_category(session, flat.home_id, "Internet", BillClass.PREPAID)
    body = {
        "give": give_body(funds, flat.maruf, fund_id=str(theirs.id)),
        "groceries": groceries_body(flat.rabbi, session, **paid),
        "bills": bill_paid_body(
            flat.rabbi, session, bill_category_id=str(internet.id), **paid
        ),
    }[path]
    log_in_member(client, redis_client, clock, flat.rabbi)

    response = client.post(f"/api/v1/entries/{path}", json=body)

    assert (response.status_code, response.json()["message"]) == (
        404,
        "Fund not found.",
    )
    assert session.exec(select(Entry)).all() == []


def test_who_can_pay_names_the_open_funds_only(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN the home made New sofa, and Trip, which is closed
    WHEN  Maruf (member) sends GET /api/v1/entries/spendable
    THEN  it answers the grocery fund, the home fund and New sofa by name, and
          every current member with no money
    """
    sofa, trip = a_new_fund(session, flat), a_new_fund(session, flat, "Trip")
    ledger.close_fund(session, flat.rabbi, trip.id, clock())
    log_in_member(client, redis_client, clock, flat.maruf)

    response = client.get("/api/v1/entries/spendable")

    assert response.status_code == 200, response.text
    assert response.json()["data"] == {
        "funds": [
            {"id": str(funds.grocery.id), "kind": "grocery", "name": "Grocery fund"},
            {"id": str(funds.home.id), "kind": "home", "name": "Home fund"},
            {"id": str(sofa.id), "kind": "custom", "name": "New sofa"},
        ],
        "members": [
            {"id": str(each.id), "name": each.name, "cash": []}
            for each in (flat.hijam, flat.maruf, flat.rabbi)
        ],
    }


def test_expenses_filtered_by_both_a_source_and_a_fund_answer_422(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he asks for expenses paid from the pocket and from the grocery fund
    THEN  it answers 422, as none can be both
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    both = {"source": "pocket", "fund": str(funds.grocery.id)}

    response = client.get("/api/v1/entries", params=both)

    assert response.status_code == 422, response.text


# An expense paid by several people (Phase 5, B157 to B171).


def test_groceries_paid_by_two_people_are_one_expense(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
) -> None:
    """
    GIVEN Maruf (member) adds fish for ৳150: ৳100 from his pocket and ৳50
          from Hijam's
    WHEN  Rabbi (owner) confirms it once
    THEN  the month lists one row of ৳150 with both parts, spent ৳150, and
          each of them paid their own part
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    saved = client.post(
        "/api/v1/entries/groceries",
        json=split_body(
            flat.maruf,
            session,
            {"paid_from": "pocket", "amount": "100.00"},
            {
                "member_id": str(flat.hijam.id),
                "paid_from": "pocket",
                "amount": "50.00",
            },
        ),
    )
    assert saved.status_code == 201, saved.text
    log_in_member(client, redis_client, clock, flat.rabbi)

    confirmed = confirm(client, saved.json()["data"]["id"])

    assert confirmed.status_code == 200, confirmed.text
    month = client.get("/api/v1/entries", params={"month": "2026-11-01"}).json()
    [row] = month["data"]["entries"]
    assert (row["status"], row["split"]["amount"]) == ("confirmed", "150.00")
    assert [(p["member"]["name"], p["amount"]) for p in row["split"]["parts"]] == [
        ("Maruf", "100.00"),
        ("Hijam Shusil", "50.00"),
    ]
    assert confirmed.json()["data"]["spent"]["total"] == "150.00"
    for member, own in ((flat.maruf, "100.00"), (flat.hijam, "50.00")):
        log_in_member(client, redis_client, clock, member)
        home = client.get("/api/v1/home/summary").json()["data"]
        assert home["i_paid"]["pocket"] == own


def split_body(
    buyer: Membership, session: Session, *parts: dict[str, Any], **changes: Any
) -> dict[str, Any]:
    """Fish for ৳150 bought today, paid in these parts, as the form sends it."""
    body = groceries_body(buyer, session, amount="150.00", items="Fish") | changes
    del body["paid_from"]
    return body | {"parts": list(parts)}


MINE = {"paid_from": "pocket", "amount": "100.00"}
HIJAMS = {"member_id": "hijam", "paid_from": "pocket", "amount": "50.00"}


def named(flat: Flat, parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The parts, with Hijam's id in place of his name."""
    hijam = {"member_id": str(flat.hijam.id)}
    return [part | (hijam if "member_id" in part else {}) for part in parts]


@pytest.mark.parametrize(
    ("path", "parts", "changes"),
    [
        ("groceries", [MINE], {"amount": "100.00"}),
        ("groceries", [MINE, HIJAMS], {"amount": "160.00"}),
        ("groceries", [MINE, HIJAMS], {"amount": "140.00"}),
        ("groceries", [MINE, MINE, HIJAMS], {"amount": "250.00"}),
        ("groceries", [MINE | {"amount": "10.00"}] * 11, {"amount": "110.00"}),
        ("groceries", [MINE, HIJAMS | {"amount": "0"}], {"amount": "100.00"}),
        ("groceries", [MINE, HIJAMS], {"paid_from": "pocket"}),
        ("groceries", None, {}),
        ("bills", [MINE, HIJAMS], {"amount": "160.00"}),
        ("bill not paid", [MINE, HIJAMS], {}),
    ],
    ids=[
        "one part",
        "under the total",
        "over the total",
        "one source twice",
        "11 parts",
        "a part of ৳0",
        "one payer and parts",
        "neither",
        "a bill's under the total",
        "a bill not paid yet",
    ],
)
def test_parts_that_dont_say_who_paid_it_all_answer_422_and_save_nothing(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    path: str,
    parts: list[dict[str, Any]] | None,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Rabbi (owner) is logged in
    WHEN  he sends an expense whose parts are too few, too many, of another sum,
          of ৳0, twice from one place, sent with one payer too, or not at all;
          or parts of a bill nobody paid yet
    THEN  it answers 422, and nothing is saved
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    sent = {} if parts is None else {"parts": named(flat, parts)}
    category = a_category(session, flat.home_id)
    if path == "bill not paid":
        body, path = bill_body(str(category.id)), "/api/v1/bills"
    else:
        body = split_body(flat.rabbi, session)
        del body["parts"]
        if path == "bills":
            del body["items"]
            body["bill_category_id"] = str(category.id)
        path = f"/api/v1/entries/{path}"

    response = client.post(path, json=body | sent | changes)

    assert response.status_code == 422, response.text
    assert session.exec(select(Entry)).all() == []
    assert session.exec(select(Bill)).all() == []


@pytest.mark.parametrize("sent_as", ["new", "an edit"])
def test_a_member_cant_add_a_bill_with_no_part_of_their_own(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    sent_as: str,
) -> None:
    """
    GIVEN Maruf (member) is logged in
    WHEN  he adds a bill paid by Rabbi and Hijam, or edits his own into one
    THEN  it answers 403, and nothing changes
    """
    category = a_category(session, flat.home_id)
    log_in_member(client, redis_client, clock, flat.maruf)
    theirs = [
        {"member_id": str(payer.id), "paid_from": "pocket", "amount": "1250.00"}
        for payer in (flat.rabbi, flat.hijam)
    ]
    body = bill_paid_body(flat.maruf, session, bill_category_id=str(category.id))
    one_payer = body.pop("paid_from")
    if sent_as == "new":
        response = client.post("/api/v1/entries/bills", json=body | {"parts": theirs})
    else:
        saved = client.post(
            "/api/v1/entries/bills", json=body | {"paid_from": one_payer}
        )
        assert saved.status_code == 201, saved.text
        response = client.put(
            f"/api/v1/entries/{body['id']}",
            json={
                "kind": "bill",
                "occurred_on": body["occurred_on"],
                "amount": body["amount"],
                "receipt_id": body["receipt_id"],
                "parts": theirs,
            },
        )

    assert response.status_code == 403, response.text
    payers = session.exec(select(Entry.member_id)).all()
    assert payers == ([] if sent_as == "new" else [flat.maruf.id])


@pytest.mark.parametrize("paid_from", ["pocket", "held"])
def test_a_member_cant_leave_a_bill_in_parts_to_its_first_payer(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    paid_from: str,
) -> None:
    """
    GIVEN Hijam holds ৳2,500 of the home fund, and Maruf (member) added a bill of
          that paid half by Hijam, named first, and half by him
    WHEN  he edits it naming no parts, so all of it is Hijam's: from Hijam's pocket
          or the fund cash Hijam holds
    THEN  it answers 403, and both parts are as they were
    """
    log_in_member(client, redis_client, clock, flat.hijam)
    held = client.post(
        "/api/v1/entries/fund-in",
        json=fund_in_body(
            flat.hijam,
            session,
            funds,
            flat.hijam,
            fund_id=str(funds.home.id),
            amount="2500.00",
            paid_for="rent",
            method="cash",
        ),
    )
    assert held.status_code == 201, held.text
    category = a_category(session, flat.home_id)
    log_in_member(client, redis_client, clock, flat.maruf)
    body = bill_paid_body(flat.maruf, session, bill_category_id=str(category.id))
    del body["paid_from"]
    halves = [
        {"member_id": str(payer.id), "paid_from": "pocket", "amount": "1250.00"}
        for payer in (flat.hijam, flat.maruf)
    ]
    saved = client.post("/api/v1/entries/bills", json=body | {"parts": halves})
    assert saved.status_code == 201, saved.text

    response = client.put(
        f"/api/v1/entries/{body['id']}",
        json={
            "kind": "bill",
            "occurred_on": body["occurred_on"],
            "amount": body["amount"],
            "receipt_id": body["receipt_id"],
            "paid_from": paid_from,
            "fund_id": str(funds.home.id) if paid_from == "held" else None,
        },
    )

    assert response.status_code == 403, response.text
    parts = session.exec(select(Entry).where(Entry.kind == "bill")).all()
    assert sorted((part.member_id, part.pocket_part) for part in parts) == sorted(
        (payer.id, Decimal("1250.00")) for payer in (flat.hijam, flat.maruf)
    )


@pytest.mark.parametrize("theirs", ["member", "fund"])
def test_a_part_of_another_homes_member_or_fund_is_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    funds: Funds,
    theirs: str,
) -> None:
    """
    GIVEN Karim lives in Old Fort, which has funds of its own
    WHEN  Rabbi (owner of Our Flat) adds fish with a part of Karim's pocket, or
          of Old Fort's grocery fund
    THEN  it answers 404, and nothing is saved
    """
    karim = member_of_old_fort(session)
    ledger.add_starting_funds(session, session.get_one(Home, karim.home_id))
    session.flush()
    fund = ledger.fund_by_kind(session, karim.home_id, FundKind.GROCERY)
    log_in_member(client, redis_client, clock, flat.rabbi)
    other = (
        {"member_id": str(karim.id), "paid_from": "pocket"}
        if theirs == "member"
        else {"paid_from": "held", "fund_id": str(fund.id)}
    )
    hijams = named(flat, [HIJAMS | {"amount": "40.00"}])[0]
    body = split_body(flat.rabbi, session, MINE, hijams, other | {"amount": "10.00"})

    response = client.post("/api/v1/entries/groceries", json=body)

    assert response.status_code == 404, response.text
    assert session.exec(select(Entry)).all() == []


def test_an_expense_in_parts_waits_once_in_needs_you(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
) -> None:
    """
    GIVEN Maruf's fish, paid by him and Hijam, waits
    WHEN  Rabbi (owner) sends GET /api/v1/entries/waiting
    THEN  it is there once, with both parts
    """
    log_in_member(client, redis_client, clock, flat.maruf)
    body = split_body(flat.maruf, session, *named(flat, [MINE, HIJAMS]))
    assert client.post("/api/v1/entries/groceries", json=body).status_code == 201
    log_in_member(client, redis_client, clock, flat.rabbi)

    [waiting] = client.get("/api/v1/entries/waiting").json()["data"]

    assert (waiting["id"], len(waiting["split"]["parts"])) == (body["id"], 2)


@pytest.mark.parametrize(
    "changes",
    [
        {"reason": None},
        {"amount": None},
        {"lines": [{"name": "Fish", "price": "60"}], "amount": None},
        {"paid_to_contact_id": None},
    ],
    ids=["no reason", "no amount", "items", "a Paid to"],
)
def test_a_parts_correction_that_isnt_the_parts_own_is_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    flat: Flat,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Rabbi's (owner) confirmed fish in two parts
    WHEN  he corrects his part with no reason or amount, or with items or a
          Paid to, which are the whole expense's
    THEN  it answers 422, and nothing is saved
    """
    log_in_member(client, redis_client, clock, flat.rabbi)
    body = split_body(flat.rabbi, session, *named(flat, [MINE, HIJAMS]))
    assert client.post("/api/v1/entries/groceries", json=body).status_code == 201
    correction = {
        "kind": "part",
        "id": str(uuid.uuid7()),
        "amount": "110.00",
        "paid_from": "pocket",
        "receipt_id": body["receipt_id"],
        "reason": "Typed it wrong",
    }

    response = client.post(
        f"/api/v1/entries/{body['id']}/corrections", json=correction | changes
    )

    assert response.status_code == 422, response.text
    assert len(session.exec(select(Entry)).all()) == 2
