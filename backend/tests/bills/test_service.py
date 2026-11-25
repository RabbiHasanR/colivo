import uuid
from decimal import Decimal

import pytest
from redis import Redis
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership
from app.modules.bills import service
from app.modules.bills.models import BillCategory, BillClass
from app.modules.bills.schemas import BillCategoryIn, BillCategoryPatch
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


def test_a_bill_name_taken_in_any_case_is_refused(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" has a Cook bill, and had a Gas bill, now removed
    WHEN  another bill called "cook" is added, and then one called "Gas"
    THEN  "cook" is refused with 409 "There's already a bill called Cook.";
          "Gas" is added, because the removed one frees its name
    """
    service.add_bill(session, owner, cook_bill(), clock())
    gas = service.add_bill(session, owner, cook_bill(name="Gas"), clock())
    gas.archived_at = clock()
    session.flush()

    with pytest.raises(HTTPException) as refused:
        service.add_bill(session, owner, cook_bill(name="cook"), clock())
    service.add_bill(session, owner, cook_bill(name="Gas"), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "There's already a bill called Cook.",
    )


def bill_history(session: Session, bill_id: uuid.UUID) -> list[ChangeLog]:
    """A bill's history rows, oldest first."""
    return list(
        session.exec(
            select(ChangeLog)
            .where(
                ChangeLog.entity == ChangeEntity.BILL_CATEGORY,
                ChangeLog.entity_id == bill_id,
            )
            .order_by(col(ChangeLog.created_at), col(ChangeLog.id))
        ).all()
    )


def test_editing_a_bill_keeps_the_old_estimate_in_history(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the Cook bill, estimated at ৳2,500 every month
    WHEN  the owner changes the estimate to ৳2,800
    THEN  the bill has ৳2,800, and the history keeps 2,500 → 2,800 with who
    """
    bill = service.add_bill(session, owner, cook_bill(), clock())

    service.update_bill(
        session, owner, bill.id, BillCategoryPatch(default_estimate=Decimal("2800"))
    )

    assert session.get_one(BillCategory, bill.id).default_estimate == Decimal("2800.00")
    change = bill_history(session, bill.id)[-1]
    assert (change.action, change.changed_by, change.old_values, change.new_values) == (
        ChangeAction.UPDATE,
        owner.id,
        {"default_estimate": "2500.00"},
        {"default_estimate": "2800.00"},
    )


def test_clearing_the_estimate_makes_a_bill_actual_only(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the Cook bill, estimated at ৳2,500 every month
    WHEN  the owner clears its estimate
    THEN  it has no estimate ("Actual only"), and the history keeps 2,500 → none
    """
    bill = service.add_bill(session, owner, cook_bill(), clock())

    service.update_bill(
        session, owner, bill.id, BillCategoryPatch(default_estimate=None)
    )

    assert session.get_one(BillCategory, bill.id).default_estimate is None
    assert bill_history(session, bill.id)[-1].new_values == {"default_estimate": None}


def test_removing_a_bill_archives_it(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the Cook bill
    WHEN  the owner removes it
    THEN  it leaves the list, its row is kept as archived, and the history
          keeps the removal
    """
    bill = service.add_bill(session, owner, cook_bill(), clock())

    service.remove_bill(session, owner, bill.id, clock())

    assert service.list_bills(session, owner.home_id) == []
    assert session.get_one(BillCategory, bill.id).archived_at == clock()
    assert bill_history(session, bill.id)[-1].action == ChangeAction.DELETE


@pytest.mark.parametrize(
    ("how", "detail"),
    [
        pytest.param(
            "remove",
            "Landlord rent is a bill every home has; it can't be removed.",
            id="remove",
        ),
        pytest.param("change group", "Landlord rent stays in its group.", id="group"),
    ],
)
def test_a_starting_bill_cannot_be_removed_or_change_group(
    session: Session, redis_client: Redis, clock: MovableClock, how: str, detail: str
) -> None:
    """
    GIVEN a new home, with its Landlord rent bill
    WHEN  the owner removes it, or moves it to the postpaid group
    THEN  it is refused with 400 and why; the bill is unchanged
    """
    owner = sign_up_with_new_code(session, redis_client, clock)
    [landlord_rent] = [
        each
        for each in service.list_bills(session, owner.home_id)
        if each.name == "Landlord rent"
    ]

    with pytest.raises(HTTPException) as refused:
        if how == "remove":
            service.remove_bill(session, owner, landlord_rent.id, clock())
        else:
            service.update_bill(
                session,
                owner,
                landlord_rent.id,
                BillCategoryPatch(bill_class=BillClass.POSTPAID),
            )

    assert (refused.value.status_code, refused.value.detail) == (400, detail)
    assert bills_of(session, owner.home_id)[1] == (
        "Landlord rent",
        "rent",
        "landlord_rent",
    )
