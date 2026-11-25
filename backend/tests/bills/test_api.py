import pytest
from fastapi.testclient import TestClient
from redis import Redis

from tests.accounts.test_api import log_in_with, maruf_body, sign_up_owner
from tests.conftest import FakeNotifier, MovableClock
from tests.contacts.test_api import HIJAM_E164, HIJAM_PHONE, rahima


def cook_bill(**changes: object) -> dict[str, object]:
    """The Cook bill: postpaid, ৳2,500 estimated every month."""
    return {
        "name": "Cook",
        "bill_class": "postpaid",
        "default_estimate": "2500",
    } | changes


@pytest.mark.xfail(
    strict=True,
    reason="acceptance: a manager adds a bill with an estimate paid to the cook",
)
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
