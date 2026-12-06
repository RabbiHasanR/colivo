from datetime import date

import httpx2
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlmodel import Session

from app.modules.accounts.models import Role
from app.modules.contacts.models import Contact, HomeContactKind
from tests.accounts.test_api import (
    log_in_as_new,
    log_in_with,
    maruf_body,
    member_of_old_fort,
    sign_up_owner,
)
from tests.conftest import PNG, FakeNotifier, MovableClock, upload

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


def test_contact_is_added_with_its_photo_and_documents_in_one_request(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat" uploaded a photo, nid.png and note.png
    WHEN  POST /api/v1/contacts adds Rahima Begum, the cook, with all three
    THEN  it answers 201 with her photo and both documents, in order, and
          Contacts lists her the same
    """
    sign_up_owner(client, redis_client, clock)
    photo = upload(client, "contact_photo")
    nid = upload(client, "contact_document", filename="nid.png")
    note = upload(client, "contact_document", filename="note.png")

    added = client.post(
        "/api/v1/contacts", json=rahima(photo_id=photo, document_ids=[nid, note])
    )
    [listed] = client.get("/api/v1/contacts").json()["data"]

    assert added.status_code == 201
    cook = added.json()["data"]
    assert [each["filename"] for each in cook["documents"]] == ["nid.png", "note.png"]
    assert httpx2.get(cook["photo_url"]).content == PNG
    assert listed["documents"] == cook["documents"]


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


def test_reactivate_contact_answers_200_with_the_contact(
    client: TestClient, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in; Rahima Begum left on 20 Nov 2026
    WHEN  POST /api/v1/contacts/{id}/reactivate brings her back
    THEN  it answers 200 with her, no end date, and her first start date
    """
    sign_up_owner(client, redis_client, clock)
    contact_id = add_rahima(client)
    client.post(f"/api/v1/contacts/{contact_id}/end", json={"ended_on": "2026-11-20"})

    response = client.post(f"/api/v1/contacts/{contact_id}/reactivate")

    assert response.status_code == 200
    back = response.json()["data"]
    assert (back["id"], back["started_on"], back["ended_on"]) == (
        contact_id,
        "2026-10-01",
        None,
    )


def test_a_member_sees_current_contacts_names_kinds_and_phones_only(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
) -> None:
    """
    GIVEN "Our Flat": the landlord, Rahima Begum (cook), and Salma (cook, left)
    WHEN  Hijam, a member, reads the contacts, and then the past ones
    THEN  he gets only Rahima, with her name, kind and phone, and no email,
          account ID or note; past contacts are 403
    """
    sign_up_owner(client, redis_client, clock)
    client.put("/api/v1/home/landlord", json={"name": "Nurul Hossain", "methods": []})
    add_rahima(client)
    salma = client.post(
        "/api/v1/contacts",
        json=rahima(name="Salma Khatun", methods=[], started_on="2026-03-01"),
    ).json()["data"]["id"]
    client.post(f"/api/v1/contacts/{salma}/end", json={"ended_on": "2026-09-30"})
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    current = client.get("/api/v1/contacts")
    past = client.get("/api/v1/contacts", params={"status": "past"})

    [cook] = current.json()["data"]
    assert set(cook) == {"id", "kind", "name", "phones", "photo_url"}
    assert (cook["name"], cook["kind"]) == ("Rahima Begum", "cook")
    assert [phone["shown"] for phone in cook["phones"]] == ["01911-223344"]
    assert past.status_code == 403


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        pytest.param("POST", "/api/v1/contacts", rahima(), id="add"),
        pytest.param("PATCH", "/api/v1/contacts/{id}", {"note": "Hi"}, id="change"),
        pytest.param(
            "POST", "/api/v1/contacts/{id}/end", {"ended_on": "2026-11-20"}, id="end"
        ),
        pytest.param("POST", "/api/v1/contacts/{id}/reactivate", {}, id="bring back"),
    ],
)
def test_contacts_answer_403_for_a_member(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    path: str,
    body: dict[str, object],
) -> None:
    """
    GIVEN "Our Flat" with Rahima Begum, the cook, and Hijam logged in as a member
    WHEN  Hijam adds a contact, changes Rahima, marks her as left or brings her
          back
    THEN  each answers 403
    """
    sign_up_owner(client, redis_client, clock)
    contact_id = add_rahima(client)
    log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.request(method, path.format(id=contact_id), json=body)

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        pytest.param("PATCH", "/api/v1/contacts/{id}", {"note": "Hi"}, id="change"),
        pytest.param(
            "POST", "/api/v1/contacts/{id}/end", {"ended_on": "2026-11-20"}, id="end"
        ),
        pytest.param("POST", "/api/v1/contacts/{id}/reactivate", {}, id="bring back"),
    ],
)
def test_another_homes_contact_answers_404_and_is_never_listed(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    method: str,
    path: str,
    body: dict[str, object],
) -> None:
    """
    GIVEN the owner of "Our Flat" is logged in; "Old Fort" has its own cook
    WHEN  the owner changes Old Fort's cook, marks her as left or brings her back
    THEN  it answers 404, she is unchanged, and Our Flat's list never has her
    """
    sign_up_owner(client, redis_client, clock)
    karim = member_of_old_fort(session)
    their_cook = Contact(
        home_id=karim.home_id,
        kind=HomeContactKind.COOK,
        name="Old Fort Cook",
        started_on=date(2026, 1, 1),
    )
    session.add(their_cook)
    session.flush()

    response = client.request(method, path.format(id=their_cook.id), json=body)

    assert response.status_code == 404
    session.refresh(their_cook)
    assert (their_cook.note, their_cook.ended_on) == (None, None)
    assert client.get("/api/v1/contacts").json().get("data", []) == []


def test_staff_set_a_contacts_photo_and_add_a_document(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN the owner of "Our Flat" added Rahima Begum, the cook
    WHEN  they set her photo, then add her NID as a document
    THEN  the photo answers 200 with a photo link; the document 201 with it
          listed by name
    """
    sign_up_owner(client, redis_client, clock)
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]
    photo = upload(client, "contact_photo")
    nid = upload(client, "contact_document", filename="nid.png")

    with_photo = client.put(
        f"/api/v1/contacts/{cook_id}/photo", json={"attachment_id": photo}
    )
    with_nid = client.post(
        f"/api/v1/contacts/{cook_id}/documents", json={"attachment_ids": [nid]}
    )

    assert with_photo.status_code == 200
    assert httpx2.get(with_photo.json()["data"]["photo_url"]).content == PNG
    assert with_nid.status_code == 201
    assert [doc["filename"] for doc in with_nid.json()["data"]["documents"]] == [
        "nid.png"
    ]


@pytest.mark.parametrize(
    ("who", "method", "path", "body", "status"),
    [
        pytest.param(
            "member", "PUT", "photo", {"attachment_id": None}, 403, id="member photo"
        ),
        pytest.param(
            "member",
            "POST",
            "documents",
            {"attachment_ids": ["01a1fd00-0000-7000-8000-000000000001"]},
            403,
            id="member document",
        ),
        pytest.param(
            "owner",
            "POST",
            "documents",
            {"attachment_ids": ["01a1fd00-0000-7000-8000-000000000001"]},
            404,
            id="another home's contact",
        ),
        pytest.param(
            "owner", "POST", "documents", {"attachment_ids": []}, 422, id="no files"
        ),
    ],
)
def test_contact_files_answer_403_404_and_422(
    client: TestClient,
    session: Session,
    redis_client: Redis,
    clock: MovableClock,
    who: str,
    method: str,
    path: str,
    body: dict[str, object],
    status: int,
) -> None:
    """
    GIVEN "Our Flat" with Rahima Begum, the cook; "Old Fort" with its own cook
    WHEN  a member changes Rahima's files; the owner adds a document to Old
          Fort's cook; or sends no files
    THEN  they answer 403, 404 and 422
    """
    sign_up_owner(client, redis_client, clock)
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]
    if status == 404:
        karim = member_of_old_fort(session)
        theirs = Contact(
            home_id=karim.home_id,
            kind=HomeContactKind.COOK,
            name="Amena",
            started_on=date(2026, 1, 1),
        )
        session.add(theirs)
        session.flush()
        cook_id = str(theirs.id)
    if who == "member":
        log_in_as_new(client, session, redis_client, clock, role=Role.MEMBER)

    response = client.request(method, f"/api/v1/contacts/{cook_id}/{path}", json=body)

    assert response.status_code == status


def nurul_as_landlord(client: TestClient) -> str:
    """The logged-in owner saves Nurul Hossain as the landlord; returns his id."""
    return client.put(
        "/api/v1/home/landlord",
        json={
            "name": "Nurul Hossain",
            "methods": [{"kind": "phone", "value": "01711234567", "label": "Mobile"}],
        },
    ).json()["data"]["id"]


@pytest.mark.parametrize(
    ("file", "viewer", "status"),
    [
        pytest.param("cook document", "member", 403, id="a document, member"),
        pytest.param("cook document", "manager", 200, id="a document, manager"),
        pytest.param("cook photo", "member", 200, id="the cook's photo, member"),
        pytest.param(
            "landlord photo", "member", 403, id="the landlord's photo, member"
        ),
    ],
)
def test_contact_files_open_only_for_whom_they_are(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
    file: str,
    viewer: str,
    status: int,
) -> None:
    """
    GIVEN "Our Flat": the cook Rahima with a photo and a document, the
          landlord Nurul with a photo; Hijam is a manager or a member
    WHEN  Hijam asks for the link to one of those files
    THEN  documents open for staff only; the cook's photo for any member;
          the landlord's photo not for a member
    """
    sign_up_owner(client, redis_client, clock)
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]
    landlord_id = nurul_as_landlord(client)
    files = {
        "cook photo": upload(client, "contact_photo"),
        "landlord photo": upload(client, "contact_photo"),
        "cook document": upload(client, "contact_document"),
    }
    client.put(
        f"/api/v1/contacts/{cook_id}/photo", json={"attachment_id": files["cook photo"]}
    )
    client.put(
        f"/api/v1/contacts/{landlord_id}/photo",
        json={"attachment_id": files["landlord photo"]},
    )
    client.post(
        f"/api/v1/contacts/{cook_id}/documents",
        json={"attachment_ids": [files["cook document"]]},
    )
    client.post(
        "/api/v1/members",
        json=maruf_body(name="Hijam Shusil", contact=HIJAM_PHONE, role=viewer),
    )
    log_in_with(client, notifier, HIJAM_PHONE, HIJAM_E164)

    response = client.get(f"/api/v1/attachments/{files[file]}/link")

    assert response.status_code == status


def test_a_member_sees_a_contacts_photo_but_not_their_documents(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN Rahima Begum, the cook, with a photo and a document; Maruf, a member
    WHEN  Maruf reads the home's contacts
    THEN  Rahima comes with a link to her photo, and no documents
    """
    sign_up_owner(client, redis_client, clock)
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]
    photo = upload(client, "contact_photo")
    client.put(f"/api/v1/contacts/{cook_id}/photo", json={"attachment_id": photo})
    document = upload(client, "contact_document")
    client.post(
        f"/api/v1/contacts/{cook_id}/documents", json={"attachment_ids": [document]}
    )
    client.post("/api/v1/members", json=maruf_body())
    log_in_with(client, notifier, "01812 345678", "+8801812345678")

    [cook] = client.get("/api/v1/contacts").json()["data"]

    assert httpx2.get(cook["photo_url"]).content == PNG
    assert "documents" not in cook


def test_removing_a_contact_document_answers_without_it(
    client: TestClient, redis_client: Redis, clock: MovableClock, clean_storage: str
) -> None:
    """
    GIVEN Rahima Begum, the cook, with one document
    WHEN  the owner removes it, then removes it again
    THEN  the first answers 200 with no documents; the second 404
    """
    sign_up_owner(client, redis_client, clock)
    cook_id = client.post("/api/v1/contacts", json=rahima()).json()["data"]["id"]
    nid = upload(client, "contact_document")
    client.post(f"/api/v1/contacts/{cook_id}/documents", json={"attachment_ids": [nid]})

    removed = client.delete(f"/api/v1/contacts/{cook_id}/documents/{nid}")
    again = client.delete(f"/api/v1/contacts/{cook_id}/documents/{nid}")

    assert removed.status_code == 200
    assert removed.json()["data"]["documents"] == []
    assert again.status_code == 404


# A tiny PDF, for documents.
LEASE_PDF = (
    b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"
)


def test_owner_adds_the_lease_and_only_staff_can_view_it(
    client: TestClient,
    redis_client: Redis,
    notifier: FakeNotifier,
    clock: MovableClock,
    clean_storage: str,
) -> None:
    """
    GIVEN "Our Flat", with Nurul Hossain as its landlord, Hijam as a manager
          and Maruf as a member
    WHEN  the owner uploads "Lease agreement.pdf" and adds it to Nurul
    THEN  Nurul's documents list it; Hijam can open it, Maruf can't (403)
    """
    sign_up_owner(client, redis_client, clock)
    nurul_id = nurul_as_landlord(client)
    client.post(
        "/api/v1/members",
        json=maruf_body(name="Hijam Shusil", contact=HIJAM_PHONE, role="manager"),
    )
    client.post("/api/v1/members", json=maruf_body())
    lease = upload(
        client,
        "contact_document",
        content=LEASE_PDF,
        content_type="application/pdf",
        filename="Lease agreement.pdf",
    )

    added = client.post(
        f"/api/v1/contacts/{nurul_id}/documents", json={"attachment_ids": [lease]}
    )
    log_in_with(client, notifier, HIJAM_PHONE, HIJAM_E164)
    hijam_opens = client.get(f"/api/v1/attachments/{lease}/link")
    log_in_with(client, notifier, "01812 345678", "+8801812345678")
    maruf_opens = client.get(f"/api/v1/attachments/{lease}/link")

    assert added.status_code == 201
    assert [doc["filename"] for doc in added.json()["data"]["documents"]] == [
        "Lease agreement.pdf"
    ]
    assert hijam_opens.status_code == 200
    assert httpx2.get(hijam_opens.json()["data"]["url"]).content == LEASE_PDF
    assert maruf_opens.status_code == 403


@pytest.mark.parametrize("how", ["adding a contact", "adding a document"])
def test_a_document_already_on_another_contact_is_refused(
    client: TestClient,
    redis_client: Redis,
    clock: MovableClock,
    clean_storage: str,
    how: str,
) -> None:
    """
    GIVEN Rahima Begum, the cook, with her NID as a document
    WHEN  the owner adds SpeedNet with the same file, or adds it to SpeedNet
    THEN  it answers 400, and only Rahima has it
    """
    sign_up_owner(client, redis_client, clock)
    nid = upload(client, "contact_document", filename="nid.png")
    client.post("/api/v1/contacts", json=rahima(document_ids=[nid]))
    speednet = rahima(name="SpeedNet", kind="internet", methods=[])

    if how == "adding a contact":
        speednet["document_ids"] = [nid]
        response = client.post("/api/v1/contacts", json=speednet)
    else:
        added = client.post("/api/v1/contacts", json=speednet).json()["data"]
        response = client.post(
            f"/api/v1/contacts/{added['id']}/documents", json={"attachment_ids": [nid]}
        )

    assert (response.status_code, response.json()["message"]) == (
        400,
        "That file is already on a contact; upload it again.",
    )
    listed = client.get("/api/v1/contacts").json()["data"]
    having_it = [each["name"] for each in listed if each["documents"]]
    assert having_it == ["Rahima Begum"]
