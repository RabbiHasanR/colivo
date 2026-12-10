import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session

from app.core.notifier import Channel
from app.modules.accounts import codes, sessions
from app.modules.accounts.constants import SESSION_COOKIE
from app.modules.accounts.contact import Contact
from app.modules.accounts.models import Membership, Person, Role
from app.modules.homes import service as homes_service
from app.modules.homes.models import Room, RoomRent
from tests.accounts.test_api import (
    log_in_as_new,
    maruf_body,
    member_of_old_fort,
    sign_up_owner,
)
from tests.conftest import PNG, MovableClock, upload


def test_setup_answers_403_for_a_member(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", whose owner signed up, and Maruf, a member there
    WHEN  Maruf asks for the setup checklist
    THEN  it answers 403: the checklist is for the owner and managers
    """
    owner = Contact(channel=Channel.SMS, value="+8801712345678")
    signed_up = client.post(
        "/api/v1/auth/sign-up",
        json={
            "contact": owner.value,
            "code": codes.issue_code(redis_client, owner, clock()),
            "name": "Rabbi Hasan",
            "home_name": "Our Flat",
            "first_month": "2026-11-01",
            "lives_here": True,
        },
    )
    home_id = uuid.UUID(signed_up.json()["data"]["home"]["id"])
    maruf = Person(phone="+8801812345678")
    session.add(maruf)
    session.flush()
    session.add(
        Membership(home_id=home_id, person_id=maruf.id, name="Maruf", role=Role.MEMBER)
    )
    session.flush()
    token = sessions.create_session(redis_client, maruf.id, clock())
    client.cookies.clear()

    response = client.get(
        "/api/v1/home/setup", headers={"Cookie": f"{SESSION_COOKIE}={token}"}
    )

    assert response.status_code == 403


def test_owner_adds_a_room_and_puts_a_member_in_it(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  they add Room B (৳7,775, 2 beds) and add Maruf and Hijam to it
    THEN  Rooms lists Room B with both of them, each paying ৳3,887.50, and the
          members list shows them in Room B
    """
    sign_up_owner(client, redis_client, clock)

    added = client.post(
        "/api/v1/rooms", json={"name": "Room B", "rent": "7775.00", "beds": 2}
    )
    assert added.status_code == 201
    room_id = room_in(added, "Room B")["id"]
    for body in (
        maruf_body(room_id=room_id),
        maruf_body(name="Hijam Shusil", contact="01911 223344", room_id=room_id),
    ):
        assert client.post("/api/v1/members", json=body).status_code == 201

    rooms = client.get("/api/v1/rooms").json()["data"]
    members = client.get("/api/v1/members").json()["data"]

    [room_b] = rooms["rooms"]
    assert (room_b["name"], room_b["rent"], room_b["beds"]) == ("Room B", "7775.00", 2)
    assert sorted(person["name"] for person in room_b["people"]) == [
        "Hijam Shusil",
        "Maruf",
    ]
    assert room_b["each_pays"] == "3887.50"
    assert (rooms["people"], rooms["rent_total"]) == (2, "7775.00")
    rooms_by_name = {
        member["name"]: member["room"] and member["room"]["name"] for member in members
    }
    assert rooms_by_name == {
        "Rabbi Hasan": None,
        "Maruf": "Room B",
        "Hijam Shusil": "Room B",
    }


def test_a_room_is_added_with_its_photos_and_people(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat"; Maruf lives in Room A since November 2026
    WHEN  they add Room B with two photos and Maruf, from that month
    THEN  one answer has Room B with both photos, showing them, and Maruf since
          November; nobody is in Room A
    """
    sign_up_owner(client, redis_client, clock)
    room_a = add_room_a(client)
    maruf = client.post("/api/v1/members", json=maruf_body(room_id=room_a))
    photos = [upload(client, "room_photo") for _ in range(2)]
    maruf_id = maruf.json()["data"]["id"]

    added = client.post(
        "/api/v1/rooms",
        json={
            "name": "Room B",
            "rent": "7775",
            "beds": 2,
            "photo_ids": photos,
            "people": [{"membership_id": maruf_id, "starts_on": "2026-11-01"}],
        },
    )

    assert added.status_code == 201
    room_b = room_in(added, "Room B")
    assert [photo["id"] for photo in room_b["photos"]] == photos
    assert httpx2.get(room_b["photos"][0]["url"]).content == PNG
    [person] = room_b["people"]
    assert (person["name"], person["since"]) == ("Maruf", "2026-11-01")
    assert room_in(added, "Room A")["people"] == []


def test_add_room_answers_201_with_the_room(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/rooms adds Room A at ৳6,670 with 1 bed
    THEN  it answers 201 with the room in the standard envelope, rent as a
          string, nobody in it yet
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post(
        "/api/v1/rooms", json={"name": "Room A", "rent": "6670", "beds": 1}
    )

    assert response.status_code == 201
    body = response.json()
    assert (body["success"], body["message"]) == (True, "Room added")
    room = room_in(response, "Room A")
    assert (room["name"], room["rent"], room["beds"], room["people"]) == (
        "Room A",
        "6670.00",
        1,
        [],
    )
    assert room["each_pays"] is None


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"beds": 0}, id="no beds"),
        pytest.param({"beds": 51}, id="more than 50 beds"),
        pytest.param({"rent": "-1"}, id="negative rent"),
        pytest.param({"rent": "1.234"}, id="less than a paisa"),
        pytest.param({"name": "  "}, id="blank name"),
    ],
)
def test_add_room_answers_422_for_bad_beds_rent_or_name(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  POST /api/v1/rooms has no beds, too many, a negative rent, a rent
          below a paisa, or a blank name
    THEN  it answers 422 and no room is added
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post(
        "/api/v1/rooms",
        json={"name": "Room A", "rent": "6670", "beds": 1} | changes,
    )

    assert response.status_code == 422


def test_adding_a_room_answers_with_the_whole_rooms_table(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat", Room A at ৳6,670 and the landlord's rent
          ৳15,645
    WHEN  they add Room B (৳7,775, 2 beds)
    THEN  it answers 201 with the whole rooms table: both rooms, ৳14,445 in
          all and ৳1,200 short of the landlord
    """
    sign_up_owner(client, redis_client, clock)
    add_room_a(client)
    client.patch("/api/v1/home", json={"rent": "15645"})

    response = client.post(
        "/api/v1/rooms", json={"name": "Room B", "rent": "7775", "beds": 2}
    )

    assert response.status_code == 201
    table = response.json()["data"]
    assert [room["name"] for room in table["rooms"]] == ["Room A", "Room B"]
    assert (table["rent_total"], table["rent_gap"]) == ("14445.00", "-1200.00")


def room_in(response: httpx2.Response, name: str) -> dict[str, Any]:
    """The room called ``name`` in a rooms table answer (POST or PATCH)."""
    rooms = response.json()["data"]["rooms"]
    return next(room for room in rooms if room["name"] == name)


def add_room_a(client: TestClient) -> str:
    """Add Room A (৳6,670, 1 bed) as the logged-in owner; return its id."""
    response = client.post(
        "/api/v1/rooms", json={"name": "Room A", "rent": "6670", "beds": 1}
    )
    return room_in(response, "Room A")["id"]


def test_add_room_without_a_rent_keeps_it_at_zero(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat", which shares rent equally
    WHEN  they add Room C with 2 beds and no rent
    THEN  it answers 201 and Room C's rent is ৳0
    """
    sign_up_owner(client, redis_client, clock)
    client.put("/api/v1/home/rules", json=OUR_RULES | {"rent_basis": "equal"})

    response = client.post("/api/v1/rooms", json={"name": "Room C", "beds": 2})

    assert response.status_code == 201
    assert room_in(response, "Room C")["rent"] == "0.00"


def test_update_room_answers_200_with_the_whole_table(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, and Room A (৳6,670, 1 bed)
    WHEN  PATCH /api/v1/rooms/{id} renames it Room A1 with 2 beds and ৳7,000,
          and then sends a negative rent
    THEN  the first answers 200 with the whole rooms table, Room A1 changed
          and the total ৳7,000; the second 422
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)

    changed = client.patch(
        f"/api/v1/rooms/{room_id}", json={"name": "Room A1", "beds": 2, "rent": "7000"}
    )
    refused = client.patch(f"/api/v1/rooms/{room_id}", json={"rent": "-5"})

    assert changed.status_code == 200
    table = changed.json()["data"]
    [room] = table["rooms"]
    assert (room["name"], room["beds"], room["rent"]) == ("Room A1", 2, "7000.00")
    assert table["rent_total"] == "7000.00"
    assert refused.status_code == 422


def test_remove_room_answers_200_with_the_rooms_left(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, with Room A (৳6,670) and
          Room B (৳7,775), nobody in them
    WHEN  DELETE /api/v1/rooms/{id} removes Room A
    THEN  it answers 200 with the whole table: Room B, and ৳7,775 in all, as
          Rooms then reads it
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)
    client.post("/api/v1/rooms", json={"name": "Room B", "beds": 2, "rent": "7775"})

    response = client.delete(f"/api/v1/rooms/{room_id}")

    assert (response.status_code, response.json()["message"]) == (200, "Room removed")
    table = response.json()["data"]
    assert [room["name"] for room in table["rooms"]] == ["Room B"]
    assert table["rent_total"] == "7775.00"
    assert client.get("/api/v1/rooms").json()["data"] == table


def test_move_member_answers_200_with_their_new_room(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, with Room A and Maruf in no room
    WHEN  PUT /api/v1/members/{id}/room puts Maruf in Room A from November,
          and then is sent without a month
    THEN  the first answers 200 with Maruf in Room A; the second 422
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]

    moved = client.put(
        f"/api/v1/members/{maruf_id}/room",
        json={"room_id": room_id, "starts_on": "2026-11-01"},
    )
    refused = client.put(f"/api/v1/members/{maruf_id}/room", json={"room_id": room_id})

    assert moved.status_code == 200
    assert moved.json()["data"]["room"] == {
        "id": room_id,
        "name": "Room A",
        "since": "2026-11-01",
        "leaves_on": None,
    }
    assert refused.status_code == 422


def test_adding_someone_to_a_room_answers_the_whole_table(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Maruf in Room A since November 2026, and Room B with nobody in it
    WHEN  the owner adds Maruf to Room B from that month, and then sends it
          without a month
    THEN  the first answers 201 with the table: Maruf in Room B, paying all of
          its rent, and nobody in Room A; the second 422
    """
    sign_up_owner(client, redis_client, clock)
    maruf = client.post("/api/v1/members", json=maruf_body(room_id=add_room_a(client)))
    body = {"membership_id": maruf.json()["data"]["id"]}
    room_b = {"name": "Room B", "rent": "7775", "beds": 2}
    room_id = room_in(client.post("/api/v1/rooms", json=room_b), "Room B")["id"]
    path = f"/api/v1/rooms/{room_id}/people"

    added = client.post(path, json=body | {"starts_on": "2026-11-01"})
    refused = client.post(path, json=body)

    assert added.status_code == 201
    shown = room_in(added, "Room B")
    [person] = shown["people"]
    assert (person["name"], person["since"]) == ("Maruf", "2026-11-01")
    assert shown["each_pays"] == "7775.00"
    assert room_in(added, "Room A")["people"] == []
    assert refused.status_code == 422


def test_leaving_a_room_changes_who_shares_the_rent(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" shares the landlord's ৳20,000 equally; the owner and Maruf
          are in Room B
    WHEN  the owner removes Maruf from it, and then includes him in the rent
    THEN  the owner alone pays ৳20,000 and Maruf has no room; then both pay
          ৳10,000, and the members list says Maruf shares the rent
    """
    sign_up_owner(client, redis_client, clock)
    client.post("/api/v1/members", json=maruf_body())
    maruf, owner = client.get("/api/v1/members").json()["data"]
    people = [
        {"membership_id": each["id"], "starts_on": "2026-11-01"}
        for each in (maruf, owner)
    ]
    room = {"name": "Room B", "beds": 2, "people": people}
    room_id = room_in(client.post("/api/v1/rooms", json=room), "Room B")["id"]
    client.patch("/api/v1/home", json={"rent": "20000"})
    client.put("/api/v1/home/rules", json=OUR_RULES | {"rent_basis": "equal"})

    removed = client.delete(
        f"/api/v1/rooms/{room_id}/people/{maruf['id']}",
        params={"starts_on": "2026-11-01"},
    )
    included = client.put(
        f"/api/v1/members/{maruf['id']}/rent-share", json={"shares_rent": True}
    )
    rooms = client.get("/api/v1/rooms").json()["data"]

    assert removed.status_code == 200
    table = removed.json()["data"]
    assert (table["members"], table["share"]) == (1, "20000.00")
    assert [each["name"] for each in table["rooms"][0]["people"]] == ["Rabbi Hasan"]
    assert included.status_code == 200
    shown = included.json()["data"]
    assert (shown["room"], shown["shares_rent"]) == (None, True)
    assert (rooms["members"], rooms["share"]) == (2, "10000.00")
    assert rooms["sharers_without_room"] == ["Maruf"]


def test_removing_someone_who_isnt_in_the_room_answers_404(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Room A, and Maruf in no room
    WHEN  the owner removes Maruf from Room A, and then sends no month
    THEN  the first answers 404; the second 422
    """
    sign_up_owner(client, redis_client, clock)
    maruf = client.post("/api/v1/members", json=maruf_body()).json()["data"]
    path = f"/api/v1/rooms/{add_room_a(client)}/people/{maruf['id']}"

    missing = client.delete(path, params={"starts_on": "2026-11-01"})
    no_month = client.delete(path)

    assert (missing.status_code, missing.json()["message"]) == (
        404,
        "They aren't in this room.",
    )
    assert no_month.status_code == 422


def test_only_the_owner_includes_someone_in_the_rent(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Maruf in Room A, and Hijam, a manager
    WHEN  the owner includes Maruf, who has a room; then Hijam tries, and
          removes Maruf from the room still sharing the rent
    THEN  400; then 403 for both of Hijam's, and Maruf stays in Room A
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)
    maruf = client.post("/api/v1/members", json=maruf_body(room_id=room_id))
    maruf_id = maruf.json()["data"]["id"]
    path = f"/api/v1/members/{maruf_id}/rent-share"

    with_a_room = client.put(path, json={"shares_rent": True})
    log_in_as_new(client, session, redis_client, clock, role=Role.MANAGER)
    by_a_manager = client.put(path, json={"shares_rent": True})
    while_removing = client.delete(
        f"/api/v1/rooms/{room_id}/people/{maruf_id}",
        params={"starts_on": "2026-11-01", "shares_rent": True},
    )

    assert (with_a_room.status_code, with_a_room.json()["message"]) == (
        400,
        "They have a room, so they share the rent already.",
    )
    assert (by_a_manager.status_code, while_removing.status_code) == (403, 403)
    [room_a] = client.get("/api/v1/rooms").json()["data"]["rooms"]
    assert [each["name"] for each in room_a["people"]] == ["Maruf"]


def test_members_and_me_show_the_members_room(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, in no room, and Maruf, who joined
          on 21 Nov 2026, in Room A
    WHEN  the members list and the owner's own details are read
    THEN  Maruf's room is Room A since November, and the owner's is none in both
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)
    client.post("/api/v1/members", json=maruf_body(room_id=room_id))

    members = client.get("/api/v1/members").json()["data"]
    me = client.get("/api/v1/me").json()["data"]

    assert {member["name"]: member["room"] for member in members} == {
        "Rabbi Hasan": None,
        "Maruf": {
            "id": room_id,
            "name": "Room A",
            "since": "2026-11-01",
            "leaves_on": None,
        },
    }
    assert me["membership"]["room"] is None


@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("POST", "/api/v1/rooms", id="add a room"),
        pytest.param("PATCH", "/api/v1/rooms/{room}", id="change a room"),
        pytest.param("DELETE", "/api/v1/rooms/{room}", id="remove a room"),
        pytest.param("PUT", "/api/v1/members/{member}/room", id="move someone"),
        pytest.param("POST", "/api/v1/rooms/{room}/people", id="add someone to it"),
        pytest.param(
            "DELETE",
            "/api/v1/rooms/{room}/people/{member}?starts_on=2026-11-01",
            id="remove someone from it",
        ),
        pytest.param(
            "PUT", "/api/v1/members/{member}/rent-share", id="include them in the rent"
        ),
    ],
)
def test_rooms_answer_403_for_a_member(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    path: str,
) -> None:
    """
    GIVEN "Our Flat" with Room A and Maruf, and Hijam logged in as a member
    WHEN  Hijam adds, changes or removes rooms, or moves Maruf
    THEN  each answers 403
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)
    maruf_id = client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"]
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.request(
        method,
        path.format(room=room_id, member=maruf_id),
        json={"name": "Room Z", "rent": "1", "beds": 1, "room_id": room_id}
        | {"starts_on": "2026-11-01", "membership_id": maruf_id}
        | {"shares_rent": True},
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        pytest.param(
            "PATCH", "/api/v1/rooms/{their_room}", {"beds": 3}, id="change their room"
        ),
        pytest.param("DELETE", "/api/v1/rooms/{their_room}", None, id="remove it"),
        pytest.param(
            "PUT",
            "/api/v1/members/{maruf}/room",
            {"room_id": "{their_room}", "starts_on": "2026-11-01"},
            id="move ours into their room",
        ),
        pytest.param(
            "PUT",
            "/api/v1/members/{karim}/room",
            {"room_id": "{our_room}", "starts_on": "2026-11-01"},
            id="move their member into ours",
        ),
        pytest.param(
            "POST",
            "/api/v1/rooms/{their_room}/people",
            {"membership_id": "{maruf}", "starts_on": "2026-11-01"},
            id="add ours to their room",
        ),
        pytest.param(
            "POST",
            "/api/v1/rooms/{our_room}/people",
            {"membership_id": "{karim}", "starts_on": "2026-11-01"},
            id="add their member to ours",
        ),
        pytest.param(
            "DELETE",
            "/api/v1/rooms/{their_room}/people/{karim}?starts_on=2026-11-01",
            None,
            id="remove their member",
        ),
        pytest.param(
            "PUT",
            "/api/v1/members/{karim}/rent-share",
            {"shares_rent": "true"},
            id="include their member in the rent",
        ),
    ],
)
def test_another_homes_room_or_member_answers_404(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, with Room A and Maruf; "Old
          Fort" has Karim and its own Karim's Room
    WHEN  the owner changes or removes Old Fort's room, moves Maruf into it,
          or moves Karim into Room A
    THEN  each answers 404, and Old Fort's room and Karim are unchanged
    """
    sign_up_owner(client, redis_client, clock)
    ids = {
        "our_room": add_room_a(client),
        "maruf": client.post("/api/v1/members", json=maruf_body()).json()["data"]["id"],
    }
    karim = member_of_old_fort(session)
    their_room = Room(home_id=karim.home_id, name="Karim's Room", beds=2)
    session.add(their_room)
    session.flush()
    session.add(
        RoomRent(
            home_id=karim.home_id,
            room_id=their_room.id,
            starts_on=date(2026, 1, 1),
            amount=Decimal("5000.00"),
        )
    )
    session.flush()
    ids |= {"their_room": str(their_room.id), "karim": str(karim.id)}

    response = client.request(
        method,
        path.format(**ids),
        json={key: str(value).format(**ids) for key, value in body.items()}
        if body
        else None,
    )

    assert response.status_code == 404
    session.refresh(their_room)
    assert (their_room.beds, their_room.archived_at) == (2, None)
    assert homes_service.room_of(session, karim, clock()) is None


OUR_RULES = {
    "deposit_months": 2,
    "notice_months": 2,
    "rent_basis": "by_room",
    "rent_split": "equal",
    "rent_gap_policy": "split_equally",
}


def test_owner_saves_the_home_rules_and_reads_them_back(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in, with no rules yet
    WHEN  PUT /api/v1/home/rules saves a 2-month deposit, 2-month notice, rent
          shared by room, rent changes shared equally and gaps split
          equally; then GET reads them
    THEN  GET first answers null, and afterwards the rules from 21 Nov 2026
    """
    sign_up_owner(client, redis_client, clock)
    before = client.get("/api/v1/home/rules")

    saved = client.put("/api/v1/home/rules", json=OUR_RULES)
    after = client.get("/api/v1/home/rules")

    assert (before.status_code, before.json().get("data")) == (200, None)
    assert saved.status_code == 200
    assert after.json()["data"] == OUR_RULES | {
        "starts_on": "2026-11-21",
        "rent_basis_change": None,
    }


def test_owner_shares_rent_equally_from_next_month(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" and three members in Room B, the landlord's
          rent ৳15,645, and rules By room from 21 Nov 2026
    WHEN  on 22 Nov the owner saves Everyone equally from next month, and
          Rooms is read that day and on 1 Dec
    THEN  on 22 Nov rent is still By room, with Equal from 1 Dec 2026; on
          1 Dec each of the 4 pays ৳3,911.25 and there is no gap
    """
    sign_up_owner(client, redis_client, clock)
    for name, phone in [
        ("Maruf", "+8801812345678"),
        ("Hijam", "+8801912345678"),
        ("Karim", "+8801512345678"),
    ]:
        client.post("/api/v1/members", json=maruf_body(name=name, contact=phone))
    members = client.get("/api/v1/members").json()["data"]
    people = [
        {"membership_id": each["id"], "starts_on": "2026-11-01"} for each in members
    ]
    client.post("/api/v1/rooms", json={"name": "Room B", "beds": 4, "people": people})
    client.patch("/api/v1/home", json={"rent": "15645"})
    client.put("/api/v1/home/rules", json=OUR_RULES | {"rent_basis": "by_room"})
    clock.advance(timedelta(days=1))

    client.put(
        "/api/v1/home/rules",
        json=OUR_RULES | {"rent_basis": "equal", "rent_basis_from": "next_month"},
    )
    before = client.get("/api/v1/rooms").json()["data"]
    clock.advance(timedelta(days=9))
    after = client.get("/api/v1/rooms").json()["data"]

    assert (before["rent_basis"], before["rent_basis_change"]) == (
        "by_room",
        {"rent_basis": "equal", "starts_on": "2026-12-01"},
    )
    assert {
        key: after[key]
        for key in ("rent_basis", "members", "share", "rent_gap", "rent_basis_change")
    } == {
        "rent_basis": "equal",
        "members": 4,
        "share": "3911.25",
        "rent_gap": None,
        "rent_basis_change": None,
    }


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"deposit_months": 13}, id="deposit over 12"),
        pytest.param({"notice_months": -1}, id="negative notice"),
        pytest.param({"deposit_months": 1.5}, id="half a month"),
        pytest.param({"rent_gap_policy": "landlord_pays"}, id="unknown policy"),
        pytest.param({"rent_basis": "by_bed"}, id="unknown rent basis"),
    ],
)
def test_save_rules_answers_422_for_bad_months_or_policy(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  PUT /api/v1/home/rules has 13 or -1 months, 1.5 months, or an
          unknown gap policy or way to share rent
    THEN  it answers 422 and no rules are saved
    """
    sign_up_owner(client, redis_client, clock)

    response = client.put("/api/v1/home/rules", json=OUR_RULES | changes)

    assert response.status_code == 422
    assert client.get("/api/v1/home/rules").json().get("data") is None


@pytest.mark.parametrize("role", [Role.MANAGER, Role.MEMBER])
def test_home_rules_answer_403_unless_the_owner_saves_them(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    role: Role,
) -> None:
    """
    GIVEN "Our Flat", and Hijam logged in as a manager or a member
    WHEN  Hijam saves the home rules
    THEN  it answers 403: only the owner saves them
    """
    sign_up_owner(client, redis_client, clock)
    log_in_as_new(client, session, redis_client, clock, role=role)

    response = client.put("/api/v1/home/rules", json=OUR_RULES)

    assert response.status_code == 403


def test_update_home_answers_200_with_the_changed_details(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in
    WHEN  PATCH /api/v1/home sets the address, lease start and landlord rent,
          and then sends an over-long address and a negative rent
    THEN  the first answers 200 with them; the others 422
    """
    sign_up_owner(client, redis_client, clock)

    changed = client.patch(
        "/api/v1/home",
        json={
            "address": "House 12, Road 5, Mirpur",
            "lease_started_on": "2025-01-01",
            "rent": "15645",
        },
    )
    too_long = client.patch("/api/v1/home", json={"address": "x" * 201})
    negative = client.patch("/api/v1/home", json={"rent": "-1"})

    assert changed.status_code == 200
    home = changed.json()["data"]
    assert (home["name"], home["address"], home["lease_started_on"], home["rent"]) == (
        "Our Flat",
        "House 12, Road 5, Mirpur",
        "2025-01-01",
        "15645.00",
    )
    assert (too_long.status_code, negative.status_code) == (422, 422)


def test_rooms_and_home_carry_the_landlord_rent_and_the_gap(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat": Room A at ৳6,670, the landlord's rent
          ৳15,645 and the landlord Nurul Hossain
    WHEN  GET /api/v1/rooms and GET /api/v1/home are read
    THEN  both carry the landlord's rent and the gap, -৳8,975; Home & landlord
          also carries the rooms' total and the landlord
    """
    sign_up_owner(client, redis_client, clock)
    add_room_a(client)
    client.patch("/api/v1/home", json={"rent": "15645"})
    client.put("/api/v1/home/landlord", json={"name": "Nurul Hossain", "methods": []})

    rooms = client.get("/api/v1/rooms").json()["data"]
    home = client.get("/api/v1/home").json()["data"]

    assert (rooms["landlord_rent"], rooms["rent_gap"]) == ("15645.00", "-8975.00")
    assert (home["rent"], home["rooms_total"], home["rent_gap"]) == (
        "15645.00",
        "6670.00",
        "-8975.00",
    )
    assert home["landlord"]["name"] == "Nurul Hossain"


@pytest.mark.parametrize(
    ("role", "method", "path"),
    [
        pytest.param(Role.MANAGER, "PATCH", "/api/v1/home", id="manager changes home"),
        pytest.param(
            Role.MANAGER, "PUT", "/api/v1/home/landlord", id="manager sets landlord"
        ),
        pytest.param(Role.MEMBER, "PATCH", "/api/v1/home", id="member changes home"),
        pytest.param(
            Role.MEMBER, "PUT", "/api/v1/home/landlord", id="member sets landlord"
        ),
    ],
)
def test_home_and_landlord_answer_403_unless_the_owner_changes_them(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    role: Role,
    method: str,
    path: str,
) -> None:
    """
    GIVEN "Our Flat", and Hijam logged in as a manager or a member
    WHEN  Hijam changes the home or its landlord
    THEN  it answers 403: only the owner changes them
    """
    sign_up_owner(client, redis_client, clock)
    log_in_as_new(client, session, redis_client, clock, role=role)

    response = client.request(
        method, path, json={"name": "Nurul Hossain", "methods": [], "rent": "1"}
    )

    assert response.status_code == 403


def test_owner_adds_a_home_photo_and_a_manager_cannot(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN the owner of "Our Flat" uploaded a photo of the home
    WHEN  they add it; then a manager adds one
    THEN  the owner's answers 201 with the photo listed, its link showing it;
          the manager's 403
    """
    sign_up_owner(client, redis_client, clock)
    photo = upload(client, "home_photo")

    added = client.post("/api/v1/home/photos", json={"attachment_ids": [photo]})
    log_in_as_new(client, session, redis_client, clock, role=Role.MANAGER)
    refused = client.post("/api/v1/home/photos", json={"attachment_ids": [photo]})

    assert added.status_code == 201
    [shown] = added.json()["data"]["photos"]
    assert shown["id"] == photo
    assert httpx2.get(shown["url"]).content == PNG
    assert refused.status_code == 403


def test_adding_no_home_photos_answers_422(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat"
    WHEN  they add home photos with an empty list
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)

    response = client.post("/api/v1/home/photos", json={"attachment_ids": []})

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("whose", "role", "status"),
    [
        pytest.param("ours", Role.OWNER, 201, id="the owner"),
        pytest.param("ours", Role.MEMBER, 403, id="a member"),
        pytest.param("Old Fort's", Role.OWNER, 404, id="another home's room"),
    ],
)
def test_room_photos_are_added_by_staff_of_its_home(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    clean_storage: str,
    whose: str,
    role: Role,
    status: int,
) -> None:
    """
    GIVEN Room A of "Our Flat", and a room of "Old Fort"
    WHEN  the owner adds a photo to Room A, a member does, or the owner adds
          one to Old Fort's room
    THEN  201 with the photo, its link showing it; 403; 404
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)
    photo = upload(client, "room_photo")
    if whose == "Old Fort's":
        theirs = Room(home_id=member_of_old_fort(session).home_id, name="Room 1")
        session.add(theirs)
        session.flush()
        room_id = str(theirs.id)
    if role == Role.MEMBER:
        log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.post(
        f"/api/v1/rooms/{room_id}/photos", json={"attachment_ids": [photo]}
    )

    assert response.status_code == status
    if status == 201:
        [shown] = response.json()["data"]["photos"]
        assert shown["id"] == photo
        assert httpx2.get(shown["url"]).content == PNG


def test_adding_no_room_photos_answers_422(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN Room A of "Our Flat"
    WHEN  the owner adds photos to it with an empty list
    THEN  it answers 422
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)

    response = client.post(
        f"/api/v1/rooms/{room_id}/photos", json={"attachment_ids": []}
    )

    assert response.status_code == 422


def test_removing_a_room_photo_answers_without_it(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN Room A has one photo
    WHEN  the owner removes it, then removes it again; then a member tries
    THEN  the first answers 200 with no photos; the second 404; the member 403
    """
    sign_up_owner(client, redis_client, clock)
    photo = upload(client, "room_photo")
    path = f"/api/v1/rooms/{add_room_a(client)}/photos"
    client.post(path, json={"attachment_ids": [photo]})

    removed = client.delete(f"{path}/{photo}")
    again = client.delete(f"{path}/{photo}")
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)
    refused = client.delete(f"{path}/{photo}")

    assert removed.status_code == 200
    assert removed.json()["data"]["photos"] == []
    assert (again.status_code, refused.status_code) == (404, 403)


def test_rooms_show_each_persons_photo_and_since_when(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN Maruf in Room A since November 2026, with a profile photo
    WHEN  the owner opens Rooms
    THEN  Room A lists him with the link to his photo and that month
    """
    sign_up_owner(client, redis_client, clock)
    maruf = client.post("/api/v1/members", json=maruf_body(room_id=add_room_a(client)))
    photo = upload(client, "profile_photo")
    maruf_id = maruf.json()["data"]["id"]
    client.put(f"/api/v1/members/{maruf_id}/photo", json={"attachment_id": photo})

    rooms = client.get("/api/v1/rooms")

    [person] = room_in(rooms, "Room A")["people"]
    assert (person["name"], person["since"]) == ("Maruf", "2026-11-01")
    assert httpx2.get(person["photo_url"]).content == PNG


@pytest.mark.parametrize("whose", ["home", "room"])
def test_a_photo_already_in_use_is_refused(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    clean_storage: str,
    whose: str,
) -> None:
    """
    GIVEN a photo added to "Our Flat", or to its Room A
    WHEN  the owner adds the same photo again
    THEN  it answers 400, saying to upload it again
    """
    sign_up_owner(client, redis_client, clock)
    path = "/api/v1/home/photos"
    if whose == "room":
        path = f"/api/v1/rooms/{add_room_a(client)}/photos"
    body = {"attachment_ids": [upload(client, f"{whose}_photo")]}
    client.post(path, json=body)

    again = client.post(path, json=body)

    assert (again.status_code, again.json()["message"]) == (
        400,
        "That photo is already in use; upload it again.",
    )


@pytest.mark.parametrize("kind", ["home photo", "room photo", "profile photo"])
def test_any_member_opens_home_room_and_profile_photos(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    clean_storage: str,
    kind: str,
) -> None:
    """
    GIVEN the owner of "Our Flat" added a home photo, a photo of Room A and
          their own profile photo
    WHEN  a member asks for the link to one of them
    THEN  it answers 200: these photos are for everyone in the home
    """
    sign_up_owner(client, redis_client, clock)
    room_id = add_room_a(client)
    photos = {
        "home photo": upload(client, "home_photo"),
        "room photo": upload(client, "room_photo"),
        "profile photo": upload(client, "profile_photo"),
    }
    client.post("/api/v1/home/photos", json={"attachment_ids": [photos["home photo"]]})
    client.post(
        f"/api/v1/rooms/{room_id}/photos",
        json={"attachment_ids": [photos["room photo"]]},
    )
    client.put("/api/v1/me/photo", json={"attachment_id": photos["profile photo"]})
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.get(f"/api/v1/attachments/{photos[kind]}/link")

    assert response.status_code == 200


def test_removing_a_home_photo_answers_without_it(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN "Our Flat" has one photo
    WHEN  the owner removes it, then removes it again
    THEN  the first answers 200 with no photos; the second 404
    """
    sign_up_owner(client, redis_client, clock)
    photo = upload(client, "home_photo")
    client.post("/api/v1/home/photos", json={"attachment_ids": [photo]})

    removed = client.delete(f"/api/v1/home/photos/{photo}")
    again = client.delete(f"/api/v1/home/photos/{photo}")

    assert removed.status_code == 200
    assert removed.json()["data"]["photos"] == []
    assert again.status_code == 404


def test_home_answers_a_member_200_with_the_public_fields_only(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN "Our Flat", with its address, lease and landlord's rent, and the
          landlord Nurul Hossain with a phone, an email and a photo
    WHEN  Hijam, a member, reads Home & landlord
    THEN  it answers 200 with the home's facts and the landlord's name; the
          phone, email and photo are nowhere in it
    """
    sign_up_owner(client, redis_client, clock)
    client.patch(
        "/api/v1/home",
        json={
            "address": "House 12, Road 5, Mirpur",
            "lease_started_on": "2025-01-01",
            "rent": "15645",
        },
    )
    landlord = client.put(
        "/api/v1/home/landlord",
        json={
            "name": "Nurul Hossain",
            "methods": [
                {"kind": "phone", "value": "01711-234567"},
                {"kind": "email", "value": "nurul@example.com"},
            ],
        },
    ).json()["data"]["id"]
    photo_id = upload(client, "contact_photo")
    client.put(f"/api/v1/contacts/{landlord}/photo", json={"attachment_id": photo_id})
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.get("/api/v1/home")

    assert (response.status_code, response.json()["message"]) == (200, "Home")
    home = response.json()["data"]
    assert home == {
        "name": "Our Flat",
        "code": home["code"],
        "address": "House 12, Road 5, Mirpur",
        "lease_started_on": "2025-01-01",
        "rent": "15645.00",
        "rents": [
            {
                "starts_on": "2026-11-01",
                "amount": "15645.00",
                "difference": None,
                "reason": None,
                "coming": False,
            }
        ],
        "landlord_name": "Nurul Hossain",
        "photos": [],
    }
    assert photo_id not in response.text


@pytest.mark.parametrize("path", ["rooms", "home/rules"])
def test_rooms_and_rules_answer_a_member_200_with_what_the_owner_gets(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    path: str,
) -> None:
    """
    GIVEN "Our Flat" with Room A, the landlord's rent and the home rules
    WHEN  the owner, and then Hijam, a member, reads Rooms or Home rules
    THEN  Hijam gets 200 with the same answer
    """
    sign_up_owner(client, redis_client, clock)
    add_room_a(client)
    client.patch("/api/v1/home", json={"rent": "15645"})
    client.put("/api/v1/home/rules", json=OUR_RULES)
    owners = client.get(f"/api/v1/{path}").json()["data"]
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.get(f"/api/v1/{path}")

    assert response.status_code == 200
    assert owners is not None
    assert response.json()["data"] == owners


def test_member_reads_the_home_settings_without_private_details(
    client: TestClient, session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" with rules, Room A, Maruf (a phone), and the landlord
          Nurul Hossain (a phone and an email), whom Landlord rent is paid to
    WHEN  Hijam, a member, opens Home & landlord, Rooms, Members, Home rules
          and Bills
    THEN  each answers 200 with its names; no answer has the landlord's phone
          or email, and Maruf's phone is in Members only (Phase 3b)
    """
    sign_up_owner(client, redis_client, clock)
    client.put("/api/v1/home/rules", json=OUR_RULES)
    add_room_a(client)
    client.post("/api/v1/members", json=maruf_body())
    client.put(
        "/api/v1/home/landlord",
        json={
            "name": "Nurul Hossain",
            "methods": [
                {"kind": "phone", "value": "01711-234567"},
                {"kind": "email", "value": "nurul@example.com"},
            ],
        },
    )
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    home, rooms, members, rules, bills = (
        client.get(f"/api/v1/{path}")
        for path in ("home", "rooms", "members", "home/rules", "bill-categories")
    )

    answers = (home, rooms, members, rules, bills)
    assert [answer.status_code for answer in answers] == [200] * 5
    assert "Nurul Hossain" in home.text
    assert "Room A" in rooms.text
    assert "Maruf" in members.text
    assert rules.json()["data"]["deposit_months"] == 2
    assert "Landlord rent" in bills.text
    # Phones are sent as +8801711234567 or shown as 01711-234567.
    everything = "".join(answer.text for answer in answers).replace("-", "")
    for private in ("1711234567", "nurul@example.com"):
        assert private not in everything
    # Phase 3b: a member sees the current members' phones, on Members only.
    others = "".join(answer.text for answer in (home, rooms, rules, bills))
    assert "1812345678" in members.text and "1812345678" not in others


def test_owner_raises_the_landlord_rent_from_next_month(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" on 21 Nov 2026, with Room A at ৳6,670 and
          the landlord's rent ৳15,645
    WHEN  they change the landlord's rent to ৳16,645 from December, and Rooms
          is read that day and on 1 Dec
    THEN  Home & landlord lists both rents with the difference and the reason;
          November still compares with ৳15,645, and December with ৳16,645
    """
    sign_up_owner(client, redis_client, clock)
    add_room_a(client)
    client.patch("/api/v1/home", json={"rent": "15645"})

    changed = client.post(
        "/api/v1/home/rent-changes",
        json={
            "amount": "16645",
            "starts_on": "2026-12-01",
            "reason": "Yearly increase",
        },
    )
    november = client.get("/api/v1/rooms").json()["data"]
    clock.advance(timedelta(days=10))
    december = client.get("/api/v1/rooms").json()["data"]

    assert changed.status_code == 201
    home = changed.json()["data"]
    assert home["rent"] == "15645.00"
    assert home["rents"] == [
        {
            "starts_on": "2026-12-01",
            "amount": "16645.00",
            "difference": "1000.00",
            "reason": "Yearly increase",
            "coming": True,
        },
        {
            "starts_on": "2026-11-01",
            "amount": "15645.00",
            "difference": None,
            "reason": None,
            "coming": False,
        },
    ]
    assert (november["landlord_rent"], november["rent_gap"]) == ("15645.00", "-8975.00")
    assert (december["landlord_rent"], december["rent_gap"]) == ("16645.00", "-9975.00")


JANUARY_RENT = {"amount": "21000", "starts_on": "2027-01-01", "reason": "Yearly"}


@pytest.mark.parametrize("role", [Role.MANAGER, Role.MEMBER])
def test_rent_changes_answer_403_unless_the_owner_makes_them(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    role: Role,
) -> None:
    """
    GIVEN "Our Flat" with its landlord's rent, and Hijam, a manager or a member
    WHEN  Hijam changes the landlord's rent from January
    THEN  it answers 403
    """
    sign_up_owner(client, redis_client, clock)
    client.patch("/api/v1/home", json={"rent": "20000"})
    log_in_as_new(client, session, redis_client, clock, role=role)

    response = client.post("/api/v1/home/rent-changes", json=JANUARY_RENT)

    assert response.status_code == 403


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"amount": "-1"}, id="negative rent"),
        pytest.param({"reason": "  "}, id="blank reason"),
    ],
)
def test_rent_changes_answer_422_for_a_bad_rent_or_reason(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    changes: dict[str, str],
) -> None:
    """
    GIVEN the owner of "Our Flat", with its landlord's rent
    WHEN  they change it to a negative rent, or give a blank reason
    THEN  it answers 422 and the rent history stays as it was
    """
    sign_up_owner(client, redis_client, clock)
    client.patch("/api/v1/home", json={"rent": "20000"})

    response = client.post("/api/v1/home/rent-changes", json=JANUARY_RENT | changes)

    assert response.status_code == 422
    assert len(client.get("/api/v1/home").json()["data"]["rents"]) == 1


@pytest.mark.parametrize(
    ("role", "status", "rents"),
    [
        pytest.param(Role.OWNER, 200, 1, id="owner"),
        pytest.param(Role.MANAGER, 403, 2, id="manager"),
    ],
)
def test_removing_a_rent_change_answers_the_owner_without_it(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    role: Role,
    status: int,
    rents: int,
) -> None:
    """
    GIVEN "Our Flat", whose landlord's rent changes from January 2027
    WHEN  the owner, or Hijam, a manager, removes that change
    THEN  the owner gets 200 with one rent left; Hijam 403, and both rents stay
    """
    sign_up_owner(client, redis_client, clock)
    client.patch("/api/v1/home", json={"rent": "20000"})
    client.post("/api/v1/home/rent-changes", json=JANUARY_RENT)
    if role == Role.MANAGER:
        log_in_as_new(client, session, redis_client, clock, role=role)

    response = client.delete("/api/v1/home/rent-changes/2027-01-01")

    assert response.status_code == status
    home = client.get("/api/v1/home").json()["data"]
    assert len(home["rents"]) == rents
    if status == 200:
        assert response.json()["data"]["rents"] == home["rents"]


def test_rules_from_next_month_answer_the_waiting_change(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat", which shares rent by room
    WHEN  PUT /api/v1/home/rules chooses Everyone equally from next month, and
          then from an unknown month
    THEN  the first answers 200 with the change waiting for 1 Dec 2026; the
          second 422
    """
    sign_up_owner(client, redis_client, clock)
    client.put("/api/v1/home/rules", json=OUR_RULES)
    equal = OUR_RULES | {"rent_basis": "equal", "rent_basis_from": "next_month"}

    waiting = client.put("/api/v1/home/rules", json=equal)
    unknown = client.put(
        "/api/v1/home/rules", json=equal | {"rent_basis_from": "next_year"}
    )

    assert waiting.status_code == 200
    assert waiting.json()["data"]["rent_basis_change"] == {
        "rent_basis": "equal",
        "starts_on": "2026-12-01",
    }
    assert unknown.status_code == 422
