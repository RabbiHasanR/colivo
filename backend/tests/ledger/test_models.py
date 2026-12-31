import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.accounts.models import Membership
from app.modules.bills.models import Bill
from app.modules.files.models import AttachmentPurpose
from app.modules.homes.models import Home
from app.modules.ledger.models import (
    DeleteReason,
    Entry,
    EntryItem,
    EntryKind,
    EntryStatus,
    Fund,
    FundKeeper,
    FundKind,
    PaidFor,
    PaymentMethod,
    RejectReason,
    ReturnReason,
    SharedFrom,
)
from tests.conftest import TEST_NOW, a_file
from tests.ledger.conftest import Funds, a_category, a_contact
from tests.meals.conftest import TODAY, Flat


def grocery_row(session: Session, buyer: Membership, **changes: Any) -> Entry:
    """A waiting ৳450 grocery entry ``buyer`` sent with a new receipt, with
    changes (unsaved)."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "home_id": buyer.home_id,
        "kind": EntryKind.GROCERY,
        "occurred_on": TODAY,
        "amount": Decimal(450),
        "pocket_part": Decimal(450),
        "member_id": buyer.id,
        "note": "Potatoes, onions, eggs",
        "receipt_id": a_file(session, buyer, purpose=AttachmentPurpose.RECEIPT).id,
        "status": EntryStatus.WAITING,
        "created_by": buyer.id,
    }
    return Entry(**(fields | changes))


def test_two_entries_never_share_a_receipt(session: Session, flat: Flat) -> None:
    """
    GIVEN Maruf's grocery entry with his receipt
    WHEN  a second entry is saved with the same receipt
    THEN  the database refuses it
    """
    first = grocery_row(session, flat.maruf)
    session.add(first)
    session.flush()

    session.add(grocery_row(session, flat.maruf, receipt_id=first.receipt_id))

    with pytest.raises(IntegrityError, match="uq_entry_receipt_id"):
        session.flush()


@pytest.mark.parametrize(
    ("changes", "check"),
    [
        ({"amount": Decimal(0), "pocket_part": Decimal(0)}, "ck_entry_amount"),
        ({"pocket_part": Decimal(500)}, "ck_entry_pocket_part"),
        ({"pocket_part": Decimal(-1)}, "ck_entry_pocket_part"),
        ({"note": "   "}, "ck_entry_note"),
        ({"note": "x" * 201}, "ck_entry_note"),
        ({"reject_note": "x" * 201}, "ck_entry_reject_note"),
        ({"receipt_id": None}, "ck_entry_receipt"),
        ({"decided_at": TEST_NOW}, "ck_entry_decided"),
        ({"reject_reason": RejectReason.OTHER}, "ck_entry_rejected"),
        ({"status": EntryStatus.REJECTED}, "ck_entry_rejected"),
    ],
    ids=[
        "৳0",
        "pocket part above the amount",
        "pocket part below 0",
        "blank note",
        "201-character note",
        "201-character reject note",
        "groceries with no receipt",
        "decided when but not by whom",
        "a reject reason while waiting",
        "rejected with no reason",
    ],
)
def test_entry_checks_refuse_impossible_rows(
    session: Session, flat: Flat, changes: dict[str, Any], check: str
) -> None:
    """
    GIVEN Maruf's waiting ৳450 grocery entry, with one thing made impossible
    WHEN  it is saved
    THEN  the database refuses it, naming the rule broken
    """
    session.add(grocery_row(session, flat.maruf, **changes))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


@pytest.mark.parametrize(
    ("changes", "check"),
    [
        ({"paid_for": PaidFor.RENT}, "ck_entry_paid_for_kind"),
        ({"method": PaymentMethod.BKASH}, "ck_entry_method_kind"),
        ({"transaction_ref": "8K2Q91"}, "ck_entry_transaction_method"),
    ],
    ids=[
        "groceries with a purpose",
        "groceries with a method",
        "a transaction ID without a method",
    ],
)
def test_the_database_refuses_payment_fields_on_other_kinds(
    session: Session, flat: Flat, changes: dict[str, Any], check: str
) -> None:
    """
    GIVEN Maruf's waiting ৳450 grocery entry, given a payment's purpose, a
          method, or a transaction ID with no method
    WHEN  it is saved
    THEN  the database refuses it, naming the rule broken
    """
    session.add(grocery_row(session, flat.maruf, **changes))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


def test_a_home_has_only_one_fund_of_each_kind(session: Session, flat: Flat) -> None:
    """
    GIVEN Our Flat has a grocery fund
    WHEN  a second grocery fund is saved for it
    THEN  the database refuses it
    """
    session.add(Fund(home_id=flat.home_id, kind=FundKind.GROCERY))
    session.flush()

    session.add(Fund(home_id=flat.home_id, kind=FundKind.GROCERY))

    with pytest.raises(IntegrityError, match="uq_fund_home_id_kind"):
        session.flush()


def test_two_open_funds_of_a_home_never_share_a_name(
    session: Session, owner: Membership, flat: Flat
) -> None:
    """
    GIVEN Our Flat closed a fund called "New sofa", and another home has one
    WHEN  Our Flat makes a "New sofa", then a "NEW SOFA"
    THEN  the first is saved, and the database refuses the second
    """
    other = Home(code="OF-0001", name="Old Fort", first_month=date(2026, 11, 1))
    session.add(other)
    session.flush()
    closed_at = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    sofa: dict[str, Any] = {"kind": FundKind.CUSTOM, "name": "New sofa"}
    session.add(Fund(home_id=flat.home_id, closed_at=closed_at, **sofa))
    session.add(Fund(home_id=other.id, **sofa))
    session.add(Fund(home_id=flat.home_id, **sofa))
    session.flush()

    session.add(Fund(home_id=flat.home_id, kind=FundKind.CUSTOM, name="NEW SOFA"))

    with pytest.raises(IntegrityError, match="uq_fund_open_name"):
        session.flush()


@pytest.mark.parametrize(
    ("fields", "check"),
    [
        ({"kind": FundKind.CUSTOM}, "ck_fund_named"),
        ({"kind": FundKind.CUSTOM, "name": "  "}, "ck_fund_name"),
        ({"kind": FundKind.CUSTOM, "name": "x" * 41}, "ck_fund_name"),
        ({"kind": FundKind.HOME, "name": "Home fund"}, "ck_fund_named"),
        (
            {"kind": FundKind.HOME, "closed_at": datetime(2026, 11, 20, tzinfo=UTC)},
            "ck_fund_closed_at",
        ),
    ],
    ids=["no name", "a blank name", "41 characters", "a named home fund", "closed"],
)
def test_only_a_new_fund_has_a_name_and_closes(
    session: Session, flat: Flat, fields: dict[str, Any], check: str
) -> None:
    """
    GIVEN Our Flat
    WHEN  a new fund with no name, a blank or a 41-character one is saved, or
          a home fund with a name or a closing time
    THEN  the database refuses it
    """
    session.add(Fund(home_id=flat.home_id, **fields))

    with pytest.raises(IntegrityError, match=f'"{check}"'):
        session.flush()


def maruf_keeps(flat: Flat, funds: Funds) -> FundKeeper:
    """Maruf's link to the grocery fund from 21 Nov (unsaved)."""
    return FundKeeper(
        home_id=flat.home_id,
        fund_id=funds.grocery.id,
        membership_id=flat.maruf.id,
        started_on=TODAY,
    )


def test_a_member_keeps_a_fund_only_once_at_a_time(
    session: Session, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN Maruf keeps the grocery fund
    WHEN  a second current link for him and that fund is saved
    THEN  the database refuses it
    """
    session.add(maruf_keeps(flat, funds))
    session.flush()

    session.add(maruf_keeps(flat, funds))

    with pytest.raises(IntegrityError, match="uq_fund_keeper_current"):
        session.flush()


def test_a_keeper_link_never_ends_before_it_starts(
    session: Session, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN Maruf's link to the grocery fund starts on 21 Nov
    WHEN  it is saved ending on 20 Nov
    THEN  the database refuses it
    """
    session.add(
        FundKeeper(
            home_id=flat.home_id,
            fund_id=funds.grocery.id,
            membership_id=flat.maruf.id,
            started_on=TODAY,
            ended_on=TODAY - timedelta(days=1),
        )
    )

    with pytest.raises(IntegrityError, match="ck_fund_keeper_ended_on"):
        session.flush()


@pytest.mark.parametrize(
    ("case", "check"),
    [
        ("a shared part with no source", "ck_entry_shared"),
        ("fund groceries with no fund", "ck_entry_fund"),
        ("money put in with no fund", "ck_entry_fund"),
        ("a holder on groceries", "ck_entry_holder"),
        ("money put in with no holder", "ck_entry_holder"),
        ("money put in with no receipt", "ck_entry_receipt"),
        ("an unknown source", "ck_entry_shared_from"),
    ],
)
def test_fund_cash_checks_refuse_impossible_rows(
    session: Session, flat: Flat, funds: Funds, case: str, check: str
) -> None:
    """
    GIVEN Maruf's waiting ৳450 grocery entry, or his ৳450 put in the grocery
          fund for Hijam, with one thing about whose cash made impossible
    WHEN  it is saved
    THEN  the database refuses it, naming the rule broken
    """
    from_fund = {
        "shared_from": "held",
        "pocket_part": Decimal(0),
        "fund_id": funds.grocery.id,
    }
    put_in = {
        "kind": EntryKind.FUND_IN,
        "note": None,
        "fund_id": funds.grocery.id,
        "holder_id": flat.hijam.id,
    }
    changes = {
        "a shared part with no source": {"pocket_part": Decimal(400)},
        "fund groceries with no fund": from_fund | {"fund_id": None},
        "money put in with no fund": put_in | {"fund_id": None},
        "a holder on groceries": {"holder_id": flat.hijam.id},
        "money put in with no holder": put_in | {"holder_id": None},
        "money put in with no receipt": put_in | {"receipt_id": None},
        "an unknown source": from_fund | {"shared_from": "gift"},
    }[case]
    session.add(grocery_row(session, flat.maruf, **changes))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


@pytest.mark.parametrize("kind", [EntryKind.GIVE, EntryKind.HANDOVER])
def test_a_give_or_handover_names_two_different_people(
    session: Session, flat: Flat, funds: Funds, kind: EntryKind
) -> None:
    """
    GIVEN a ৳500 give, or a handover, of the grocery fund's cash
    WHEN  it is saved with Maruf on both sides
    THEN  the database refuses it
    """
    session.add(
        grocery_row(
            session,
            flat.maruf,
            kind=kind,
            note=None,
            receipt_id=None,
            amount=Decimal(500),
            pocket_part=Decimal(0),
            shared_from="held",
            fund_id=funds.grocery.id,
            holder_id=flat.maruf.id,
        )
    )

    with pytest.raises(IntegrityError, match="ck_entry_two_people"):
        session.flush()


@pytest.mark.parametrize("case", ["a grocery entry", "the same fund"])
def test_to_fund_is_for_handovers_to_another_fund(
    session: Session, flat: Flat, funds: Funds, case: str
) -> None:
    """
    GIVEN groceries paid from the grocery fund, or a handover of its cash
          from Rabbi to Hijam
    WHEN  it is saved moving into the home fund (the groceries), or into
          the grocery fund itself (the handover)
    THEN  the database refuses it
    """
    is_handover = case == "the same fund"
    session.add(
        grocery_row(
            session,
            flat.rabbi,
            kind=EntryKind.HANDOVER if is_handover else EntryKind.GROCERY,
            note=None if is_handover else "Rice",
            receipt_id=None
            if is_handover
            else a_file(session, flat.rabbi, purpose=AttachmentPurpose.RECEIPT).id,
            amount=Decimal(500),
            pocket_part=Decimal(0),
            shared_from="held",
            fund_id=funds.grocery.id,
            to_fund_id=funds.grocery.id if is_handover else funds.home.id,
            holder_id=flat.hijam.id if is_handover else None,
        )
    )

    with pytest.raises(IntegrityError, match="ck_entry_to_fund"):
        session.flush()


@pytest.mark.parametrize(
    ("item", "constraint"),
    [
        ({"price": Decimal(0)}, "ck_entry_item_price"),
        ({"name": "   "}, "ck_entry_item_name"),
        ({"position": 0}, "uq_entry_item_entry_id"),
    ],
    ids=["price of 0", "blank name", "two items in one place"],
)
def test_an_item_has_a_name_a_price_above_0_and_its_own_place(
    session: Session, flat: Flat, item: dict[str, Any], constraint: str
) -> None:
    """
    GIVEN Maruf's grocery entry with Rice ৳300 as its first item
    WHEN  an item is saved with a price of ৳0, a blank name, or in the
          first item's place
    THEN  the database refuses it
    """
    entry = grocery_row(session, flat.maruf, note=None)
    session.add(entry)
    session.flush()
    session.add(
        EntryItem(entry_id=entry.id, position=0, name="Rice", price=Decimal(300))
    )
    session.flush()
    fields: dict[str, Any] = {"position": 1, "name": "Oil", "price": Decimal(180)}

    session.add(EntryItem(entry_id=entry.id, **(fields | item)))

    with pytest.raises(IntegrityError, match=constraint):
        session.flush()


@pytest.mark.parametrize(
    ("changes", "check"),
    [
        ({"status": EntryStatus.DELETED}, "ck_entry_deleted"),
        ({"delete_reason": DeleteReason.OTHER}, "ck_entry_deleted"),
        (
            {
                "status": EntryStatus.DELETED,
                "delete_reason": DeleteReason.OTHER,
                "delete_note": "x" * 201,
            },
            "ck_entry_delete_note",
        ),
    ],
    ids=["deleted with no reason", "a reason while waiting", "a 201-character note"],
)
def test_a_delete_reason_goes_with_the_deleted_status_only(
    session: Session, flat: Flat, changes: dict[str, Any], check: str
) -> None:
    """
    GIVEN Maruf's waiting grocery entry
    WHEN  it is saved deleted with no reason, with a delete reason while it
          waits, or with a delete note of 201 characters
    THEN  the database refuses it
    """
    session.add(grocery_row(session, flat.maruf, **changes))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


def test_only_money_put_in_has_a_members_confirmation(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN Maruf's waiting grocery entry
    WHEN  it is saved with a member's confirmation, which only money put in
          that someone else recorded has
    THEN  the database refuses it
    """
    session.add(grocery_row(session, flat.maruf, member_confirmed_at=TEST_NOW))

    with pytest.raises(IntegrityError, match="ck_entry_member_confirmed"):
        session.flush()


@pytest.mark.parametrize(
    ("kind", "changes", "check"),
    [
        (EntryKind.BILL, {"bill_category_id": None}, "ck_entry_bill_category"),
        (EntryKind.BILL, {"receipt_id": None}, "ck_entry_receipt"),
        (EntryKind.BILL, {"holder_id": "maruf"}, "ck_entry_holder"),
        (EntryKind.GROCERY, {"bill_id": "bill"}, "ck_entry_bill_kind"),
        (
            EntryKind.FUND_IN,
            {
                "paid_to_contact_id": "contact",
                "fund_id": "fund",
                "holder_id": "rabbi",
                "note": None,
            },
            "ck_entry_paid_to_kind",
        ),
    ],
    ids=[
        "a bill paid without its category",
        "a bill paid without a receipt",
        "a bill paid with a holder",
        "groceries paying a bill",
        "money put in with a Paid to",
    ],
)
def test_the_database_refuses_bill_fields_on_other_kinds(
    session: Session,
    flat: Flat,
    funds: Funds,
    kind: EntryKind,
    changes: dict[str, Any],
    check: str,
) -> None:
    """
    GIVEN Maruf's ৳450 bill paid for the cook, his ৳450 groceries or money he
          put in, with one bill rule broken
    WHEN  it is saved
    THEN  the database refuses it, naming the rule broken
    """
    cook = a_category(session, flat.home_id)
    bill = Bill(
        home_id=flat.home_id,
        bill_category_id=cook.id,
        month=TODAY.replace(day=1),
        amount=Decimal(2500),
        created_by=flat.rabbi.id,
    )
    session.add(bill)
    session.flush()
    named = {
        "maruf": flat.maruf.id,
        "rabbi": flat.rabbi.id,
        "fund": funds.grocery.id,
        "bill": bill.id,
        "contact": a_contact(session, flat.home_id).id,
    }
    fields: dict[str, Any] = {"kind": kind}
    if kind == EntryKind.BILL:
        fields["bill_category_id"] = cook.id
    fields |= {key: named.get(value, value) for key, value in changes.items()}
    session.add(grocery_row(session, flat.maruf, **fields))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


@pytest.mark.parametrize(
    ("changes", "check"),
    [({"amount": Decimal(0)}, "ck_bill_amount"), ({"month": TODAY}, "ck_bill_month")],
    ids=["৳0", "not a 1st"],
)
def test_the_database_refuses_a_bill_of_zero_or_a_month_not_a_first(
    session: Session, flat: Flat, changes: dict[str, Any], check: str
) -> None:
    """
    GIVEN the cook's ৳2,500 bill for November, at ৳0 or for 21 Nov
    WHEN  it is saved
    THEN  the database refuses it, naming the rule broken
    """
    fields: dict[str, Any] = {
        "home_id": flat.home_id,
        "bill_category_id": a_category(session, flat.home_id).id,
        "month": TODAY.replace(day=1),
        "amount": Decimal(2500),
        "created_by": flat.rabbi.id,
    }
    session.add(Bill(**(fields | changes)))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


@pytest.mark.parametrize(
    ("kind", "check"),
    [
        (EntryKind.GIVE, None),
        (EntryKind.FUND_IN, "ck_entry_bill_kind"),
        (EntryKind.HANDOVER, "ck_entry_bill_kind"),
    ],
    ids=["money given", "money put in", "a handover"],
)
def test_the_database_lets_only_bills_and_gives_name_a_bill(
    session: Session, flat: Flat, funds: Funds, kind: EntryKind, check: str | None
) -> None:
    """
    GIVEN the cook's ৳2,500 bill for November
    WHEN  ৳450 of the home fund that Rabbi gives Maruf, that Maruf puts in
          with Rabbi, or that Maruf hands Rabbi, is saved naming it
    THEN  the money given is saved; the others are refused, naming the rule
    """
    bill = Bill(
        home_id=flat.home_id,
        bill_category_id=a_category(session, flat.home_id).id,
        month=TODAY.replace(day=1),
        amount=Decimal(2500),
        created_by=flat.rabbi.id,
    )
    session.add(bill)
    session.flush()
    from_cash = kind != EntryKind.FUND_IN
    row = grocery_row(
        session,
        flat.maruf,
        kind=kind,
        fund_id=funds.home.id,
        holder_id=flat.rabbi.id,
        pocket_part=Decimal(0) if from_cash else Decimal(450),
        shared_from=SharedFrom.HELD if from_cash else None,
        bill_id=bill.id,
    )
    session.add(row)

    if check is None:
        session.flush()
        assert session.get_one(Entry, row.id).bill_id == bill.id
    else:
        with pytest.raises(IntegrityError, match=check):
            session.flush()


# Return or exchange (Phase 5, group 6).


def return_row(session: Session, original: Entry, **changes: Any) -> Entry:
    """A waiting return of ৳800 of ``original`` for a ৳350 plug, ৳450 back
    to the pocket, Not needed, with a new slip and plug receipt, with
    changes (unsaved)."""
    returner = original.member_id
    uploader = session.get_one(Membership, returner)
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "home_id": original.home_id,
        "kind": EntryKind.RETURN,
        "original_id": original.id,
        "occurred_on": TODAY,
        "amount": Decimal(450),
        "pocket_part": Decimal(450),
        "returned": Decimal(800),
        "taken": Decimal(350),
        "note": "Plug, 2-pin",
        "taken_receipt_id": a_file(
            session, uploader, purpose=AttachmentPurpose.RECEIPT
        ).id,
        "return_reason": ReturnReason.NOT_NEEDED,
        "member_id": returner,
        "receipt_id": a_file(session, uploader, purpose=AttachmentPurpose.RECEIPT).id,
        "status": EntryStatus.WAITING,
        "created_by": returner,
    }
    return Entry(**(fields | changes))


def confirmed_wire(session: Session, flat: Flat) -> Entry:
    """Maruf's confirmed ৳800 of groceries from his pocket, saved."""
    wire = grocery_row(
        session,
        flat.maruf,
        amount=Decimal(800),
        pocket_part=Decimal(800),
        status=EntryStatus.CONFIRMED,
    )
    session.add(wire)
    session.flush()
    return wire


def test_a_return_with_0_back_is_saved(session: Session, flat: Flat) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of groceries
    WHEN  a return of all of it for something of the same price is saved
    THEN  the database keeps it, with ৳0 back
    """
    wire = confirmed_wire(session, flat)
    session.add(
        return_row(
            session, wire, amount=Decimal(0), pocket_part=Decimal(0), taken=Decimal(800)
        )
    )

    session.flush()


@pytest.mark.parametrize(
    ("changes", "check"),
    [
        ({"original_id": None}, "ck_entry_original"),
        ({"returned": None}, "ck_entry_return_fields"),
        ({"taken": None}, "ck_entry_return_fields"),
        ({"return_reason": None}, "ck_entry_return_fields"),
        (
            {
                "returned": Decimal(0),
                "taken": Decimal(0),
                "amount": Decimal(0),
                "pocket_part": Decimal(0),
                "taken_receipt_id": None,
            },
            "ck_entry_returned",
        ),
        (
            {
                "taken": Decimal(-50),
                "amount": Decimal(850),
                "pocket_part": Decimal(850),
                "taken_receipt_id": None,
            },
            "ck_entry_taken",
        ),
        ({"amount": Decimal(500)}, "ck_entry_money_back"),
        ({"taken_receipt_id": None}, "ck_entry_taken_receipt"),
        (
            {"taken": Decimal(0), "amount": Decimal(800), "pocket_part": Decimal(800)},
            "ck_entry_taken_receipt",
        ),
        ({"holder_id": "rabbi"}, "ck_entry_holder"),
        ({"receipt_id": None}, "ck_entry_receipt"),
        (
            {"pocket_part": Decimal(300), "shared_from": SharedFrom.GIVEN},
            "ck_entry_fund",
        ),
    ],
    ids=[
        "a return of no entry",
        "no value returned",
        "nothing said taken",
        "no reason",
        "৳0 returned",
        "taken below ৳0",
        "money back not returned less taken",
        "something taken without its receipt",
        "a taken receipt with nothing taken",
        "a holder on a return",
        "no slip",
        "a shared part back with no fund",
    ],
)
def test_return_checks_refuse_impossible_rows(
    session: Session, flat: Flat, changes: dict[str, Any], check: str
) -> None:
    """
    GIVEN a return of Maruf's confirmed ৳800 of groceries, with one thing
          made impossible
    WHEN  it is saved
    THEN  the database refuses it, naming the rule broken
    """
    wire = confirmed_wire(session, flat)
    if changes.get("holder_id") == "rabbi":
        changes = changes | {"holder_id": flat.rabbi.id}
    session.add(return_row(session, wire, **changes))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


def test_return_fields_are_refused_on_groceries(session: Session, flat: Flat) -> None:
    """
    GIVEN Maruf's waiting ৳450 of groceries, said to return ৳800
    WHEN  it is saved
    THEN  the database refuses it: only a return has a value returned
    """
    session.add(grocery_row(session, flat.maruf, returned=Decimal(800)))

    with pytest.raises(IntegrityError, match="ck_entry_return_fields"):
        session.flush()


def test_a_taken_receipt_is_used_once(session: Session, flat: Flat) -> None:
    """
    GIVEN a return of Maruf's confirmed ৳800 of groceries, with its plug
          receipt
    WHEN  a second return is saved with the same plug receipt
    THEN  the database refuses it
    """
    wire = confirmed_wire(session, flat)
    first = return_row(
        session,
        wire,
        returned=Decimal(400),
        amount=Decimal(50),
        pocket_part=Decimal(50),
    )
    session.add(first)
    session.flush()

    session.add(
        return_row(
            session,
            wire,
            returned=Decimal(400),
            amount=Decimal(50),
            pocket_part=Decimal(50),
            taken_receipt_id=first.taken_receipt_id,
        )
    )

    with pytest.raises(IntegrityError, match="uq_entry_taken_receipt_id"):
        session.flush()


# Corrections (Phase 5, group 7).


@pytest.mark.parametrize(("kind", "saved"), [("correction", False), ("return", True)])
def test_one_version_of_an_entry_counts(
    session: Session, flat: Flat, kind: str, saved: bool
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of groceries
    WHEN  a confirmed correction of it, or a confirmed return, is saved
          while it is still confirmed
    THEN  the correction is refused: one version counts; the return is kept
    """
    wire = confirmed_wire(session, flat)
    if kind == "correction":
        row = grocery_row(
            session, flat.maruf, original_id=wire.id, status=EntryStatus.CONFIRMED
        )
    else:
        row = return_row(session, wire, status=EntryStatus.CONFIRMED)
    session.add(row)

    if saved:
        session.flush()
        return
    with pytest.raises(IntegrityError, match="uq_entry_counting_version"):
        session.flush()


@pytest.mark.parametrize(("kind", "saved"), [("correction", False), ("return", True)])
def test_one_correction_waits_per_entry(
    session: Session, flat: Flat, kind: str, saved: bool
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of groceries
    WHEN  two waiting corrections of it, or two waiting returns, are saved
    THEN  the second correction is refused; both returns are kept
    """
    wire = confirmed_wire(session, flat)
    for _ in range(2):
        if kind == "correction":
            row = grocery_row(session, flat.maruf, original_id=wire.id)
        else:
            row = return_row(
                session,
                wire,
                returned=Decimal(400),
                amount=Decimal(50),
                pocket_part=Decimal(50),
            )
        session.add(row)

    if saved:
        session.flush()
        return
    with pytest.raises(IntegrityError, match="uq_entry_waiting_correction"):
        session.flush()


def test_a_correction_may_keep_its_versions_receipt(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of groceries with their receipt
    WHEN  a waiting correction of them is saved with the same receipt
    THEN  the database keeps it
    """
    wire = confirmed_wire(session, flat)
    session.add(
        grocery_row(
            session, flat.maruf, original_id=wire.id, receipt_id=wire.receipt_id
        )
    )

    session.flush()


@pytest.mark.parametrize(
    ("case", "check"),
    [
        ("no receipt", "ck_entry_receipt"),
        ("to its payer", "ck_entry_two_people"),
    ],
)
def test_a_refund_needs_a_receipt_and_two_people(
    session: Session, flat: Flat, funds: Funds, case: str, check: str
) -> None:
    """
    GIVEN a ৳500 refund by bKash from the home fund cash Rabbi holds
    WHEN  it is saved with no receipt, or to Rabbi himself
    THEN  the database refuses it, naming the rule broken
    """
    changes: dict[str, Any] = {
        "no receipt": {"receipt_id": None},
        "to its payer": {"holder_id": flat.maruf.id},
    }[case]
    fields = {
        "kind": EntryKind.REFUND,
        "note": None,
        "amount": Decimal(500),
        "pocket_part": Decimal(0),
        "shared_from": SharedFrom.HELD,
        "fund_id": funds.home.id,
        "holder_id": flat.rabbi.id,
        "method": PaymentMethod.BKASH,
    }
    session.add(grocery_row(session, flat.maruf, **(fields | changes)))

    with pytest.raises(IntegrityError, match=check):
        session.flush()


# An expense paid by several people (Phase 5, group 25).


@pytest.mark.parametrize(
    ("kind", "saved"),
    [("grocery", True), ("bill", True), ("fund_in", False), ("return", False)],
)
def test_only_groceries_and_bills_paid_are_in_parts(
    session: Session, flat: Flat, funds: Funds, kind: str, saved: bool
) -> None:
    """
    GIVEN an expense's first part
    WHEN  groceries, a bill paid, money put in or a return are saved as
          another part of it
    THEN  the first two are kept, and the database refuses the others
    """
    first = confirmed_wire(session, flat)
    match kind:
        case "grocery":
            part = grocery_row(session, flat.hijam, split_id=first.id)
        case "bill":
            category = a_category(session, flat.home_id)
            part = grocery_row(
                session,
                flat.hijam,
                split_id=first.id,
                kind=EntryKind.BILL,
                bill_category_id=category.id,
            )
        case "fund_in":
            part = grocery_row(
                session,
                flat.hijam,
                split_id=first.id,
                kind=EntryKind.FUND_IN,
                fund_id=funds.grocery.id,
                holder_id=flat.rabbi.id,
            )
        case _:
            part = return_row(session, first, split_id=first.id)
    session.add(part)

    if saved:
        session.flush()
    else:
        with pytest.raises(IntegrityError, match="ck_entry_split_kind"):
            session.flush()


@pytest.mark.parametrize("same_expense", [True, False], ids=["a part", "another"])
def test_an_expenses_parts_share_its_receipt_and_nothing_else_does(
    session: Session, flat: Flat, same_expense: bool
) -> None:
    """
    GIVEN the first part of an expense, with its receipt
    WHEN  another part of it, or an expense of its own, is saved with it
    THEN  the part is kept, and the database refuses the other
    """
    first = grocery_row(session, flat.maruf)
    first.split_id = first.id
    session.add(first)
    session.flush()

    session.add(
        grocery_row(
            session,
            flat.hijam,
            receipt_id=first.receipt_id,
            split_id=first.id if same_expense else None,
        )
    )

    if same_expense:
        session.flush()
    else:
        with pytest.raises(IntegrityError, match="uq_entry_receipt_id"):
            session.flush()
