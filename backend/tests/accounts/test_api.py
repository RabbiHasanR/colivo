import re
import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session, col, func, select

from app.core.config import settings
from app.core.notifier import Channel
from app.modules.accounts import codes, sessions
from app.modules.accounts.constants import HOME_HEADER, SESSION_COOKIE
from app.modules.accounts.contact import Contact
from app.modules.accounts.models import (
    Membership,
    MembershipPeriod,
    MembershipStatus,
    Person,
    Role,
)
from app.modules.homes import service as homes_service
from app.modules.ledger.models import Fund
from tests.conftest import PNG, FakeNotifier, MovableClock, upload

PHONE = "01712 345678"
PHONE_E164 = "+8801712345678"


def test_owner_signs_up_and_home_is_created(
    client: TestClient, notifier: FakeNotifier
) -> None:
    """
    GIVEN nobody uses the phone 01712 345678
    WHEN  its owner asks for a code and signs up with it, creating "Our Flat"
    THEN  they are logged in as the owner of Our Flat, which has a Home ID
          and a setup checklist with "Home created" done
    """
    client.post("/api/v1/auth/codes", json={"contact": PHONE})
    code = notifier.last_code_to(PHONE_E164)

    sign_up = client.post(
        "/api/v1/auth/sign-up",
        json={
            "contact": PHONE,
            "code": code,
            "name": "Rabbi Hasan",
            "home_name": "Our Flat",
            "address": "Mirpur",
            "first_month": "2026-11-01",
            "lives_here": True,
        },
    )
    me = client.get("/api/v1/me").json()["data"]
    setup = client.get("/api/v1/home/setup").json()["data"]

    assert sign_up.status_code == 201
    assert me["person"]["phone"] == PHONE_E164
    assert me["membership"]["name"] == "Rabbi Hasan"
    assert me["membership"]["role"] == "owner"
    assert me["home"]["name"] == "Our Flat"
    assert re.fullmatch(r"OF-\d{4}", me["home"]["code"])
    assert {"key": "home_created", "done": True} in setup["steps"]


def test_sign_up_gives_the_new_home_a_grocery_fund_and_a_home_fund(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN nobody uses the phone 01712 345678
    WHEN  Rabbi signs up "Our Flat"
    THEN  Our Flat has one grocery fund and one home fund
    """
    sign_up_owner(client, redis_client, clock)

    home_id = client.get("/api/v1/me").json()["data"]["home"]["id"]
    kinds = session.exec(select(Fund.kind).where(Fund.home_id == uuid.UUID(home_id)))
    assert sorted(kinds) == ["grocery", "home"]


def sign_up_body(code: str, **changes: Any) -> dict[str, Any]:
    """The sign-up request for "Our Flat" by 01712 345678, with any field changed."""
    return {
        "contact": PHONE_E164,
        "code": code,
        "name": "Rabbi Hasan",
        "home_name": "Our Flat",
        "address": "Mirpur",
        "first_month": "2026-11-01",
        "lives_here": True,
    } | changes


def code_for_phone(redis_client: Redis, clock: MovableClock) -> str:
    """Issue a code for 01712 345678 straight from the code store."""
    contact = Contact(channel=Channel.SMS, value=PHONE_E164)
    return codes.issue_code(redis_client, contact, clock())


def test_sign_up_answers_201_with_the_new_home_and_a_session_cookie(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN a valid code for 01712 345678
    WHEN  POST /api/v1/auth/sign-up creates "Our Flat"
    THEN  it answers 201 with the owner and the home, and sets the session cookie
    """
    code = code_for_phone(redis_client, clock)

    response = client.post("/api/v1/auth/sign-up", json=sign_up_body(code))

    assert response.status_code == 201
    data = response.json()["data"]
    assert data["membership"]["role"] == "owner"
    assert data["home"]["name"] == "Our Flat"
    assert SESSION_COOKIE in response.cookies


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"name": None}, id="no name"),
        pytest.param({"name": "   "}, id="blank name"),
        pytest.param({"home_name": "x" * 81}, id="home name over 80"),
        pytest.param({"address": "x" * 201}, id="address over 200"),
    ],
)
def test_sign_up_answers_422_for_a_bad_name(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN a valid code
    WHEN  sign-up is sent with a missing, blank or too long name, home name or address
    THEN  it answers 422
    """
    code = code_for_phone(redis_client, clock)

    response = client.post("/api/v1/auth/sign-up", json=sign_up_body(code, **changes))

    assert response.status_code == 422


def test_codes_answer_the_same_for_anyone(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN 01712 345678 owns "Our Flat", and nobody uses 01812 345678
    WHEN  POST /api/v1/auth/codes is called for each
    THEN  both answer 200 with the same body, so the answer tells nobody
          whether a number has an account
    """
    client.post(
        "/api/v1/auth/sign-up", json=sign_up_body(code_for_phone(redis_client, clock))
    )
    # A new code waits a minute after the last one (B11).
    clock.advance(timedelta(minutes=2))

    owner = client.post("/api/v1/auth/codes", json={"contact": PHONE_E164})
    stranger = client.post("/api/v1/auth/codes", json={"contact": "+8801812345678"})

    assert (owner.status_code, stranger.status_code) == (200, 200)
    assert owner.json() == stranger.json()


def test_codes_answer_422_for_something_that_is_not_a_phone_or_email(
    client: TestClient,
) -> None:
    """
    GIVEN the text "hello"
    WHEN  POST /api/v1/auth/codes is called with it
    THEN  it answers 422, naming the contact field
    """
    response = client.post("/api/v1/auth/codes", json={"contact": "hello"})

    assert response.status_code == 422
    assert response.json()["errors"][0].startswith("body.contact: ")


@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("GET", "/api/v1/me", id="me"),
        pytest.param("POST", "/api/v1/auth/log-out", id="log-out"),
        pytest.param("GET", "/api/v1/home/setup", id="setup"),
        pytest.param("GET", "/api/v1/home/summary", id="home summary"),
    ],
)
@pytest.mark.parametrize(
    "cookie",
    [
        pytest.param(None, id="no cookie"),
        pytest.param(f"{SESSION_COOKIE}=not-a-session", id="unknown token"),
    ],
)
def test_endpoints_need_a_log_in(
    client: TestClient, method: str, path: str, cookie: str | None
) -> None:
    """
    GIVEN nobody is logged in, or the cookie holds a token that is no session
    WHEN  an endpoint behind log-in is called
    THEN  it answers 401
    """
    headers = {"Cookie": cookie} if cookie else {}

    response = client.request(method, path, headers=headers)

    assert response.status_code == 401


def test_log_out_ends_the_session_and_clears_the_cookie(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN an owner who just signed up and is logged in
    WHEN  they log out
    THEN  the cookie is cleared, and their old token no longer logs anyone in
    """
    signed_up = client.post(
        "/api/v1/auth/sign-up", json=sign_up_body(code_for_phone(redis_client, clock))
    )
    token = signed_up.cookies[SESSION_COOKIE]

    response = client.post("/api/v1/auth/log-out")

    assert response.status_code == 200
    assert "Max-Age=0" in response.headers["set-cookie"]
    old_token = client.get(
        "/api/v1/me", headers={"Cookie": f"{SESSION_COOKIE}={token}"}
    )
    assert old_token.status_code == 401


def test_me_says_whether_setup_is_done(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat", just signed up
    WHEN  GET /api/v1/me is read
    THEN  its home says setup isn't done yet
    """
    sign_up_owner(client, redis_client, clock)

    me = client.get("/api/v1/me").json()["data"]

    assert me["home"]["setup_done"] is False


def test_me_sends_the_cookie_again_for_30_days(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN an owner who is logged in
    WHEN  the app asks who is logged in (it does on every start)
    THEN  the session cookie comes back with 30 more days, so the browser
          keeps it as long as the server does
    """
    client.post(
        "/api/v1/auth/sign-up", json=sign_up_body(code_for_phone(redis_client, clock))
    )

    response = client.get("/api/v1/me")

    assert f"{SESSION_COOKIE}=" in response.headers["set-cookie"]
    assert "Max-Age=2592000" in response.headers["set-cookie"]


@pytest.mark.parametrize("secure", [True, False], ids=["secure on", "secure off"])
def test_session_cookie_is_httponly_lax_and_secure_when_set(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    monkeypatch: pytest.MonkeyPatch,
    secure: bool,
) -> None:
    """
    GIVEN SESSION_COOKIE_SECURE is on (any real deployment) or off (localhost)
    WHEN  someone signs up and gets the session cookie
    THEN  page scripts can't read it (HttpOnly), other sites can't send it on
          their forms (SameSite=Lax), and it travels over HTTPS only when on
    """
    monkeypatch.setattr(settings, "session_cookie_secure", secure)

    response = client.post(
        "/api/v1/auth/sign-up", json=sign_up_body(code_for_phone(redis_client, clock))
    )

    attributes = {
        part.strip().split("=")[0].lower()
        for part in response.headers["set-cookie"].split(";")
    }
    assert {"httponly", "samesite"} <= attributes
    assert "samesite=lax" in response.headers["set-cookie"].lower()
    assert ("secure" in attributes) == secure


def test_owner_logs_back_in_with_one_time_code(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" signed up and then logged out
    WHEN  two minutes later they ask for a code and log in with it
    THEN  they are logged in again as the owner of Our Flat
    """
    client.post(
        "/api/v1/auth/sign-up", json=sign_up_body(code_for_phone(redis_client, clock))
    )
    client.post("/api/v1/auth/log-out")
    clock.advance(timedelta(minutes=2))

    client.post("/api/v1/auth/codes", json={"contact": PHONE})
    logged_in = client.post(
        "/api/v1/auth/log-in",
        json={"contact": PHONE, "code": notifier.last_code_to(PHONE_E164)},
    )
    me = client.get("/api/v1/me").json()["data"]

    assert logged_in.status_code == 200
    assert (me["membership"]["role"], me["home"]["name"]) == ("owner", "Our Flat")


def test_log_in_answers_422_for_something_that_is_not_a_phone_or_email(
    client: TestClient,
) -> None:
    """
    GIVEN the text "hello"
    WHEN  POST /api/v1/auth/log-in is called with it and a code
    THEN  it answers 422, naming the contact field
    """
    response = client.post(
        "/api/v1/auth/log-in", json={"contact": "hello", "code": "123456"}
    )

    assert response.status_code == 422
    assert response.json()["errors"][0].startswith("body.contact: ")


def test_log_in_with_an_expired_code_answers_400_with_the_reason(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN a code sent to 01712 345678 five minutes ago
    WHEN  POST /api/v1/auth/log-in uses it
    THEN  it answers 400, and the envelope's data says the code expired
    """
    code = code_for_phone(redis_client, clock)
    clock.advance(timedelta(minutes=5))

    response = client.post(
        "/api/v1/auth/log-in", json={"contact": PHONE_E164, "code": code}
    )

    assert response.status_code == 400
    assert response.json() == {
        "success": False,
        "message": "This code expired. Codes work for 5 minutes.",
        "errors": ["This code expired. Codes work for 5 minutes."],
        "data": {"reason": "expired"},
    }


def test_log_in_with_a_wrong_code_answers_400_with_tries_left(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN a code sent to 01712 345678
    WHEN  POST /api/v1/auth/log-in is sent with a different code
    THEN  it answers 400, and the envelope's data says how many tries are left
    """
    code = code_for_phone(redis_client, clock)
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"

    response = client.post(
        "/api/v1/auth/log-in", json={"contact": PHONE_E164, "code": wrong}
    )

    assert response.status_code == 400
    assert response.json()["data"] == {"reason": "wrong", "tries_left": 4}


def test_codes_answer_how_long_a_code_lasts(client: TestClient) -> None:
    """
    GIVEN nobody has asked for a code for 01712 345678 yet
    WHEN  POST /api/v1/auth/codes is called
    THEN  it answers that an SMS was sent and the code lasts 300 seconds;
          nothing about waiting to resend
    """
    response = client.post("/api/v1/auth/codes", json={"contact": PHONE})

    assert response.json()["data"] == {"channel": "sms", "expires_in_seconds": 300}


def test_a_second_code_can_be_sent_at_once_and_replaces_the_first(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> None:
    """
    GIVEN Rabbi, owner of "Our Flat", logged out 10 minutes after signing up
    WHEN  he asks for a code, presses Resend code at once, and logs in first
          with the old code, then with the new one
    THEN  both codes are sent; the old one answers "expired", the new one
          logs him in
    """
    sign_up_owner(client, redis_client, clock)
    client.cookies.clear()
    clock.advance(timedelta(minutes=10))

    first = client.post("/api/v1/auth/codes", json={"contact": PHONE})
    old_code = notifier.last_code_to(PHONE_E164)
    again = client.post("/api/v1/auth/codes", json={"contact": PHONE})
    new_code = notifier.last_code_to(PHONE_E164)
    with_old = client.post(
        "/api/v1/auth/log-in", json={"contact": PHONE, "code": old_code}
    )
    with_new = client.post(
        "/api/v1/auth/log-in", json={"contact": PHONE, "code": new_code}
    )

    assert (first.status_code, again.status_code) == (200, 200)
    assert (with_old.status_code, with_old.json()["data"]) == (
        400,
        {"reason": "expired"},
    )
    assert with_new.status_code == 200


MARUF_PHONE = "01812 345678"
MARUF_E164 = "+8801812345678"


def test_owner_adds_member_who_then_logs_in(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan owns "Our Flat"
    WHEN  he adds Maruf by phone, and Maruf logs in with a one-time code
    THEN  Maruf got a notice, and is logged in as a member of Our Flat added
          by Rabbi Hasan
    """
    client.post(
        "/api/v1/auth/sign-up", json=sign_up_body(code_for_phone(redis_client, clock))
    )

    added = client.post(
        "/api/v1/members",
        json={
            "name": "Maruf",
            "contact": MARUF_PHONE,
            "joined_on": "2026-11-21",
            "role": "member",
        },
    )
    client.post("/api/v1/auth/log-out")
    client.post("/api/v1/auth/codes", json={"contact": MARUF_PHONE})
    client.post(
        "/api/v1/auth/log-in",
        json={"contact": MARUF_PHONE, "code": notifier.last_code_to(MARUF_E164)},
    )
    me = client.get("/api/v1/me").json()["data"]

    assert added.status_code == 201
    assert any(
        message.to == MARUF_E164 and "Our Flat" in message.text
        for message in notifier.sent
    ), "Maruf was told he was added"
    assert (me["membership"]["name"], me["membership"]["role"]) == ("Maruf", "member")
    assert me["home"]["name"] == "Our Flat"
    assert me["membership"]["added_by_name"] == "Rabbi Hasan"


def maruf_body(**changes: Any) -> dict[str, Any]:
    """Adding Maruf (01812 345678) as a member from 21 Nov 2026, with changes."""
    return {
        "name": "Maruf",
        "contact": MARUF_PHONE,
        "joined_on": "2026-11-21",
        "role": "member",
    } | changes


def sign_up_owner(client: TestClient, redis_client: Redis, clock: MovableClock) -> None:
    """Sign Rabbi Hasan up as the owner of "Our Flat"; the client is logged in."""
    client.post(
        "/api/v1/auth/sign-up", json=sign_up_body(code_for_phone(redis_client, clock))
    )


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"name": "  "}, id="blank name"),
        pytest.param({"contact": "hello"}, id="not a phone or email"),
    ],
)
def test_add_member_answers_422_for_a_bad_name_or_contact(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/members is sent with a blank name or a contact that is
          neither a phone nor an email
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post("/api/v1/members", json=maruf_body(**changes))

    assert response.status_code == 422


def owner_home_id(client: TestClient) -> uuid.UUID:
    """The logged-in person's home."""
    return uuid.UUID(client.get("/api/v1/me").json()["data"]["home"]["id"])


def log_in_as_new(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    *,
    role: Role,
    phone: str = "+8801912345678",
) -> None:
    """Put someone with ``role`` in the logged-in person's home, and log in as them.

    Set-up only: members can't be given roles through the API until group 5.
    """
    home_id = owner_home_id(client)
    person = Person(phone=phone)
    session.add(person)
    session.flush()
    session.add(
        Membership(home_id=home_id, person_id=person.id, name="Hijam", role=role)
    )
    session.flush()
    token = sessions.create_session(redis_client, person.id, clock())
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, token)


def members_named(session: Session, name: str) -> int:
    """How many memberships have ``name``."""
    return session.exec(
        select(func.count()).select_from(Membership).where(Membership.name == name)
    ).one()


@pytest.mark.parametrize(
    ("adder", "status", "added"),
    [
        pytest.param(Role.OWNER, 201, 1, id="owner"),
        pytest.param(Role.MANAGER, 403, 0, id="manager"),
    ],
)
def test_only_the_owner_can_add_a_manager(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    adder: Role,
    status: int,
    added: int,
) -> None:
    """
    GIVEN "Our Flat", with its owner and (in one case) a manager logged in
    WHEN  they add Maruf as a manager
    THEN  the owner may (201); a manager may not (403), and nobody is added
    """
    sign_up_owner(client, redis_client, clock)
    if adder == Role.MANAGER:
        log_in_as_new(client, session, redis_client, clock, role=Role.MANAGER)

    response = client.post("/api/v1/members", json=maruf_body(role="manager"))

    assert (response.status_code, members_named(session, "Maruf")) == (status, added)


def test_members_answer_403_for_a_member(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN a member (not the owner or a manager) of "Our Flat" is logged in
    WHEN  they try to add a member
    THEN  it answers 403
    """
    sign_up_owner(client, redis_client, clock)
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.post("/api/v1/members", json=maruf_body())

    assert response.status_code == 403


def test_change_member_answers_422_for_a_blank_name(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf
    WHEN  PATCH /api/v1/members/<Maruf> sends a blank name
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)
    member_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]

    response = client.patch(f"/api/v1/members/{member_id}", json={"name": "  "})

    assert response.status_code == 422


def test_change_me_answers_422_for_a_blank_name(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  PATCH /api/v1/me sends a blank name
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)

    response = client.patch("/api/v1/me", json={"name": "  "})

    assert response.status_code == 422


def member_of_old_fort(session: Session) -> Membership:
    """Karim, a member of another home, "Old Fort"."""
    home = homes_service.create_home(
        session, name="Old Fort", address="Dhanmondi", first_month=date(2026, 1, 1)
    )
    person = Person(phone="+8801612345678")
    session.add(person)
    session.flush()
    karim = Membership(home_id=home.id, person_id=person.id, name="Karim")
    session.add(karim)
    session.flush()
    return karim


@pytest.mark.parametrize("whose", ["another home's", "nobody's"])
def test_changing_another_homes_member_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    whose: str,
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, and Karim is in "Old Fort"
    WHEN  they try to rename Karim, or a member id that doesn't exist
    THEN  it answers 404, and nothing about Old Fort is in the answer
    """
    sign_up_owner(client, redis_client, clock)
    karim = member_of_old_fort(session)
    member_id = karim.id if whose == "another home's" else uuid.uuid7()

    response = client.patch(f"/api/v1/members/{member_id}", json={"name": "Rahim"})

    assert response.status_code == 404
    assert "Karim" not in response.text and "Old Fort" not in response.text
    session.refresh(karim)
    assert karim.name == "Karim"


def test_member_of_another_home_is_added_to_this_home(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Karim is an active member of "Old Fort", and Rabbi owns "Our Flat"
    WHEN  Rabbi adds Karim's phone to Our Flat
    THEN  Karim is a member of Our Flat too, and still active in Old Fort
    """
    sign_up_owner(client, redis_client, clock)
    karim = member_of_old_fort(session)

    response = client.post(
        "/api/v1/members", json=maruf_body(name="Karim", contact="01612 345678")
    )

    assert response.status_code == 201
    names = [m["name"] for m in client.get("/api/v1/members").json()["data"]]
    assert "Karim" in names
    session.refresh(karim)
    assert karim.status == "active"


def test_person_in_two_homes_shows_each_homes_details_only(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Maruf is "Maruf Ahmed", a manager of "Old Fort" since January
    WHEN  the owner of "Our Flat" adds him as "Maruf", a member from 21 Nov,
          and asks for the members list
    THEN  Our Flat lists him as "Maruf", member, joined 21 Nov, and nothing of
          his Old Fort name, role, dates or home
    """
    sign_up_owner(client, redis_client, clock)
    old_fort = homes_service.create_home(
        session, name="Old Fort", address=None, first_month=date(2026, 1, 1)
    )
    person = Person(phone=MARUF_E164)
    session.add(person)
    session.flush()
    in_old_fort = Membership(
        home_id=old_fort.id, person_id=person.id, name="Maruf Ahmed", role=Role.MANAGER
    )
    session.add(in_old_fort)
    session.flush()
    session.add(
        MembershipPeriod(
            home_id=old_fort.id,
            membership_id=in_old_fort.id,
            starts_on=date(2026, 1, 1),
        )
    )
    session.flush()
    client.post("/api/v1/members", json=maruf_body())

    response = client.get("/api/v1/members")

    [maruf] = [m for m in response.json()["data"] if m["phone"] == MARUF_E164]
    assert (maruf["name"], maruf["role"], maruf["joined_on"]) == (
        "Maruf",
        "member",
        "2026-11-21",
    )
    for other in ("Maruf Ahmed", "manager", "Old Fort", "2026-01-01"):
        assert other not in response.text


def test_members_list_shows_only_this_homes_members(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" has its owner and Maruf, and Karim is in "Old Fort"
    WHEN  the owner of Our Flat asks for the members list
    THEN  it lists Maruf and the owner, and nothing of Old Fort
    """
    sign_up_owner(client, redis_client, clock)
    client.post("/api/v1/members", json=maruf_body())
    member_of_old_fort(session)

    response = client.get("/api/v1/members")

    names = [member["name"] for member in response.json()["data"]]
    assert names == ["Maruf", "Rabbi Hasan"]
    assert "Old Fort" not in response.text


def test_owner_deactivates_member_who_can_no_longer_log_in(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan owns "Our Flat" and added Maruf, joining 21 Nov 2026
    WHEN  he deactivates Maruf from today, and Maruf then tries to log in
    THEN  Maruf is inactive, and his log-in, with the right code, answers 404
          "Not added yet"
    """
    sign_up_owner(client, redis_client, clock)
    member_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]

    deactivated = client.post(
        f"/api/v1/members/{member_id}/deactivate", json={"on": "2026-11-21"}
    )
    client.post("/api/v1/auth/log-out")
    client.post("/api/v1/auth/codes", json={"contact": MARUF_PHONE})
    log_in = client.post(
        "/api/v1/auth/log-in",
        json={"contact": MARUF_PHONE, "code": notifier.last_code_to(MARUF_E164)},
    )

    assert deactivated.status_code == 200
    assert deactivated.json()["data"]["status"] == "inactive"
    assert log_in.status_code == 404


def add_maruf(client: TestClient) -> str:
    """The logged-in owner adds Maruf; returns his member id."""
    return client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]


@pytest.mark.parametrize("caller", [Role.MANAGER, Role.MEMBER])
def test_only_the_owner_changes_roles(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    caller: Role,
) -> None:
    """
    GIVEN "Our Flat" with Maruf, and a manager (or member) logged in
    WHEN  they try to make Maruf a manager
    THEN  it answers 403: only the owner gives roles (FR-63)
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    log_in_as_new(client, session, redis_client, clock, role=caller)

    response = client.put(f"/api/v1/members/{member_id}/role", json={"role": "manager"})

    assert response.status_code == 403


@pytest.mark.parametrize("role", ["owner", "boss"])
def test_change_role_answers_422_for_a_role_that_cannot_be_given(
    client: TestClient, redis_client: Redis, clock: MovableClock, role: str
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf
    WHEN  they try to make Maruf "owner", or a role that doesn't exist
    THEN  it answers 422: only member and manager can be given
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)

    response = client.put(f"/api/v1/members/{member_id}/role", json={"role": role})

    assert response.status_code == 422


def test_deactivated_member_is_logged_out_at_once(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Maruf is a member of "Our Flat", logged in on his own phone
    WHEN  the owner deactivates him from today
    THEN  Maruf's next request on that phone answers 401 (FR-80)
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    maruf = session.get_one(Membership, uuid.UUID(member_id))
    # Maruf's phone: its own client, with its own cookies.
    with TestClient(client.app, base_url="https://testserver") as marufs_phone:
        marufs_phone.cookies.set(
            SESSION_COOKIE,
            sessions.create_session(redis_client, maruf.person_id, clock()),
        )
        before = marufs_phone.get("/api/v1/me").json()["data"]
        assert before["membership"]["name"] == "Maruf", "the phone is Maruf's"

        client.post(
            f"/api/v1/members/{member_id}/deactivate", json={"on": "2026-11-21"}
        )

        assert marufs_phone.get("/api/v1/me").status_code == 401


def test_deactivate_answers_422_without_a_date(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf
    WHEN  they deactivate Maruf without saying from when
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)

    response = client.post(f"/api/v1/members/{member_id}/deactivate", json={})

    assert response.status_code == 422


def test_reactivate_answers_422_without_a_date(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf and deactivated him
    WHEN  they reactivate Maruf without saying from when
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    client.post(f"/api/v1/members/{member_id}/deactivate", json={"on": "2026-11-21"})

    response = client.post(f"/api/v1/members/{member_id}/reactivate", json={})

    assert response.status_code == 422


def test_members_list_includes_deactivated_members_with_their_status(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf and deactivated him
    WHEN  they ask for the members list
    THEN  Maruf is in it, as inactive, for the Past tab
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    client.post(f"/api/v1/members/{member_id}/deactivate", json={"on": "2026-11-21"})

    response = client.get("/api/v1/members")

    statuses = {m["name"]: m["status"] for m in response.json()["data"]}
    assert statuses == {"Maruf": "inactive", "Rabbi Hasan": "active"}


@pytest.mark.parametrize(
    ("method", "action", "body"),
    [
        pytest.param("PUT", "role", {"role": "manager"}, id="role"),
        pytest.param("POST", "deactivate", {"on": "2026-11-21"}, id="deactivate"),
        pytest.param("POST", "reactivate", {"on": "2026-12-01"}, id="reactivate"),
    ],
)
def test_status_and_role_changes_answer_404_for_another_homes_member(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    action: str,
    body: dict[str, Any],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, and Karim is in "Old Fort"
    WHEN  they change Karim's role, deactivate him or reactivate him
    THEN  each answers 404, and Karim stays as he was
    """
    sign_up_owner(client, redis_client, clock)
    karim = member_of_old_fort(session)

    response = client.request(method, f"/api/v1/members/{karim.id}/{action}", json=body)

    assert response.status_code == 404
    assert "Karim" not in response.text
    session.refresh(karim)
    assert (karim.role, karim.status) == ("member", "active")


def rabbi_joins_old_fort(session: Session) -> uuid.UUID:
    """Make Rabbi (01712 345678) an active member of "Old Fort"; its id."""
    person = session.exec(select(Person).where(Person.phone == PHONE_E164)).one()
    old_fort = homes_service.create_home(
        session, name="Old Fort", address="Dhanmondi", first_month=date(2026, 1, 1)
    )
    session.add(Membership(home_id=old_fort.id, person_id=person.id, name="Rabbi"))
    session.flush()
    return old_fort.id


def test_person_in_two_homes_chooses_one_after_log_in(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> None:
    """
    GIVEN Rabbi owns "Our Flat" and is a member of "Old Fort"
    WHEN  he logs in, and then opens Old Fort by naming it
    THEN  log-in lists both homes without choosing one, a request naming no
          home is refused with "choose_home", and naming Old Fort opens it
          as a member
    """
    sign_up_owner(client, redis_client, clock)
    old_fort_id = rabbi_joins_old_fort(session)
    client.post("/api/v1/auth/log-out")
    clock.advance(timedelta(minutes=2))
    client.post("/api/v1/auth/codes", json={"contact": PHONE})

    logged_in = client.post(
        "/api/v1/auth/log-in",
        json={"contact": PHONE, "code": notifier.last_code_to(PHONE_E164)},
    ).json()["data"]
    unnamed = client.get("/api/v1/me")
    named = client.get("/api/v1/me", headers={"X-Colivo-Home": str(old_fort_id)})

    assert logged_in["me"] is None
    assert [home["name"] for home in logged_in["homes"]] == ["Old Fort", "Our Flat"]
    assert unnamed.status_code == 409
    assert unnamed.json()["data"] == {"reason": "choose_home"}
    me = named.json()["data"]
    assert (me["home"]["name"], me["membership"]["role"]) == ("Old Fort", "member")


def test_my_homes_lists_active_homes_without_a_header(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat", is a member of "Old Fort", and was a member
          of "Green House" (deactivated)
    WHEN  he asks for his homes, naming none
    THEN  it lists Old Fort and Our Flat with his role, and not Green House
    """
    sign_up_owner(client, redis_client, clock)
    rabbi_joins_old_fort(session)
    person = session.exec(select(Person).where(Person.phone == PHONE_E164)).one()
    green_house = homes_service.create_home(
        session, name="Green House", address=None, first_month=date(2026, 1, 1)
    )
    session.add(
        Membership(
            home_id=green_house.id,
            person_id=person.id,
            name="Rabbi",
            status=MembershipStatus.INACTIVE,
        )
    )
    session.flush()

    response = client.get("/api/v1/me/homes")

    assert response.status_code == 200
    homes = [(home["name"], home["role"]) for home in response.json()["data"]]
    assert homes == [("Old Fort", "member"), ("Our Flat", "owner")]


def test_me_shows_the_chosen_homes_first_log_in_check(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat" (details checked at sign-up) and was just
          added to "Old Fort" (not checked yet)
    WHEN  he asks who he is, naming Old Fort, then Our Flat
    THEN  Old Fort's answer shows its check still to do; Our Flat's is done
    """
    sign_up_owner(client, redis_client, clock)
    our_flat_id = owner_home_id(client)
    old_fort_id = rabbi_joins_old_fort(session)

    in_old_fort = client.get("/api/v1/me", headers={HOME_HEADER: str(old_fort_id)})
    in_our_flat = client.get("/api/v1/me", headers={HOME_HEADER: str(our_flat_id)})

    old_fort, our_flat = in_old_fort.json()["data"], in_our_flat.json()["data"]
    assert (old_fort["home"]["name"], old_fort["membership"]["details_checked"]) == (
        "Old Fort",
        False,
    )
    assert (our_flat["home"]["name"], our_flat["membership"]["details_checked"]) == (
        "Our Flat",
        True,
    )


def test_me_lists_the_persons_other_homes_for_the_switcher(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat" and is a member of "Old Fort"
    WHEN  he asks who he is in Our Flat
    THEN  the answer lists only Old Fort to switch to, and no homes besides
    """
    sign_up_owner(client, redis_client, clock)
    our_flat_id = owner_home_id(client)
    rabbi_joins_old_fort(session)

    response = client.get("/api/v1/me", headers={HOME_HEADER: str(our_flat_id)})

    me = response.json()["data"]
    assert [home["name"] for home in me["other_homes"]] == ["Old Fort"]
    assert set(me) == {"person", "membership", "home", "other_homes"}


def test_adding_a_member_without_naming_a_home_changes_nothing(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat" and is a member of "Old Fort"
    WHEN  he adds Maruf without naming a home
    THEN  it is refused with 409 "choose_home", and Maruf is in no home
    """
    sign_up_owner(client, redis_client, clock)
    rabbi_joins_old_fort(session)

    response = client.post("/api/v1/members", json=maruf_body())

    assert response.status_code == 409
    assert response.json()["data"] == {"reason": "choose_home"}
    assert members_named(session, "Maruf") == 0


def test_log_out_works_without_choosing_a_home(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat" and is a member of "Old Fort"
    WHEN  he logs out without naming a home
    THEN  he is logged out: the next request needs a log-in
    """
    sign_up_owner(client, redis_client, clock)
    rabbi_joins_old_fort(session)

    response = client.post("/api/v1/auth/log-out")

    assert response.status_code == 200
    assert client.get("/api/v1/me/homes").status_code == 401


def test_not_in_home_answer_is_the_same_for_any_home(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat", and Karim's "Old Fort" exists
    WHEN  Rabbi names Old Fort, and then a home id that doesn't exist
    THEN  both answers are the same 403, and neither names Old Fort
    """
    sign_up_owner(client, redis_client, clock)
    old_fort_id = member_of_old_fort(session).home_id

    other = client.get("/api/v1/me", headers={HOME_HEADER: str(old_fort_id)})
    unknown = client.get("/api/v1/me", headers={HOME_HEADER: str(uuid.uuid7())})

    assert (other.status_code, unknown.status_code) == (403, 403)
    assert other.json() == unknown.json()
    assert "Old Fort" not in other.text


def test_my_homes_answers_401_with_no_active_home(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Hijam is logged in, and his only home deactivates him
    WHEN  his open page asks for his homes
    THEN  it answers 401: he is logged out at once
    """
    sign_up_owner(client, redis_client, clock)
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)
    hijam = session.exec(select(Membership).where(Membership.name == "Hijam")).one()
    hijam.status = MembershipStatus.INACTIVE
    session.flush()

    response = client.get("/api/v1/me/homes")

    assert response.status_code == 401


def test_role_follows_the_chosen_home(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat" and is a plain member of "Old Fort"
    WHEN  he asks for the setup checklist in each home
    THEN  Our Flat answers it; Old Fort refuses with 403 for his role there
    """
    sign_up_owner(client, redis_client, clock)
    our_flat_id = owner_home_id(client)
    old_fort_id = rabbi_joins_old_fort(session)

    in_our_flat, in_old_fort = (
        client.get("/api/v1/home/setup", headers={HOME_HEADER: str(home_id)})
        for home_id in (our_flat_id, old_fort_id)
    )

    assert in_our_flat.status_code == 200
    assert in_old_fort.status_code == 403
    assert in_old_fort.json().get("data") is None


def test_home_header_that_is_not_an_id_answers_422(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi owns "Our Flat"
    WHEN  a request names the home "our-flat", which isn't a home id
    THEN  it answers 422, saying which header is wrong
    """
    sign_up_owner(client, redis_client, clock)

    response = client.get("/api/v1/me", headers={HOME_HEADER: "our-flat"})

    assert response.status_code == 422
    assert "x-colivo-home" in response.json()["errors"][0].lower()


MARUF_EMAIL = "maruf@example.com"


def log_in_with(
    client: TestClient, notifier: FakeNotifier, contact: str, to: str
) -> dict[str, Any]:
    """Log out, then log in with ``contact`` and the code sent to ``to``."""
    client.post("/api/v1/auth/log-out")
    client.post("/api/v1/auth/codes", json={"contact": contact})
    return client.post(
        "/api/v1/auth/log-in",
        json={"contact": contact, "code": notifier.last_code_to(to)},
    ).json()


def test_owner_changes_a_members_log_in_without_a_code(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan owns "Our Flat" and added Maruf by phone
    WHEN  he saves a new name, 01912 345678 and an email for Maruf at once
    THEN  it answers 200 with them, no code is sent, and Maruf logs in with
          the email and with the new phone
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    notifier.sent.clear()

    saved = client.patch(
        f"/api/v1/members/{member_id}",
        json={
            "name": "Maruf Hossain",
            "phone": "01912 345678",
            "email": "Maruf@Example.com",
        },
    )
    texts = [message.text for message in notifier.sent]
    by_email = log_in_with(client, notifier, MARUF_EMAIL, MARUF_EMAIL)
    by_phone = log_in_with(client, notifier, "01912 345678", "+8801912345678")

    assert saved.status_code == 200
    member = saved.json()["data"]
    assert (member["name"], member["phone"], member["email"]) == (
        "Maruf Hossain",
        "+8801912345678",
        MARUF_EMAIL,
    )
    assert not any("code" in text for text in texts)
    assert by_email["data"]["me"]["membership"]["name"] == "Maruf Hossain"
    assert by_phone["data"]["me"]["membership"]["name"] == "Maruf Hossain"


def maruf_joins_old_fort(
    session: Session, status: MembershipStatus = MembershipStatus.ACTIVE
) -> None:
    """Make Maruf (01812 345678) a member of another home, "Old Fort"."""
    person = session.exec(select(Person).where(Person.phone == MARUF_E164)).one()
    old_fort = homes_service.create_home(
        session, name="Old Fort", address="Dhanmondi", first_month=date(2026, 1, 1)
    )
    session.add(
        Membership(
            home_id=old_fort.id, person_id=person.id, name="Maruf", status=status
        )
    )
    session.flush()


# Ways the owner or a manager changes a member's log-in.
LOG_IN_CHANGES = [
    pytest.param({"email": MARUF_EMAIL}, id="add"),
    pytest.param({"phone": None}, id="remove"),
]


@pytest.mark.parametrize("body", LOG_IN_CHANGES)
def test_a_member_in_another_home_is_refused_403(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    body: dict[str, Any],
) -> None:
    """
    GIVEN Maruf, a member of "Our Flat", is also active in "Old Fort"
    WHEN  the owner of Our Flat adds an email to his log-in, or removes his phone
    THEN  it answers 403 "Only they can change …", and nothing is sent
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    maruf_joins_old_fort(session)
    notifier.sent.clear()

    response = client.patch(f"/api/v1/members/{member_id}", json=body)

    assert response.status_code == 403
    assert response.json()["message"] == (
        "Only they can change their log-in, from My profile."
    )
    assert notifier.sent == []


@pytest.mark.parametrize("body", LOG_IN_CHANGES)
@pytest.mark.parametrize("role", [Role.OWNER, Role.MANAGER])
def test_your_own_log_in_is_changed_only_on_my_profile(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    role: Role,
    body: dict[str, Any],
) -> None:
    """
    GIVEN the owner, or Hijam, a manager, is logged in
    WHEN  they add an email to, or remove the phone of, their own row on Members
    THEN  it answers 403 "Change yours on My profile.", where it needs a code
    """
    sign_up_owner(client, redis_client, clock)
    if role == Role.MANAGER:
        log_in_as_new(client, session, redis_client, clock, role=role)
    notifier.sent.clear()

    response = client.patch(f"/api/v1/members/{owner_membership_id(client)}", json=body)

    assert (response.status_code, response.json()["message"]) == (
        403,
        "Change yours on My profile.",
    )
    assert notifier.sent == []


def test_members_list_says_whose_log_in_can_be_changed(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Maruf is also in "Old Fort", and Sumi is only in "Our Flat"
    WHEN  the owner of Our Flat reads the members list
    THEN  Maruf's and the owner's own log-in can't be changed there and Sumi's
          can, and nothing in the
          list is about Old Fort
    """
    sign_up_owner(client, redis_client, clock)
    add_maruf(client)
    client.post("/api/v1/members", json=maruf_body(name="Sumi", contact="01912 345678"))
    maruf_joins_old_fort(session)

    listed = client.get("/api/v1/members").json()["data"]

    editable = {each["name"]: each["contact_editable"] for each in listed}
    assert editable == {"Maruf": False, "Rabbi Hasan": False, "Sumi": True}
    assert set(listed[0]) == {
        "id",
        "name",
        "phone",
        "email",
        "role",
        "status",
        "joined_on",
        "room",
        "coming_room",
        "move_from",
        "shares_rent",
        "contact_editable",
        "id_document_type",
        "photo_url",
        "away_until",
        "still_holds",
    }


def owner_membership_id(client: TestClient) -> str:
    """The logged-in owner's own member id."""
    return client.get("/api/v1/me").json()["data"]["membership"]["id"]


@pytest.mark.parametrize("caller", [Role.MANAGER, Role.MEMBER])
@pytest.mark.parametrize("body", LOG_IN_CHANGES)
def test_a_manager_cant_change_the_owners_log_in_nor_a_member_anyones(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    caller: Role,
    body: dict[str, Any],
) -> None:
    """
    GIVEN Rabbi Hasan owns "Our Flat"
    WHEN  a manager or a member adds an email to his log-in, or removes his phone
    THEN  it answers 403, and nothing is sent
    """
    sign_up_owner(client, redis_client, clock)
    owner_id = owner_membership_id(client)
    log_in_as_new(client, session, redis_client, clock, role=caller)
    notifier.sent.clear()

    response = client.patch(f"/api/v1/members/{owner_id}", json=body)

    assert response.status_code == 403
    assert notifier.sent == []


@pytest.mark.parametrize("whose", ["another home's", "nobody's"])
@pytest.mark.parametrize("body", LOG_IN_CHANGES)
def test_changing_another_homes_members_log_in_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    whose: str,
    body: dict[str, Any],
) -> None:
    """
    GIVEN Karim is a member of "Old Fort", not of "Our Flat"
    WHEN  the owner of Our Flat changes the log-in of Karim, or of an unknown id
    THEN  it answers 404 "Member not found.", and nothing is sent
    """
    sign_up_owner(client, redis_client, clock)
    karim = member_of_old_fort(session)
    target = karim.id if whose == "another home's" else uuid.uuid7()
    notifier.sent.clear()

    response = client.patch(f"/api/v1/members/{target}", json=body)

    assert response.status_code == 404
    assert response.json()["message"] == "Member not found."
    assert notifier.sent == []


@pytest.mark.parametrize(
    ("body", "message"),
    [
        pytest.param({"phone": "hello"}, "Enter a phone number.", id="phone"),
        pytest.param({"phone": MARUF_EMAIL}, "Enter a phone number.", id="an email"),
        pytest.param({"email": "01912 345678"}, "Enter an email.", id="email"),
    ],
)
def test_a_new_phone_or_email_in_the_wrong_form_answers_422(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    body: dict[str, Any],
    message: str,
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf
    WHEN  "hello" or an email is saved as his phone, or a phone as his email
    THEN  it answers 422, naming the field and what to enter
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)

    response = client.patch(f"/api/v1/members/{member_id}", json=body)

    assert response.status_code == 422
    [field] = body
    assert response.json()["errors"] == [f"body.{field}: Value error, {message}"]


def maruf_session(session: Session, redis_client: Redis, clock: MovableClock) -> str:
    """An open session for Maruf (01812 345678), as if he logged in elsewhere."""
    person = session.exec(select(Person).where(Person.phone == MARUF_E164)).one()
    return sessions.create_session(redis_client, person.id, clock())


def me_with(client: TestClient, token: str) -> int:
    """The status of GET /api/v1/me for the session ``token``."""
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, token)
    return client.get("/api/v1/me").status_code


def test_changing_a_members_phone_logs_them_out(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> None:
    """
    GIVEN Maruf is logged in on his phone
    WHEN  the owner changes Maruf's phone to 01912 345678
    THEN  Maruf's open session answers 401: he logs in again with the new one
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    token = maruf_session(session, redis_client, clock)

    client.patch(f"/api/v1/members/{member_id}", json={"phone": "01912 345678"})

    assert me_with(client, token) == 401


def test_adding_an_email_leaves_the_member_logged_in(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> None:
    """
    GIVEN Maruf is logged in on his phone
    WHEN  the owner adds maruf@example.com to Maruf
    THEN  Maruf's open session still works: nothing was taken away
    """
    sign_up_owner(client, redis_client, clock)
    member_id = add_maruf(client)
    token = maruf_session(session, redis_client, clock)

    client.patch(f"/api/v1/members/{member_id}", json={"email": MARUF_EMAIL})

    assert me_with(client, token) == 200


def test_person_changes_their_own_phone_with_a_code(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan logs in with 01712 345678
    WHEN  he asks for a code to 01912 345678 on My profile and saves it with it
    THEN  he logs in with the new phone, and the old one is "Not added yet"
    """
    sign_up_owner(client, redis_client, clock)

    sent = client.post("/api/v1/me/contact/code", json={"contact": "01912 345678"})
    saved = client.put(
        "/api/v1/me/contact",
        json={
            "contact": "01912 345678",
            "code": notifier.last_code_to("+8801912345678"),
        },
    )
    clock.advance(timedelta(minutes=1))
    by_new = log_in_with(client, notifier, "01912 345678", "+8801912345678")
    client.post("/api/v1/auth/log-out")
    client.post("/api/v1/auth/codes", json={"contact": PHONE})
    by_old = client.post(
        "/api/v1/auth/log-in",
        json={"contact": PHONE, "code": notifier.last_code_to(PHONE_E164)},
    )

    assert (sent.status_code, saved.status_code) == (200, 200)
    assert saved.json()["data"]["phone"] == "+8801912345678"
    assert by_new["data"]["me"]["membership"]["name"] == "Rabbi Hasan"
    assert by_old.status_code == 404


def test_me_answers_the_persons_phone_and_email(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan logs in with 01712 345678 and added rabbi@example.com
    WHEN  GET /api/v1/me is read
    THEN  its person has both the phone and the email
    """
    sign_up_owner(client, redis_client, clock)
    add_my_email(client, notifier)

    me = client.get("/api/v1/me").json()["data"]

    assert me["person"] == {"phone": PHONE_E164, "email": "rabbi@example.com"}


def test_my_contact_code_goes_to_the_new_email(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan logs in with 01712 345678
    WHEN  POST /api/v1/me/contact/code is sent for rabbi@example.com
    THEN  it answers 200, and the code goes to the email, not to his phone
    """
    sign_up_owner(client, redis_client, clock)
    notifier.sent.clear()

    response = client.post(
        "/api/v1/me/contact/code", json={"contact": "rabbi@example.com"}
    )

    assert response.status_code == 200
    assert [message.to for message in notifier.sent] == ["rabbi@example.com"]


def add_my_email(
    client: TestClient, notifier: FakeNotifier
) -> tuple[int, dict[str, Any]]:
    """The logged-in person adds rabbi@example.com on My profile.

    Returns:
        The answer's status and body.
    """
    client.post("/api/v1/me/contact/code", json={"contact": "rabbi@example.com"})
    response = client.put(
        "/api/v1/me/contact",
        json={
            "contact": "rabbi@example.com",
            "code": notifier.last_code_to("rabbi@example.com"),
        },
    )
    return response.status_code, response.json()


def test_saving_my_new_email_answers_200_with_both(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan logs in with 01712 345678 and has a code for his email
    WHEN  PUT /api/v1/me/contact is sent with rabbi@example.com and the code
    THEN  it answers 200 with his phone and his new email
    """
    sign_up_owner(client, redis_client, clock)

    status, body = add_my_email(client, notifier)

    assert status == 200
    assert body["data"] == {
        "phone": PHONE_E164,
        "email": "rabbi@example.com",
    }


def test_removing_my_email_answers_200_with_only_the_phone(
    client: TestClient, redis_client: Redis, notifier: FakeNotifier, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi Hasan logs in with 01712 345678 and rabbi@example.com
    WHEN  DELETE /api/v1/me/contact/email is sent
    THEN  it answers 200 with only his phone
    """
    sign_up_owner(client, redis_client, clock)
    add_my_email(client, notifier)

    response = client.delete("/api/v1/me/contact/email")

    assert response.status_code == 200
    assert response.json()["data"] == {"phone": PHONE_E164, "email": None}


@pytest.mark.parametrize(
    ("method", "path", "body", "message"),
    [
        pytest.param(
            "POST",
            "/api/v1/me/contact/code",
            {"contact": PHONE},
            "That's already your phone or email.",
            id="same phone",
        ),
        pytest.param(
            "DELETE",
            "/api/v1/me/contact/phone",
            None,
            "You need a phone or an email to log in.",
            id="last one",
        ),
        pytest.param(
            "DELETE",
            "/api/v1/me/contact/email",
            None,
            "You have no email to remove.",
            id="none to remove",
        ),
    ],
)
def test_my_log_in_refusals_speak_to_me(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    path: str,
    body: dict[str, Any] | None,
    message: str,
) -> None:
    """
    GIVEN Rabbi Hasan logs in with only 01712 345678
    WHEN  he asks for a code to it, removes it, or removes an email he lacks
    THEN  it answers 400, worded to him
    """
    sign_up_owner(client, redis_client, clock)
    clock.advance(timedelta(minutes=1))

    response = client.request(method, path, json=body)

    assert (response.status_code, response.json()["message"]) == (400, message)


MY_CONTACT_CALLS = [
    pytest.param("POST", "/api/v1/me/contact/code", {"contact": "hello"}, id="code"),
    pytest.param(
        "PUT", "/api/v1/me/contact", {"contact": "hello", "code": "123456"}, id="save"
    ),
    pytest.param("DELETE", "/api/v1/me/contact/fax", None, id="remove"),
]


@pytest.mark.parametrize(("method", "path", "body"), MY_CONTACT_CALLS)
def test_my_log_in_answers_422_for_what_is_not_a_phone_or_email(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    """
    GIVEN Rabbi Hasan is logged in
    WHEN  he sends "hello" as a new contact, or removes a "fax"
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)

    response = client.request(method, path, json=body)

    assert response.status_code == 422


@pytest.mark.parametrize(("method", "path", "body"), MY_CONTACT_CALLS)
def test_my_log_in_needs_a_log_in(
    client: TestClient, method: str, path: str, body: dict[str, Any] | None
) -> None:
    """
    GIVEN nobody is logged in
    WHEN  any of the My profile log-in calls is sent
    THEN  it answers 401
    """
    path = path.replace("/fax", "/email")
    body = body and {"contact": "rabbi@example.com", "code": "123456"}

    response = client.request(method, path, json=body)

    assert response.status_code == 401


def test_a_person_in_two_homes_changes_their_phone_without_choosing_a_home(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> None:
    """
    GIVEN Rabbi Hasan is active in "Our Flat" and "Old Fort"
    WHEN  he changes his phone on My profile, naming no home
    THEN  it answers 200, not "Choose a home": a log-in belongs to no one home
    """
    sign_up_owner(client, redis_client, clock)
    rabbi_joins_old_fort(session)
    client.post("/api/v1/me/contact/code", json={"contact": "01912 345678"})

    response = client.put(
        "/api/v1/me/contact",
        json={
            "contact": "01912 345678",
            "code": notifier.last_code_to("+8801912345678"),
        },
    )

    assert response.status_code == 200


def rabbi_on_another_browser(
    session: Session, redis_client: Redis, clock: MovableClock
) -> str:
    """A second open session for Rabbi (01712 345678), as on his phone."""
    person = session.exec(select(Person).where(Person.phone == PHONE_E164)).one()
    return sessions.create_session(redis_client, person.id, clock())


def test_changing_my_phone_logs_out_my_other_browsers_only(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> None:
    """
    GIVEN Rabbi Hasan is logged in on his laptop and his phone
    WHEN  he changes his phone on My profile on the laptop
    THEN  the laptop stays logged in, and the phone's session answers 401
    """
    sign_up_owner(client, redis_client, clock)
    laptop = client.cookies[SESSION_COOKIE]
    other = rabbi_on_another_browser(session, redis_client, clock)
    client.post("/api/v1/me/contact/code", json={"contact": "01912 345678"})

    client.put(
        "/api/v1/me/contact",
        json={
            "contact": "01912 345678",
            "code": notifier.last_code_to("+8801912345678"),
        },
    )

    assert (me_with(client, laptop), me_with(client, other)) == (200, 401)


def test_removing_my_email_keeps_this_browser_logged_in(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
) -> None:
    """
    GIVEN Rabbi Hasan logs in with a phone and an email, on two browsers
    WHEN  he removes his email on My profile on the laptop
    THEN  the laptop stays logged in, and the other browser answers 401
    """
    sign_up_owner(client, redis_client, clock)
    add_my_email(client, notifier)
    laptop = client.cookies[SESSION_COOKIE]
    other = rabbi_on_another_browser(session, redis_client, clock)

    client.delete("/api/v1/me/contact/email")

    assert (me_with(client, laptop), me_with(client, other)) == (200, 401)


def nid_body(front_id: str, back_id: str | None) -> dict[str, Any]:
    """Maruf's NID, number 1234567890, with these uploaded images."""
    return {
        "doc_type": "nid",
        "number": "1234567890",
        "front_id": front_id,
        "back_id": back_id,
    }


def test_members_list_gives_each_members_id_document_type(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf with his NID, and Sumi with no ID
    WHEN  they read the members list
    THEN  Maruf's ID document type is "nid", and Sumi's is null
    """
    sign_up_owner(client, redis_client, clock)
    nid = nid_body(upload(client, "id_document"), upload(client, "id_document"))
    client.post("/api/v1/members", json=maruf_body(id_document=nid))
    client.post("/api/v1/members", json=maruf_body(name="Sumi", contact="01912 345678"))

    listed = client.get("/api/v1/members").json()["data"]

    types = {each["name"]: each["id_document_type"] for each in listed}
    assert (types["Maruf"], types["Sumi"]) == ("nid", None)


def test_saving_an_id_document_answers_422_for_an_unknown_type(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf
    WHEN  PUT /api/v1/members/{id}/id-document is sent with the type "voter_card"
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = add_maruf(client)
    voter_card = nid_body(str(uuid.uuid7()), None) | {"doc_type": "voter_card"}

    response = client.put(f"/api/v1/members/{maruf_id}/id-document", json=voter_card)

    assert response.status_code == 422


def test_saving_an_id_document_answers_the_member_with_its_type(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat" added Maruf, and uploaded his NID
    WHEN  PUT /api/v1/members/{id}/id-document saves it
    THEN  it answers Maruf as the members list has him, with the type "nid"
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = add_maruf(client)
    nid = nid_body(upload(client, "id_document"), upload(client, "id_document"))

    saved = client.put(f"/api/v1/members/{maruf_id}/id-document", json=nid)

    assert saved.status_code == 200
    member = saved.json()["data"]
    assert (member["name"], member["id_document_type"]) == ("Maruf", "nid")
    assert member in client.get("/api/v1/members").json()["data"]


HIJAM_PHONE = "01912 345678"
HIJAM_E164 = "+8801912345678"


def owner_adds_maruf_with_his_nid(client: TestClient) -> tuple[str, str, str]:
    """The logged-in owner uploads Maruf's NID and adds him with it.

    Returns:
        Maruf's member id, and the ids of the NID's front and back.
    """
    front, back = upload(client, "id_document"), upload(client, "id_document")
    body = maruf_body(id_document=nid_body(front, back))
    return client.post("/api/v1/members", json=body).json()["data"]["id"], front, back


def doc_type_read(response: httpx2.Response) -> tuple[int, str | None]:
    """An answer's status and the ID document's type in it, if any."""
    data = response.json().get("data") or {}
    return response.status_code, data.get("doc_type")


@pytest.mark.parametrize(
    ("role", "method", "outcome"),
    [
        pytest.param("member", "GET", (403, None), id="a member reads it"),
        pytest.param("member", "PUT", (403, None), id="a member saves one"),
        pytest.param("manager", "GET", (200, "nid"), id="a manager reads it"),
    ],
)
def test_only_the_owner_and_managers_read_or_save_a_members_id_document(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
    role: str,
    method: str,
    outcome: tuple[int, str | None],
) -> None:
    """
    GIVEN Maruf was added to "Our Flat" with his NID; Hijam is a member or a
          manager
    WHEN  Hijam reads Maruf's ID document, or saves one for him
    THEN  a member is refused (403); a manager reads the NID
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id, front, back = owner_adds_maruf_with_his_nid(client)
    hijam = maruf_body(name="Hijam", contact=HIJAM_PHONE, role=role)
    client.post("/api/v1/members", json=hijam)
    log_in_with(client, notifier, HIJAM_PHONE, HIJAM_E164)

    response = client.request(
        method, f"/api/v1/members/{maruf_id}/id-document", json=nid_body(front, back)
    )

    assert doc_type_read(response) == outcome


def test_a_past_members_id_document_is_still_read_by_the_owner(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN Maruf was added to "Our Flat" with his NID, then deactivated
    WHEN  the owner reads his ID document
    THEN  it is still there: the NID (FR-61)
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id, _, _ = owner_adds_maruf_with_his_nid(client)
    client.post(f"/api/v1/members/{maruf_id}/deactivate", json={"on": "2026-11-21"})

    response = client.get(f"/api/v1/members/{maruf_id}/id-document")

    assert doc_type_read(response) == (200, "nid")


@pytest.mark.parametrize(
    ("hijam_role", "viewer", "status"),
    [
        pytest.param("member", (HIJAM_PHONE, HIJAM_E164), 403, id="another member"),
        pytest.param("member", (MARUF_PHONE, MARUF_E164), 200, id="the member"),
        pytest.param("manager", (HIJAM_PHONE, HIJAM_E164), 200, id="a manager"),
    ],
)
def test_an_id_documents_images_open_only_for_the_owner_managers_and_the_member(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
    hijam_role: str,
    viewer: tuple[str, str],
    status: int,
) -> None:
    """
    GIVEN Maruf was added to "Our Flat" with his NID; Hijam is a member or a
          manager
    WHEN  Hijam, or Maruf, asks for the link to the NID's back
    THEN  another member is refused (403); Maruf and a manager get it
    """
    sign_up_owner(client, redis_client, clock)
    _, _, back = owner_adds_maruf_with_his_nid(client)
    hijam = maruf_body(name="Hijam", contact=HIJAM_PHONE, role=hijam_role)
    client.post("/api/v1/members", json=hijam)
    log_in_with(client, notifier, *viewer)

    response = client.get(f"/api/v1/attachments/{back}/link")

    assert response.status_code == status


def test_a_member_reads_their_own_id_document(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf was added to "Our Flat" with his NID
    WHEN  Maruf reads his own ID document
    THEN  it is his NID
    """
    sign_up_owner(client, redis_client, clock)
    owner_adds_maruf_with_his_nid(client)
    log_in_with(client, notifier, MARUF_PHONE, MARUF_E164)

    response = client.get("/api/v1/me/id-document")

    assert doc_type_read(response) == (200, "nid")


@pytest.mark.parametrize("whose", ["a member's", "your own"])
def test_an_id_document_gives_links_that_open_its_front_and_back(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
    whose: str,
) -> None:
    """
    GIVEN Maruf was added to "Our Flat" with his NID
    WHEN  the owner reads it, or Maruf reads his own
    THEN  it has a link that opens the front and one that opens the back, and
          no file ids
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id, _, _ = owner_adds_maruf_with_his_nid(client)
    path = f"/api/v1/members/{maruf_id}/id-document"
    if whose == "your own":
        log_in_with(client, notifier, MARUF_PHONE, MARUF_E164)
        path = "/api/v1/me/id-document"

    nid = client.get(path).json()["data"]

    assert set(nid) == {
        "id",
        "doc_type",
        "number",
        "front_url",
        "back_url",
        "created_at",
    }
    assert httpx2.get(nid["front_url"]).content == PNG
    assert httpx2.get(nid["back_url"]).content == PNG


def test_a_passport_has_no_link_to_a_back(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat" saved Maruf's passport: its photo page only
    WHEN  they read it
    THEN  it has a front link, and null for the back
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = add_maruf(client)
    passport = nid_body(upload(client, "id_document"), None) | {"doc_type": "passport"}
    client.put(f"/api/v1/members/{maruf_id}/id-document", json=passport)

    read = client.get(f"/api/v1/members/{maruf_id}/id-document").json()["data"]

    assert read["front_url"].startswith("http")
    assert read["back_url"] is None


def test_me_gives_your_id_documents_type(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf was added to "Our Flat" with his NID; the owner has no ID
    WHEN  each asks who they are
    THEN  the owner's ID type is null, and Maruf's "nid"
    """
    sign_up_owner(client, redis_client, clock)
    owner_adds_maruf_with_his_nid(client)

    owner = client.get("/api/v1/me").json()["data"]["membership"]
    log_in_with(client, notifier, MARUF_PHONE, MARUF_E164)
    maruf = client.get("/api/v1/me").json()["data"]["membership"]

    assert (owner["id_document_type"], maruf["id_document_type"]) == (None, "nid")


def test_members_list_and_me_give_a_link_to_the_photo(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat" set their own photo; Maruf has none
    WHEN  they read My profile and the members list
    THEN  both give a link that opens the owner's photo; Maruf's is null
    """
    sign_up_owner(client, redis_client, clock)
    client.put(
        "/api/v1/me/photo", json={"attachment_id": upload(client, "profile_photo")}
    )
    add_maruf(client)

    mine = client.get("/api/v1/me").json()["data"]["membership"]["photo_url"]
    listed = client.get("/api/v1/members").json()["data"]

    photos = {each["name"]: each["photo_url"] for each in listed}
    assert httpx2.get(mine).content == PNG
    assert httpx2.get(photos["Rabbi Hasan"]).content == PNG
    assert photos["Maruf"] is None


def test_a_member_cant_set_someone_elses_photo(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN Maruf, a member of "Our Flat", uploaded a photo
    WHEN  he sets it as the owner's photo
    THEN  it answers 403
    """
    sign_up_owner(client, redis_client, clock)
    owner_id = owner_membership_id(client)
    add_maruf(client)
    log_in_with(client, notifier, MARUF_PHONE, MARUF_E164)
    photo = upload(client, "profile_photo")

    response = client.put(
        f"/api/v1/members/{owner_id}/photo", json={"attachment_id": photo}
    )

    assert response.status_code == 403


def test_manager_adds_an_id_document_and_only_staff_and_the_member_can_view_it(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN "Our Flat" with Maruf and Hijam, both members
    WHEN  the owner uploads Maruf's NID front and back and saves it as his ID
    THEN  the members list shows Maruf's NID; Maruf sees his ID and can open
          its front; Hijam can't open it (403)
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]
    client.post(
        "/api/v1/members", json=maruf_body(name="Hijam Shusil", contact="01912 345678")
    )
    front = upload(client, "id_document", filename="front.png")
    back = upload(client, "id_document", filename="back.png")

    saved = client.put(
        f"/api/v1/members/{maruf_id}/id-document",
        json={
            "doc_type": "nid",
            "number": "1234567890",
            "front_id": front,
            "back_id": back,
        },
    )
    listed = client.get("/api/v1/members").json()["data"]
    log_in_with(client, notifier, MARUF_PHONE, MARUF_E164)
    own = client.get("/api/v1/me/id-document").json()["data"]
    maruf_opens = client.get(f"/api/v1/attachments/{front}/link")
    log_in_with(client, notifier, "01912 345678", "+8801912345678")
    hijam_opens = client.get(f"/api/v1/attachments/{front}/link")

    assert saved.status_code == 200
    assert {m["name"]: m["id_document_type"] for m in listed}["Maruf"] == "nid"
    assert (own["doc_type"], own["number"]) == ("nid", "1234567890")
    assert maruf_opens.status_code == 200
    assert httpx2.get(maruf_opens.json()["data"]["url"]).content == PNG
    assert hijam_opens.status_code == 403


def test_members_answer_a_member_200_with_the_public_fields_only(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" with its owner and Maruf, and Hijam logged in as a member
    WHEN  Hijam asks for the members list
    THEN  it answers 200, and each person has only their name, phone, email,
          role, join date, room, photo and last away day: no ID document or
          status (Phase 3b added the phone and email; Phase 3c the away day)
    """
    sign_up_owner(client, redis_client, clock)
    client.post("/api/v1/members", json=maruf_body())
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.get("/api/v1/members")

    assert (response.status_code, response.json()["message"]) == (200, "Members")
    people = response.json()["data"]
    assert [person["name"] for person in people] == ["Hijam", "Maruf", "Rabbi Hasan"]
    public = {
        "id",
        "name",
        "phone",
        "email",
        "role",
        "joined_on",
        "room",
        "photo_url",
        "away_until",
    }
    assert [set(person) for person in people] == [public] * 3
    assert (people[1]["role"], people[1]["joined_on"]) == ("member", "2026-11-21")


def test_members_list_says_from_which_month_each_may_move(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" on 21 Nov 2026, with Room B; its owner doesn't live there;
          Maruf joined in September and is in Room B, with a plan to leave it;
          Hijam joins on 10 Dec
    WHEN  the owner asks for the members list
    THEN  Maruf may move from November, Hijam from December, and the owner never
    """
    code = code_for_phone(redis_client, clock)
    client.post("/api/v1/auth/sign-up", json=sign_up_body(code, lives_here=False))
    rooms = client.post("/api/v1/rooms", json={"name": "Room B", "rent": 1, "beds": 2})
    room_id = rooms.json()["data"]["rooms"][0]["id"]
    maruf = client.post(
        "/api/v1/members", json=maruf_body(joined_on="2026-09-10", room_id=room_id)
    ).json()["data"]
    client.post(
        "/api/v1/members",
        json=maruf_body(name="Hijam", contact="01912 345678", joined_on="2026-12-10"),
    )
    client.put(
        f"/api/v1/members/{maruf['id']}/room",
        json={"room_id": None, "starts_on": "2026-12-01"},
    )

    listed = client.get("/api/v1/members").json()["data"]

    assert {each["name"]: each["move_from"] for each in listed} == {
        "Hijam": "2026-12-01",
        "Maruf": "2026-11-01",
        "Rabbi Hasan": None,
    }
    assert listed[1]["room"]["leaves_on"] == "2026-12-01"


# Phase 3b, group 2: phones and emails for everyone.


def test_a_member_sees_current_members_phones_and_emails(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat": Rabbi Hasan (by phone), Maruf (added by email), and
          Hijam logged in as a member
    WHEN  Hijam asks for the members list
    THEN  he gets Rabbi's phone and Maruf's email, each with none for the other
    """
    sign_up_owner(client, redis_client, clock)
    client.post("/api/v1/members", json=maruf_body(contact="maruf@example.com"))
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    people = client.get("/api/v1/members").json()["data"]

    contacts = {each["name"]: (each["phone"], each["email"]) for each in people}
    assert contacts["Rabbi Hasan"] == (PHONE_E164, None)
    assert contacts["Maruf"] == (None, "maruf@example.com")


# Phase 3b, group 3: stays and changed dates.


def test_owner_moves_a_stay_start_and_the_member_gets_the_meals_of_the_days_added(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" on 21 Nov 2026: Maruf joined on 20 Nov, and the owner
          confirmed lunch and dinner of 19 Nov, before Maruf's stay
    WHEN  the owner moves the start of Maruf's stay to 19 Nov, saying he ate
          lunch with a guest, and dinner, that day
    THEN  it answers 200 with his one stay from 19 Nov and 3 meals written,
          and November's grid bills him those 3 meals
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post(
        "/api/v1/members", json=maruf_body(joined_on="2026-11-20")
    ).json()["data"]["id"]
    client.post("/api/v1/meal-days/confirm", json={"served_on": "2026-11-19"})
    [stay] = client.get(f"/api/v1/members/{maruf_id}/stays").json()["data"]["stays"]

    sessions = client.get("/api/v1/meal-sessions").json()["data"]
    lunch, dinner = (
        next(each["id"] for each in sessions if each["name"] == name)
        for name in ("Lunch", "Dinner")
    )
    ate = [
        {
            "served_on": "2026-11-19",
            "meal_session_id": lunch,
            "own": "1",
            "guests": "1",
        },
        {"served_on": "2026-11-19", "meal_session_id": dinner, "own": "1"},
    ]

    changed = client.patch(
        f"/api/v1/members/{maruf_id}/stays/{stay['id']}",
        json={"starts_on": "2026-11-19", "meals": ate},
    )

    assert (changed.status_code, changed.json()["message"]) == (200, "Stay changed")
    data = changed.json()["data"]
    assert [(each["starts_on"], each["ends_on"]) for each in data["stays"]] == [
        ("2026-11-19", None)
    ]
    assert (Decimal(data["meals_written"]), Decimal(data["meals_removed"])) == (3, 0)
    assert data["member"]["joined_on"] == "2026-11-19"
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]
    billable = {each["membership_id"]: each["billable"] for each in grid["members"]}
    assert Decimal(billable[maruf_id]) == 3


def test_stays_answer_the_owner_200_with_each_stay(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", where Maruf joined on 21 Nov 2026
    WHEN  the owner asks for Maruf's stays
    THEN  it answers 200 "Stays": the owner may change them, and his one
          stay is open from 21 Nov
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]

    response = client.get(f"/api/v1/members/{maruf_id}/stays")

    assert (response.status_code, response.json()["message"]) == (200, "Stays")
    data = response.json()["data"]
    assert data["editable"] is True
    assert [set(each) for each in data["stays"]] == [{"id", "starts_on", "ends_on"}]
    assert (data["stays"][0]["starts_on"], data["stays"][0]["ends_on"]) == (
        "2026-11-21",
        None,
    )


@pytest.mark.parametrize("method", ["GET", "PATCH"])
def test_a_member_cant_read_or_change_stays(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
) -> None:
    """
    GIVEN "Our Flat" with Maruf, and Hijam logged in as a member
    WHEN  Hijam asks for Maruf's stays, or changes his stay
    THEN  it answers 403, and the stay is unchanged
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]
    [stay] = client.get(f"/api/v1/members/{maruf_id}/stays").json()["data"]["stays"]
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.request(
        method,
        f"/api/v1/members/{maruf_id}/stays"
        + (f"/{stay['id']}" if method == "PATCH" else ""),
        json={"starts_on": "2026-11-15"} if method == "PATCH" else None,
    )

    assert response.status_code == 403
    period = session.get_one(MembershipPeriod, uuid.UUID(stay["id"]))
    assert period.starts_on == date(2026, 11, 21)


@pytest.mark.parametrize(
    ("method", "whose", "stay_of"),
    [
        pytest.param("GET", "karim", None, id="another home's member"),
        pytest.param("PATCH", "karim", "karim", id="another home's member's stay"),
        pytest.param("PATCH", "maruf", "karim", id="another home's stay"),
        pytest.param("PATCH", "maruf", "owner", id="someone else's stay here"),
    ],
)
def test_stays_answer_404_for_another_homes_member_or_a_stay_not_theirs(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    whose: str,
    stay_of: str | None,
) -> None:
    """
    GIVEN "Our Flat" with its owner and Maruf, and Karim in "Old Fort",
          each with a stay
    WHEN  the owner of Our Flat reads Karim's stays, or changes a stay
          through someone it doesn't belong to
    THEN  it answers 404 and no stay changes
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]
    karim = member_of_old_fort(session)
    session.add(
        MembershipPeriod(
            home_id=karim.home_id, membership_id=karim.id, starts_on=date(2026, 1, 1)
        )
    )
    session.flush()
    ids = {"karim": str(karim.id), "maruf": maruf_id}
    owner_id = client.get("/api/v1/me").json()["data"]["membership"]["id"]
    stay_ids = {
        "karim": str(
            session.exec(
                select(MembershipPeriod.id).where(
                    MembershipPeriod.membership_id == karim.id
                )
            ).one()
        ),
        "owner": client.get(f"/api/v1/members/{owner_id}/stays").json()["data"][
            "stays"
        ][0]["id"],
    }
    before = session.exec(select(col(MembershipPeriod.starts_on))).all()

    path = f"/api/v1/members/{ids[whose]}/stays"
    response = (
        client.get(path)
        if method == "GET"
        else client.patch(
            f"{path}/{stay_ids[stay_of or 'karim']}", json={"starts_on": "2026-11-15"}
        )
    )

    assert response.status_code == 404
    assert "Old Fort" not in response.text
    session.expire_all()
    assert session.exec(select(col(MembershipPeriod.starts_on))).all() == before


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="no date"),
        pytest.param({"starts_on": "2 Dec"}, id="not a date"),
    ],
)
def test_changing_a_stay_answers_422_with_no_date_or_a_bad_one(
    client: TestClient, redis_client: Redis, clock: MovableClock, body: dict[str, Any]
) -> None:
    """
    GIVEN "Our Flat", where Maruf joined on 21 Nov 2026
    WHEN  the owner changes his stay with no date, or with "2 Dec"
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]
    [stay] = client.get(f"/api/v1/members/{maruf_id}/stays").json()["data"]["stays"]

    response = client.patch(f"/api/v1/members/{maruf_id}/stays/{stay['id']}", json=body)

    assert response.status_code == 422


# Phase 3b, group 4: undo a leaving.


def test_owner_undoes_a_mistaken_leaving_and_the_two_stays_become_one(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" on 21 Nov 2026: Maruf joined on 1 Nov, was deactivated
          from 19 Nov by mistake and reactivated from 20 Nov; the owner
          confirmed lunch and dinner of 19 Nov, when Maruf had no stay
    WHEN  the owner undoes the leaving of his first stay, saying he ate lunch
          with a guest, and dinner, on 19 Nov
    THEN  it answers 200 "Leaving undone" with one open stay from 1 Nov and
          3 meals written, and November's grid bills him those 3 meals
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post(
        "/api/v1/members", json=maruf_body(joined_on="2026-11-01")
    ).json()["data"]["id"]
    client.post(f"/api/v1/members/{maruf_id}/deactivate", json={"on": "2026-11-19"})
    client.post(f"/api/v1/members/{maruf_id}/reactivate", json={"on": "2026-11-20"})
    client.post("/api/v1/meal-days/confirm", json={"served_on": "2026-11-19"})
    stays = client.get(f"/api/v1/members/{maruf_id}/stays").json()["data"]["stays"]
    first = stays[-1]
    sessions = client.get("/api/v1/meal-sessions").json()["data"]
    lunch, dinner = (
        next(each["id"] for each in sessions if each["name"] == name)
        for name in ("Lunch", "Dinner")
    )
    ate = [
        {
            "served_on": "2026-11-19",
            "meal_session_id": lunch,
            "own": "1",
            "guests": "1",
        },
        {"served_on": "2026-11-19", "meal_session_id": dinner, "own": "1"},
    ]

    undone = client.post(
        f"/api/v1/members/{maruf_id}/stays/{first['id']}/undo-leaving",
        json={"meals": ate},
    )

    assert (undone.status_code, undone.json()["message"]) == (200, "Leaving undone")
    data = undone.json()["data"]
    assert [(each["starts_on"], each["ends_on"]) for each in data["stays"]] == [
        ("2026-11-01", None)
    ]
    assert data["member"]["status"] == "active"
    assert (Decimal(data["meals_written"]), Decimal(data["meals_removed"])) == (3, 0)
    grid = client.get("/api/v1/meals", params={"month": "2026-11-01"}).json()["data"]
    billable = {each["membership_id"]: each["billable"] for each in grid["members"]}
    assert Decimal(billable[maruf_id]) == 3


def test_a_member_cant_undo_a_leaving(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
) -> None:
    """
    GIVEN "Our Flat" with Maruf, who left on 19 Nov 2026, and Hijam logged
          in as a member
    WHEN  Hijam undoes Maruf's leaving
    THEN  it answers 403, and Maruf's stay is still ended
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post(
        "/api/v1/members", json=maruf_body(joined_on="2026-11-01")
    ).json()["data"]["id"]
    client.post(f"/api/v1/members/{maruf_id}/deactivate", json={"on": "2026-11-19"})
    [stay] = client.get(f"/api/v1/members/{maruf_id}/stays").json()["data"]["stays"]
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.post(
        f"/api/v1/members/{maruf_id}/stays/{stay['id']}/undo-leaving",
        json={"meals": []},
    )

    assert response.status_code == 403
    period = session.get_one(MembershipPeriod, uuid.UUID(stay["id"]))
    session.refresh(period)
    assert period.ends_on == date(2026, 11, 19)


@pytest.mark.parametrize(
    ("whose", "stay_of"),
    [
        pytest.param("karim", "karim", id="another home's member's stay"),
        pytest.param("maruf", "karim", id="another home's stay"),
        pytest.param("maruf", "owner", id="someone else's stay here"),
    ],
)
def test_undoing_a_leaving_answers_404_for_another_homes_member_or_a_stay_not_theirs(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    whose: str,
    stay_of: str,
) -> None:
    """
    GIVEN "Our Flat" with its owner and Maruf, and Karim in "Old Fort",
          who left it on 1 Feb 2026
    WHEN  the owner of Our Flat undoes a leaving through someone the stay
          doesn't belong to
    THEN  it answers 404 and no stay changes
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]
    karim = member_of_old_fort(session)
    karims = MembershipPeriod(
        home_id=karim.home_id,
        membership_id=karim.id,
        starts_on=date(2026, 1, 1),
        ends_on=date(2026, 2, 1),
    )
    session.add(karims)
    session.flush()
    owner_id = client.get("/api/v1/me").json()["data"]["membership"]["id"]
    ids = {"karim": str(karim.id), "maruf": maruf_id}
    stay_ids = {
        "karim": str(karims.id),
        "owner": client.get(f"/api/v1/members/{owner_id}/stays").json()["data"][
            "stays"
        ][0]["id"],
    }
    before = session.exec(
        select(col(MembershipPeriod.starts_on), col(MembershipPeriod.ends_on))
    ).all()

    response = client.post(
        f"/api/v1/members/{ids[whose]}/stays/{stay_ids[stay_of]}/undo-leaving",
        json={"meals": []},
    )

    assert response.status_code == 404
    session.expire_all()
    after = session.exec(
        select(col(MembershipPeriod.starts_on), col(MembershipPeriod.ends_on))
    ).all()
    assert sorted(after) == sorted(before)


def test_undoing_a_leaving_answers_422_for_a_meal_count_off_the_half_steps(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat": Maruf joined on 1 Nov 2026 and left on 19 Nov
    WHEN  the owner undoes his leaving with a lunch of 0.3 on 19 Nov
    THEN  it answers 422, and his stay is still ended
    """
    sign_up_owner(client, redis_client, clock)
    maruf_id = client.post(
        "/api/v1/members", json=maruf_body(joined_on="2026-11-01")
    ).json()["data"]["id"]
    client.post(f"/api/v1/members/{maruf_id}/deactivate", json={"on": "2026-11-19"})
    [stay] = client.get(f"/api/v1/members/{maruf_id}/stays").json()["data"]["stays"]
    lunch = next(
        each["id"]
        for each in client.get("/api/v1/meal-sessions").json()["data"]
        if each["name"] == "Lunch"
    )

    response = client.post(
        f"/api/v1/members/{maruf_id}/stays/{stay['id']}/undo-leaving",
        json={
            "meals": [
                {"served_on": "2026-11-19", "meal_session_id": lunch, "own": "0.3"}
            ]
        },
    )

    assert response.status_code == 422
    [after] = client.get(f"/api/v1/members/{maruf_id}/stays").json()["data"]["stays"]
    assert after["ends_on"] == "2026-11-19"
