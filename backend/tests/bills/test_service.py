from decimal import Decimal

from redis import Redis
from sqlmodel import Session, col, select

from app.modules.accounts.models import Membership
from app.modules.bills import service
from app.modules.bills.models import BillCategory
from app.modules.bills.schemas import BillCategoryIn
from app.modules.contacts import service as contacts_service
from app.modules.contacts.models import Contact
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes import service as homes_service
from tests.accounts.test_service import sign_up_with_new_code
from tests.conftest import MovableClock
from tests.contacts.test_service import rahima


def bills_of(session: Session, home_id: object) -> list[tuple[str, str, str | None]]:
    """The home's active bills, A to Z: (name, class, starting)."""
    rows = session.exec(
        select(BillCategory)
        .where(BillCategory.home_id == home_id, col(BillCategory.archived_at).is_(None))
        .order_by(col(BillCategory.name))
    ).all()
    return [(row.name, row.bill_class, row.starting) for row in rows]


def test_sign_up_gives_the_home_household_and_landlord_rent(
    session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN nobody has signed up
    WHEN  Rabbi Hasan signs up and creates "Our Flat"
    THEN  the home has two bills: Household (other) and Landlord rent (rent),
          marked as its starting bills
    """
    owner = sign_up_with_new_code(session, redis_client, clock)

    assert bills_of(session, owner.home_id) == [
        ("Household", "other", "household"),
        ("Landlord rent", "rent", "landlord_rent"),
    ]


def cook_bill(**changes: object) -> BillCategoryIn:
    """The Cook bill: postpaid, ৳2,500 every month, with changes."""
    fields: dict[str, object] = {
        "name": "Cook",
        "bill_class": "postpaid",
        "default_estimate": Decimal("2500"),
    }
    return BillCategoryIn.model_validate(fields | changes)


def add_rahima(session: Session, owner: Membership, clock: MovableClock) -> Contact:
    """Rahima Begum, the cook, as a current contact of the owner's home."""
    return contacts_service.add_contact(session, owner, rahima(), clock())


def test_owner_adds_a_bill_with_a_group_an_estimate_and_paid_to(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", with Rahima Begum, the cook
    WHEN  the owner adds the Cook bill: postpaid, ৳2,500 every month, paid to Rahima
    THEN  the home has it, with those details, and the history keeps it
    """
    cook = add_rahima(session, owner, clock)

    added = service.add_bill(
        session, owner, cook_bill(paid_to_contact_id=cook.id), clock()
    )

    saved = session.get_one(BillCategory, added.id)
    assert (
        saved.name,
        saved.bill_class,
        saved.default_estimate,
        saved.paid_to_contact_id,
        saved.starting,
    ) == ("Cook", "postpaid", Decimal("2500.00"), cook.id, None)
    assert session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.BILL_CATEGORY,
            ChangeLog.entity_id == added.id,
            ChangeLog.action == ChangeAction.CREATE,
        )
    ).one()


def test_setup_ticks_bills_once_the_home_adds_one(
    session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN a new home: only Household and Landlord rent; then a bill that was
          added and archived
    WHEN  the checklist is read before, after the archived one, and after
          the Cook bill is added
    THEN  "bills" is done only once the home has a bill of its own in use
    """
    owner = sign_up_with_new_code(session, redis_client, clock)

    def done() -> bool:
        steps = homes_service.get_setup(session, owner.home_id).steps
        return "bills" in {step.key for step in steps if step.done}

    before = done()
    archived = service.add_bill(session, owner, cook_bill(name="Gas"), clock())
    archived.archived_at = clock()
    session.flush()
    with_archived = done()

    service.add_bill(session, owner, cook_bill(), clock())

    assert (before, with_archived, done()) == (False, False, True)
