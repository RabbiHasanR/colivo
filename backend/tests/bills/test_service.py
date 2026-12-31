import uuid
from datetime import date
from decimal import Decimal

import pytest
from redis import Redis
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, Role
from app.modules.bills import service
from app.modules.bills.models import BillCategory, BillClass
from app.modules.bills.schemas import BillCategoryIn, BillCategoryPatch
from app.modules.contacts import service as contacts_service
from app.modules.contacts.models import Contact, HomeContactKind
from app.modules.contacts.schemas import ContactEndIn
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes import service as homes_service
from app.modules.homes.models import Home
from tests.accounts.test_service import sign_up_with_new_code
from tests.conftest import MovableClock, new_member, queries_of
from tests.contacts.test_service import nurul, rahima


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


@pytest.mark.parametrize(
    ("whose", "status", "detail"),
    [
        pytest.param(
            "left", 400, "Rahima Begum has left; choose a current contact.", id="left"
        ),
        pytest.param("another home's", 404, "Contact not found.", id="another home"),
    ],
)
def test_paid_to_must_be_a_current_contact(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    whose: str,
    status: int,
    detail: str,
) -> None:
    """
    GIVEN Rahima Begum, who left on 20 Nov 2026; and another home's cook
    WHEN  the owner adds the Cook bill paid to Rahima, or to the other cook
    THEN  it is refused: 400 for a contact who left, 404 for another home's
    """
    if whose == "left":
        contact = add_rahima(session, owner, clock)
        contact.ended_on = date(2026, 11, 20)
        session.flush()
    else:
        other = Home(code="OF-0001", name="Old Fort", first_month=date(2026, 1, 1))
        session.add(other)
        session.flush()
        contact = Contact(
            home_id=other.id,
            kind=HomeContactKind.COOK,
            name="Their Cook",
            started_on=date(2026, 1, 1),
        )
        session.add(contact)
        session.flush()

    with pytest.raises(HTTPException) as refused:
        service.add_bill(
            session, owner, cook_bill(paid_to_contact_id=contact.id), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (status, detail)


def test_a_contact_who_left_stays_on_their_bills_marked_left(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the Cook bill, paid to Rahima Begum
    WHEN  Rahima is marked as left on 20 Nov 2026
    THEN  the Cook bill is still paid to her, marked as left
    """
    cook = add_rahima(session, owner, clock)
    service.add_bill(session, owner, cook_bill(paid_to_contact_id=cook.id), clock())

    contacts_service.end_contact(
        session, owner, cook.id, ContactEndIn(ended_on=date(2026, 11, 20)), clock()
    )

    [bill] = service.list_bills(session, owner.home_id)
    assert bill.paid_to is not None
    assert (bill.paid_to.name, bill.paid_to.left) == ("Rahima Begum", True)


def test_a_bill_paid_to_a_returning_contact_no_longer_says_they_left(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the Cook bill, paid to Rahima Begum, who left on 20 Nov 2026
    WHEN  the owner brings Rahima back
    THEN  the Cook bill is paid to her, no longer marked as left
    """
    cook = add_rahima(session, owner, clock)
    service.add_bill(session, owner, cook_bill(paid_to_contact_id=cook.id), clock())
    contacts_service.end_contact(
        session, owner, cook.id, ContactEndIn(ended_on=date(2026, 11, 20)), clock()
    )

    contacts_service.reactivate_contact(session, owner, cook.id)

    [bill] = service.list_bills(session, owner.home_id)
    assert bill.paid_to is not None
    assert (bill.paid_to.name, bill.paid_to.left) == ("Rahima Begum", False)


def test_saving_the_landlord_makes_landlord_rent_paid_to_them(
    session: Session, redis_client: Redis, clock: MovableClock
) -> None:
    """
    GIVEN a new home: Landlord rent is paid to nobody yet
    WHEN  the owner saves Nurul Hossain as the landlord, then changes Landlord
          rent's Paid to to Rahima, and saves the landlord again
    THEN  Landlord rent was paid to Nurul after the first save, and stays paid
          to Rahima after the second
    """
    owner = sign_up_with_new_code(session, redis_client, clock)
    contacts_service.set_landlord(session, owner, nurul(), clock())
    landlord_rent = next(
        each
        for each in service.list_bills(session, owner.home_id)
        if each.name == "Landlord rent"
    )
    first = landlord_rent.paid_to
    cook = add_rahima(session, owner, clock)
    service.update_bill(
        session, owner, landlord_rent.id, BillCategoryPatch(paid_to_contact_id=cook.id)
    )

    contacts_service.set_landlord(session, owner, nurul(name="Nurul H."), clock())

    after = next(
        each
        for each in service.list_bills(session, owner.home_id)
        if each.name == "Landlord rent"
    )
    assert first is not None and first.name == "Nurul Hossain"
    assert after.paid_to is not None and after.paid_to.name == "Rahima Begum"


@pytest.mark.parametrize(
    ("role", "phones"),
    [
        pytest.param(
            Role.MEMBER,
            {"Cook": "01911-223344", "Landlord": None, "Old cook": None},
            id="a member",
        ),
        pytest.param(
            Role.MANAGER,
            {
                "Cook": "01911-223344",
                "Landlord": "01711-234567",
                "Old cook": "01311-556677",
            },
            id="a manager",
        ),
    ],
)
def test_a_member_sees_no_phone_of_the_landlord_or_a_contact_who_left(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    role: Role,
    phones: dict[str, str | None],
) -> None:
    """
    GIVEN bills paid to Rahima (the cook), to the landlord, and to Salma, a
          cook who left; each has a phone
    WHEN  a member, or a manager, reads the bills
    THEN  the member gets every name and only Rahima's phone; the manager
          gets all three phones
    """
    cook = add_rahima(session, owner, clock)
    landlord = contacts_service.set_landlord(session, owner, nurul(), clock())
    salma = contacts_service.add_contact(
        session,
        owner,
        rahima(
            name="Salma Khatun", methods=[{"kind": "phone", "value": "01311-556677"}]
        ),
        clock(),
    )
    for name, contact in (("Cook", cook), ("Landlord", landlord), ("Old cook", salma)):
        bill = cook_bill(name=name, paid_to_contact_id=contact.id)
        service.add_bill(session, owner, bill, clock())
    contacts_service.end_contact(
        session, owner, salma.id, ContactEndIn(ended_on=date(2026, 11, 20)), clock()
    )
    hijam = new_member(session, owner.home_id, "Hijam", "+8801912345678", role)

    bills = service.list_bills_for(session, hijam)

    paid_to = {bill.name: bill.paid_to for bill in bills if bill.paid_to}
    assert {name: each.phone for name, each in paid_to.items()} == phones
    assert [each.name for each in paid_to.values()] == [
        "Rahima Begum",
        "Nurul Hossain",
        "Salma Khatun",
    ]


def test_reading_our_bills_takes_the_same_queries_however_many(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the Cook bill, paid to Rahima Begum, who has a phone
    WHEN  the home has 4 more bills, each paid to someone else with a phone,
          and the owner reads them again
    THEN  reading them takes as many queries as before
    """

    def read() -> object:
        return service.list_bills_for(session, owner)

    def add(name: str) -> None:
        payee = contacts_service.add_contact(
            session, owner, rahima(name=f"{name} payee"), clock()
        )
        bill = cook_bill(name=name, paid_to_contact_id=payee.id)
        service.add_bill(session, owner, bill, clock())

    add("Cook")
    before = queries_of(session, read)
    for name in ("Gas", "Internet", "Water", "Garbage"):
        add(name)

    assert queries_of(session, read) == before
