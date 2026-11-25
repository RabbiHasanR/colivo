from datetime import date

from sqlmodel import Session, col, select

from app.modules.accounts.models import Membership
from app.modules.contacts import service
from app.modules.contacts.models import Contact, ContactKind, ContactMethod
from app.modules.contacts.schemas import LandlordIn
from app.modules.history.models import ChangeEntity, ChangeLog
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
            Contact.home_id == owner.home_id, Contact.kind == ContactKind.LANDLORD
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
