import uuid
from datetime import datetime

from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.contact import national_phone
from app.modules.accounts.models import Membership
from app.modules.contacts.constants import LANDLORD_ON_HOME
from app.modules.contacts.models import Contact, ContactKind, ContactMethod, MethodKind
from app.modules.contacts.schemas import (
    ContactIn,
    ContactMethodIn,
    ContactMethodOut,
    ContactOut,
    LandlordIn,
)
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
    return list(
        session.exec(
            select(ContactMethod)
            .where(ContactMethod.contact_id == contact_id)
            .order_by(col(ContactMethod.created_at), col(ContactMethod.id))
        ).all()
    )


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
            Contact.kind == ContactKind.LANDLORD,
            col(Contact.ended_on).is_(None),
        )
    ).first()


def set_landlord(
    session: Session, owner: Membership, data: LandlordIn, now: datetime
) -> Contact:
    """Save the home's landlord on Home & landlord (owner only).

    The first save makes the landlord contact, working with the home since
    the lease started (today if no lease start is set); later saves change
    it. Each save is kept in the history.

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
            kind=ContactKind.LANDLORD,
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


def contact_out(session: Session, contact: Contact) -> ContactOut:
    """Describe a contact with everything the owner and managers may see.

    Args:
        session: The database session.
        contact: The contact.

    Returns:
        The contact and its phones and emails.
    """
    return ContactOut(
        id=contact.id,
        kind=contact.kind,
        name=contact.name,
        account_ref=contact.account_ref,
        note=contact.note,
        started_on=contact.started_on,
        ended_on=contact.ended_on,
        methods=[method_out(each) for each in methods_of(session, contact.id)],
    )


def add_contact(
    session: Session, editor: Membership, data: ContactIn, now: datetime
) -> Contact:
    """Add someone the home deals with (FR-109), kept in the history.

    Args:
        session: The database session.
        editor: The owner or manager adding them.
        data: Their kind, name, start, account ID, note, phones and emails.
        now: The current time.

    Returns:
        The new contact.

    Raises:
        HTTPException: 400 for the landlord, who is added on Home & landlord.
    """
    if data.kind == ContactKind.LANDLORD:
        raise HTTPException(400, LANDLORD_ON_HOME)
    contact = Contact(
        home_id=editor.home_id,
        kind=data.kind,
        name=data.name,
        account_ref=data.account_ref,
        note=data.note,
        started_on=data.started_on,
    )
    session.add(contact)
    session.flush()
    replace_methods(session, contact, data.methods)
    history.record_change(
        session,
        home_id=contact.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.CONTACT,
        entity_id=contact.id,
        action=ChangeAction.CREATE,
        new_values=data.model_dump(mode="json"),
    )
    session.commit()
    session.refresh(contact)
    return contact
