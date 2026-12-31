from collections.abc import Callable
from datetime import date

import pytest
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, Role
from app.modules.bills.models import BillCategory, BillClass
from app.modules.contacts import service
from app.modules.contacts.models import (
    Contact,
    ContactDocument,
    ContactMethod,
    HomeContactKind,
)
from app.modules.contacts.schemas import (
    ContactEndIn,
    ContactIn,
    ContactOut,
    ContactPatch,
    ContactStatus,
    LandlordIn,
)
from app.modules.files.models import Attachment, AttachmentPurpose, AttachmentStatus
from app.modules.files.schemas import DocumentsIn, PhotoIn
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes import service as homes_service
from app.modules.homes.schemas import HomeDetailsPatch
from tests.accounts.test_api import member_of_old_fort
from tests.conftest import MovableClock, a_file, new_member, queries_of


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


@pytest.mark.parametrize(
    ("lease_started_on", "since"),
    [
        pytest.param(date(2025, 1, 1), date(2025, 1, 1), id="set: they follow it"),
        pytest.param(None, date(2025, 9, 1), id="cleared: they keep their date"),
    ],
)
def test_the_landlords_start_date_follows_the_lease_start(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    lease_started_on: date | None,
    since: date,
) -> None:
    """
    GIVEN "Our Flat", its lease since 1 Sep 2025 and its landlord Nurul since
          the same day
    WHEN  the owner corrects the lease start to 1 Jan 2025, or clears it
    THEN  Nurul is since 1 Jan 2025, with the old date in the history; a
          cleared lease start leaves their date as it was
    """
    homes_service.update_home_details(
        session, owner, HomeDetailsPatch(lease_started_on=date(2025, 9, 1)), clock()
    )
    landlord = service.set_landlord(session, owner, nurul(), clock())

    homes_service.update_home_details(
        session, owner, HomeDetailsPatch(lease_started_on=lease_started_on), clock()
    )

    session.refresh(landlord)
    assert landlord.started_on == since
    date_changes = session.exec(
        select(ChangeLog.old_values, ChangeLog.new_values).where(
            ChangeLog.entity_id == landlord.id,
            ChangeLog.action == ChangeAction.UPDATE,
        )
    ).all()
    assert date_changes == (
        [({"started_on": "2025-09-01"}, {"started_on": "2025-01-01"})]
        if lease_started_on
        else []
    )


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


def contact_changes(session: Session, contact_id: object) -> list[ChangeLog]:
    """The history of one contact, oldest first."""
    return list(
        session.exec(
            select(ChangeLog)
            .where(ChangeLog.entity_id == contact_id)
            .order_by(col(ChangeLog.created_at), col(ChangeLog.id))
        ).all()
    )


def documents_in(*files: Attachment) -> DocumentsIn:
    """These files, as the documents to add to a contact."""
    return DocumentsIn(attachment_ids=[file.id for file in files])


def test_staff_add_a_contacts_photo_and_documents(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook; Hijam, a manager, uploaded her photo, her
          NID's front and a note from her
    WHEN  Hijam sets the photo and adds the two documents together
    THEN  her contact has the photo and both documents, in order, and each
          change is in her history, by Hijam
    """
    hijam = new_member(session, owner.home_id, "Hijam", "+8801912345678", Role.MANAGER)
    cook = service.add_contact(session, owner, rahima(), clock())
    photo = a_file(session, hijam, purpose=AttachmentPurpose.CONTACT_PHOTO)
    nid = a_file(
        session, hijam, purpose=AttachmentPurpose.CONTACT_DOCUMENT, filename="nid.png"
    )
    note = a_file(
        session,
        hijam,
        purpose=AttachmentPurpose.CONTACT_DOCUMENT,
        filename="note.pdf",
        content_type="application/pdf",
    )

    service.set_contact_photo(session, hijam, cook.id, PhotoIn(attachment_id=photo.id))
    service.add_contact_documents(session, hijam, cook.id, documents_in(nid, note))

    shown = service.contact_out(session, session.get_one(Contact, cook.id))
    assert shown.photo_url is not None
    assert [doc.filename for doc in shown.documents] == ["nid.png", "note.pdf"]
    changes = contact_changes(session, cook.id)[1:]
    assert [(each.changed_by, each.new_values) for each in changes] == [
        (hijam.id, {"photo_id": str(photo.id)}),
        (hijam.id, {"document_id": str(nid.id)}),
        (hijam.id, {"document_id": str(note.id)}),
    ]


def test_contact_documents_are_saved_together_or_not_at_all(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook; the owner uploaded her NID and a home photo
    WHEN  the owner adds both to her as documents in one save
    THEN  it is refused with 400, and she has no documents
    """
    cook = service.add_contact(session, owner, rahima(), clock())
    nid = a_file(session, owner, purpose=AttachmentPurpose.CONTACT_DOCUMENT)
    wrong = a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO)

    with pytest.raises(HTTPException) as refused:
        service.add_contact_documents(session, owner, cook.id, documents_in(nid, wrong))

    assert refused.value.status_code == 400
    assert service.documents_of(session, cook.id) == []


def add_photo(session: Session, editor: Membership, contact: Contact) -> None:
    """``editor`` sets a contact photo they uploaded on ``contact``."""
    photo = a_file(session, editor, purpose=AttachmentPurpose.CONTACT_PHOTO)
    service.set_contact_photo(
        session, editor, contact.id, PhotoIn(attachment_id=photo.id)
    )


def add_document(session: Session, editor: Membership, contact: Contact) -> None:
    """``editor`` adds a contact document they uploaded to ``contact``."""
    document = a_file(session, editor, purpose=AttachmentPurpose.CONTACT_DOCUMENT)
    service.add_contact_documents(session, editor, contact.id, documents_in(document))


# Adds a file to a contact: (session, editor, contact).
AddFile = Callable[[Session, Membership, Contact], None]


@pytest.mark.parametrize("add", [add_photo, add_document], ids=["photo", "document"])
def test_only_the_owner_adds_the_landlords_files(
    session: Session, owner: Membership, clock: MovableClock, add: AddFile
) -> None:
    """
    GIVEN Nurul Hossain, the landlord, and Hijam, a manager
    WHEN  Hijam adds a photo or a document to Nurul
    THEN  it is refused (403): the landlord's files are the owner's
    """
    hijam = new_member(session, owner.home_id, "Hijam", "+8801912345678", Role.MANAGER)
    landlord = service.set_landlord(session, owner, nurul(), clock())

    with pytest.raises(HTTPException) as refused:
        add(session, hijam, landlord)

    assert refused.value.status_code == 403


@pytest.mark.parametrize("add", [add_photo, add_document], ids=["photo", "document"])
def test_a_contact_who_has_left_takes_no_new_files(
    session: Session, owner: Membership, clock: MovableClock, add: AddFile
) -> None:
    """
    GIVEN Rahima Begum, the cook, left on 20 Nov 2026
    WHEN  the owner adds a photo or a document to her
    THEN  it is refused (400): a past contact's details stay as they were
    """
    cook = service.add_contact(session, owner, rahima(), clock())
    service.end_contact(
        session, owner, cook.id, ContactEndIn(ended_on=date(2026, 11, 20)), clock()
    )

    with pytest.raises(HTTPException) as refused:
        add(session, owner, cook)

    assert refused.value.status_code == 400


def test_a_contact_file_must_be_a_finished_upload_of_its_purpose(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook; the owner uploaded a profile photo
    WHEN  the owner gives it to her as a document, then as her photo
    THEN  both are refused (400): neither is a contact file
    """
    cook = service.add_contact(session, owner, rahima(), clock())
    profile = a_file(session, owner, purpose=AttachmentPurpose.PROFILE_PHOTO)
    refused: list[int] = []

    for add in (
        lambda: service.add_contact_documents(
            session, owner, cook.id, documents_in(profile)
        ),
        lambda: service.set_contact_photo(
            session, owner, cook.id, PhotoIn(attachment_id=profile.id)
        ),
    ):
        with pytest.raises(HTTPException) as refusal:
            add()
        refused.append(refusal.value.status_code)

    assert refused == [400, 400]


def test_removing_a_contact_document_keeps_it_as_removed(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook, with her NID as a document
    WHEN  the owner removes it
    THEN  it is no longer listed; its link row stays, removed at that time,
          the file stays, and the history keeps the removal
    """
    cook = service.add_contact(session, owner, rahima(), clock())
    nid = a_file(session, owner, purpose=AttachmentPurpose.CONTACT_DOCUMENT)
    service.add_contact_documents(session, owner, cook.id, documents_in(nid))

    service.remove_contact_document(session, owner, cook.id, nid.id, clock())

    kept = session.exec(
        select(ContactDocument).where(ContactDocument.attachment_id == nid.id)
    ).one()
    assert service.documents_of(session, cook.id) == []
    assert kept.removed_at == clock()
    assert session.get(Attachment, nid.id) is not None
    assert contact_changes(session, cook.id)[-1].old_values == {
        "document_id": str(nid.id)
    }


def test_adding_a_contact_keeps_its_files_in_the_history(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the owner uploaded a photo and a NID
    WHEN  they add Rahima Begum, the cook, with both
    THEN  she has both, and her history has the one entry, with both files
    """
    photo = a_file(session, owner, purpose=AttachmentPurpose.CONTACT_PHOTO)
    nid = a_file(session, owner, purpose=AttachmentPurpose.CONTACT_DOCUMENT)

    cook = service.add_contact(
        session, owner, rahima(photo_id=photo.id, document_ids=[nid.id]), clock()
    )

    assert cook.photo_id == photo.id
    assert [doc.id for doc in service.documents_of(session, cook.id)] == [nid.id]
    [created] = contact_changes(session, cook.id)
    assert created.new_values is not None
    assert created.new_values["photo_id"] == str(photo.id)
    assert created.new_values["document_ids"] == [str(nid.id)]


@pytest.mark.parametrize(
    ("bad_file", "status"),
    [
        pytest.param("another home's document", 404, id="another home's document"),
        pytest.param("profile photo", 400, id="a photo for something else"),
        pytest.param("never arrived", 400, id="a file that never arrived"),
    ],
)
def test_a_contact_is_not_added_when_a_file_is_refused(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    clean_storage: str,
    bad_file: str,
    status: int,
) -> None:
    """
    GIVEN a good photo and NID, and one bad file: another home's document, a
          profile photo as the contact's photo, or a document whose upload
          never arrived
    WHEN  the owner adds Rahima Begum with the good files and the bad one
    THEN  it is refused, and there is no contact and no document
    """
    photo = a_file(session, owner, purpose=AttachmentPurpose.CONTACT_PHOTO)
    nid = a_file(session, owner, purpose=AttachmentPurpose.CONTACT_DOCUMENT)
    photo_id, document_ids = photo.id, [nid.id]
    if bad_file == "another home's document":
        karim = member_of_old_fort(session)
        theirs = a_file(session, karim, purpose=AttachmentPurpose.CONTACT_DOCUMENT)
        document_ids.append(theirs.id)
    elif bad_file == "profile photo":
        photo_id = a_file(session, owner, purpose=AttachmentPurpose.PROFILE_PHOTO).id
    else:
        missing = a_file(
            session,
            owner,
            purpose=AttachmentPurpose.CONTACT_DOCUMENT,
            status=AttachmentStatus.PENDING,
        )
        document_ids.append(missing.id)

    with pytest.raises(HTTPException) as refused:
        service.add_contact(
            session,
            owner,
            rahima(photo_id=photo_id, document_ids=document_ids),
            clock(),
        )

    assert refused.value.status_code == status
    assert session.exec(select(Contact)).all() == []
    assert session.exec(select(ContactDocument)).all() == []


def test_the_same_document_sent_twice_is_saved_once(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the owner uploaded Rahima's NID
    WHEN  they add Rahima with the NID named twice
    THEN  she has it once
    """
    nid = a_file(session, owner, purpose=AttachmentPurpose.CONTACT_DOCUMENT)

    cook = service.add_contact(
        session, owner, rahima(document_ids=[nid.id, nid.id]), clock()
    )

    assert [doc.id for doc in service.documents_of(session, cook.id)] == [nid.id]


def test_a_past_contact_is_brought_back_as_they_were(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook since 1 Oct 2026, left on 20 Nov
    WHEN  the owner brings her back
    THEN  she is current, with her phone, email, note and first start date;
          the history keeps that she had left on 20 Nov
    """
    cook = service.add_contact(session, owner, rahima(), clock())
    before = service.contact_out(session, cook)
    service.end_contact(
        session, owner, cook.id, ContactEndIn(ended_on=date(2026, 11, 20)), clock()
    )

    service.reactivate_contact(session, owner, cook.id)

    [back] = service.list_contacts(session, owner, ContactStatus.CURRENT)
    assert back == before
    assert service.list_contacts(session, owner, ContactStatus.PAST) == []
    change = contact_changes(session, cook.id)[-1]
    assert (change.changed_by, change.old_values, change.new_values) == (
        owner.id,
        {"ended_on": "2026-11-20"},
        {"ended_on": None},
    )


def test_a_current_contact_cant_be_brought_back(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook, still working
    WHEN  the owner brings her back
    THEN  it is refused with 400, and nothing is added to her history
    """
    cook = service.add_contact(session, owner, rahima(), clock())

    with pytest.raises(HTTPException) as refused:
        service.reactivate_contact(session, owner, cook.id)

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "They haven't left.",
    )
    assert len(contact_changes(session, cook.id)) == 1


def test_reading_the_contacts_takes_the_same_queries_however_many(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum, the cook, with a phone, an email and a document, whom
          a bill is paid to
    WHEN  the home has 4 more contacts like her, and the owner reads them again
    THEN  reading them takes as many queries as before, and each has their own
          phone, bill and document
    """
    listed: list[ContactOut] = []

    def read() -> None:
        listed[:] = service.list_contacts(session, owner, ContactStatus.CURRENT)

    def add(number: int) -> None:
        phone = {"kind": "phone", "value": f"0191122330{number}"}
        email = {"kind": "email", "value": f"payee{number}@example.com"}
        contact = service.add_contact(
            session, owner, rahima(name=f"P{number}", methods=[phone, email]), clock()
        )
        document = a_file(
            session,
            owner,
            purpose=AttachmentPurpose.CONTACT_DOCUMENT,
            filename=f"{number}.png",
        )
        service.add_contact_documents(
            session, owner, contact.id, documents_in(document)
        )
        session.add(
            BillCategory(
                home_id=owner.home_id,
                name=f"Bill {number}",
                bill_class=BillClass.POSTPAID,
                paid_to_contact_id=contact.id,
            )
        )
        session.flush()

    add(0)
    before = queries_of(session, read)
    for number in range(1, 5):
        add(number)

    after = queries_of(session, read)

    assert [
        (each.methods[0].shown, each.bills, [doc.filename for doc in each.documents])
        for each in listed
    ] == [
        (f"01911-22330{number}", [f"Bill {number}"], [f"{number}.png"])
        for number in range(5)
    ]
    assert after == before
