import uuid
from collections.abc import Iterable, Sequence
from datetime import datetime

from sqlmodel import Session, col, func, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import STAFF, Membership
from app.modules.bills.constants import (
    BILL_NAME_TAKEN,
    BILL_NOT_FOUND,
    HOUSEHOLD_NAME,
    LANDLORD_RENT_NAME,
    PAID_TO_LEFT,
    STARTING_BILL_GROUP,
    STARTING_BILL_STAYS,
)
from app.modules.bills.models import BillCategory, BillClass, StartingBill
from app.modules.bills.schemas import (
    BillCategoryIn,
    BillCategoryOut,
    BillCategoryPatch,
    BillPaidToOut,
    NewBillIn,
)
from app.modules.contacts import service as contacts_service
from app.modules.contacts.models import (
    Contact,
    ContactMethod,
    HomeContactKind,
    MethodKind,
)
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.models import Home
from app.modules.homes.service import money_text

# The bills every home starts with (FR-05): name, class, which one.
STARTING_BILLS = (
    (HOUSEHOLD_NAME, BillClass.OTHER, StartingBill.HOUSEHOLD),
    (LANDLORD_RENT_NAME, BillClass.RENT, StartingBill.LANDLORD_RENT),
)


def add_starting_bills(session: Session, home: Home) -> None:
    """Give a new home its Household and Landlord rent bills (not committed).

    Household is for non-food things bought for the home (FR-05); Landlord
    rent is what the home pays the landlord.

    Args:
        session: The database session.
        home: The new home.
    """
    for name, bill_class, starting in STARTING_BILLS:
        session.add(
            BillCategory(
                home_id=home.id, name=name, bill_class=bill_class, starting=starting
            )
        )


def check_bill_name_free(
    session: Session,
    home_id: uuid.UUID,
    name: str,
    except_id: uuid.UUID | None = None,
) -> None:
    """Refuse a bill name the home already uses, in any letter case.

    Removed (archived) bills free their names, as the unique index does.

    Args:
        session: The database session.
        home_id: The home.
        name: The wanted name.
        except_id: A bill that may keep its own name (when renaming it).

    Raises:
        HTTPException: 409 naming the bill that has it.
    """
    query = select(BillCategory.name).where(
        BillCategory.home_id == home_id,
        func.lower(BillCategory.name) == name.lower(),
        col(BillCategory.archived_at).is_(None),
    )
    if except_id is not None:
        query = query.where(BillCategory.id != except_id)
    taken = session.exec(query).first()
    if taken is not None:
        raise HTTPException(409, BILL_NAME_TAKEN.format(name=taken))


def check_paid_to(
    session: Session, home_id: uuid.UUID, contact_id: uuid.UUID | None
) -> None:
    """Refuse a Paid to contact the home can't pay now (FR-111).

    Args:
        session: The database session.
        home_id: The home.
        contact_id: The chosen contact, if any.

    Raises:
        HTTPException: 404 for another home's contact; 400 for one who left.
    """
    if contact_id is None:
        return
    contact = contacts_service.get_contact(session, home_id, contact_id)
    if contact.ended_on is not None:
        raise HTTPException(400, PAID_TO_LEFT.format(name=contact.name))


def usual_payee(session: Session, contact_id: uuid.UUID | None) -> uuid.UUID | None:
    """Whom a bill starts being paid to (Phase 5, B100, B102).

    Args:
        session: The database session.
        contact_id: Its usual contact, or whom a bill not paid yet is owed to.

    Returns:
        The same contact, or None once they left.
    """
    if contact_id is None or session.get_one(Contact, contact_id).ended_on is not None:
        return None
    return contact_id


def create_bill(
    session: Session, editor: Membership, data: BillCategoryIn
) -> BillCategory:
    """Create a bill the home pays, kept in the history (not committed).

    Args:
        session: The database session.
        editor: The owner or manager adding it.
        data: Its name, group, estimate every month and whom it is paid to.

    Returns:
        The new bill.

    Raises:
        HTTPException: 409 for a name the home already uses; 404 for another
            home's contact; 400 for a contact who left.
    """
    check_bill_name_free(session, editor.home_id, data.name)
    check_paid_to(session, editor.home_id, data.paid_to_contact_id)
    bill = BillCategory(
        home_id=editor.home_id,
        name=data.name,
        bill_class=data.bill_class,
        default_estimate=data.default_estimate,
        paid_to_contact_id=data.paid_to_contact_id,
    )
    session.add(bill)
    session.flush()
    history.record_change(
        session,
        home_id=bill.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.BILL_CATEGORY,
        entity_id=bill.id,
        action=ChangeAction.CREATE,
        new_values=data.model_dump(mode="json"),
    )
    return bill


def save_new_bill(
    session: Session,
    editor: Membership,
    new_bill: NewBillIn,
    paid_to_contact_id: uuid.UUID | None = None,
) -> BillCategory:
    """Save a bill to our bills with what is paid, owed or given for it (B58, B69).

    Not committed: it is saved with that, or not at all.

    Args:
        session: The database session.
        editor: The owner or manager saving it.
        new_bill: Its name and group.
        paid_to_contact_id: Whom it was paid, or is owed, to: its usual
            contact from now on (B103).

    Returns:
        The new bill.

    Raises:
        HTTPException: 409 for a name the home already uses.
    """
    return create_bill(
        session,
        editor,
        BillCategoryIn(**dict(new_bill), paid_to_contact_id=paid_to_contact_id),
    )


def add_bill(
    session: Session, editor: Membership, data: BillCategoryIn, now: datetime
) -> BillCategory:
    """Add a bill the home pays (FR-05).

    Args:
        session: The database session.
        editor: The owner or manager adding it.
        data: Its name, group, estimate every month and whom it is paid to.
        now: The current time.

    Returns:
        The new bill.

    Raises:
        HTTPException: 409 for a name the home already uses; 404 for another
            home's contact; 400 for a contact who left.
    """
    bill = create_bill(session, editor, data)
    session.commit()
    session.refresh(bill)
    return bill


def payees_out(
    session: Session, contact_ids: Iterable[uuid.UUID | None]
) -> dict[uuid.UUID, BillPaidToOut]:
    """Describe whom bills are paid to: name, primary phone, and if they left.

    Two queries, whatever the number of bills (Phase 5, B117), or none when
    they name no one.

    Args:
        session: The database session.
        contact_ids: The bills' Paid to contacts, None for a bill with none.

    Returns:
        The contacts as Bills & categories shows them, by id.
    """
    ids = {each for each in contact_ids if each is not None}
    if not ids:
        return {}
    methods = contacts_service.methods_by_contact(session, ids)
    contacts = session.exec(select(Contact).where(col(Contact.id).in_(ids)))
    return {each.id: payee_out(each, methods[each.id]) for each in contacts}


def payee_out(contact: Contact, methods: list[ContactMethod]) -> BillPaidToOut:
    """Describe one contact a bill is paid to.

    Args:
        contact: The contact.
        methods: Their phones and emails.

    Returns:
        The contact as Bills & categories shows them.
    """
    phones = [each for each in methods if each.kind == MethodKind.PHONE]
    primary = next((each for each in phones if each.is_primary), None)
    return BillPaidToOut(
        id=contact.id,
        name=contact.name,
        kind=contact.kind,
        phone=contacts_service.method_out(primary).shown if primary else None,
        left=contact.ended_on is not None,
    )


def visible_paid_to(
    paid_to: BillPaidToOut | None, viewer: Membership
) -> BillPaidToOut | None:
    """Whom a bill is paid to, as ``viewer`` may see them (B82, FR-112).

    Args:
        paid_to: Whom it is paid to, if anyone.
        viewer: Who is reading it.

    Returns:
        The same contact; a member gets no phone of the landlord or of a
        contact who left, as on Contacts.
    """
    if paid_to is None or viewer.role in STAFF:
        return paid_to
    if paid_to.left or paid_to.kind == HomeContactKind.LANDLORD:
        return paid_to.model_copy(update={"phone": None})
    return paid_to


def bill_out(session: Session, bill: BillCategory) -> BillCategoryOut:
    """Describe a bill for Bills & categories, as ``bills_out`` does.

    Args:
        session: The database session.
        bill: The bill.

    Returns:
        The bill as shown.
    """
    return bills_out(session, [bill])[0]


def bills_out(session: Session, bills: Sequence[BillCategory]) -> list[BillCategoryOut]:
    """Describe bills for Bills & categories, in the same order.

    Args:
        session: The database session.
        bills: The bills.

    Returns:
        Each one's name, group, split, estimate, whom it is paid to, and
        whether it can be removed.
    """
    payees = payees_out(session, [bill.paid_to_contact_id for bill in bills])
    return [
        BillCategoryOut(
            id=bill.id,
            name=bill.name,
            bill_class=bill.bill_class,
            split="by_room" if bill.bill_class == BillClass.RENT else "equal",
            default_estimate=bill.default_estimate,
            paid_to=bill.paid_to_contact_id and payees[bill.paid_to_contact_id],
            starting=bill.starting,
            removable=bill.starting is None,
        )
        for bill in bills
    ]


def list_bills(session: Session, home_id: uuid.UUID) -> list[BillCategoryOut]:
    """The home's bills, A to Z.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        Each active bill.
    """
    bills = session.exec(
        select(BillCategory)
        .where(BillCategory.home_id == home_id, col(BillCategory.archived_at).is_(None))
        .order_by(func.lower(BillCategory.name))
    ).all()
    return bills_out(session, bills)


def list_bills_for(session: Session, viewer: Membership) -> list[BillCategoryOut]:
    """The home's bills, A to Z, as ``viewer`` may see them (B82).

    Args:
        session: The database session.
        viewer: Who is reading them.

    Returns:
        Each active bill.
    """
    bills = list_bills(session, viewer.home_id)
    for bill in bills:
        bill.paid_to = visible_paid_to(bill.paid_to, viewer)
    return bills


def get_bill(
    session: Session, home_id: uuid.UUID, bill_id: uuid.UUID, *, lock: bool = False
) -> BillCategory:
    """One of the home's bills; another home's, or a removed one, is not found.

    Args:
        session: The database session.
        home_id: The home asking.
        bill_id: The bill.
        lock: Lock its row until the transaction ends.

    Returns:
        The bill.

    Raises:
        HTTPException: 404, never saying whether another home has it.
    """
    query = select(BillCategory).where(
        BillCategory.id == bill_id,
        BillCategory.home_id == home_id,
        col(BillCategory.archived_at).is_(None),
    )
    if lock:
        query = query.with_for_update()
    bill = session.exec(query).first()
    if bill is None:
        raise HTTPException(404, BILL_NOT_FOUND)
    return bill


def history_value(field: str, value: object) -> object:
    """A bill's field as the history keeps it: money as "2500.00", ids as text.

    Args:
        field: The field's name.
        value: Its value.

    Returns:
        The value, ready for the history's JSON.
    """
    if value is None:
        return None
    if field == "default_estimate":
        return money_text(value)  # pyright: ignore[reportArgumentType]
    return str(value)


def update_bill(
    session: Session, editor: Membership, bill_id: uuid.UUID, data: BillCategoryPatch
) -> BillCategory:
    """Change a bill (FR-100: estimates included); old values stay in history.

    Args:
        session: The database session.
        editor: The owner or manager changing it.
        bill_id: The bill.
        data: The fields to change; a null estimate or Paid to clears it.

    Returns:
        The bill.

    Raises:
        HTTPException: 404 for another home's bill; 409 for a name in use;
            400 for moving Household or Landlord rent to another group.
    """
    bill = get_bill(session, editor.home_id, bill_id, lock=True)
    if (
        bill.starting is not None
        and data.bill_class is not None
        and data.bill_class != bill.bill_class
    ):
        raise HTTPException(400, STARTING_BILL_GROUP.format(name=bill.name))
    old_values: dict[str, object] = {}
    new_values: dict[str, object] = {}
    for field in ("name", "bill_class", "default_estimate", "paid_to_contact_id"):
        if field not in data.model_fields_set:
            continue
        old, new = getattr(bill, field), getattr(data, field)
        if new is None and field in ("name", "bill_class"):
            continue
        if field == "name" and new is not None and new != bill.name:
            check_bill_name_free(session, bill.home_id, new, except_id=bill.id)
        if field == "paid_to_contact_id" and new != old:
            check_paid_to(session, bill.home_id, new)
        if old != new:
            old_values[field] = history_value(field, old)
            new_values[field] = history_value(field, new)
            setattr(bill, field, new)
    if new_values:
        history.record_change(
            session,
            home_id=bill.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.BILL_CATEGORY,
            entity_id=bill.id,
            action=ChangeAction.UPDATE,
            old_values=old_values,
            new_values=new_values,
        )
    session.commit()
    session.refresh(bill)
    return bill


def remove_bill(
    session: Session, editor: Membership, bill_id: uuid.UUID, now: datetime
) -> BillCategory:
    """Remove a bill: it is archived, never deleted (FR-96).

    Args:
        session: The database session.
        editor: The owner or manager removing it.
        bill_id: The bill.
        now: The current time.

    Returns:
        The archived bill.

    Raises:
        HTTPException: 404 for another home's bill; 400 for Household or
            Landlord rent, which every home keeps.
    """
    bill = get_bill(session, editor.home_id, bill_id, lock=True)
    if bill.starting is not None:
        raise HTTPException(400, STARTING_BILL_STAYS.format(name=bill.name))
    bill.archived_at = now
    history.record_change(
        session,
        home_id=bill.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.BILL_CATEGORY,
        entity_id=bill.id,
        action=ChangeAction.DELETE,
        old_values={"name": bill.name},
    )
    session.commit()
    session.refresh(bill)
    return bill
