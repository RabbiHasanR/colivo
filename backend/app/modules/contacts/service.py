import uuid
from collections import defaultdict
from collections.abc import Collection, Sequence
from datetime import date, datetime

from sqlmodel import Session, col, func, select
from starlette.exceptions import HTTPException

from app.modules.accounts.contact import national_phone
from app.modules.accounts.models import STAFF, Membership, Role
from app.modules.bills.models import BillCategory, StartingBill
from app.modules.contacts.constants import (
    CONTACT_LEFT,
    CONTACT_NOT_FOUND,
    CONTACT_NOT_LEFT,
    DOCUMENT_IN_USE,
    DOCUMENT_NOT_FOUND,
    LANDLORD_CHANGED_ON_HOME,
    LANDLORD_FILES_FOR_OWNER,
    LANDLORD_ON_HOME,
    LEFT_BEFORE_START,
    LEFT_LATER,
    PAST_FOR_STAFF,
)
from app.modules.contacts.models import (
    Contact,
    ContactDocument,
    ContactMethod,
    HomeContactKind,
    MethodKind,
)
from app.modules.contacts.schemas import (
    ContactEndIn,
    ContactIn,
    ContactMethodIn,
    ContactMethodOut,
    ContactOut,
    ContactPatch,
    ContactPublicOut,
    ContactStatus,
    LandlordIn,
)
from app.modules.files import service as files_service
from app.modules.files.models import Attachment, AttachmentPurpose
from app.modules.files.schemas import DocumentOut, DocumentsIn, PhotoIn
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.dates import home_today
from app.modules.homes.models import Home


def methods_of(session: Session, contact_id: uuid.UUID) -> list[ContactMethod]:
    """A contact's phones and emails, in the order they were given.

    Args:
        session: The database session.
        contact_id: The contact.

    Returns:
        The method rows.
    """
    return methods_by_contact(session, [contact_id])[contact_id]


def methods_by_contact(
    session: Session, contact_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, list[ContactMethod]]:
    """Several contacts' phones and emails, in one query.

    Args:
        session: The database session.
        contact_ids: The contacts.

    Returns:
        Each contact's method rows in the order they were given, none for a
        contact without any.
    """
    by_contact: dict[uuid.UUID, list[ContactMethod]] = defaultdict(list)
    for method in session.exec(
        select(ContactMethod)
        .where(col(ContactMethod.contact_id).in_(contact_ids))
        .order_by(col(ContactMethod.created_at), col(ContactMethod.id))
    ):
        by_contact[method.contact_id].append(method)
    return by_contact


def method_values(methods: list[ContactMethod]) -> list[dict[str, object]]:
    """Phones and emails as the history keeps them.

    Args:
        methods: The method rows.

    Returns:
        One dict per method: kind, value, label and whether it is primary.
    """
    return [
        {
            "kind": each.kind,
            "value": each.value,
            "label": each.label,
            "is_primary": each.is_primary,
        }
        for each in methods
    ]


def replace_methods(
    session: Session, contact: Contact, methods: list[ContactMethodIn]
) -> None:
    """Replace a contact's phones and emails (not committed).

    With no primary chosen for a kind, its first one is primary (FR-109).
    The removed values are kept in the history by the caller.

    Args:
        session: The database session.
        contact: The contact.
        methods: Their phones and emails now.
    """
    for old in methods_of(session, contact.id):
        session.delete(old)
    session.flush()
    chosen = {each.kind for each in methods if each.is_primary}
    for each in methods:
        # With no primary chosen, the first phone and the first email are.
        primary = each.is_primary or each.kind not in chosen
        chosen.add(each.kind)
        session.add(
            ContactMethod(
                home_id=contact.home_id,
                contact_id=contact.id,
                kind=each.kind,
                value=each.value,
                label=each.label,
                is_primary=primary,
            )
        )
    session.flush()


def active_landlord(session: Session, home_id: uuid.UUID) -> Contact | None:
    """The home's landlord, if it has one (FR-109: one at a time).

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The landlord contact, or None.
    """
    return session.exec(
        select(Contact).where(
            Contact.home_id == home_id,
            Contact.kind == HomeContactKind.LANDLORD,
            col(Contact.ended_on).is_(None),
        )
    ).first()


def pay_landlord_rent_to(session: Session, landlord: Contact) -> None:
    """Make the home's Landlord rent bill paid to its landlord (FR-111).

    Only while it is paid to nobody: a Paid to someone chose stays.

    Args:
        session: The database session.
        landlord: The home's landlord.
    """
    landlord_rent = session.exec(
        select(BillCategory).where(
            BillCategory.home_id == landlord.home_id,
            BillCategory.starting == StartingBill.LANDLORD_RENT,
            col(BillCategory.paid_to_contact_id).is_(None),
        )
    ).first()
    if landlord_rent is not None:
        landlord_rent.paid_to_contact_id = landlord.id


def set_landlord(
    session: Session, owner: Membership, data: LandlordIn, now: datetime
) -> Contact:
    """Save the home's landlord on Home & landlord (owner only).

    The first save makes the landlord contact, working with the home since
    the lease started (today if no lease start is set); later saves change
    it. Landlord rent is then paid to them, if it is paid to nobody yet.
    Each save is kept in the history.

    Args:
        session: The database session.
        owner: The owner saving it.
        data: The landlord's name, phones and emails.
        now: The current time.

    Returns:
        The landlord contact.
    """
    home = session.get_one(Home, owner.home_id, with_for_update=True)
    landlord = active_landlord(session, home.id)
    old_values: dict[str, object] | None = None
    if landlord is None:
        landlord = Contact(
            home_id=home.id,
            kind=HomeContactKind.LANDLORD,
            name=data.name,
            started_on=home.lease_started_on or home_today(session, home.id, now),
        )
        session.add(landlord)
        session.flush()
    else:
        old_values = {
            "name": landlord.name,
            "methods": method_values(methods_of(session, landlord.id)),
        }
        landlord.name = data.name
    replace_methods(session, landlord, data.methods)
    pay_landlord_rent_to(session, landlord)
    history.record_change(
        session,
        home_id=home.id,
        changed_by=owner.id,
        entity=ChangeEntity.CONTACT,
        entity_id=landlord.id,
        action=ChangeAction.CREATE if old_values is None else ChangeAction.UPDATE,
        old_values=old_values,
        new_values={
            "name": landlord.name,
            "methods": method_values(methods_of(session, landlord.id)),
        },
    )
    session.commit()
    session.refresh(landlord)
    return landlord


def follow_lease_start(
    session: Session, owner: Membership, lease_started_on: date
) -> None:
    """Make the landlord's start date the lease's, kept in the history (B105).

    Nothing happens with no landlord yet (their first save uses the lease
    start) or when the dates already match. The caller commits.

    Args:
        session: The database session.
        owner: The owner who saved the lease start.
        lease_started_on: The day the lease started.
    """
    landlord = active_landlord(session, owner.home_id)
    if landlord is None or landlord.started_on == lease_started_on:
        return
    history.record_change(
        session,
        home_id=owner.home_id,
        changed_by=owner.id,
        entity=ChangeEntity.CONTACT,
        entity_id=landlord.id,
        action=ChangeAction.UPDATE,
        old_values={"started_on": landlord.started_on.isoformat()},
        new_values={"started_on": lease_started_on.isoformat()},
    )
    landlord.started_on = lease_started_on


def method_out(method: ContactMethod) -> ContactMethodOut:
    """Describe a phone or email, with how to show it.

    Args:
        method: The method row.

    Returns:
        Its kind, value, label, whether it is primary, and a phone in the
        national format ("01711-234567").
    """
    shown = (
        national_phone(method.value)
        if method.kind == MethodKind.PHONE
        else method.value
    )
    return ContactMethodOut(
        kind=method.kind,
        value=method.value,
        shown=shown,
        label=method.label,
        is_primary=method.is_primary,
    )


def bills_by_payee(
    session: Session, contact_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, list[str]]:
    """The names of the bills paid to several contacts, in one query (FR-111).

    Args:
        session: The database session.
        contact_ids: The contacts.

    Returns:
        For each contact, the names of the active bills that name them as Paid
        to, A to Z.
    """
    names: dict[uuid.UUID, list[str]] = defaultdict(list)
    for contact_id, name in session.exec(
        select(BillCategory.paid_to_contact_id, BillCategory.name)
        .where(
            col(BillCategory.paid_to_contact_id).in_(contact_ids),
            col(BillCategory.archived_at).is_(None),
        )
        .order_by(func.lower(BillCategory.name))
    ):
        assert contact_id is not None
        names[contact_id].append(name)
    return names


def contact_out(session: Session, contact: Contact) -> ContactOut:
    """Describe a contact with everything the owner and managers may see.

    Args:
        session: The database session.
        contact: The contact.

    Returns:
        The contact and its phones and emails.
    """
    return contacts_out(session, [contact])[0]


def contacts_out(session: Session, contacts: Sequence[Contact]) -> list[ContactOut]:
    """Describe contacts, in the same order, as ``contact_out`` does one.

    Three queries, whatever the number of contacts (Phase 5, B117).

    Args:
        session: The database session.
        contacts: The contacts.

    Returns:
        The contacts with their phones, emails, bills and documents.
    """
    ids = [contact.id for contact in contacts]
    methods = methods_by_contact(session, ids)
    bills = bills_by_payee(session, ids)
    documents = documents_by_contact(session, ids)
    return [
        ContactOut(
            id=contact.id,
            kind=contact.kind,
            name=contact.name,
            account_ref=contact.account_ref,
            note=contact.note,
            started_on=contact.started_on,
            ended_on=contact.ended_on,
            methods=[method_out(each) for each in methods[contact.id]],
            bills=bills[contact.id],
            photo_url=files_service.file_url(contact.home_id, contact.photo_id),
            documents=documents[contact.id],
        )
        for contact in contacts
    ]


def create_contact(session: Session, editor: Membership, data: ContactIn) -> Contact:
    """Create someone the home deals with, kept in the history (not committed).

    Args:
        session: The database session.
        editor: The owner or manager adding them.
        data: Their kind, name, start, account ID, note, phones and emails,
            and the uploaded photo and documents.

    Returns:
        The new contact.

    Raises:
        HTTPException: 400 for the landlord, who is added on Home & landlord;
            400 or 404 for a photo or document that can't be used, and then
            nothing is saved.
    """
    if data.kind == HomeContactKind.LANDLORD:
        raise HTTPException(400, LANDLORD_ON_HOME)
    # Before anything is saved: a refused file adds no contact (B92).
    if data.photo_id is not None:
        check_photo(session, editor.home_id, data.photo_id)
    for document_id in data.document_ids:
        check_document(session, editor.home_id, document_id)
    contact = Contact(
        home_id=editor.home_id,
        kind=data.kind,
        name=data.name,
        account_ref=data.account_ref,
        note=data.note,
        started_on=data.started_on,
        photo_id=data.photo_id,
    )
    session.add(contact)
    session.flush()
    replace_methods(session, contact, data.methods)
    for document_id in data.document_ids:
        attach_document(session, contact, document_id)
    history.record_change(
        session,
        home_id=contact.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.CONTACT,
        entity_id=contact.id,
        action=ChangeAction.CREATE,
        new_values=data.model_dump(mode="json"),
    )
    return contact


def add_contact(
    session: Session, editor: Membership, data: ContactIn, now: datetime
) -> Contact:
    """Add someone the home deals with (FR-109), kept in the history.

    Args:
        session: The database session.
        editor: The owner or manager adding them.
        data: Their details, as ``create_contact`` takes them.
        now: The current time.

    Returns:
        The new contact.

    Raises:
        HTTPException: As ``create_contact`` does.
    """
    contact = create_contact(session, editor, data)
    session.commit()
    session.refresh(contact)
    return contact


def get_contact(
    session: Session, home_id: uuid.UUID, contact_id: uuid.UUID, *, lock: bool = False
) -> Contact:
    """One of the home's contacts; another home's is not found.

    Args:
        session: The database session.
        home_id: The home asking.
        contact_id: The contact.
        lock: Lock its row until the transaction ends.

    Returns:
        The contact.

    Raises:
        HTTPException: 404, never saying whether another home has it.
    """
    query = select(Contact).where(Contact.id == contact_id, Contact.home_id == home_id)
    if lock:
        query = query.with_for_update()
    contact = session.exec(query).first()
    if contact is None:
        raise HTTPException(404, CONTACT_NOT_FOUND)
    return contact


def contact_values(session: Session, contact: Contact) -> dict[str, object]:
    """A contact's details as the history keeps them.

    Args:
        session: The database session.
        contact: The contact.

    Returns:
        Its kind, name, start, account ID, note, phones and emails.
    """
    return {
        "kind": contact.kind,
        "name": contact.name,
        "started_on": contact.started_on.isoformat(),
        "account_ref": contact.account_ref,
        "note": contact.note,
        "methods": method_values(methods_of(session, contact.id)),
    }


def check_editable_here(contact: Contact) -> None:
    """Refuse changing the landlord, or a past contact, on Contacts.

    The landlord is changed on Home & landlord; a contact who has left keeps
    their details as they were (FR-110).

    Args:
        contact: The contact.

    Raises:
        HTTPException: 400 and why.
    """
    if contact.kind == HomeContactKind.LANDLORD:
        raise HTTPException(400, LANDLORD_CHANGED_ON_HOME)
    if contact.ended_on is not None:
        raise HTTPException(400, CONTACT_LEFT)


def update_contact(
    session: Session, editor: Membership, contact_id: uuid.UUID, data: ContactPatch
) -> Contact:
    """Change a contact (FR-109); the old values stay in the history.

    Args:
        session: The database session.
        editor: The owner or manager changing it.
        contact_id: The contact.
        data: The fields to change; ``methods`` replaces all of them.

    Returns:
        The contact.

    Raises:
        HTTPException: 404 for another home's contact; 400 for the landlord,
            a contact who has left, or making someone the landlord here.
    """
    contact = get_contact(session, editor.home_id, contact_id, lock=True)
    check_editable_here(contact)
    if data.kind == HomeContactKind.LANDLORD:
        raise HTTPException(400, LANDLORD_ON_HOME)
    old_values = contact_values(session, contact)
    for field in ("kind", "name", "started_on", "account_ref", "note"):
        if field in data.model_fields_set:
            value = getattr(data, field)
            if value is not None or field in ("account_ref", "note"):
                setattr(contact, field, value)
    if data.methods is not None:
        replace_methods(session, contact, data.methods)
    history.record_change(
        session,
        home_id=contact.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.CONTACT,
        entity_id=contact.id,
        action=ChangeAction.UPDATE,
        old_values=old_values,
        new_values=contact_values(session, contact),
    )
    session.commit()
    session.refresh(contact)
    return contact


def end_contact(
    session: Session,
    editor: Membership,
    contact_id: uuid.UUID,
    data: ContactEndIn,
    now: datetime,
) -> Contact:
    """Mark a contact as left (FR-110): they move to Past contacts, never deleted.

    Args:
        session: The database session.
        editor: The owner or manager marking them.
        contact_id: The contact.
        data: The day they stopped working with the home.
        now: The current time.

    Returns:
        The contact.

    Raises:
        HTTPException: 404 for another home's contact; 400 for the landlord,
            one who already left, or a day before their start or after today.
    """
    contact = get_contact(session, editor.home_id, contact_id, lock=True)
    check_editable_here(contact)
    if data.ended_on < contact.started_on:
        raise HTTPException(400, LEFT_BEFORE_START)
    if data.ended_on > home_today(session, contact.home_id, now):
        raise HTTPException(400, LEFT_LATER)
    contact.ended_on = data.ended_on
    history.record_change(
        session,
        home_id=contact.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.CONTACT,
        entity_id=contact.id,
        action=ChangeAction.UPDATE,
        old_values={"ended_on": None},
        new_values={"ended_on": data.ended_on.isoformat()},
    )
    session.commit()
    session.refresh(contact)
    return contact


def reactivate_contact(
    session: Session, editor: Membership, contact_id: uuid.UUID
) -> Contact:
    """Bring a past contact back to Current, as they were (B99).

    Their first start date stays; the day they had left is only in the
    history.

    Args:
        session: The database session.
        editor: The owner or manager bringing them back.
        contact_id: The contact.

    Returns:
        The contact.

    Raises:
        HTTPException: 404 for another home's contact; 400 for one who
            hasn't left.
    """
    contact = get_contact(session, editor.home_id, contact_id, lock=True)
    if contact.ended_on is None:
        raise HTTPException(400, CONTACT_NOT_LEFT)
    left_on = contact.ended_on.isoformat()
    contact.ended_on = None
    history.record_change(
        session,
        home_id=contact.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.CONTACT,
        entity_id=contact.id,
        action=ChangeAction.UPDATE,
        old_values={"ended_on": left_on},
        new_values={"ended_on": None},
    )
    session.commit()
    session.refresh(contact)
    return contact


def list_contacts(
    session: Session, viewer: Membership, status: ContactStatus
) -> list[ContactOut]:
    """The home's current or past contacts, A to Z, for the owner and managers.

    Args:
        session: The database session.
        viewer: The owner or manager reading them.
        status: Current contacts, or past ones.

    Returns:
        The contacts with everything about them.
    """
    ended = col(Contact.ended_on)
    contacts = session.exec(
        select(Contact)
        .where(
            Contact.home_id == viewer.home_id,
            ended.is_(None) if status == ContactStatus.CURRENT else ended.is_not(None),
        )
        .order_by(func.lower(Contact.name))
    ).all()
    return contacts_out(session, contacts)


def list_contacts_for(
    session: Session, viewer: Membership, status: ContactStatus
) -> list[ContactOut] | list[ContactPublicOut]:
    """The home's contacts as ``viewer`` may see them (FR-112).

    The owner and managers see everything, current or past. Every other
    member sees only the names, kinds and phones of current contacts other
    than the landlord.

    Args:
        session: The database session.
        viewer: Who is reading them.
        status: Current contacts, or past ones.

    Returns:
        The contacts, A to Z.

    Raises:
        HTTPException: 403 for a member asking for past contacts.
    """
    if viewer.role in STAFF:
        return list_contacts(session, viewer, status)
    if status == ContactStatus.PAST:
        raise HTTPException(403, PAST_FOR_STAFF)
    return [
        ContactPublicOut(
            id=each.id,
            kind=each.kind,
            name=each.name,
            phones=[phone for phone in each.methods if phone.kind == MethodKind.PHONE],
            photo_url=each.photo_url,
        )
        for each in list_contacts(session, viewer, ContactStatus.CURRENT)
        if each.kind != HomeContactKind.LANDLORD
    ]


def documents_of(session: Session, contact_id: uuid.UUID) -> list[DocumentOut]:
    """A contact's documents, oldest first; removed ones are left out.

    Args:
        session: The database session.
        contact_id: The contact.

    Returns:
        Each document's file: id, name, type and size.
    """
    return documents_by_contact(session, [contact_id])[contact_id]


def documents_by_contact(
    session: Session, contact_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, list[DocumentOut]]:
    """Several contacts' documents, in one query, as ``documents_of`` has them.

    Args:
        session: The database session.
        contact_ids: The contacts.

    Returns:
        Each contact's documents, none for a contact without any.
    """
    documents: dict[uuid.UUID, list[DocumentOut]] = defaultdict(list)
    for contact_id, file in session.exec(
        select(ContactDocument.contact_id, Attachment)
        .join(Attachment, col(ContactDocument.attachment_id) == Attachment.id)
        .where(
            col(ContactDocument.contact_id).in_(contact_ids),
            col(ContactDocument.removed_at).is_(None),
        )
        .order_by(col(ContactDocument.created_at), col(ContactDocument.id))
    ):
        documents[contact_id].append(
            DocumentOut.model_validate(file, from_attributes=True)
        )
    return documents


def contact_for_files(
    session: Session, editor: Membership, contact_id: uuid.UUID
) -> Contact:
    """A contact whose photo or documents ``editor`` changes (B45).

    Args:
        session: The database session.
        editor: The owner or a manager.
        contact_id: The contact.

    Returns:
        The contact, locked until the change is saved.

    Raises:
        HTTPException: 404 for another home's contact; 403 for the
            landlord's, unless ``editor`` is the owner; 400 for a contact who
            has left (their details stay as they were, FR-110).
    """
    contact = get_contact(session, editor.home_id, contact_id, lock=True)
    if contact.kind == HomeContactKind.LANDLORD and editor.role != Role.OWNER:
        raise HTTPException(403, LANDLORD_FILES_FOR_OWNER)
    if contact.ended_on is not None:
        raise HTTPException(400, CONTACT_LEFT)
    return contact


def record_file_change(
    session: Session,
    editor: Membership,
    contact: Contact,
    old_values: dict[str, object] | None,
    new_values: dict[str, object] | None,
) -> None:
    """Keep a change to a contact's photo or documents in the history (B47)."""
    history.record_change(
        session,
        home_id=contact.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.CONTACT,
        entity_id=contact.id,
        action=ChangeAction.UPDATE,
        old_values=old_values,
        new_values=new_values,
    )


def check_photo(session: Session, home_id: uuid.UUID, photo_id: uuid.UUID) -> None:
    """Refuse a photo a contact can't use: not the home's, or not uploaded."""
    files_service.ready_attachment(
        session, home_id, photo_id, AttachmentPurpose.CONTACT_PHOTO
    )


def check_document(
    session: Session, home_id: uuid.UUID, document_id: uuid.UUID
) -> None:
    """Refuse a document a contact can't use.

    Not the home's, not uploaded, or on a contact already (removed ones
    included: a file belongs to one record).
    """
    files_service.ready_attachment(
        session, home_id, document_id, AttachmentPurpose.CONTACT_DOCUMENT
    )
    if files_service.is_contact_document(session, document_id):
        raise HTTPException(400, DOCUMENT_IN_USE)


def attach_document(session: Session, contact: Contact, document_id: uuid.UUID) -> None:
    """Put a checked document on a contact (not committed)."""
    session.add(
        ContactDocument(
            home_id=contact.home_id, contact_id=contact.id, attachment_id=document_id
        )
    )
    session.flush()


def set_contact_photo(
    session: Session, editor: Membership, contact_id: uuid.UUID, data: PhotoIn
) -> Contact:
    """Set or remove a contact's photo (FR-109), kept in the history.

    Args:
        session: The database session.
        editor: The owner or a manager.
        contact_id: The contact.
        data: A finished contact photo upload, or None to remove it.

    Returns:
        The contact.

    Raises:
        HTTPException: 404 for another home's contact or file; 400 for an
            unfinished upload or another kind of file.
    """
    contact = contact_for_files(session, editor, contact_id)
    if data.attachment_id is not None:
        check_photo(session, contact.home_id, data.attachment_id)
    record_file_change(
        session,
        editor,
        contact,
        {"photo_id": contact.photo_id and str(contact.photo_id)},
        {"photo_id": data.attachment_id and str(data.attachment_id)},
    )
    contact.photo_id = data.attachment_id
    session.add(contact)
    session.commit()
    session.refresh(contact)
    return contact


def add_contact_documents(
    session: Session, editor: Membership, contact_id: uuid.UUID, data: DocumentsIn
) -> Contact:
    """Add documents to a contact (FR-109), all or none, each in the history.

    Args:
        session: The database session.
        editor: The owner or a manager.
        contact_id: The contact.
        data: Finished contact document uploads, in the order to list them.

    Returns:
        The contact.

    Raises:
        HTTPException: 404 for another home's contact or file; 400 for an
            unfinished upload, another kind of file, or one already on a
            contact.
    """
    contact = contact_for_files(session, editor, contact_id)
    for document_id in data.attachment_ids:
        check_document(session, contact.home_id, document_id)
    for document_id in data.attachment_ids:
        attach_document(session, contact, document_id)
        record_file_change(
            session, editor, contact, None, {"document_id": str(document_id)}
        )
    session.commit()
    session.refresh(contact)
    return contact


def remove_contact_document(
    session: Session,
    editor: Membership,
    contact_id: uuid.UUID,
    attachment_id: uuid.UUID,
    now: datetime,
) -> Contact:
    """Take a document off a contact (B47): it is kept, marked removed.

    Args:
        session: The database session.
        editor: The owner or a manager.
        contact_id: The contact.
        attachment_id: The document's file.
        now: The current time.

    Returns:
        The contact.

    Raises:
        HTTPException: 404 for another home's contact, or a file that isn't
            one of its documents.
    """
    contact = contact_for_files(session, editor, contact_id)
    document = session.exec(
        select(ContactDocument).where(
            ContactDocument.contact_id == contact.id,
            ContactDocument.attachment_id == attachment_id,
            col(ContactDocument.removed_at).is_(None),
        )
    ).first()
    if document is None:
        raise HTTPException(404, DOCUMENT_NOT_FOUND)
    document.removed_at = now
    session.add(document)
    record_file_change(
        session, editor, contact, {"document_id": str(attachment_id)}, None
    )
    session.commit()
    session.refresh(contact)
    return contact
