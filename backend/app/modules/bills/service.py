import uuid
from datetime import datetime

from sqlmodel import Session, col, func, select

from app.modules.accounts.models import Membership
from app.modules.bills.constants import HOUSEHOLD_NAME, LANDLORD_RENT_NAME
from app.modules.bills.models import BillCategory, BillClass, StartingBill
from app.modules.bills.schemas import BillCategoryIn, BillCategoryOut, BillPaidToOut
from app.modules.contacts import service as contacts_service
from app.modules.contacts.models import Contact, MethodKind
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.models import Home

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


def add_bill(
    session: Session, editor: Membership, data: BillCategoryIn, now: datetime
) -> BillCategory:
    """Add a bill the home pays (FR-05), kept in the history.

    Args:
        session: The database session.
        editor: The owner or manager adding it.
        data: Its name, group, estimate every month and whom it is paid to.
        now: The current time.

    Returns:
        The new bill.
    """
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
    session.commit()
    session.refresh(bill)
    return bill


def paid_to_out(session: Session, contact_id: uuid.UUID | None) -> BillPaidToOut | None:
    """Describe whom a bill is paid to: name, primary phone, and if they left.

    Args:
        session: The database session.
        contact_id: The bill's Paid to contact, if any.

    Returns:
        The contact as Bills & categories shows them, or None.
    """
    if contact_id is None:
        return None
    contact = session.get_one(Contact, contact_id)
    phones = [
        method
        for method in contacts_service.methods_of(session, contact.id)
        if method.kind == MethodKind.PHONE
    ]
    primary = next((each for each in phones if each.is_primary), None)
    return BillPaidToOut(
        id=contact.id,
        name=contact.name,
        kind=contact.kind,
        phone=contacts_service.method_out(primary).shown if primary else None,
        left=contact.ended_on is not None,
    )


def bill_out(session: Session, bill: BillCategory) -> BillCategoryOut:
    """Describe a bill for Bills & categories.

    Args:
        session: The database session.
        bill: The bill.

    Returns:
        Its name, group, split, estimate, whom it is paid to, and whether it
        can be removed.
    """
    return BillCategoryOut(
        id=bill.id,
        name=bill.name,
        bill_class=bill.bill_class,
        split="by_room" if bill.bill_class == BillClass.RENT else "equal",
        default_estimate=bill.default_estimate,
        paid_to=paid_to_out(session, bill.paid_to_contact_id),
        removable=bill.starting is None,
    )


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
    return [bill_out(session, bill) for bill in bills]
