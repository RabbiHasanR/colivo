from datetime import date

import pytest
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership
from app.modules.contacts import service
from app.modules.contacts.models import Contact, ContactMethod, HomeContactKind
from app.modules.contacts.schemas import (
    ContactEndIn,
    ContactIn,
    ContactPatch,
    ContactStatus,
    LandlordIn,
)
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes import service as homes_service
from app.modules.homes.schemas import HomeDetailsPatch
from tests.conftest import MovableClock


def methods_of(
    session: Session, contact: Contact
) -> list[tuple[str, str, str | None, bool]]:
    """A contact's phones and emails, in order: (kind, value, label, primary)."""
    rows = session.exec(
        select(ContactMethod)
        .where(ContactMethod.contact_id == contact.id)
        .order_by(col(ContactMethod.created_at), col(ContactMethod.id))
    ).all()
    return [(row.kind, row.value, row.label, row.is_primary) for row in rows]


def nurul(**changes: object) -> LandlordIn:
    """Nurul Hossain, the landlord, with a phone and a bKash number."""
    fields: dict[str, object] = {
        "name": "Nurul Hossain",
        "methods": [
            {"kind": "phone", "value": "01711-234567", "label": "Mobile"},
            {"kind": "phone", "value": "01811-765432", "label": "bKash"},
        ],
    }
    return LandlordIn.model_validate(fields | changes)


def test_owner_sets_the_landlord_then_changes_them(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", whose lease started on 1 Jan 2025, with no landlord yet
    WHEN  the owner saves Nurul Hossain as the landlord, then adds his email
    THEN  the home has one landlord contact, since 1 Jan 2025, now with two
          phones and the email; both saves are in the history
    """
    homes_service.update_home_details(
        session, owner, HomeDetailsPatch(lease_started_on=date(2025, 1, 1)), clock()
    )

    first = service.set_landlord(session, owner, nurul(), clock())
    second = service.set_landlord(
        session,
        owner,
        nurul(
            methods=[
                {"kind": "phone", "value": "01711-234567", "label": "Mobile"},
                {"kind": "phone", "value": "01811-765432", "label": "bKash"},
                {"kind": "email", "value": "Nurul.Hossain@Example.com"},
            ]
        ),
        clock(),
    )

    assert second.id == first.id
    landlords = session.exec(
        select(Contact).where(
            Contact.home_id == owner.home_id, Contact.kind == HomeContactKind.LANDLORD
        )
    ).all()
    assert [(each.name, each.started_on) for each in landlords] == [
        ("Nurul Hossain", date(2025, 1, 1))
    ]
    assert [
        (kind, value, label) for kind, value, label, _ in methods_of(session, second)
    ] == [
        ("phone", "+8801711234567", "Mobile"),
        ("phone", "+8801811765432", "bKash"),
        ("email", "nurul.hossain@example.com", None),
    ]
    changes = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.CONTACT, ChangeLog.entity_id == first.id
        )
    ).all()
    assert len(changes) == 2


def rahima(**changes: object) -> ContactIn:
    """Rahima Begum, the cook since 1 Oct 2026, with a phone and an email."""
    fields: dict[str, object] = {
        "kind": "cook",
        "name": "Rahima Begum",
        "started_on": date(2026, 10, 1),
        "note": "Comes 11 am and 7 pm, off on Friday",
        "methods": [
            {"kind": "phone", "value": "01911-223344", "label": "Mobile"},
            {"kind": "email", "value": "Rahima@Example.com"},
        ],
    }
    return ContactIn.model_validate(fields | changes)


def test_owner_adds_a_contact_with_phones_emails_and_details(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  the owner adds SpeedNet, the internet provider since 1 Jan 2025,
          with customer ID SN-20417, a note, a support line and an email
    THEN  it is a current contact with those details; its phone is in
          E.164 and its email in lower case, labels kept
    """
    added = service.add_contact(
        session,
        owner,
        rahima(
            kind="internet",
            name="SpeedNet",
            started_on=date(2025, 1, 1),
            account_ref="SN-20417",
            note="40 Mbps",
            methods=[
                {"kind": "phone", "value": "09612-000111", "label": "Support"},
                {"kind": "email", "value": "Support@SpeedNet.example"},
            ],
        ),
        clock(),
    )

    contact = session.get_one(Contact, added.id)
    assert (
        contact.kind,
        contact.name,
        contact.started_on,
        contact.ended_on,
        contact.account_ref,
        contact.note,
    ) == ("internet", "SpeedNet", date(2025, 1, 1), None, "SN-20417", "40 Mbps")
    assert [
        (kind, value, label) for kind, value, label, _ in methods_of(session, contact)
    ] == [
        ("phone", "+8809612000111", "Support"),
        ("email", "support@speednet.example", None),
    ]


def test_the_landlord_cannot_be_added_as_a_contact(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  the owner adds a contact of kind "landlord"
    THEN  it is refused with 400 "Add the landlord on Home & landlord."
    """
    with pytest.raises(HTTPException) as refused:
        service.add_contact(
            session, owner, rahima(kind="landlord", name="Nurul Hossain"), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Add the landlord on Home & landlord.",
    )


@pytest.mark.parametrize(
    ("chosen", "primary_phone"),
    [
        pytest.param(None, "+8801711234567", id="none chosen: the first"),
        pytest.param(1, "+8801811765432", id="the second chosen"),
    ],
)
def test_the_first_phone_and_email_are_primary_unless_another_is_chosen(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    chosen: int | None,
    primary_phone: str,
) -> None:
    """
    GIVEN two phones and one email for a new contact
    WHEN  they are saved with no primary chosen, or the second phone chosen
    THEN  the first phone, or the chosen one, is the primary phone; the email
          is the primary email
    """
    phones: list[dict[str, object]] = [
        {"kind": "phone", "value": "01711-234567"},
        {"kind": "phone", "value": "01811-765432"},
    ]
    if chosen is not None:
        phones[chosen]["is_primary"] = True

    added = service.add_contact(
        session,
        owner,
        rahima(methods=[*phones, {"kind": "email", "value": "rahima@example.com"}]),
        clock(),
    )

    primaries = [
        (kind, value)
        for kind, value, _, primary in methods_of(session, added)
        if primary
    ]
    assert primaries == [("phone", primary_phone), ("email", "rahima@example.com")]


def test_editing_a_contact_replaces_its_phones_and_keeps_the_old_in_history(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook, with one phone and an email
    WHEN  the owner changes her note and replaces her phone with a new one
    THEN  she has the new phone (and no email), the new note, and the
          history keeps the old note and phones and emails
    """
    cook = service.add_contact(session, owner, rahima(), clock())

    service.update_contact(
        session,
        owner,
        cook.id,
        ContactPatch.model_validate(
            {
                "note": "Comes at 10 am",
                "methods": [{"kind": "phone", "value": "01711-000000", "label": "New"}],
            }
        ),
    )

    assert session.get_one(Contact, cook.id).note == "Comes at 10 am"
    assert [(kind, value) for kind, value, _, _ in methods_of(session, cook)] == [
        ("phone", "+8801711000000")
    ]
    change = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == cook.id, ChangeLog.action == ChangeAction.UPDATE
        )
    ).one()
    assert change.old_values is not None
    assert change.old_values["note"] == "Comes 11 am and 7 pm, off on Friday"
    assert [each["value"] for each in change.old_values["methods"]] == [
        "+8801911223344",
        "rahima@example.com",
    ]


@pytest.mark.parametrize(
    ("whom", "detail"),
    [
        pytest.param(
            "landlord", "Change the landlord on Home & landlord.", id="landlord"
        ),
        pytest.param(
            "left", "They've left; their details stay as they were.", id="left"
        ),
        pytest.param(
            "made landlord", "Add the landlord on Home & landlord.", id="made landlord"
        ),
    ],
)
def test_the_landlord_or_a_contact_who_left_cannot_be_edited_here(
    session: Session, owner: Membership, clock: MovableClock, whom: str, detail: str
) -> None:
    """
    GIVEN the landlord Nurul Hossain, and Rahima Begum, the cook
    WHEN  the landlord is edited as a contact, Rahima is edited after she
          left, or Rahima is made the landlord
    THEN  it is refused with 400 and why
    """
    if whom == "landlord":
        target = service.set_landlord(session, owner, nurul(), clock())
    else:
        target = service.add_contact(session, owner, rahima(), clock())
    if whom == "left":
        target.ended_on = date(2026, 11, 20)
        session.flush()
    patch = (
        ContactPatch(kind=HomeContactKind.LANDLORD)
        if whom == "made landlord"
        else ContactPatch(note="Hi")
    )

    with pytest.raises(HTTPException) as refused:
        service.update_contact(session, owner, target.id, patch)

    assert (refused.value.status_code, refused.value.detail) == (400, detail)


def test_marking_a_contact_as_left_moves_them_to_past(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook since 1 Oct 2026
    WHEN  the owner marks her as left on 20 Nov 2026
    THEN  she is no longer current but listed under Past, with her details
          kept; the history keeps the end date
    """
    cook = service.add_contact(session, owner, rahima(), clock())

    service.end_contact(
        session, owner, cook.id, ContactEndIn(ended_on=date(2026, 11, 20)), clock()
    )

    current = service.list_contacts(session, owner, ContactStatus.CURRENT)
    past = service.list_contacts(session, owner, ContactStatus.PAST)
    assert current == []
    assert [(each.name, each.ended_on, len(each.methods)) for each in past] == [
        ("Rahima Begum", date(2026, 11, 20), 2)
    ]
    change = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == cook.id, ChangeLog.action == ChangeAction.UPDATE
        )
    ).one()
    assert change.new_values == {"ended_on": "2026-11-20"}


@pytest.mark.parametrize(
    ("whom", "ended_on", "detail"),
    [
        pytest.param(
            "cook",
            date(2026, 9, 30),
            "They can't leave before they started.",
            id="before the start",
        ),
        pytest.param(
            "cook", date(2026, 11, 22), "Leaving is today or earlier.", id="future"
        ),
        pytest.param(
            "left",
            date(2026, 11, 21),
            "They've left; their details stay as they were.",
            id="twice",
        ),
        pytest.param(
            "landlord",
            date(2026, 11, 21),
            "Change the landlord on Home & landlord.",
            id="landlord",
        ),
    ],
)
def test_leaving_is_refused_before_the_start_in_the_future_twice_or_for_the_landlord(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    whom: str,
    ended_on: date,
    detail: str,
) -> None:
    """
    GIVEN Rahima Begum, the cook since 1 Oct 2026, and the landlord; today is
          21 Nov 2026 in Dhaka
    WHEN  Rahima is marked as left on 30 Sep or 22 Nov, or a second time, or
          the landlord is marked as left
    THEN  it is refused with 400 and why
    """
    if whom == "landlord":
        target = service.set_landlord(session, owner, nurul(), clock())
    else:
        target = service.add_contact(session, owner, rahima(), clock())
    if whom == "left":
        target.ended_on = date(2026, 11, 20)
        session.flush()

    with pytest.raises(HTTPException) as refused:
        service.end_contact(
            session, owner, target.id, ContactEndIn(ended_on=ended_on), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (400, detail)
