import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session

from app.modules.accounts.models import Role
from app.modules.bills.models import BillCategory, BillClass
from tests.accounts.test_api import (
    log_in_as_new,
    log_in_with,
    maruf_body,
    member_of_old_fort,
    sign_up_owner,
)
from tests.conftest import FakeNotifier, MovableClock
from tests.contacts.test_api import HIJAM_E164, HIJAM_PHONE, rahima


def cook_bill(**changes: object) -> dict[str, object]:
    """The Cook bill: postpaid, ৳2,500 estimated every month."""
    return {
        "name": "Cook",
        "bill_class": "postpaid",
        "default_estimate": "2500",
    } | changes


def test_manager_adds_a_bill_with_an_estimate_paid_to_the_cook(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", with Hijam as a manager and Rahima Begum, the cook
    WHEN  Hijam adds the Cook bill: postpaid, ৳2,500 every month, paid to Rahima
    THEN  Bills & categories lists Cook (split equally, ৳2,500, paid to Rahima
          Begum at 01911-223344) beside Household and Landlord rent
    """
    sign_up_owner(client, redis_client, clock)
    client.post(
        "/api/v1/members",
        json=maruf_body(name="Hijam Shusil", contact=HIJAM_PHONE, role="manager"),
    )
    log_in_with(client, notifier, HIJAM_PHONE, HIJAM_E164)
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]

    added = client.post(
        "/api/v1/bill-categories", json=cook_bill(paid_to_contact_id=cook_id)
    )
    bills = client.get("/api/v1/bill-categories").json()["data"]

    assert added.status_code == 201
    assert [bill["name"] for bill in bills] == ["Cook", "Household", "Landlord rent"]
    [cook] = [bill for bill in bills if bill["name"] == "Cook"]
    assert (cook["bill_class"], cook["split"], cook["default_estimate"]) == (
        "postpaid",
        "equal",
        "2500.00",
    )
    assert (cook["paid_to"]["name"], cook["paid_to"]["phone"]) == (
        "Rahima Begum",
        "01911-223344",
    )


def test_list_bills_shows_split_estimate_and_paid_to(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" added Rahima Begum and the Cook bill, paid
          to her at ৳2,500 every month
    WHEN  GET /api/v1/bill-categories is read
    THEN  bills come A to Z: Cook (equal, ৳2,500, Rahima Begum at
          01911-223344, removable), Household (equal, actual only) and
          Landlord rent (by room, not removable); the last two say which
          starting bill they are
    """
    sign_up_owner(client, redis_client, clock)
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]
    client.post("/api/v1/bill-categories", json=cook_bill(paid_to_contact_id=cook_id))

    response = client.get("/api/v1/bill-categories")

    assert response.status_code == 200
    bills = {bill["name"]: bill for bill in response.json()["data"]}
    assert list(bills) == ["Cook", "Household", "Landlord rent"]
    assert [
        (bill["split"], bill["default_estimate"], bill["removable"])
        for bill in bills.values()
    ] == [("equal", "2500.00", True), ("equal", None, False), ("by_room", None, False)]
    assert [bill["starting"] for bill in bills.values()] == [
        None,
        "household",
        "landlord_rent",
    ]
    assert bills["Cook"]["paid_to"] == {
        "id": cook_id,
        "name": "Rahima Begum",
        "kind": "cook",
        "phone": "01911-223344",
        "left": False,
    }


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"default_estimate": "-1"}, id="negative estimate"),
        pytest.param({"name": "  "}, id="blank name"),
        pytest.param({"bill_class": "utility"}, id="unknown group"),
    ],
)
def test_add_bill_answers_422_for_a_bad_estimate_name_or_group(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, object],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/bill-categories has a negative estimate, a blank name or
          an unknown group
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post("/api/v1/bill-categories", json=cook_bill(**changes))

    assert response.status_code == 422


def test_update_and_remove_bill_answer_200(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" added the Cook bill
    WHEN  PATCH /api/v1/bill-categories/{id} sets its estimate to ৳2,800, then
          sends a negative one; and DELETE removes it
    THEN  the PATCH answers 200 with ৳2,800, the negative one 422, the DELETE
          200, and Cook is no longer listed
    """
    sign_up_owner(client, redis_client, clock)
    bill_id = client.post("/api/v1/bill-categories", json=cook_bill()).json()["data"][
        "id"
    ]

    changed = client.patch(
        f"/api/v1/bill-categories/{bill_id}", json={"default_estimate": "2800"}
    )
    refused = client.patch(
        f"/api/v1/bill-categories/{bill_id}", json={"default_estimate": "-5"}
    )
    removed = client.delete(f"/api/v1/bill-categories/{bill_id}")

    assert (changed.status_code, changed.json()["data"]["default_estimate"]) == (
        200,
        "2800.00",
    )
    assert (refused.status_code, removed.status_code) == (422, 200)
    names = [
        bill["name"] for bill in client.get("/api/v1/bill-categories").json()["data"]
    ]
    assert "Cook" not in names


def test_contacts_list_the_bills_paid_to_them(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat": Rahima Begum and the landlord Nurul;
          Landlord rent is paid to Nurul, and Cook to Rahima
    WHEN  GET /api/v1/contacts is read
    THEN  Nurul's bills are ["Landlord rent"] and Rahima's ["Cook"]
    """
    sign_up_owner(client, redis_client, clock)
    client.put("/api/v1/home/landlord", json={"name": "Nurul Hossain", "methods": []})
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]
    client.post("/api/v1/bill-categories", json=cook_bill(paid_to_contact_id=cook_id))

    contacts = client.get("/api/v1/contacts").json()["data"]

    assert {contact["name"]: contact["bills"] for contact in contacts} == {
        "Nurul Hossain": ["Landlord rent"],
        "Rahima Begum": ["Cook"],
    }


@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("POST", "/api/v1/bill-categories", id="add"),
        pytest.param("PATCH", "/api/v1/bill-categories/{id}", id="change"),
        pytest.param("DELETE", "/api/v1/bill-categories/{id}", id="remove"),
    ],
)
def test_bills_answer_403_for_a_member(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    path: str,
) -> None:
    """
    GIVEN "Our Flat" with the Cook bill, and Hijam logged in as a member
    WHEN  Hijam adds, changes or removes bills
    THEN  each answers 403
    """
    sign_up_owner(client, redis_client, clock)
    bill_id = client.post("/api/v1/bill-categories", json=cook_bill()).json()["data"][
        "id"
    ]
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.request(method, path.format(id=bill_id), json=cook_bill())

    assert response.status_code == 403


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_another_homes_bill_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in; "Old Fort" has a Gas bill
    WHEN  the owner changes or removes Old Fort's bill
    THEN  it answers 404, and the bill is unchanged
    """
    sign_up_owner(client, redis_client, clock)
    karim = member_of_old_fort(session)
    their_bill = BillCategory(
        home_id=karim.home_id, name="Gas", bill_class=BillClass.PREPAID
    )
    session.add(their_bill)
    session.flush()

    response = client.request(
        method, f"/api/v1/bill-categories/{their_bill.id}", json={"name": "Taken"}
    )

    assert response.status_code == 404
    session.refresh(their_bill)
    assert (their_bill.name, their_bill.archived_at) == ("Gas", None)
