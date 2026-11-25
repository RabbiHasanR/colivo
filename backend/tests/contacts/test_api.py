import pytest
from fastapi.testclient import TestClient
from redis import Redis

from tests.accounts.test_api import log_in_with, maruf_body, sign_up_owner
from tests.conftest import FakeNotifier, MovableClock

HIJAM_PHONE = "01912 345678"
HIJAM_E164 = "+8801912345678"


def rahima(**changes: object) -> dict[str, object]:
    """Rahima Begum, the cook since 1 Oct 2026, with a phone and an email."""
    return {
        "kind": "cook",
        "name": "Rahima Begum",
        "started_on": "2026-10-01",
        "note": "Comes 11 am and 7 pm, off on Friday",
        "methods": [
            {"kind": "phone", "value": "01911-223344", "label": "Mobile"},
            {"kind": "email", "value": "Rahima@Example.com"},
        ],
    } | changes


@pytest.mark.xfail(
    strict=True,
    reason="acceptance: a manager adds the cook; a member sees only name and phone",
)
def test_manager_adds_a_cook_and_a_member_sees_only_name_and_phone(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", with Hijam as a manager and Maruf as a member
    WHEN  Hijam adds Rahima Begum, the cook, with a phone, an email and a
          note; then Maruf reads the home's contacts
    THEN  Maruf sees Rahima's name, kind and phone (01911-223344), and not
          her email or note
    """
    sign_up_owner(client, redis_client, clock)
    client.post(
        "/api/v1/members",
        json=maruf_body(name="Hijam Shusil", contact=HIJAM_PHONE, role="manager"),
    )
    client.post("/api/v1/members", json=maruf_body())
    log_in_with(client, notifier, HIJAM_PHONE, HIJAM_E164)

    added = client.post("/api/v1/contacts", json=rahima())
    log_in_with(client, notifier, "01812 345678", "+8801812345678")
    seen = client.get("/api/v1/contacts")

    assert added.status_code == 201
    assert seen.status_code == 200
    [cook] = seen.json()["data"]
    assert (cook["name"], cook["kind"]) == ("Rahima Begum", "cook")
    assert [(phone["shown"], phone["label"]) for phone in cook["phones"]] == [
        ("01911-223344", "Mobile")
    ]
    assert not {"emails", "methods", "note", "account_ref"} & set(cook)


def test_set_landlord_answers_200_with_the_landlord(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  PUT /api/v1/home/landlord saves Nurul Hossain with his phone, and
          then a blank name
    THEN  the first answers 200 with the landlord, his phone shown as
          01711-234567; the second 422
    """
    sign_up_owner(client, redis_client, clock)

    saved = client.put(
        "/api/v1/home/landlord",
        json={
            "name": "Nurul Hossain",
            "methods": [{"kind": "phone", "value": "01711234567", "label": "Mobile"}],
        },
    )
    blank = client.put("/api/v1/home/landlord", json={"name": " ", "methods": []})

    assert saved.status_code == 200
    landlord = saved.json()["data"]
    assert (landlord["kind"], landlord["name"]) == ("landlord", "Nurul Hossain")
    assert [(each["value"], each["shown"]) for each in landlord["methods"]] == [
        ("+8801711234567", "01711-234567")
    ]
    assert blank.status_code == 422


def test_add_contact_answers_201_with_its_phones_shown(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/contacts adds Rahima Begum, the cook
    THEN  it answers 201 with her, her phone stored in E.164 and shown as
          01911-223344, her email in lower case
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post("/api/v1/contacts", json=rahima())

    assert response.status_code == 201
    cook = response.json()["data"]
    assert (cook["kind"], cook["name"], cook["started_on"], cook["ended_on"]) == (
        "cook",
        "Rahima Begum",
        "2026-10-01",
        None,
    )
    assert [(each["value"], each["shown"]) for each in cook["methods"]] == [
        ("+8801911223344", "01911-223344"),
        ("rahima@example.com", "rahima@example.com"),
    ]


def test_add_contact_answers_422_for_two_primary_phones(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/contacts has two phones both marked primary
    THEN  it answers 422, and no contact is added
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post(
        "/api/v1/contacts",
        json=rahima(
            methods=[
                {"kind": "phone", "value": "01711-234567", "is_primary": True},
                {"kind": "phone", "value": "01811-765432", "is_primary": True},
            ]
        ),
    )

    assert response.status_code == 422
    assert client.get("/api/v1/contacts").json().get("data") in (None, [])


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"methods": [{"kind": "phone", "value": "12"}]}, id="not a phone"),
        pytest.param(
            {"methods": [{"kind": "email", "value": "rahima at home"}]},
            id="not an email",
        ),
        pytest.param({"name": "  "}, id="blank name"),
        pytest.param({"kind": "plumber"}, id="unknown kind"),
    ],
)
def test_add_contact_answers_422_for_a_bad_phone_email_name_or_kind(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, object],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/contacts has a phone or an email that isn't one, a blank
          name or an unknown kind
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post("/api/v1/contacts", json=rahima(**changes))

    assert response.status_code == 422


def add_rahima(client: TestClient) -> str:
    """Add Rahima Begum, the cook, as the logged-in owner; return her id."""
    return client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]


def test_update_contact_answers_200_with_the_contact(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, and Rahima Begum, the cook
    WHEN  PATCH /api/v1/contacts/{id} changes her note, then sends an email
          that isn't one
    THEN  the first answers 200 with the new note; the second 422
    """
    sign_up_owner(client, redis_client, clock)
    contact_id = add_rahima(client)

    changed = client.patch(
        f"/api/v1/contacts/{contact_id}", json={"note": "Comes at 10 am"}
    )
    refused = client.patch(
        f"/api/v1/contacts/{contact_id}",
        json={"methods": [{"kind": "email", "value": "nope"}]},
    )

    assert changed.status_code == 200
    assert changed.json()["data"]["note"] == "Comes at 10 am"
    assert refused.status_code == 422


def test_end_contact_answers_200_and_needs_a_date(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, and Rahima Begum, the cook
    WHEN  POST /api/v1/contacts/{id}/end has no date, and then 20 Nov 2026
    THEN  the first answers 422; the second 200 with her end date
    """
    sign_up_owner(client, redis_client, clock)
    contact_id = add_rahima(client)

    no_date = client.post(f"/api/v1/contacts/{contact_id}/end", json={})
    ended = client.post(
        f"/api/v1/contacts/{contact_id}/end", json={"ended_on": "2026-11-20"}
    )

    assert no_date.status_code == 422
    assert ended.status_code == 200
    assert ended.json()["data"]["ended_on"] == "2026-11-20"
