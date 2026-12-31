import threading
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from typing import Any

import pytest
from sqlalchemy import Engine, event, text
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, MembershipStatus, Role
from app.modules.bills.models import Bill, BillCategory, BillClass, StartingBill
from app.modules.bills.schemas import NewBillIn
from app.modules.contacts.models import Contact, ContactMethod, HomeContactKind
from app.modules.files.models import Attachment, AttachmentPurpose, AttachmentStatus
from app.modules.files.service import is_receipt
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.history.service import record_change
from app.modules.homes.models import Home, HomeRent
from app.modules.ledger import service
from app.modules.ledger.models import (
    DeleteReason,
    Entry,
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
from app.modules.ledger.schemas import (
    BillCorrectionIn,
    BillEditIn,
    BillIn,
    BillPaymentEditIn,
    BillPaymentIn,
    BillRemoveIn,
    BillStatus,
    ChangeOut,
    ConfirmEntryIn,
    CorrectionIn,
    DeleteIn,
    EntriesOut,
    EntryField,
    EntryOut,
    ExpenseFilters,
    ExpenseKind,
    FundCashOut,
    FundInCorrectionIn,
    FundInEditIn,
    FundInIn,
    FundNameIn,
    FundRef,
    FundTotalsOut,
    GiveIn,
    GroceryCorrectionIn,
    GroceryEditIn,
    GroceryIn,
    HandoverFrom,
    HandoverIn,
    HistoryAction,
    HolderRole,
    InOutKind,
    KeepersIn,
    LineIn,
    ListedStatus,
    MemberRef,
    MoveFilters,
    NewPaidToIn,
    PaidFrom,
    PaidFromOut,
    PartCorrectionIn,
    PartIn,
    PartPaidOut,
    PendingCorrectionOut,
    RefundIn,
    RejectIn,
    ReturnIn,
    SavedEntryOut,
    SpentOut,
    ToPaySummaryOut,
)
from tests.accounts.test_api import member_of_old_fort
from tests.conftest import MovableClock, a_file, new_member, queries_of
from tests.ledger.conftest import Funds, a_category, a_contact
from tests.meals.conftest import TODAY, Flat


def a_receipt(session: Session, uploader: Membership) -> Attachment:
    """A ready receipt photo ``uploader`` uploaded (no bytes stored)."""
    return a_file(session, uploader, purpose=AttachmentPurpose.RECEIPT)


def groceries(receipt: Attachment, **changes: Any) -> GroceryIn:
    """৳450 of potatoes, onions and eggs bought today from my pocket, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "occurred_on": TODAY,
        "amount": Decimal("450.00"),
        "items": "Potatoes, onions, eggs",
        "receipt_id": receipt.id,
        "paid_from": PaidFrom.POCKET,
    }
    return GroceryIn(**(fields | changes))


def test_a_members_groceries_wait_for_the_owner_or_a_manager(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) bought ৳450 of potatoes, onions and eggs today
    WHEN  he records them with his receipt
    THEN  they wait for the owner or a manager, all from his pocket, bought
          and entered by him
    """
    receipt = a_receipt(session, flat.maruf)

    entry, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )

    assert entry.status == EntryStatus.WAITING
    assert (entry.amount, entry.pocket_part) == (Decimal("450.00"), Decimal("450.00"))
    assert (entry.member.name, entry.created_by) == ("Maruf", "Maruf")
    assert (entry.note, entry.occurred_on) == (
        "Potatoes, onions, eggs",
        date(2026, 11, 21),
    )


@pytest.mark.parametrize("recorder_name", ["rabbi", "hijam"])
@pytest.mark.parametrize("buyer_name", ["themselves", "maruf"])
def test_the_owners_and_a_managers_groceries_are_saved_confirmed(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    recorder_name: str,
    buyer_name: str,
) -> None:
    """
    GIVEN Rabbi (owner) or Hijam (manager)
    WHEN  they record ৳450 of groceries bought by themselves or by Maruf
    THEN  the entry is saved confirmed at once, bought by that member and
          entered by them, with nobody deciding it later
    """
    recorder: Membership = getattr(flat, recorder_name)
    buyer = recorder if buyer_name == "themselves" else flat.maruf

    entry, _ = service.record_groceries(
        session,
        recorder,
        groceries(a_receipt(session, recorder), member_id=buyer.id),
        clock(),
    )

    assert entry.status == EntryStatus.CONFIRMED
    assert (entry.member.name, entry.created_by) == (buyer.name, recorder.name)
    assert (entry.decided_by, entry.decided_at) == (None, None)


@pytest.mark.parametrize(
    ("recorder_name", "again", "groceries_total"),
    [
        ("rabbi", False, Decimal("800.00")),
        ("maruf", False, Decimal("300.00")),
        ("rabbi", True, Decimal("800.00")),
    ],
    ids=["confirmed", "waiting", "sent again"],
)
def test_saving_groceries_answers_their_months_confirmed_total(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    recorder_name: str,
    again: bool,
    groceries_total: Decimal,
) -> None:
    """
    GIVEN ৳300 of groceries already confirmed in November
    WHEN  Rabbi (owner) saves ৳500 more, confirmed; or Maruf saves ৳500,
          waiting; or Rabbi's save is sent a second time
    THEN  the answer carries November's confirmed groceries after it:
          ৳800, ৳300 and ৳800
    """
    service.record_groceries(
        session,
        flat.rabbi,
        groceries(a_receipt(session, flat.rabbi), amount=Decimal("300.00")),
        clock(),
    )
    recorder: Membership = getattr(flat, recorder_name)
    data = groceries(a_receipt(session, recorder), amount=Decimal("500.00"))
    if again:
        service.record_groceries(session, recorder, data, clock())

    entry, _ = service.record_groceries(session, recorder, data, clock())

    assert entry.spent is not None
    assert entry.spent.groceries == groceries_total


def three_items() -> list[LineIn]:
    """Rice ৳300, Oil ৳180.50 and Chicken ৳420: ৳900.50 in all."""
    return [
        LineIn(name="Rice", price=Decimal("300")),
        LineIn(name="Oil", price=Decimal("180.50")),
        LineIn(name="Chicken", price=Decimal("420")),
    ]


def test_groceries_as_priced_items_are_saved_with_their_sum(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf bought Rice for ৳300, Oil for ৳180.50 and Chicken for ৳420
    WHEN  he records them as three priced items
    THEN  the entry's amount and pocket part are ৳900.50, the items are kept
          in that order, and there is no note
    """
    data = groceries(
        a_receipt(session, flat.maruf), amount=None, items=None, lines=three_items()
    )

    entry, _ = service.record_groceries(session, flat.maruf, data, clock())

    assert (entry.amount, entry.pocket_part) == (Decimal("900.50"), Decimal("900.50"))
    assert [(line.name, line.price) for line in entry.lines] == [
        ("Rice", Decimal("300.00")),
        ("Oil", Decimal("180.50")),
        ("Chicken", Decimal("420.00")),
    ]
    assert entry.note is None


def test_groceries_for_a_member_who_left_are_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has left the home (deactivated)
    WHEN  Rabbi (owner) records groceries bought by Maruf
    THEN  it is refused with 400 "Maruf isn't a current member.", and nothing
          is saved
    """
    flat.maruf.status = MembershipStatus.INACTIVE
    session.add(flat.maruf)
    session.flush()

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(
            session,
            flat.rabbi,
            groceries(a_receipt(session, flat.rabbi), member_id=flat.maruf.id),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Maruf isn't a current member.",
    )
    assert session.exec(select(Entry)).all() == []


def maruf_waiting(session: Session, flat: Flat, clock: MovableClock) -> uuid.UUID:
    """Maruf's ৳450 of groceries today, waiting; the entry's id."""
    entry, _ = service.record_groceries(
        session, flat.maruf, groceries(a_receipt(session, flat.maruf)), clock()
    )
    return entry.id


def confirm(
    session: Session, decider: Membership, entry_id: uuid.UUID, now: datetime
) -> SavedEntryOut:
    """``decider`` confirms the entry as it is now."""
    # Only its version, so the service still reads the entry itself afresh.
    version = select(Entry.updated_at).where(Entry.id == entry_id)
    updated_at = session.exec(version).one()
    assert updated_at is not None
    seen = ConfirmEntryIn(updated_at=updated_at)
    return service.confirm_entry(session, decider, entry_id, seen, now)


def test_confirming_a_waiting_entry_makes_it_count(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  Rabbi (owner) confirms them
    THEN  they are confirmed by Rabbi, now, and November's confirmed
          groceries are ৳450
    """
    entry_id = maruf_waiting(session, flat, clock)

    entry = confirm(session, flat.rabbi, entry_id, clock())

    assert entry.status == EntryStatus.CONFIRMED
    assert (entry.decided_by, entry.decided_at) == ("Rabbi Hasan", clock())
    assert service.confirmed_groceries(
        session, flat.home_id, date(2026, 11, 1)
    ) == Decimal("450.00")


def test_confirming_groceries_answers_the_new_total_of_their_month(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026; ৳300 of groceries bought on
          31 Oct and ৳1,000 bought on 1 Nov are confirmed; Maruf's ৳450
          bought on 31 Oct waits
    WHEN  Rabbi (owner) confirms Maruf's today, 21 Nov
    THEN  the answer carries October's confirmed groceries, ৳750, not
          November's
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    for day, amount in [(date(2026, 10, 31), 300), (date(2026, 11, 1), 1000)]:
        service.record_groceries(
            session,
            flat.rabbi,
            groceries(
                a_receipt(session, flat.rabbi), occurred_on=day, amount=Decimal(amount)
            ),
            clock(),
        )
    marufs, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(a_receipt(session, flat.maruf), occurred_on=date(2026, 10, 31)),
        clock(),
    )

    confirmed = confirm(session, flat.rabbi, marufs.id, clock())

    assert confirmed.spent is not None
    assert confirmed.spent.groceries == Decimal("750.00")


def test_rejecting_keeps_the_reason_and_the_note(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  Hijam (manager) rejects them: the amount doesn't match, "Receipt
          shows ৳400"
    THEN  they are rejected by Hijam, now, with that reason and note
    """
    entry_id = maruf_waiting(session, flat, clock)

    entry = service.reject_entry(
        session,
        flat.hijam,
        entry_id,
        RejectIn(reason=RejectReason.AMOUNT_MISMATCH, note="Receipt shows ৳400"),
        clock(),
    )

    assert entry.status == EntryStatus.REJECTED
    assert (entry.decided_by, entry.decided_at) == ("Hijam Shusil", clock())
    assert (entry.reject_reason, entry.reject_note) == (
        RejectReason.AMOUNT_MISMATCH,
        "Receipt shows ৳400",
    )


def test_a_manager_never_confirms_an_entry_they_sent(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries wait, and then he is made a manager
    WHEN  Maruf confirms them himself
    THEN  it is refused with 403 "Someone else confirms your own entry.", and
          they still wait
    """
    entry_id = maruf_waiting(session, flat, clock)
    flat.maruf.role = Role.MANAGER
    session.add(flat.maruf)
    session.flush()

    with pytest.raises(HTTPException) as refused:
        confirm(session, flat.maruf, entry_id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Someone else confirms your own entry.",
    )
    assert session.get_one(Entry, entry_id).status == EntryStatus.WAITING


def test_entries_waiting_for_me_are_the_ones_i_can_confirm_oldest_first(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf sent ৳450 of groceries, then ৳120 of bread; Rabbi (owner)
          recorded his own ৳300, confirmed at once
    WHEN  Rabbi, then Maruf, read the entries waiting for them
    THEN  Rabbi gets Maruf's two, oldest first, each his to confirm; Maruf,
          who confirms nothing, gets none
    """
    first = maruf_waiting(session, flat, clock)
    second, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(a_receipt(session, flat.maruf), amount=Decimal(120), items="Bread"),
        clock(),
    )
    service.record_groceries(
        session,
        flat.rabbi,
        groceries(a_receipt(session, flat.rabbi), amount=Decimal(300)),
        clock(),
    )

    for_rabbi = service.waiting_for(session, flat.rabbi)
    for_maruf = service.waiting_for(session, flat.maruf)

    assert [entry.id for entry in for_rabbi] == [first, second.id]
    assert all(entry.can_confirm for entry in for_rabbi)
    assert for_maruf == []


def test_the_sender_withdraws_their_waiting_entry(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  Maruf withdraws them
    THEN  they are withdrawn by Maruf, now, and nobody can confirm them
    """
    entry_id = maruf_waiting(session, flat, clock)

    entry = service.withdraw_entry(session, flat.maruf, entry_id, clock())

    assert entry.status == EntryStatus.WITHDRAWN
    assert (entry.decided_by, entry.decided_at) == ("Maruf", clock())
    assert service.waiting_for(session, flat.rabbi) == []


@pytest.mark.parametrize("decision", ["waiting", "rejected", "withdrawn"])
def test_waiting_rejected_and_withdrawn_groceries_count_nowhere(
    session: Session, flat: Flat, clock: MovableClock, decision: str
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today are waiting, rejected or withdrawn
    WHEN  November's confirmed groceries are summed
    THEN  they come to ৳0
    """
    entry_id = maruf_waiting(session, flat, clock)
    if decision == "rejected":
        service.reject_entry(
            session,
            flat.rabbi,
            entry_id,
            RejectIn(reason=RejectReason.RECEIPT_UNCLEAR),
            clock(),
        )
    if decision == "withdrawn":
        service.withdraw_entry(session, flat.maruf, entry_id, clock())

    total = service.confirmed_groceries(session, flat.home_id, date(2026, 11, 1))

    assert total == 0


def test_groceries_count_in_the_month_of_their_date(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026; Rabbi (owner) recorded ৳100 of
          groceries bought on 31 Oct and ৳200 bought on 1 Nov
    WHEN  October's and November's confirmed groceries are summed
    THEN  October has ৳100 and November ৳200
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    for day, amount in [(date(2026, 10, 31), 100), (date(2026, 11, 1), 200)]:
        service.record_groceries(
            session,
            flat.rabbi,
            groceries(
                a_receipt(session, flat.rabbi),
                occurred_on=day,
                amount=Decimal(amount),
            ),
            clock(),
        )

    october = service.confirmed_groceries(session, flat.home_id, date(2026, 10, 1))
    november = service.confirmed_groceries(session, flat.home_id, date(2026, 11, 1))

    assert (october, november) == (Decimal(100), Decimal(200))


@pytest.mark.parametrize("listed_by", ["the month's entries", "waiting for me"])
def test_a_months_and_the_waiting_entries_carry_their_items(
    session: Session, flat: Flat, clock: MovableClock, listed_by: str
) -> None:
    """
    GIVEN Maruf recorded Rice ৳300, Oil ৳180.50 and Chicken ৳420 as priced
          items, waiting
    WHEN  Rabbi (owner) reads November's entries, or the entries waiting for
          him
    THEN  the entry lists its three items in order
    """
    service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf), amount=None, items=None, lines=three_items()
        ),
        clock(),
    )

    if listed_by == "waiting for me":
        [entry] = service.waiting_for(session, flat.rabbi)
    else:
        [entry] = service.month_entries(
            session, flat.rabbi, date(2026, 11, 1), clock()
        ).entries

    assert [line.name for line in entry.lines] == ["Rice", "Oil", "Chicken"]


def test_a_months_entries_are_listed_latest_first_with_the_confirmed_total(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026; Rabbi (owner) recorded ৳100 on
          31 Oct, ৳200 on 1 Nov and ৳50 on 20 Nov; Maruf sent ৳450 today
          (21 Nov), waiting
    WHEN  Maruf reads November's entries
    THEN  he gets the three November ones, latest first, with ৳250 of
          confirmed groceries
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    for day, amount in [(31, 100), (1, 200), (20, 50)]:
        month = 10 if day == 31 else 11
        service.record_groceries(
            session,
            flat.rabbi,
            groceries(
                a_receipt(session, flat.rabbi),
                occurred_on=date(2026, month, day),
                amount=Decimal(amount),
            ),
            clock(),
        )
    maruf_waiting(session, flat, clock)

    listed = service.month_entries(session, flat.maruf, date(2026, 11, 1), clock())
    cards = service.month_summary(session, flat.maruf, date(2026, 11, 1), clock())

    assert [(each.occurred_on.day, each.amount) for each in listed.entries] == [
        (21, Decimal(450)),
        (20, Decimal(50)),
        (1, Decimal(200)),
    ]
    assert cards.spent.groceries == Decimal(250)


def test_a_receipt_already_on_an_entry_is_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf recorded ৳450 of groceries with his receipt
    WHEN  he records other groceries with the same receipt
    THEN  it is refused with 400 "That receipt is already on another entry."
    """
    receipt = a_receipt(session, flat.maruf)
    service.record_groceries(session, flat.maruf, groceries(receipt), clock())

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(
            session, flat.maruf, groceries(receipt, items="Bread"), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "That receipt is already on another entry.",
    )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        (
            {"status": AttachmentStatus.PENDING},
            "The file hasn't arrived; upload it again.",
        ),
        (
            {"purpose": AttachmentPurpose.PROFILE_PHOTO},
            "That file was uploaded for something else.",
        ),
    ],
    ids=["not uploaded", "a profile photo"],
)
def test_a_receipt_not_uploaded_or_for_something_else_is_refused(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    changes: dict[str, Any],
    message: str,
) -> None:
    """
    GIVEN Maruf started a receipt upload that never arrived, or uploaded a
          profile photo
    WHEN  he records groceries with it as the receipt
    THEN  it is refused with 400 and why, and nothing is saved
    """
    receipt = a_file(
        session, flat.maruf, **({"purpose": AttachmentPurpose.RECEIPT} | changes)
    )

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.maruf, groceries(receipt), clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize(
    ("day", "message"),
    [
        (date(2026, 11, 22), "Groceries can't be dated after today."),
        (date(2026, 10, 31), "Groceries can be recorded from November 2026."),
    ],
    ids=["tomorrow", "before the first month"],
)
def test_groceries_dated_in_the_future_or_before_the_first_month_are_refused(
    session: Session, flat: Flat, clock: MovableClock, day: date, message: str
) -> None:
    """
    GIVEN "Our Flat" starts in November 2026; it's 21 Nov 2026
    WHEN  Maruf records groceries dated tomorrow, or 31 Oct
    THEN  it is refused with 400 and why, and nothing is saved
    """
    with pytest.raises(HTTPException) as refused:
        service.record_groceries(
            session,
            flat.maruf,
            groceries(a_receipt(session, flat.maruf), occurred_on=day),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.exec(select(Entry)).all() == []


def test_a_save_sent_twice_is_saved_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf saved ৳450 of groceries, and the answer was lost
    WHEN  his phone sends the same save again
    THEN  it answers the saved entry, not saved again, and there is one entry
    """
    sent = groceries(a_receipt(session, flat.maruf))
    first, _ = service.record_groceries(session, flat.maruf, sent, clock())

    again, saved_now = service.record_groceries(session, flat.maruf, sent, clock())

    assert (again, saved_now) == (first, False)
    assert len(session.exec(select(Entry)).all()) == 1


@pytest.mark.parametrize("sent_again", ["the same items", "other items"])
def test_priced_items_sent_again_answer_the_saved_entry_unless_they_differ(
    session: Session, flat: Flat, clock: MovableClock, sent_again: str
) -> None:
    """
    GIVEN Maruf saved Rice ৳300, Oil ৳180.50 and Chicken ৳420 as priced items
    WHEN  the save is sent again with the same items, or with Rice ৳480.50
          and Chicken ৳420 (the same ৳900.50 total)
    THEN  the same items answer the saved entry, saved once; other items are
          refused with 409, and the saved items stay
    """
    receipt = a_receipt(session, flat.maruf)
    first = groceries(receipt, amount=None, items=None, lines=three_items())
    saved, _ = service.record_groceries(session, flat.maruf, first, clock())
    lines = (
        three_items()
        if sent_again == "the same items"
        else [
            LineIn(name="Rice", price=Decimal("480.50")),
            LineIn(name="Chicken", price=Decimal("420")),
        ]
    )
    again = first.model_copy(update={"lines": lines})

    if sent_again == "the same items":
        answered, saved_now = service.record_groceries(
            session, flat.maruf, again, clock()
        )
        assert (answered, saved_now) == (saved, False)
    else:
        with pytest.raises(HTTPException) as refused:
            service.record_groceries(session, flat.maruf, again, clock())
        assert refused.value.status_code == 409
    assert len(service.lines_of(session, saved.id)) == 3


@pytest.mark.parametrize("whose", ["other values", "another home's"])
def test_an_id_already_used_for_something_else_is_refused(
    session: Session, flat: Flat, clock: MovableClock, whose: str
) -> None:
    """
    GIVEN Maruf saved ৳450 of groceries; Karim, in "Old Fort", saved some too
    WHEN  Maruf sends ৳500 with his entry's id, or groceries with Karim's id
    THEN  it is refused with 409 "That entry was already saved with other
          details.", and nothing changes
    """
    first, _ = service.record_groceries(
        session, flat.maruf, groceries(a_receipt(session, flat.maruf)), clock()
    )
    karim = member_of_old_fort(session)
    karims, _ = service.record_groceries(
        session, karim, groceries(a_receipt(session, karim)), clock()
    )
    used = first.id if whose == "other values" else karims.id

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(
            session,
            flat.maruf,
            groceries(a_receipt(session, flat.maruf), id=used, amount=Decimal(500)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "That entry was already saved with other details.",
    )
    assert session.get_one(Entry, used).amount == Decimal(450)


@pytest.mark.parametrize(
    ("decision", "who", "new_values"),
    [
        ("confirm", "rabbi", {"status": "confirmed"}),
        (
            "reject",
            "rabbi",
            {
                "status": "rejected",
                "reject_reason": "amount_mismatch",
                "reject_note": "Receipt shows ৳400",
            },
        ),
        ("withdraw", "maruf", {"status": "withdrawn"}),
    ],
)
def test_every_decision_is_kept_in_history(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    decision: str,
    who: str,
    new_values: dict[str, str],
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries wait
    WHEN  Rabbi (owner) confirms or rejects them, or Maruf withdraws them
    THEN  the history has one change to the entry, by them: from waiting to
          the decision, with the reason and note of a rejection
    """
    entry_id = maruf_waiting(session, flat, clock)
    decider: Membership = getattr(flat, who)

    if decision == "confirm":
        confirm(session, decider, entry_id, clock())
    if decision == "reject":
        service.reject_entry(
            session,
            decider,
            entry_id,
            RejectIn(reason=RejectReason.AMOUNT_MISMATCH, note="Receipt shows ৳400"),
            clock(),
        )
    if decision == "withdraw":
        service.withdraw_entry(session, decider, entry_id, clock())

    [change] = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.ENTRY)
    ).all()
    assert (change.entity_id, change.action, change.changed_by) == (
        entry_id,
        ChangeAction.UPDATE,
        decider.id,
    )
    assert (change.old_values, change.new_values) == ({"status": "waiting"}, new_values)


def keepers(*members: Membership) -> KeepersIn:
    """A fund's new keepers: these members."""
    return KeepersIn(membership_ids=[member.id for member in members])


def links_of(session: Session, fund_id: uuid.UUID) -> list[FundKeeper]:
    """Every keeper link of a fund, current and ended."""
    return list(session.exec(select(FundKeeper).where(FundKeeper.fund_id == fund_id)))


def test_setting_keepers_adds_the_new_ones_and_ends_the_missing_ones(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN Hijam and Maruf keep the grocery fund from 21 Nov
    WHEN  on 22 Nov Rabbi sets its keepers to Maruf (twice) and Shusil
    THEN  Hijam's link ends on 22 Nov, Maruf's is untouched, Shusil's starts
          on 22 Nov; the fund answers Maruf and Shusil
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000001")
    grocery = funds.grocery.id
    service.set_keepers(
        session, flat.rabbi, grocery, keepers(flat.hijam, flat.maruf), clock()
    )
    maruf_link = next(
        link
        for link in links_of(session, grocery)
        if link.membership_id == flat.maruf.id
    )
    clock.advance(timedelta(days=1))

    fund = service.set_keepers(
        session, flat.rabbi, grocery, keepers(flat.maruf, flat.maruf, shusil), clock()
    )

    tomorrow = TODAY + timedelta(days=1)
    assert {
        (link.membership_id, link.started_on, link.ended_on)
        for link in links_of(session, grocery)
    } == {
        (flat.hijam.id, TODAY, tomorrow),
        (flat.maruf.id, TODAY, None),
        (shusil.id, tomorrow, None),
    }
    assert maruf_link.ended_on is None
    assert [keeper.name for keeper in fund.keepers] == ["Maruf", "Shusil"]


def test_a_member_can_keep_both_funds(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN Maruf keeps the grocery fund
    WHEN  Rabbi makes him a keeper of the home fund too
    THEN  he keeps both
    """
    service.set_keepers(
        session, flat.rabbi, funds.grocery.id, keepers(flat.maruf), clock()
    )

    service.set_keepers(
        session, flat.rabbi, funds.home.id, keepers(flat.maruf), clock()
    )

    assert [
        [keeper.name for keeper in fund.keepers]
        for fund in service.home_funds(session, flat.rabbi)
    ] == [["Maruf"], ["Maruf"]]


def test_chosen_keepers_are_saved_when_the_request_ends(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN the grocery fund has no keepers
    WHEN  Rabbi makes Maruf its keeper and the request ends
    THEN  Maruf still keeps it
    """
    session.commit()

    service.set_keepers(
        session, flat.rabbi, funds.grocery.id, keepers(flat.maruf), clock()
    )
    # As the end of the request does: what wasn't committed goes.
    session.rollback()

    assert [link.membership_id for link in links_of(session, funds.grocery.id)] == [
        flat.maruf.id
    ]


def test_a_removed_keeper_is_ended_today_and_kept_with_its_history(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN Rabbi made Maruf a keeper of the grocery fund on 21 Nov
    WHEN  he removes him on 22 Nov
    THEN  Maruf's link is still there, ended on 22 Nov, and the history has
          its start and its end, both by Rabbi
    """
    grocery = funds.grocery.id
    service.set_keepers(session, flat.rabbi, grocery, keepers(flat.maruf), clock())
    clock.advance(timedelta(days=1))

    service.set_keepers(session, flat.rabbi, grocery, keepers(), clock())

    [link] = links_of(session, grocery)
    assert (link.started_on, link.ended_on) == (TODAY, date(2026, 11, 22))
    changes = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.FUND_KEEPER)
        .order_by(col(ChangeLog.action))
    ).all()
    assert [
        (change.entity_id, change.action, change.changed_by, change.new_values)
        for change in changes
    ] == [
        (
            link.id,
            ChangeAction.CREATE,
            flat.rabbi.id,
            {
                "fund_id": str(grocery),
                "membership_id": str(flat.maruf.id),
                "started_on": "2026-11-21",
            },
        ),
        (link.id, ChangeAction.UPDATE, flat.rabbi.id, {"ended_on": "2026-11-22"}),
    ]


def test_a_keeper_added_again_gets_a_new_link(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN Rabbi made Maruf a keeper of the grocery fund on 21 Nov and removed
          him on 22 Nov
    WHEN  he makes him a keeper again on 23 Nov
    THEN  Maruf has two links: 21 to 22 Nov, and one from 23 Nov
    """
    grocery = funds.grocery.id
    for chosen in (keepers(flat.maruf), keepers()):
        service.set_keepers(session, flat.rabbi, grocery, chosen, clock())
        clock.advance(timedelta(days=1))

    service.set_keepers(session, flat.rabbi, grocery, keepers(flat.maruf), clock())

    assert {
        (link.started_on, link.ended_on) for link in links_of(session, grocery)
    } == {
        (TODAY, date(2026, 11, 22)),
        (date(2026, 11, 23), None),
    }


def test_a_keeper_who_is_not_a_current_member_is_refused(
    session: Session, clock: MovableClock, flat: Flat, funds: Funds
) -> None:
    """
    GIVEN Maruf has left the home (deactivated)
    WHEN  Rabbi makes him a keeper of the grocery fund
    THEN  it is refused with 400 "Maruf isn't a current member.", and nothing
          is saved
    """
    flat.maruf.status = MembershipStatus.INACTIVE
    session.add(flat.maruf)
    session.flush()

    with pytest.raises(HTTPException) as refused:
        service.set_keepers(
            session, flat.rabbi, funds.grocery.id, keepers(flat.maruf), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Maruf isn't a current member.",
    )
    assert links_of(session, funds.grocery.id) == []


def kind_of(fund: FundRef | None) -> FundKind | None:
    """The kind of the fund an answer names, if it names one."""
    return fund and fund.kind


def money_in(
    receipt: Attachment, funds: Funds, holder: Membership, **changes: Any
) -> FundInIn:
    """৳2,000 put into the grocery fund today, received by ``holder``, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "fund_id": funds.grocery.id,
        "holder_id": holder.id,
        "occurred_on": TODAY,
        "amount": Decimal("2000.00"),
        "receipt_id": receipt.id,
    }
    return FundInIn(**(fields | changes))


def test_money_put_in_waits_for_the_holder_named(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) gave ৳2,000 for the grocery fund to Hijam (manager)
    WHEN  he records it with the receipt, naming Hijam as the one who got it
    THEN  it waits for Hijam: money put in the grocery fund, credited to
          Maruf in full, received by Hijam
    """
    entry, _ = service.record_fund_in(
        session,
        flat.maruf,
        money_in(a_receipt(session, flat.maruf), funds, flat.hijam),
        clock(),
    )

    assert (entry.kind, entry.status) == (EntryKind.FUND_IN, EntryStatus.WAITING)
    assert (kind_of(entry.fund), entry.holder) == (
        FundKind.GROCERY,
        MemberRef(id=flat.hijam.id, name="Hijam Shusil"),
    )
    assert (entry.member.name, entry.amount, entry.pocket_part) == (
        "Maruf",
        Decimal("2000.00"),
        Decimal("2000.00"),
    )
    assert (entry.shared_from, entry.shared_part) == (None, Decimal(0))


def rent(
    receipt: Attachment, funds: Funds, holder: Membership, **changes: Any
) -> FundInIn:
    """৳3,887.50 of rent paid today by bKash (TrxID 8K2Q91) into the home fund,
    received by ``holder``, with changes."""
    fields: dict[str, Any] = {
        "fund_id": funds.home.id,
        "amount": Decimal("3887.50"),
        "paid_for": "rent",
        "method": "bkash",
        "transaction_ref": "8K2Q91",
    }
    return money_in(receipt, funds, holder, **(fields | changes))


def test_a_members_rent_payment_waits_for_the_home_fund_holder_named(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) paid Hijam (manager) ৳3,887.50 of rent by bKash
    WHEN  he reports it with the receipt and the transaction ID, naming Hijam
    THEN  it waits for Hijam: money paid into the home fund for rent, by
          bKash, TrxID 8K2Q91, credited to Maruf in full
    """
    entry, _ = service.record_fund_in(
        session,
        flat.maruf,
        rent(a_receipt(session, flat.maruf), funds, flat.hijam),
        clock(),
    )

    assert (entry.kind, entry.status, kind_of(entry.fund)) == (
        EntryKind.FUND_IN,
        EntryStatus.WAITING,
        FundKind.HOME,
    )
    assert entry.holder == MemberRef(id=flat.hijam.id, name="Hijam Shusil")
    assert (entry.paid_for, entry.method, entry.transaction_ref) == (
        "rent",
        "bkash",
        "8K2Q91",
    )
    assert (entry.amount, entry.pocket_part) == (
        Decimal("3887.50"),
        Decimal("3887.50"),
    )


def test_a_payment_to_someone_who_doesnt_hold_the_home_fund_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil is a member who keeps only the grocery fund
    WHEN  Maruf reports rent he paid Shusil
    THEN  it is refused with 400 "Shusil doesn't hold the home fund.", and
          nothing is saved
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000333")
    service.set_keepers(
        session,
        flat.rabbi,
        funds.grocery.id,
        KeepersIn(membership_ids=[shusil.id]),
        clock(),
    )

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(
            session,
            flat.maruf,
            rent(a_receipt(session, flat.maruf), funds, shusil),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Shusil doesn't hold the home fund.",
    )
    assert session.exec(select(Entry)).all() == []


def test_the_same_payment_id_with_another_method_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf saved rent he paid Hijam by bKash, and the answer was lost
    WHEN  the same id is sent again, once as it was and once by cash
    THEN  the first answers the saved payment; the second is refused with
          409, and one payment is saved
    """
    data = rent(a_receipt(session, flat.maruf), funds, flat.hijam)
    saved, _ = service.record_fund_in(session, flat.maruf, data, clock())

    again, created = service.record_fund_in(session, flat.maruf, data, clock())
    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(
            session, flat.maruf, data.model_copy(update={"method": "cash"}), clock()
        )

    assert (again.id, created) == (saved.id, False)
    assert refused.value.status_code == 409
    assert len(session.exec(select(Entry)).all()) == 1


@pytest.mark.parametrize(
    ("fund", "changes", "message"),
    [
        ("home", {"paid_for": None}, "A payment into the home fund needs a purpose."),
        (
            "home",
            {"method": None, "transaction_ref": None},
            "A payment into the home fund needs a method.",
        ),
        (
            "grocery",
            {"paid_for": "rent"},
            "Money put into the grocery fund has no purpose.",
        ),
    ],
    ids=[
        "home fund without a purpose",
        "home fund without a method",
        "grocery fund with a purpose",
    ],
)
def test_payment_purpose_and_method_rules_by_fund(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    fund: str,
    changes: dict[str, Any],
    message: str,
) -> None:
    """
    GIVEN Maruf pays Hijam into the home fund with no purpose or no method,
          or into the grocery fund naming a purpose
    WHEN  he reports it
    THEN  it is refused with 400 saying what is wrong, and nothing is saved
    """
    receipt = a_receipt(session, flat.maruf)
    data = (
        rent(receipt, funds, flat.hijam, **changes)
        if fund == "home"
        else money_in(receipt, funds, flat.hijam, **changes)
    )

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.exec(select(Entry)).all() == []


def test_a_confirmed_home_fund_payment_counts_in_the_holders_cash(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf reported ৳3,887.50 rent he paid Hijam
    WHEN  Hijam confirms it
    THEN  Hijam holds ৳3,887.50 of the home fund, and nothing of the grocery
          fund
    """
    entry, _ = service.record_fund_in(
        session,
        flat.maruf,
        rent(a_receipt(session, flat.maruf), funds, flat.hijam),
        clock(),
    )

    confirm(session, flat.hijam, entry.id, clock())

    assert (
        service.held_cash(session, funds.home.id, flat.hijam.id),
        service.held_cash(session, funds.grocery.id, flat.hijam.id),
    ) == (Decimal("3887.50"), Decimal(0))


def test_a_confirmed_home_fund_payment_counts_in_the_members_i_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf reported ৳3,887.50 rent he paid Hijam, and Hijam confirmed it
    WHEN  what Maruf paid in November is added up
    THEN  he paid ৳3,887.50, all of it to a fund, with nothing waiting
    """
    entry, _ = service.record_fund_in(
        session,
        flat.maruf,
        rent(a_receipt(session, flat.maruf), funds, flat.hijam),
        clock(),
    )
    confirm(session, flat.hijam, entry.id, clock())

    paid = service.paid_by(session, flat.maruf, date(2026, 11, 1))

    assert (paid.total, paid.fund, paid.pocket, paid.waiting) == (
        Decimal("3887.50"),
        Decimal("3887.50"),
        Decimal("0.00"),
        Decimal("0.00"),
    )


@pytest.mark.parametrize(
    ("decision", "cash"),
    [
        ("waiting", Decimal(0)),
        ("confirmed", Decimal("2000.00")),
        ("rejected", Decimal(0)),
        ("withdrawn", Decimal(0)),
    ],
)
def test_money_put_in_counts_in_the_holders_cash_only_once_confirmed(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decision: str,
    cash: Decimal,
) -> None:
    """
    GIVEN Maruf put ৳2,000 in the grocery fund, naming Hijam as the one who
          got it
    WHEN  it still waits, Hijam confirms it, Hijam rejects it ("not
          received") or Maruf withdraws it
    THEN  Hijam holds ৳2,000 of the grocery fund only once it is confirmed
    """
    entry, _ = service.record_fund_in(
        session,
        flat.maruf,
        money_in(a_receipt(session, flat.maruf), funds, flat.hijam),
        clock(),
    )
    if decision == "confirmed":
        confirm(session, flat.hijam, entry.id, clock())
    elif decision == "rejected":
        reason = RejectIn(reason=RejectReason.NOT_RECEIVED)
        service.reject_entry(session, flat.hijam, entry.id, reason, clock())
    elif decision == "withdrawn":
        service.withdraw_entry(session, flat.maruf, entry.id, clock())

    assert service.held_cash(session, funds.grocery.id, flat.hijam.id) == cash


@pytest.mark.parametrize(
    ("day", "message"),
    [
        (date(2026, 11, 22), "Money put in can't be dated after today."),
        (date(2026, 10, 31), "Money put in can be recorded from November 2026."),
    ],
    ids=["tomorrow", "before the first month"],
)
def test_money_put_in_dated_in_the_future_or_before_the_first_month_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    day: date,
    message: str,
) -> None:
    """
    GIVEN "Our Flat" starts in November 2026; it's 21 Nov 2026
    WHEN  Maruf records money put in dated tomorrow, or 31 Oct
    THEN  it is refused with 400 and why, and nothing is saved
    """
    data = money_in(a_receipt(session, flat.maruf), funds, flat.hijam, occurred_on=day)

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.exec(select(Entry)).all() == []


def keeps(session: Session, fund_id: uuid.UUID, member: Membership) -> None:
    """Make ``member`` a keeper of the fund from today."""
    session.add(
        FundKeeper(
            home_id=member.home_id,
            fund_id=fund_id,
            membership_id=member.id,
            started_on=TODAY,
        )
    )
    session.flush()


@pytest.mark.parametrize("holder_name", ["rabbi", "hijam", "shusil"])
def test_money_a_holder_got_is_saved_confirmed_in_their_cash(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    holder_name: str,
) -> None:
    """
    GIVEN Rabbi (owner), Hijam (manager) or Shusil (a member keeping the
          grocery fund) got ৳2,000 from Maruf for the grocery fund
    WHEN  they record it, given by Maruf, received by themselves
    THEN  it is saved confirmed, credited to Maruf, and they hold ৳2,000
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holder: Membership = (
        shusil if holder_name == "shusil" else getattr(flat, holder_name)
    )
    data = money_in(a_receipt(session, holder), funds, holder, member_id=flat.maruf.id)

    entry, _ = service.record_fund_in(session, holder, data, clock())

    assert (entry.status, entry.member.name) == (EntryStatus.CONFIRMED, "Maruf")
    assert service.held_cash(session, funds.grocery.id, holder.id) == Decimal("2000.00")


def test_money_put_in_for_a_member_who_left_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has left the home (deactivated)
    WHEN  Hijam (manager) records Maruf's money put in, which he got
    THEN  it is refused with 400 "Maruf isn't a current member.", and nothing
          is saved
    """
    flat.maruf.status = MembershipStatus.INACTIVE
    session.add(flat.maruf)
    session.flush()

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(
            session,
            flat.hijam,
            money_in(
                a_receipt(session, flat.hijam),
                funds,
                flat.hijam,
                member_id=flat.maruf.id,
            ),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Maruf isn't a current member.",
    )
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize(
    "who",
    ["a member", "a home fund keeper", "a removed keeper", "a manager who left"],
)
def test_money_put_in_to_someone_who_holds_no_fund_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, who: str
) -> None:
    """
    GIVEN Shusil is a member who keeps no fund, keeps only the home fund, or
          kept the grocery fund until Rabbi removed him today; or a manager
          who left the home
    WHEN  Maruf records ৳2,000 put in the grocery fund, received by Shusil
    THEN  it is refused with 400 "Shusil doesn't hold the grocery fund.",
          and nothing is saved
    """
    role = Role.MANAGER if who == "a manager who left" else Role.MEMBER
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111", role)
    if who == "a manager who left":
        shusil.status = MembershipStatus.INACTIVE
        session.add(shusil)
        session.flush()
    elif who == "a home fund keeper":
        keeps(session, funds.home.id, shusil)
    elif who == "a removed keeper":
        keeps(session, funds.grocery.id, shusil)
        service.set_keepers(session, flat.rabbi, funds.grocery.id, keepers(), clock())
    data = money_in(a_receipt(session, flat.maruf), funds, shusil)

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Shusil doesn't hold the grocery fund.",
    )
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize("decider_name", ["rabbi", "hijam", "babu"])
def test_only_the_holder_named_confirms_money_put_in(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decider_name: str,
) -> None:
    """
    GIVEN Shusil and Babu keep the grocery fund; Maruf put ৳2,000 in,
          naming Shusil as the one who got it
    WHEN  Rabbi (owner), Hijam (manager) or Babu confirms it
    THEN  it is refused with 403, and it still waits for Shusil
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    for keeper in (shusil, babu):
        keeps(session, funds.grocery.id, keeper)
    entry, _ = service.record_fund_in(
        session,
        flat.maruf,
        money_in(a_receipt(session, flat.maruf), funds, shusil),
        clock(),
    )
    decider = {"rabbi": flat.rabbi, "hijam": flat.hijam, "babu": babu}[decider_name]

    with pytest.raises(HTTPException) as refused:
        confirm(session, decider, entry.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only Shusil, who got the money, confirms this.",
    )
    assert session.get_one(Entry, entry.id).status == EntryStatus.WAITING


def test_money_put_in_waits_for_its_holder_only(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf put ৳2,000 in, naming Hijam (manager) as the one who got it
    WHEN  Hijam and Rabbi (owner) read the entries waiting for them
    THEN  Hijam's list has it, which he can confirm; Rabbi's is empty
    """
    entry, _ = service.record_fund_in(
        session,
        flat.maruf,
        money_in(a_receipt(session, flat.maruf), funds, flat.hijam),
        clock(),
    )

    hijams = service.waiting_for(session, flat.hijam)
    rabbis = service.waiting_for(session, flat.rabbi)

    assert [(waiting.id, waiting.can_confirm) for waiting in hijams] == [
        (entry.id, True)
    ]
    assert rabbis == []


def holding(
    session: Session,
    funds: Funds,
    holder: Membership,
    amount: str,
    clock: MovableClock,
) -> None:
    """``holder`` put ``amount`` of their own money in the grocery fund: held."""
    service.record_fund_in(
        session,
        holder,
        money_in(a_receipt(session, holder), funds, holder, amount=Decimal(amount)),
        clock(),
    )


def test_groceries_from_the_fund_take_the_buyers_cash_at_once(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳2,000 of it
    WHEN  he records ৳450 of groceries paid from the grocery fund
    THEN  they wait for the owner or a manager, all of it the fund's share,
          none his pocket; and he holds ৳1,550 at once
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "2000", clock)

    entry, _ = service.record_groceries(
        session,
        shusil,
        groceries(
            a_receipt(session, shusil),
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    assert (entry.status, kind_of(entry.fund)) == (
        EntryStatus.WAITING,
        FundKind.GROCERY,
    )
    assert (entry.shared_from, entry.shared_part, entry.pocket_part) == (
        SharedFrom.HELD,
        Decimal("450.00"),
        Decimal(0),
    )
    assert service.held_cash(session, funds.grocery.id, shusil.id) == Decimal("1550.00")


@pytest.mark.parametrize("decision", ["rejected", "withdrawn"])
def test_rejected_or_withdrawn_fund_groceries_give_the_cash_back(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, decision: str
) -> None:
    """
    GIVEN Shusil keeps the grocery fund, holds ৳2,000 of it, and spent ৳450
          of it on groceries still waiting
    WHEN  Rabbi rejects them, or Shusil withdraws them
    THEN  Shusil holds ৳2,000 again
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "2000", clock)
    entry, _ = service.record_groceries(
        session,
        shusil,
        groceries(
            a_receipt(session, shusil),
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    if decision == "rejected":
        reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
        service.reject_entry(session, flat.rabbi, entry.id, reason, clock())
    else:
        service.withdraw_entry(session, shusil, entry.id, clock())

    assert service.held_cash(session, funds.grocery.id, shusil.id) == Decimal("2000.00")


def test_the_owner_records_groceries_from_marufs_fund_cash(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳1,000 of it; Rabbi (owner)
          holds ৳500
    WHEN  Rabbi records ৳450 of groceries bought by Maruf, paid from the
          grocery fund
    THEN  they are saved confirmed, and the cash comes from Maruf's: he holds
          ৳550, Rabbi still ৳500
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "1000", clock)
    holding(session, funds, flat.rabbi, "500", clock)

    entry, _ = service.record_groceries(
        session,
        flat.rabbi,
        groceries(
            a_receipt(session, flat.rabbi),
            member_id=flat.maruf.id,
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    assert entry.status == EntryStatus.CONFIRMED
    cash = {
        member.name: service.held_cash(session, funds.grocery.id, member.id)
        for member in (flat.maruf, flat.rabbi)
    }
    assert cash == {"Maruf": Decimal("550.00"), "Rabbi Hasan": Decimal("500.00")}


@pytest.mark.parametrize(
    ("keeper", "split", "why"),
    [
        (True, {}, "Can't save: not enough money."),
        (
            True,
            {"with_pocket": True, "shared_part": Decimal(200)},
            "Can't save: not enough money.",
        ),
        (False, {}, "Maruf doesn't hold the grocery fund."),
    ],
    ids=["fund alone", "a fund part above what he holds", "holds nothing"],
)
def test_spending_more_than_you_hold_is_refused_even_when_the_fund_has_enough(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    keeper: bool,
    split: dict[str, Any],
    why: str,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳500 of the grocery fund; Maruf holds ৳140 of
          it as a keeper, or keeps none of it
    WHEN  Maruf records ৳450 of groceries paid from the grocery fund, or
          ৳200 from the fund and the rest from his pocket
    THEN  it is refused with 400, saying there isn't enough money or that he
          doesn't hold the fund, and his groceries are not saved
    """
    holding(session, funds, flat.rabbi, "500", clock)
    if keeper:
        keeps(session, funds.grocery.id, flat.maruf)
        holding(session, funds, flat.maruf, "140", clock)
    data = groceries(
        a_receipt(session, flat.maruf),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
        **split,
    )

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, why)
    assert session.get(Entry, data.id) is None


def test_fund_and_pocket_groceries_use_all_the_buyer_holds_first(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳140 of it
    WHEN  he records ৳450 of groceries paid from the grocery fund and his
          pocket, with one receipt, not saying how much from the fund
    THEN  one entry is saved: ৳140 from the fund (all he holds), ৳310 from
          his pocket; he holds ৳0
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "140", clock)
    data = groceries(
        a_receipt(session, flat.maruf),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
        with_pocket=True,
    )

    entry, _ = service.record_groceries(session, flat.maruf, data, clock())

    assert (entry.shared_part, entry.pocket_part, entry.receipt_id) == (
        Decimal("140.00"),
        Decimal("310.00"),
        data.receipt_id,
    )
    assert service.held_cash(session, funds.grocery.id, flat.maruf.id) == 0


def test_a_split_of_priced_items_uses_their_sum(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳500 of it
    WHEN  he records Rice ৳300, Oil ৳180.50 and Chicken ৳420 paid from the
          grocery fund and his pocket
    THEN  the fund pays ৳500 (all he holds) and his pocket ৳400.50, of the
          items' ৳900.50
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "500", clock)
    data = groceries(
        a_receipt(session, flat.maruf),
        amount=None,
        items=None,
        lines=three_items(),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
        with_pocket=True,
    )

    entry, _ = service.record_groceries(session, flat.maruf, data, clock())

    assert (entry.amount, entry.shared_part, entry.pocket_part) == (
        Decimal("900.50"),
        Decimal("500.00"),
        Decimal("400.50"),
    )


def test_the_fund_part_can_be_lowered(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳900 of it
    WHEN  he records ৳1,000 of groceries from the fund and his pocket, ৳740
          of it from the fund
    THEN  ৳740 is the fund's share and ৳260 his pocket; he holds ৳160
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "900", clock)
    data = groceries(
        a_receipt(session, flat.maruf),
        amount=Decimal(1000),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
        with_pocket=True,
        shared_part=Decimal(740),
    )

    entry, _ = service.record_groceries(session, flat.maruf, data, clock())

    assert (entry.shared_part, entry.pocket_part) == (Decimal(740), Decimal(260))
    assert service.held_cash(session, funds.grocery.id, flat.maruf.id) == 160


@pytest.mark.parametrize(
    ("held", "split", "parts"),
    [
        ("600", {}, (Decimal(450), Decimal(0), SharedFrom.HELD, FundKind.GROCERY)),
        ("600", {"shared_part": Decimal(0)}, (Decimal(0), Decimal(450), None, None)),
        (None, {}, (Decimal(0), Decimal(450), None, None)),
    ],
    ids=["holds more than the total", "a fund part of ৳0", "holds nothing"],
)
def test_a_split_at_the_edges_saves_as_fund_only_or_pocket_only(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    held: str | None,
    split: dict[str, Any],
    parts: tuple[Decimal, Decimal, SharedFrom | None, FundKind | None],
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳600 of it, or ৳0
    WHEN  he records ৳450 of groceries from the fund and his pocket, the
          fund's part not said or ৳0
    THEN  holding more than the total, it is all the fund's (pocket ৳0);
          with a ৳0 fund part or nothing held, it is all his pocket, with no
          fund named
    """
    keeps(session, funds.grocery.id, flat.maruf)
    if held:
        holding(session, funds, flat.maruf, held, clock)
    data = groceries(
        a_receipt(session, flat.maruf),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
        with_pocket=True,
        **split,
    )

    entry, _ = service.record_groceries(session, flat.maruf, data, clock())

    assert (
        entry.shared_part,
        entry.pocket_part,
        entry.shared_from,
        kind_of(entry.fund),
    ) == parts


def test_the_cost_per_meal_counts_the_whole_of_fund_groceries(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳140 of the grocery fund
    WHEN  he records ৳450 of groceries from the fund and his pocket (saved
          confirmed: ৳140 fund, ৳310 pocket)
    THEN  November's groceries for the cost per meal are ৳450
    """
    holding(session, funds, flat.rabbi, "140", clock)

    service.record_groceries(
        session,
        flat.rabbi,
        groceries(
            a_receipt(session, flat.rabbi),
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
            with_pocket=True,
        ),
        clock(),
    )

    assert service.confirmed_groceries(
        session, flat.home_id, date(2026, 11, 1)
    ) == Decimal("450.00")


def test_two_spends_at_once_cannot_both_pass_the_cap(engine: Engine) -> None:
    """
    GIVEN the owner of a home holds ৳500 of its grocery fund, committed
    WHEN  he records two ৳400 groceries from the fund at the same moment, on
          two connections
    THEN  one is saved and the other is refused "Can't save: not enough
          money."; he holds ৳100
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0004", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000004", Role.OWNER)
        service.add_starting_funds(setup, home)
        setup.flush()
        fund = service.fund_by_kind(setup, home.id, FundKind.GROCERY)
        service.record_fund_in(
            setup,
            owner,
            FundInIn(
                id=uuid.uuid7(),
                fund_id=fund.id,
                occurred_on=now.date(),
                amount=Decimal(500),
                receipt_id=a_receipt(setup, owner).id,
            ),
            now,
        )
        receipt_ids = [a_receipt(setup, owner).id for _ in range(2)]
        setup.commit()
        home_id, owner_id, fund_id = home.id, owner.id, fund.id
    start = threading.Barrier(2)
    outcomes: list[str] = []

    def spend(receipt_id: uuid.UUID) -> None:
        with Session(engine) as own:
            buyer = own.get_one(Membership, owner_id)
            start.wait()
            try:
                service.record_groceries(
                    own,
                    buyer,
                    GroceryIn(
                        id=uuid.uuid7(),
                        occurred_on=now.date(),
                        amount=Decimal(400),
                        items="Rice",
                        receipt_id=receipt_id,
                        paid_from=PaidFrom.HELD,
                        fund_id=fund_id,
                    ),
                    now,
                )
                outcomes.append("saved")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    try:
        threads = [threading.Thread(target=spend, args=(each,)) for each in receipt_ids]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == ["Can't save: not enough money.", "saved"]
        with Session(engine) as check:
            assert service.held_cash(check, fund_id, owner_id) == Decimal(100)
    finally:
        with engine.begin() as cleanup:
            for table in (
                "change_log",
                "entry",
                "attachment",
                "fund",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(text("DELETE FROM person WHERE phone = '+8801500000004'"))
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


def test_funds_show_each_holders_cash_and_the_total(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳1,550 of it; Hijam
          (manager) holds ৳500; Rabbi (owner) holds none; Maruf keeps none
    WHEN  the funds are read
    THEN  the grocery fund holds ৳2,050, its holders (keeper first) with
          their role and cash, Rabbi's ৳0 too, and Maruf not among them
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "1550", clock)
    holding(session, funds, flat.hijam, "500", clock)

    [grocery, _] = service.home_funds(session, flat.maruf)

    assert grocery.total == Decimal("2050.00")
    assert [(each.name, each.role, each.cash) for each in grocery.holders] == [
        ("Shusil", HolderRole.KEEPER, Decimal("1550.00")),
        ("Hijam Shusil", HolderRole.MANAGER, Decimal("500.00")),
        ("Rabbi Hasan", HolderRole.OWNER, Decimal(0)),
    ]


def test_a_funds_holders_are_its_keepers_then_the_owner_and_managers_each_a_to_z(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil and Babu keep the grocery fund; Hijam is a manager and
          Rabbi the owner
    WHEN  the funds are read
    THEN  the grocery fund's holders are Babu, Shusil, Hijam, Rabbi
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    keeps(session, funds.grocery.id, shusil)
    keeps(session, funds.grocery.id, babu)

    [grocery, _] = service.home_funds(session, flat.maruf)

    assert [each.name for each in grocery.holders] == [
        "Babu",
        "Shusil",
        "Hijam Shusil",
        "Rabbi Hasan",
    ]


def totals_in(
    session: Session, viewer: Membership, month: date, now: datetime
) -> list[FundTotalsOut]:
    """What each fund took in, spent and refunded in a month, the grocery fund
    first, as ``viewer``'s Funds says it."""
    totals = service.month_moves(session, viewer, month, now).totals
    assert totals is not None
    return totals


def test_a_months_totals_count_money_in_once_confirmed_and_spends_at_once(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund. On 21 Nov he put ৳1,000 of his own
          in (confirmed), Maruf put ৳2,000 in for him (still waiting), and
          he spent ৳300 from the fund (waiting); on 1 Dec he spent ৳100
    WHEN  November's moves are read
    THEN  the grocery fund took in ৳1,000 and spent ৳300; December's spend is
          left out
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "1000", clock)
    service.record_fund_in(
        session,
        flat.maruf,
        money_in(a_receipt(session, flat.maruf), funds, shusil),
        clock(),
    )
    for day, amount in ((TODAY, 300), (date(2026, 12, 1), 100)):
        clock.now = clock.now.replace(month=day.month, day=day.day)
        spend = groceries(
            a_receipt(session, shusil),
            occurred_on=day,
            amount=Decimal(amount),
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
        )
        service.record_groceries(session, shusil, spend, clock())

    [grocery, _] = totals_in(session, flat.maruf, date(2026, 11, 1), clock())

    assert (grocery.put_in, grocery.spent) == (1000, 300)


@pytest.mark.parametrize(
    ("held", "low"), [("499.99", True), ("500", False)], ids=["৳499.99", "৳500"]
)
def test_running_low_when_the_grocery_fund_holds_under_500(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    held: str,
    low: bool,
) -> None:
    """
    GIVEN Rabbi holds ৳499.99 or ৳500 of the grocery fund, nobody else any
    WHEN  the funds are read
    THEN  the grocery fund is running low under ৳500; the home fund never
    """
    holding(session, funds, flat.rabbi, held, clock)

    grocery, home = service.home_funds(session, flat.rabbi)

    assert (grocery.running_low, home.running_low) == (low, False)


def give(funds: Funds, shopper: Membership, **changes: Any) -> GiveIn:
    """৳500 of the grocery fund given to ``shopper`` today, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "fund_id": funds.grocery.id,
        "member_id": shopper.id,
        "occurred_on": TODAY,
        "amount": Decimal(500),
    }
    return GiveIn(**(fields | changes))


def give_confirmed(
    session: Session, giver: Membership, data: GiveIn, now: datetime
) -> EntryOut:
    """``giver`` gives the money and its shopper confirms it."""
    service.record_give(session, giver, data, now)
    shopper = session.get_one(Membership, data.member_id)
    return confirm(session, shopper, data.id, now)


def test_money_given_waits_locked_with_its_giver_until_the_shopper_confirms(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳2,000 of it
    WHEN  she gives Maruf ৳500 for groceries
    THEN  it waits; she still holds ৳2,000, of which ৳500 is locked, handing
          to Maruf; Maruf has nothing to spend and isn't listed with
          shoppers; the fund still holds ৳2,000
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "2000", clock)

    entry, _ = service.record_give(session, shusil, give(funds, flat.maruf), clock())

    assert (entry.kind, entry.status) == (EntryKind.GIVE, EntryStatus.WAITING)
    [grocery, _] = service.home_funds(session, flat.maruf)
    [holder] = [each for each in grocery.holders if each.id == shusil.id]
    assert (holder.cash, holder.locked, holder.can_spend) == (2000, 500, 1500)
    assert [each.name for each in holder.handing_to] == ["Maruf"]
    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 0
    assert (grocery.with_shoppers, grocery.total) == ([], 2000)


def shusil_gives_maruf_500(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> tuple[Membership, uuid.UUID]:
    """Shusil keeps the grocery fund, holds ৳2,000 and gives Maruf ৳500,
    waiting for him: Shusil, and the give's id."""
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "2000", clock)
    entry, _ = service.record_give(session, shusil, give(funds, flat.maruf), clock())
    return shusil, entry.id


def test_confirmed_money_given_is_the_shoppers_to_spend(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil holds ৳2,000 of the grocery fund and gave Maruf ৳500,
          waiting for him
    WHEN  Maruf confirms it
    THEN  he can spend ৳500; she holds ৳1,500, none of it locked
    """
    shusil, give_id = shusil_gives_maruf_500(session, flat, funds, clock)

    confirm(session, flat.maruf, give_id, clock())

    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 500
    [grocery, _] = service.home_funds(session, flat.maruf)
    [holder] = [each for each in grocery.holders if each.id == shusil.id]
    assert (holder.cash, holder.locked) == (1500, 0)


@pytest.mark.parametrize("answer", ["not received", "withdrawn"])
def test_not_received_or_withdrawn_money_given_goes_back_to_the_giver(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, answer: str
) -> None:
    """
    GIVEN Shusil holds ৳2,000 of the grocery fund and gave Maruf ৳500,
          waiting for him
    WHEN  Maruf says he didn't get it, or Shusil withdraws it
    THEN  she can spend all ৳2,000 again, and Maruf nothing
    """
    shusil, give_id = shusil_gives_maruf_500(session, flat, funds, clock)

    if answer == "not received":
        reason = RejectIn(reason=RejectReason.NOT_RECEIVED)
        service.reject_entry(session, flat.maruf, give_id, reason, clock())
    else:
        service.withdraw_entry(session, shusil, give_id, clock())

    assert service.held_cash(session, funds.grocery.id, shusil.id) == 2000
    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 0


@pytest.mark.parametrize("decider_name", ["shusil", "rabbi"])
def test_only_the_shopper_confirms_money_given(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decider_name: str,
) -> None:
    """
    GIVEN Shusil gave Maruf ৳500 of the grocery fund, waiting for him
    WHEN  Shusil (the giver) or Rabbi (the owner) confirms it
    THEN  it is refused with 403, and it still waits for Maruf
    """
    shusil, give_id = shusil_gives_maruf_500(session, flat, funds, clock)
    decider = {"shusil": shusil, "rabbi": flat.rabbi}[decider_name]

    with pytest.raises(HTTPException) as refused:
        confirm(session, decider, give_id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only Maruf, who got the money, confirms this.",
    )
    assert session.get_one(Entry, give_id).status == EntryStatus.WAITING


@pytest.mark.parametrize("kind", ["give", "hand-back"])
def test_an_id_sent_again_with_other_details_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, kind: str
) -> None:
    """
    GIVEN Rabbi holds ৳2,000 of the grocery fund and gave Hijam ৳500; Hijam
          handed ৳80 of it back to him
    WHEN  the give, or the hand-back, is sent again with the same id for
          ৳40 less
    THEN  it is refused with 409 "That entry was already saved with other
          details.", and the saved one is unchanged
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    given = give_confirmed(session, flat.rabbi, give(funds, flat.hijam), clock())
    back, _ = service.record_handover(
        session, flat.hijam, hand_back(funds, flat.rabbi), clock()
    )

    with pytest.raises(HTTPException) as refused:
        if kind == "give":
            again = give(funds, flat.hijam, id=given.id, amount=Decimal(460))
            service.record_give(session, flat.rabbi, again, clock())
        else:
            resent = hand_back(funds, flat.rabbi, id=back.id, amount=Decimal(40))
            service.record_handover(session, flat.hijam, resent, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "That entry was already saved with other details.",
    )
    saved = given if kind == "give" else back
    assert session.get_one(Entry, saved.id).amount == saved.amount


def test_giving_more_than_you_hold_is_refused_even_when_the_fund_has_enough(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳140; Rabbi holds ৳2,000
    WHEN  she gives Maruf ৳500
    THEN  it is refused with 400 "You can't give more than the cash you
          hold.", and nothing is given
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "140", clock)
    holding(session, funds, flat.rabbi, "2000", clock)

    with pytest.raises(HTTPException) as refused:
        service.record_give(session, shusil, give(funds, flat.maruf), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "You can't give more than the cash you hold.",
    )
    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 0


@pytest.mark.parametrize(
    ("shopper", "message"),
    [
        ("rabbi", "You can't give money to yourself."),
        ("maruf", "Maruf isn't a current member."),
    ],
    ids=["himself", "a member who left"],
)
def test_a_give_to_yourself_or_to_someone_not_current_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    shopper: str,
    message: str,
) -> None:
    """
    GIVEN Rabbi holds ৳2,000 of the grocery fund; Maruf has left the home
    WHEN  Rabbi gives ৳500 to himself, or to Maruf
    THEN  it is refused with 400 and why, and nothing is given
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    flat.maruf.status = MembershipStatus.INACTIVE
    session.add(flat.maruf)
    session.flush()

    with pytest.raises(HTTPException) as refused:
        service.record_give(
            session, flat.rabbi, give(funds, getattr(flat, shopper)), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == 2000


@pytest.mark.parametrize("who", ["a member", "a home fund keeper", "a removed keeper"])
def test_a_give_by_someone_who_holds_no_grocery_fund_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, who: str
) -> None:
    """
    GIVEN Shusil is a member who keeps no fund, keeps only the home fund, or
          kept the grocery fund until Rabbi removed him today
    WHEN  he gives Maruf ৳500 of the grocery fund
    THEN  it is refused with 403 "Only someone who holds the grocery fund can
          give its money.", and nothing is given
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    if who == "a home fund keeper":
        keeps(session, funds.home.id, shusil)
    elif who == "a removed keeper":
        keeps(session, funds.grocery.id, shusil)
        service.set_keepers(session, flat.rabbi, funds.grocery.id, keepers(), clock())

    with pytest.raises(HTTPException) as refused:
        service.record_give(session, shusil, give(funds, flat.maruf), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only someone who holds the grocery fund can give its money.",
    )
    assert session.exec(select(Entry)).all() == []


@pytest.mark.parametrize(
    ("kind", "day", "message"),
    [
        ("give", date(2026, 11, 22), "Money given can't be dated after today."),
        (
            "give",
            date(2026, 10, 31),
            "Money given can be recorded from November 2026.",
        ),
        ("hand-back", date(2026, 11, 22), "A hand-back can't be dated after today."),
        (
            "hand-back",
            date(2026, 10, 31),
            "A hand-back can be recorded from November 2026.",
        ),
    ],
    ids=[
        "a give tomorrow",
        "a give before the first month",
        "a hand-back tomorrow",
        "a hand-back before the first month",
    ],
)
def test_a_give_or_hand_back_dated_in_the_future_or_before_the_first_month_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    kind: str,
    day: date,
    message: str,
) -> None:
    """
    GIVEN "Our Flat" starts in November 2026; it's 21 Nov 2026; Rabbi
          holds ৳2,000 of the grocery fund, and gave Hijam ৳500
    WHEN  he gives Maruf ৳500, or Hijam hands ৳80 back to him, dated
          tomorrow or 31 Oct
    THEN  it is refused with 400 and why, and nothing moves
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.hijam), clock())

    with pytest.raises(HTTPException) as refused:
        if kind == "give":
            data = give(funds, flat.maruf, occurred_on=day)
            service.record_give(session, flat.rabbi, data, clock())
        else:
            back = hand_back(funds, flat.rabbi, occurred_on=day)
            service.record_handover(session, flat.hijam, back, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == 1500
    assert service.given_cash(session, funds.grocery.id, flat.hijam.id) == 500


@pytest.mark.parametrize(
    ("kind", "refusal"),
    [
        ("give", "You can't give more than the cash you hold."),
        ("hand-back", "Can't send: more than you hold."),
        ("handover", "Can't send: more than you hold."),
    ],
)
def test_two_gives_or_handovers_at_once_cannot_both_pass_the_cap(
    engine: Engine, kind: str, refusal: str
) -> None:
    """
    GIVEN the owner of a home holds ৳500 of its grocery fund, committed; or
          he gave Babu all ৳500 of it; Babu keeps the fund for a handover
    WHEN  he gives Babu ৳400, Babu hands ৳400 back to him, or he hands ৳400
          to Babu, twice at the same moment, on two connections
    THEN  one is saved and the other is refused; ৳100 is left to give or
          hand over
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0005", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000005", Role.OWNER)
        babu = new_member(setup, home.id, "Babu", "+8801500000006")
        service.add_starting_funds(setup, home)
        setup.flush()
        fund = service.fund_by_kind(setup, home.id, FundKind.GROCERY)
        service.record_fund_in(
            setup,
            owner,
            FundInIn(
                id=uuid.uuid7(),
                fund_id=fund.id,
                occurred_on=now.date(),
                amount=Decimal(500),
                receipt_id=a_receipt(setup, owner).id,
            ),
            now,
        )
        if kind == "hand-back":
            all_500 = GiveIn(
                id=uuid.uuid7(),
                fund_id=fund.id,
                member_id=babu.id,
                occurred_on=now.date(),
                amount=Decimal(500),
            )
            give_confirmed(setup, owner, all_500, now)
        if kind == "handover":
            keeps(setup, fund.id, babu)
        setup.commit()
        home_id, owner_id, babu_id, fund_id = home.id, owner.id, babu.id, fund.id
    start = threading.Barrier(2)
    outcomes: list[str] = []

    def send() -> None:
        with Session(engine) as own:
            owner = own.get_one(Membership, owner_id)
            babu = own.get_one(Membership, babu_id)
            start.wait()
            try:
                if kind == "give":
                    data = GiveIn(
                        id=uuid.uuid7(),
                        fund_id=fund_id,
                        member_id=babu_id,
                        occurred_on=now.date(),
                        amount=Decimal(400),
                    )
                    service.record_give(own, owner, data, now)
                elif kind == "handover":
                    cash = HandoverIn.model_validate(
                        {
                            "id": uuid.uuid7(),
                            "fund_id": fund_id,
                            "holder_id": babu_id,
                            "from": HandoverFrom.HELD,
                            "occurred_on": now.date(),
                            "amount": Decimal(400),
                        }
                    )
                    service.record_handover(own, owner, cash, now)
                else:
                    back = HandoverIn.model_validate(
                        {
                            "id": uuid.uuid7(),
                            "fund_id": fund_id,
                            "holder_id": owner_id,
                            "from": HandoverFrom.GIVEN,
                            "occurred_on": now.date(),
                            "amount": Decimal(400),
                        }
                    )
                    service.record_handover(own, babu, back, now)
                outcomes.append("saved")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    try:
        threads = [threading.Thread(target=send) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == [refusal, "saved"]
        with Session(engine) as check:
            left = (
                service.given_cash(check, fund_id, babu_id)
                if kind == "hand-back"
                else service.held_cash(check, fund_id, owner_id)
            )
            assert left == Decimal(100)
    finally:
        with engine.begin() as cleanup:
            for table in (
                "change_log",
                "entry",
                "attachment",
                "fund_keeper",
                "fund",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(
                text(
                    "DELETE FROM person WHERE phone IN "
                    "('+8801500000005', '+8801500000006')"
                )
            )
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


def shusil_gave_maruf_500(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> Membership:
    """Shusil keeps the grocery fund, held ৳2,000 and gave Maruf ৳500 of it,
    which he confirmed."""
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "2000", clock)
    give_confirmed(session, shusil, give(funds, flat.maruf), clock())
    return shusil


@pytest.mark.parametrize(
    ("use", "message"),
    [
        ("spend", "Can't save: not enough money."),
        ("hand back", "Can't send: more than you hold."),
    ],
)
def test_money_given_cant_be_spent_or_handed_back_before_its_confirmed(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    use: str,
    message: str,
) -> None:
    """
    GIVEN Shusil gave Maruf ৳500 for groceries, waiting for him
    WHEN  before confirming it, Maruf records ৳450 of groceries paid from
          it, or hands ৳80 of it back
    THEN  it is refused with 400 and why
    """
    shusil, _ = shusil_gives_maruf_500(session, flat, funds, clock)

    with pytest.raises(HTTPException) as refused:
        if use == "spend":
            bought = groceries(
                a_receipt(session, flat.maruf),
                paid_from=PaidFrom.GIVEN,
                fund_id=funds.grocery.id,
            )
            service.record_groceries(session, flat.maruf, bought, clock())
        else:
            back = hand_back(funds, shusil)
            service.record_handover(session, flat.maruf, back, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)


def test_groceries_from_money_given_take_the_shoppers_given_cash(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil gave Maruf ৳500 for groceries
    WHEN  Maruf records ৳420 of groceries paid from the money given
    THEN  they wait for the owner or a manager, all of it from the money
          given in the grocery fund, none his pocket; he can spend ৳80
          more, and holds none of the fund's cash; Shusil still holds ৳1,500
    """
    shusil = shusil_gave_maruf_500(session, flat, funds, clock)

    entry, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf),
            amount=Decimal(420),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    assert (entry.status, kind_of(entry.fund)) == (
        EntryStatus.WAITING,
        FundKind.GROCERY,
    )
    assert (entry.shared_from, entry.shared_part, entry.pocket_part) == (
        SharedFrom.GIVEN,
        Decimal(420),
        Decimal(0),
    )
    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 80
    assert service.held_cash(session, funds.grocery.id, flat.maruf.id) == 0
    assert service.held_cash(session, funds.grocery.id, shusil.id) == 1500


def test_given_money_and_pocket_use_all_the_given_money_first(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil gave Maruf ৳500 for groceries
    WHEN  Maruf records ৳620 of groceries from the money given + his pocket
    THEN  one entry is saved: ৳500 from the money given, ৳120 his pocket
    """
    shusil_gave_maruf_500(session, flat, funds, clock)

    entry, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf),
            amount=Decimal(620),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
            with_pocket=True,
        ),
        clock(),
    )

    assert (entry.shared_from, entry.shared_part, entry.pocket_part) == (
        SharedFrom.GIVEN,
        Decimal(500),
        Decimal(120),
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": Decimal(620)},
        {"amount": Decimal(700), "with_pocket": True, "shared_part": Decimal(600)},
        {"amount": Decimal(100), "member_id": "hijam"},
    ],
    ids=["৳620 from the money given", "a given part of ৳600", "nothing given"],
)
def test_spending_more_than_was_given_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Shusil gave Maruf ৳500 for groceries; Hijam was given nothing
    WHEN  Maruf records ৳620 from the money given alone, or ৳700 with ৳600
          of it from the money given; or Rabbi records ৳100 Hijam bought
          from money given to him
    THEN  it is refused with 400 "Can't save: not enough money.", and
          nothing is saved
    """
    shusil_gave_maruf_500(session, flat, funds, clock)
    recorder, buyer = flat.maruf, {}
    if changes.get("member_id") == "hijam":
        recorder, buyer = flat.rabbi, {"member_id": flat.hijam.id}
    data = groceries(
        a_receipt(session, recorder),
        paid_from=PaidFrom.GIVEN,
        fund_id=funds.grocery.id,
        **(changes | buyer),
    )

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, recorder, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't save: not enough money.",
    )
    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 500
    kinds = session.exec(select(Entry.kind)).all()
    assert EntryKind.GROCERY not in kinds


@pytest.mark.parametrize("decision", ["rejected", "withdrawn"])
def test_rejected_or_withdrawn_given_groceries_give_the_money_back(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, decision: str
) -> None:
    """
    GIVEN Shusil gave Maruf ৳500, and Maruf spent ৳450 of it on groceries
          still waiting
    WHEN  Rabbi rejects them, or Maruf withdraws them
    THEN  Maruf can spend ৳500 again
    """
    shusil_gave_maruf_500(session, flat, funds, clock)
    entry, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    if decision == "rejected":
        reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
        service.reject_entry(session, flat.rabbi, entry.id, reason, clock())
    else:
        service.withdraw_entry(session, flat.maruf, entry.id, clock())

    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 500


def hand_back(funds: Funds, holder: Membership, **changes: Any) -> HandoverIn:
    """৳80 of money given handed back to ``holder`` today, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "fund_id": funds.grocery.id,
        "holder_id": holder.id,
        "from": HandoverFrom.GIVEN,
        "occurred_on": TODAY,
        "amount": Decimal(80),
    }
    return HandoverIn(**(fields | changes))


def test_a_hand_back_stays_with_the_shopper_locked_until_the_holder_confirms(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil, holding ৳2,000, gave Maruf ৳500; Maruf spent ৳420
    WHEN  Maruf hands the ৳80 left back to Shusil, and later Shusil
          confirms it
    THEN  until then it waits for Shusil, Maruf can't spend it and Shusil
          doesn't hold it; once confirmed, Shusil holds ৳1,580; the fund
          holds ৳1,580 all along
    """
    shusil = shusil_gave_maruf_500(session, flat, funds, clock)
    service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf),
            amount=Decimal(420),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    entry, _ = service.record_handover(
        session, flat.maruf, hand_back(funds, shusil), clock()
    )

    assert (entry.kind, entry.status, entry.shared_from) == (
        EntryKind.HANDOVER,
        EntryStatus.WAITING,
        SharedFrom.GIVEN,
    )
    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 0
    assert service.held_cash(session, funds.grocery.id, shusil.id) == 1500
    [grocery, _] = service.home_funds(session, flat.maruf)
    assert grocery.total == 1580
    confirm(session, shusil, entry.id, clock())
    assert service.held_cash(session, funds.grocery.id, shusil.id) == 1580
    [grocery, _] = service.home_funds(session, flat.maruf)
    assert grocery.total == 1580


def maruf_hands_80_back(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> tuple[Membership, uuid.UUID]:
    """Shusil gave Maruf ৳500; Maruf spent ৳420 and hands ৳80 back to her."""
    shusil = shusil_gave_maruf_500(session, flat, funds, clock)
    service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf),
            amount=Decimal(420),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )
    entry, _ = service.record_handover(
        session, flat.maruf, hand_back(funds, shusil), clock()
    )
    return shusil, entry.id


def test_not_received_gives_the_money_back_to_the_shopper(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf hands ৳80 of money given back to Shusil
    WHEN  Shusil answers "Not received"
    THEN  Maruf can spend the ৳80 again, and Shusil doesn't hold it
    """
    shusil, entry_id = maruf_hands_80_back(session, flat, funds, clock)

    service.reject_entry(
        session,
        shusil,
        entry_id,
        RejectIn(reason=RejectReason.NOT_RECEIVED),
        clock(),
    )

    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 80
    assert service.held_cash(session, funds.grocery.id, shusil.id) == 1500


@pytest.mark.parametrize("decider_name", ["rabbi", "babu"])
def test_only_the_receiving_holder_confirms_a_hand_back(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decider_name: str,
) -> None:
    """
    GIVEN Maruf hands ৳80 of money given back to Shusil; Babu keeps the
          grocery fund too
    WHEN  Rabbi (owner) or Babu confirms it
    THEN  it is refused with 403 "Only Shusil, who got the money, confirms
          this.", and it still waits
    """
    _, entry_id = maruf_hands_80_back(session, flat, funds, clock)
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    keeps(session, funds.grocery.id, babu)
    decider = {"rabbi": flat.rabbi, "babu": babu}[decider_name]

    with pytest.raises(HTTPException) as refused:
        confirm(session, decider, entry_id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only Shusil, who got the money, confirms this.",
    )
    assert session.get_one(Entry, entry_id).status == EntryStatus.WAITING


def test_a_hand_back_waits_for_its_receiver_only(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf hands ৳80 of money given back to Shusil, and Maruf's ৳420
          of groceries wait for the owner or a manager
    WHEN  Shusil and Rabbi read the entries waiting for them
    THEN  Shusil sees the hand-back, which she can confirm; Rabbi sees only
          the groceries
    """
    shusil, entry_id = maruf_hands_80_back(session, flat, funds, clock)

    shusils = service.waiting_for(session, shusil)
    rabbis = service.waiting_for(session, flat.rabbi)

    assert [(each.id, each.can_confirm) for each in shusils] == [(entry_id, True)]
    assert [each.kind for each in rabbis] == [EntryKind.GROCERY]


@pytest.mark.parametrize(
    ("case", "amount", "handed_before"),
    [("above what is left", 100, 0), ("a second while the first waits", 80, 1)],
    ids=["above what is left", "a second while the first waits"],
)
def test_handing_back_more_than_is_left_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    amount: int,
    handed_before: int,
) -> None:
    """
    GIVEN Shusil gave Maruf ৳500 and he spent ৳420; or he also hands the
          ৳80 left back to her, still waiting
    WHEN  he hands ৳100, or ৳80 again, back to her
    THEN  it is refused with 400 "Can't send: more than you hold.", and
          nothing more is handed back
    """
    if handed_before:
        shusil, _ = maruf_hands_80_back(session, flat, funds, clock)
    else:
        shusil = shusil_gave_maruf_500(session, flat, funds, clock)
        spend = groceries(
            a_receipt(session, flat.maruf),
            amount=Decimal(420),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        )
        service.record_groceries(session, flat.maruf, spend, clock())

    with pytest.raises(HTTPException) as refused:
        service.record_handover(
            session, flat.maruf, hand_back(funds, shusil, amount=amount), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't send: more than you hold.",
    )
    handovers = session.exec(select(Entry).where(Entry.kind == EntryKind.HANDOVER))
    assert len(handovers.all()) == handed_before


@pytest.mark.parametrize(
    ("receiver", "message"),
    [
        ("herself", "You can't hand money to yourself."),
        ("a member", "Babu doesn't hold the grocery fund."),
        ("a removed keeper", "Babu doesn't hold the grocery fund."),
    ],
)
def test_a_hand_back_to_yourself_or_to_someone_who_holds_no_grocery_fund_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    receiver: str,
    message: str,
) -> None:
    """
    GIVEN Rabbi, holding ৳2,000, gave Hijam (a manager, so a holder) ৳500;
          Babu is a member who keeps no fund, or kept the grocery fund until
          Rabbi removed him today
    WHEN  Hijam hands ৳80 back to herself, or to Babu
    THEN  it is refused with 400 and why, and nothing is handed back
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.hijam), clock())
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    if receiver == "a removed keeper":
        keeps(session, funds.grocery.id, babu)
        service.set_keepers(session, flat.rabbi, funds.grocery.id, keepers(), clock())
    holder = flat.hijam if receiver == "herself" else babu

    with pytest.raises(HTTPException) as refused:
        service.record_handover(session, flat.hijam, hand_back(funds, holder), clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert service.given_cash(session, funds.grocery.id, flat.hijam.id) == 500


def test_funds_list_only_members_with_money_left(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳3,000 of the grocery fund. In November he gave Maruf
          ৳300 on 5 Nov and ৳200 on 11 Nov; Maruf spent ৳420 (waiting) and
          hands ৳50 back (waiting). He gave Hijam ৳300 on 2 Nov, which she
          spent. On 1 Dec he gave Babu ৳100, and Shusil ৳50, which she spent
    WHEN  the funds are read on 1 Dec
    THEN  the money with members is Babu's and Maruf's, A to Z, with what each
          has now, whatever month it was given; Hijam and Shusil, who spent all
          of theirs, aren't listed
    """
    holding(session, funds, flat.rabbi, "3000", clock)
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")

    def gives(shopper: Membership, amount: int, day: date) -> None:
        data = give(funds, shopper, amount=Decimal(amount), occurred_on=day)
        give_confirmed(session, flat.rabbi, data, clock())

    def spends(shopper: Membership, amount: int, day: date) -> None:
        data = groceries(
            a_receipt(session, shopper),
            amount=Decimal(amount),
            occurred_on=day,
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        )
        service.record_groceries(session, shopper, data, clock())

    gives(flat.maruf, 300, date(2026, 11, 5))
    gives(flat.maruf, 200, date(2026, 11, 11))
    spends(flat.maruf, 420, date(2026, 11, 12))
    back = hand_back(funds, flat.rabbi, amount=Decimal(50))
    service.record_handover(session, flat.maruf, back, clock())
    gives(flat.hijam, 300, date(2026, 11, 2))
    spends(flat.hijam, 300, date(2026, 11, 3))
    clock.now = clock.now.replace(month=12, day=1)
    gives(babu, 100, date(2026, 12, 1))
    gives(shusil, 50, date(2026, 12, 1))
    spends(shusil, 50, date(2026, 12, 1))

    [grocery, _] = service.home_funds(session, flat.maruf)

    assert [
        (each.name, each.left, each.handing_back, each.can_spend)
        for each in grocery.with_shoppers
    ] == [("Babu", 100, 0, 100), ("Maruf", 80, 50, 30)]


def test_a_fund_lists_its_gives_and_handovers_still_waiting(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil holds ৳2,000 of the grocery fund. On 21 Nov she gave Maruf
          ৳500, then gave Hijam ৳100, who confirmed it, then handed Rabbi
          ৳1,000; only Maruf's and Rabbi's still wait
    WHEN  the funds are read on 1 Dec
    THEN  the grocery fund lists the two that wait, oldest first; the home
          fund none
    """
    shusil, to_maruf = shusil_gives_maruf_500(session, flat, funds, clock)
    to_hijam = give(funds, flat.hijam, amount=Decimal(100))
    service.record_give(session, shusil, to_hijam, clock())
    confirm(session, flat.hijam, to_hijam.id, clock())
    to_rabbi = handover(funds.grocery.id, flat.rabbi)
    service.record_handover(session, shusil, to_rabbi, clock())
    clock.now = clock.now.replace(month=12, day=1)

    [grocery, home] = service.home_funds(session, flat.rabbi)

    assert [each.id for each in grocery.waiting] == [to_maruf, to_rabbi.id]
    assert home.waiting == []


def test_the_fund_total_counts_money_with_shoppers_and_running_low_reads_held(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi held ৳640 of the grocery fund and gave Maruf ৳500 of it
    WHEN  the funds are read
    THEN  the grocery fund holds ৳640: ৳140 with its holders, ৳500 with
          shoppers; it runs low, as its holders hold under ৳500
    """
    holding(session, funds, flat.rabbi, "640", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())

    [grocery, _] = service.home_funds(session, flat.rabbi)

    assert (grocery.total, grocery.with_shoppers_total) == (640, 500)
    assert sum(holder.cash for holder in grocery.holders) == 140
    assert grocery.running_low


def test_what_a_fund_spent_counts_cash_held_and_money_given(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳2,000 of the grocery fund: he spent ৳300 of it on
          groceries, and gave Maruf ৳500, who spent ৳420 of that
    WHEN  November's moves are read
    THEN  the grocery fund spent both, ৳720
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    service.record_groceries(
        session,
        flat.rabbi,
        groceries(
            a_receipt(session, flat.rabbi),
            amount=Decimal(300),
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf),
            amount=Decimal(420),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    [grocery, _] = totals_in(session, flat.rabbi, date(2026, 11, 1), clock())

    assert grocery.spent == 720


def handover(fund_id: uuid.UUID, holder: Membership, **changes: Any) -> HandoverIn:
    """৳1,000 of the fund cash held, handed to ``holder`` today, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "fund_id": fund_id,
        "holder_id": holder.id,
        "from": HandoverFrom.HELD,
        "occurred_on": TODAY,
        "amount": Decimal(1000),
    }
    return HandoverIn(**(fields | changes))


def shusil_holds_1000(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> Membership:
    """Shusil keeps the grocery fund and holds ৳1,000 of it."""
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "1000", clock)
    return shusil


def test_a_handover_stays_with_the_giver_locked_until_the_receiver_confirms(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳1,000 of it
    WHEN  she hands all ৳1,000 to Rabbi, and later Rabbi confirms it
    THEN  until then it waits for Rabbi: Shusil still holds ৳1,000, all of
          it locked, so she can spend nothing, and Rabbi holds nothing;
          once confirmed, Rabbi holds ৳1,000 and Shusil nothing; the fund
          holds ৳1,000 all along
    """
    shusil = shusil_holds_1000(session, flat, funds, clock)

    entry, _ = service.record_handover(
        session, shusil, handover(funds.grocery.id, flat.rabbi), clock()
    )

    assert (entry.kind, entry.status, entry.shared_from, entry.holder) == (
        EntryKind.HANDOVER,
        EntryStatus.WAITING,
        SharedFrom.HELD,
        MemberRef(id=flat.rabbi.id, name="Rabbi Hasan"),
    )
    [grocery, _] = service.home_funds(session, flat.maruf)
    holders = {each.name: each for each in grocery.holders}
    assert (
        holders["Shusil"].cash,
        holders["Shusil"].locked,
        holders["Shusil"].can_spend,
        holders["Shusil"].handing_to,
    ) == (1000, 1000, 0, [MemberRef(id=flat.rabbi.id, name="Rabbi Hasan")])
    assert (holders["Rabbi Hasan"].cash, grocery.total) == (0, 1000)
    confirm(session, flat.rabbi, entry.id, clock())
    [grocery, _] = service.home_funds(session, flat.maruf)
    holders = {each.name: each for each in grocery.holders}
    assert (holders["Shusil"].cash, holders["Shusil"].locked) == (0, 0)
    assert (holders["Rabbi Hasan"].cash, grocery.total) == (1000, 1000)


def test_not_received_releases_a_handover_to_the_giver(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil, holding ৳1,000 of the grocery fund, hands it all to Rabbi
    WHEN  Rabbi answers "Not received"
    THEN  Shusil can spend the ৳1,000 again, and Rabbi doesn't hold it
    """
    shusil = shusil_holds_1000(session, flat, funds, clock)
    entry, _ = service.record_handover(
        session, shusil, handover(funds.grocery.id, flat.rabbi), clock()
    )

    service.reject_entry(
        session,
        flat.rabbi,
        entry.id,
        RejectIn(reason=RejectReason.NOT_RECEIVED),
        clock(),
    )

    assert service.held_cash(session, funds.grocery.id, shusil.id) == 1000
    assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == 0


@pytest.mark.parametrize(
    ("sender_name", "amount", "handed_before"),
    [("shusil", 1500, 0), ("shusil", 600, 1), ("maruf", 100, 0)],
    ids=["above the cash held", "a second while the first waits", "holds nothing"],
)
def test_handing_over_more_than_you_can_spend_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    sender_name: str,
    amount: int,
    handed_before: int,
) -> None:
    """
    GIVEN Shusil holds ৳1,000 of the grocery fund (and has handed ৳600 of
          it to Rabbi, still waiting); Maruf holds none
    WHEN  Shusil hands Rabbi ৳1,500 (or ৳600 more), or Maruf hands ৳100
    THEN  it is refused with 400 "Can't send: more than you hold.", and
          nothing more is handed over
    """
    shusil = shusil_holds_1000(session, flat, funds, clock)
    if handed_before:
        service.record_handover(
            session,
            shusil,
            handover(funds.grocery.id, flat.rabbi, amount=Decimal(600)),
            clock(),
        )
    sender = {"shusil": shusil, "maruf": flat.maruf}[sender_name]

    with pytest.raises(HTTPException) as refused:
        service.record_handover(
            session,
            sender,
            handover(funds.grocery.id, flat.rabbi, amount=Decimal(amount)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't send: more than you hold.",
    )
    handed = session.exec(select(Entry).where(Entry.kind == EntryKind.HANDOVER))
    assert len(handed.all()) == handed_before


def test_only_the_receiving_holder_confirms_a_handover(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil, holding ৳1,000 of the grocery fund, hands it to Hijam
          (manager)
    WHEN  Rabbi (owner) confirms it, and both read the entries waiting for
          them
    THEN  Rabbi is refused with 403 "Only Hijam Shusil, who got the money,
          confirms this."; it waits for Hijam alone
    """
    shusil = shusil_holds_1000(session, flat, funds, clock)
    entry, _ = service.record_handover(
        session, shusil, handover(funds.grocery.id, flat.hijam), clock()
    )

    with pytest.raises(HTTPException) as refused:
        confirm(session, flat.rabbi, entry.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only Hijam Shusil, who got the money, confirms this.",
    )
    assert [each.id for each in service.waiting_for(session, flat.hijam)] == [entry.id]
    assert service.waiting_for(session, flat.rabbi) == []


@pytest.mark.parametrize(
    ("photo_of", "status", "message"),
    [
        ("shusil pending", 400, "The file hasn't arrived; upload it again."),
        ("on an entry", 400, "That receipt is already on another entry."),
        ("another home", 404, "File not found."),
    ],
    ids=["not uploaded", "already on another entry", "another home's file"],
)
def test_a_handover_photo_is_a_ready_receipt_used_once(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    photo_of: str,
    status: int,
    message: str,
) -> None:
    """
    GIVEN Shusil holds ৳1,000 of the grocery fund
    WHEN  she hands it to Rabbi with a photo whose upload never arrived, the
          receipt of her own money put in, or a file of Karim's in Old Fort
    THEN  it is refused with that status and why, and nothing is handed over
    """
    shusil = shusil_holds_1000(session, flat, funds, clock)
    if photo_of == "shusil pending":
        photo = a_file(
            session,
            shusil,
            purpose=AttachmentPurpose.RECEIPT,
            status=AttachmentStatus.PENDING,
        )
    elif photo_of == "on an entry":
        put_in = session.exec(select(Entry).where(Entry.kind == EntryKind.FUND_IN))
        photo = session.get_one(Attachment, put_in.one().receipt_id)
    else:
        photo = a_receipt(session, member_of_old_fort(session))

    with pytest.raises(HTTPException) as refused:
        service.record_handover(
            session,
            shusil,
            handover(funds.grocery.id, flat.rabbi, receipt_id=photo.id),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (status, message)
    handed = session.exec(select(Entry).where(Entry.kind == EntryKind.HANDOVER))
    assert handed.all() == []


def test_moving_cash_to_another_holder_of_the_other_fund_waits_for_them(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund
    WHEN  he moves ৳300 of it into the home fund, to Hijam (manager), and
          later Hijam confirms it
    THEN  until then it waits for Hijam and the grocery fund still holds
          ৳2,000; once confirmed, the grocery fund holds ৳1,700 and the
          home fund ৳300, all with Hijam
    """
    holding(session, funds, flat.rabbi, "2000", clock)

    entry, _ = service.record_handover(
        session,
        flat.rabbi,
        handover(
            funds.grocery.id,
            flat.hijam,
            to_fund_id=funds.home.id,
            amount=Decimal(300),
        ),
        clock(),
    )

    assert (entry.status, kind_of(entry.fund), kind_of(entry.to_fund)) == (
        EntryStatus.WAITING,
        FundKind.GROCERY,
        FundKind.HOME,
    )
    grocery, home = service.home_funds(session, flat.maruf)
    assert (grocery.total, home.total) == (2000, 0)
    confirm(session, flat.hijam, entry.id, clock())
    grocery, home = service.home_funds(session, flat.maruf)
    assert (grocery.total, home.total) == (1700, 300)
    assert service.held_cash(session, funds.home.id, flat.hijam.id) == 300


def test_moving_cash_to_yourself_between_funds_is_saved_confirmed(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund
    WHEN  he moves ৳300 of it into the home fund, to himself
    THEN  it is saved confirmed, with nobody to decide it; he holds ৳1,700
          of the grocery fund and ৳300 of the home fund at once
    """
    holding(session, funds, flat.rabbi, "2000", clock)

    entry, _ = service.record_handover(
        session,
        flat.rabbi,
        handover(
            funds.grocery.id,
            flat.rabbi,
            to_fund_id=funds.home.id,
            amount=Decimal(300),
        ),
        clock(),
    )

    assert (entry.status, entry.decided_by) == (EntryStatus.CONFIRMED, None)
    assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == 1700
    assert service.held_cash(session, funds.home.id, flat.rabbi.id) == 300


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("herself in one fund", "You can't hand money to yourself."),
        ("a member", "Maruf doesn't hold the grocery fund."),
        ("a keeper of the other fund only", "Babu doesn't hold the grocery fund."),
        ("a removed keeper", "Babu doesn't hold the grocery fund."),
        (
            "into the home fund to a grocery keeper",
            "Shusil doesn't hold the home fund.",
        ),
    ],
    ids=[
        "herself in one fund",
        "a member",
        "a keeper of the other fund only",
        "a removed keeper",
        "into the home fund to a grocery keeper",
    ],
)
def test_a_handover_to_yourself_in_one_fund_or_to_a_non_holder_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳1,000 of it; Babu keeps
          the home fund only, or kept the grocery fund until today; Rabbi
          (owner) holds ৳1,000 of the grocery fund
    WHEN  Shusil hands cash to herself, Maruf (a member) or Babu; or Rabbi
          moves cash into the home fund to Shusil
    THEN  it is refused with 400 and why, and nothing is handed over
    """
    shusil = shusil_holds_1000(session, flat, funds, clock)
    holding(session, funds, flat.rabbi, "1000", clock)
    babu = new_member(session, flat.home_id, "Babu", "+8801711000222")
    if case == "a keeper of the other fund only":
        keeps(session, funds.home.id, babu)
    if case == "a removed keeper":
        keeps(session, funds.grocery.id, babu)
        service.set_keepers(
            session, flat.rabbi, funds.grocery.id, keepers(shusil), clock()
        )
    sender, data = {
        "herself in one fund": (shusil, handover(funds.grocery.id, shusil)),
        "a member": (shusil, handover(funds.grocery.id, flat.maruf)),
        "a keeper of the other fund only": (shusil, handover(funds.grocery.id, babu)),
        "a removed keeper": (shusil, handover(funds.grocery.id, babu)),
        "into the home fund to a grocery keeper": (
            flat.rabbi,
            handover(funds.grocery.id, shusil, to_fund_id=funds.home.id),
        ),
    }[case]

    with pytest.raises(HTTPException) as refused:
        service.record_handover(session, sender, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    handed = session.exec(select(Entry).where(Entry.kind == EntryKind.HANDOVER))
    assert handed.all() == []


@pytest.mark.parametrize(
    ("case", "who", "holds"),
    [
        ("held cash", "shusil", 1000),
        ("cash locked in a handover", "shusil", 1000),
        ("money given left", "maruf", 500),
        ("a hand-back waiting", "maruf", 500),
        ("money put in waiting for them", "shusil", 3000),
        ("a handover waiting for them", "hijam", 1000),
        ("all settled", "shusil", 0),
    ],
    ids=[
        "held cash",
        "cash locked in a handover",
        "money given left",
        "a hand-back waiting",
        "money put in waiting for them",
        "a handover waiting for them",
        "all settled",
    ],
)
def test_still_holds_counts_cash_given_money_and_money_waiting_for_them(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    who: str,
    holds: int,
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳1,000 of it, and then:
          nothing more; she hands it to Rabbi, waiting; she gives Maruf ৳500;
          she gives Maruf ৳500 and he hands it back, waiting; Maruf puts
          ৳2,000 in to her, waiting; she hands it to Hijam, waiting; or she
          hands it to Rabbi, who confirms it
    WHEN  what Shusil, Maruf or Hijam still holds is read
    THEN  it is the cash they hold, locked or not, the money given them, and
          the money waiting for them to confirm; ৳0 once all is settled
    """
    shusil = shusil_holds_1000(session, flat, funds, clock)
    to_rabbi = handover(funds.grocery.id, flat.rabbi)
    if case in ("cash locked in a handover", "all settled"):
        service.record_handover(session, shusil, to_rabbi, clock())
    if case == "all settled":
        confirm(session, flat.rabbi, to_rabbi.id, clock())
    if case in ("money given left", "a hand-back waiting"):
        give_confirmed(session, shusil, give(funds, flat.maruf), clock())
    if case == "a hand-back waiting":
        back = hand_back(funds, shusil, amount=Decimal(500))
        service.record_handover(session, flat.maruf, back, clock())
    if case == "money put in waiting for them":
        put_in = money_in(a_receipt(session, flat.maruf), funds, shusil)
        service.record_fund_in(session, flat.maruf, put_in, clock())
    if case == "a handover waiting for them":
        to_hijam = handover(funds.grocery.id, flat.hijam)
        service.record_handover(session, shusil, to_hijam, clock())
    member = {"shusil": shusil, "maruf": flat.maruf, "hijam": flat.hijam}[who]

    assert service.still_holds(session, member) == holds


def test_ending_a_keeper_who_still_holds_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳1,000.50 of it
    WHEN  the owner takes her keeping away; then she hands it all to Rabbi,
          who confirms it, and the owner takes it away again
    THEN  the first is refused with 400 "Shusil still holds ৳1,000.50. They
          hand it over first." and her link stays open; the second ends it
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "1000.50", clock)

    with pytest.raises(HTTPException) as refused:
        service.set_keepers(session, flat.rabbi, funds.grocery.id, keepers(), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Shusil still holds ৳1,000.50. They hand it over first.",
    )
    link = session.exec(select(FundKeeper).where(FundKeeper.membership_id == shusil.id))
    assert link.one().ended_on is None
    all_of_it = handover(funds.grocery.id, flat.rabbi, amount=Decimal("1000.50"))
    service.record_handover(session, shusil, all_of_it, clock())
    confirm(session, flat.rabbi, all_of_it.id, clock())
    fund = service.set_keepers(
        session, flat.rabbi, funds.grocery.id, keepers(), clock()
    )
    assert fund.keepers == []


def test_a_holder_with_a_home_fund_payment_waiting_cant_be_removed(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the home fund, and Maruf reported ৳3,887.50 rent he
          paid her, still waiting for her
    WHEN  the owner takes her keeping of the home fund away
    THEN  it is refused with 400 "Shusil still holds ৳3,887.50. They hand it
          over first.", and her link stays open
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.home.id, shusil)
    paid = rent(a_receipt(session, flat.maruf), funds, shusil)
    service.record_fund_in(session, flat.maruf, paid, clock())

    with pytest.raises(HTTPException) as refused:
        service.set_keepers(session, flat.rabbi, funds.home.id, keepers(), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Shusil still holds ৳3,887.50. They hand it over first.",
    )
    link = session.exec(select(FundKeeper).where(FundKeeper.membership_id == shusil.id))
    assert link.one().ended_on is None


def rabbi_holds_300_of_the_home_fund(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """Rabbi (owner) put ৳2,000 in the grocery fund and moved ৳300 of it into
    the home fund, to himself."""
    holding(session, funds, flat.rabbi, "2000", clock)
    service.record_handover(
        session,
        flat.rabbi,
        handover(
            funds.grocery.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(300)
        ),
        clock(),
    )


def test_groceries_from_the_home_fund_take_the_buyers_home_fund_cash(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳300 of the home fund and ৳1,700 of the
          grocery fund
    WHEN  he records ৳200 of groceries paid from the home fund
    THEN  they are saved confirmed, all of it the home fund's share; he can
          spend ৳100 of the home fund, and his grocery fund cash is unchanged
    """
    rabbi_holds_300_of_the_home_fund(session, flat, funds, clock)

    entry, _ = service.record_groceries(
        session,
        flat.rabbi,
        groceries(
            a_receipt(session, flat.rabbi),
            amount=Decimal(200),
            paid_from=PaidFrom.HELD,
            fund_id=funds.home.id,
        ),
        clock(),
    )

    assert (
        entry.status,
        entry.shared_from,
        kind_of(entry.fund),
        entry.pocket_part,
    ) == (
        EntryStatus.CONFIRMED,
        SharedFrom.HELD,
        FundKind.HOME,
        0,
    )
    assert service.held_cash(session, funds.home.id, flat.rabbi.id) == 100
    assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == 1700


def test_home_fund_and_pocket_use_all_the_home_fund_cash_first(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳300 of the home fund
    WHEN  he records ৳500 of groceries paid from the home fund + his pocket,
          not saying how much from the fund
    THEN  the home fund pays ৳300 and his pocket ৳200, in one entry
    """
    rabbi_holds_300_of_the_home_fund(session, flat, funds, clock)

    entry, _ = service.record_groceries(
        session,
        flat.rabbi,
        groceries(
            a_receipt(session, flat.rabbi),
            amount=Decimal(500),
            paid_from=PaidFrom.HELD,
            fund_id=funds.home.id,
            with_pocket=True,
        ),
        clock(),
    )

    assert (entry.shared_part, entry.pocket_part, kind_of(entry.fund)) == (
        300,
        200,
        FundKind.HOME,
    )


@pytest.mark.parametrize(
    ("buyer_name", "why"),
    [
        ("rabbi", "Can't save: not enough money."),
        ("maruf", "Maruf doesn't hold the home fund."),
    ],
)
def test_spending_more_home_fund_cash_than_you_hold_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    buyer_name: str,
    why: str,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳300 of the home fund; Maruf (a member) none
    WHEN  either records ৳400 of groceries paid from the home fund alone
    THEN  it is refused with 400, Rabbi's as not enough money and Maruf's as
          he doesn't hold it, and no groceries are saved
    """
    rabbi_holds_300_of_the_home_fund(session, flat, funds, clock)
    buyer = getattr(flat, buyer_name)

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(
            session,
            buyer,
            groceries(
                a_receipt(session, buyer),
                amount=Decimal(400),
                paid_from=PaidFrom.HELD,
                fund_id=funds.home.id,
            ),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (400, why)
    bought = session.exec(select(Entry).where(Entry.kind == EntryKind.GROCERY))
    assert bought.all() == []


def test_home_fund_groceries_count_toward_the_cost_per_meal(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳300 of the home fund
    WHEN  he records ৳200 of groceries paid from it (saved confirmed)
    THEN  November's confirmed groceries are ৳200
    """
    rabbi_holds_300_of_the_home_fund(session, flat, funds, clock)

    service.record_groceries(
        session,
        flat.rabbi,
        groceries(
            a_receipt(session, flat.rabbi),
            amount=Decimal(200),
            paid_from=PaidFrom.HELD,
            fund_id=funds.home.id,
        ),
        clock(),
    )

    assert service.confirmed_groceries(session, flat.home_id, date(2026, 11, 1)) == 200


# Group 9: the entry page, editing and deleting.


def test_an_entry_is_read_with_its_items_status_and_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf recorded Rice ৳300, Oil ৳180.50 and Chicken ৳420, and Hijam
          (manager) rejected them: the amount doesn't match, "Receipt shows
          ৳850"
    WHEN  Rabbi (owner) opens the entry
    THEN  it has its three items in order, the reject reason and note, and
          its history latest first: Rejected by Hijam with that reason and
          note, then Created by Maruf
    """
    saved, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(
            a_receipt(session, flat.maruf), amount=None, items=None, lines=three_items()
        ),
        clock(),
    )
    service.reject_entry(
        session,
        flat.hijam,
        saved.id,
        RejectIn(reason=RejectReason.AMOUNT_MISMATCH, note="Receipt shows ৳850"),
        clock(),
    )

    entry = service.read_entry(session, flat.rabbi, saved.id)

    assert [line.name for line in entry.lines] == ["Rice", "Oil", "Chicken"]
    assert (entry.status, entry.reject_reason, entry.reject_note) == (
        EntryStatus.REJECTED,
        RejectReason.AMOUNT_MISMATCH,
        "Receipt shows ৳850",
    )
    assert [
        (row.by, row.action, row.changes, row.reason, row.note)
        for row in entry.history or []
    ] == [
        (
            "Hijam Shusil",
            HistoryAction.REJECTED,
            [],
            RejectReason.AMOUNT_MISMATCH,
            "Receipt shows ৳850",
        ),
        ("Maruf", HistoryAction.CREATED, [], None, None),
    ]


def test_an_entrys_own_answer_carries_its_receipts_link_and_type(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf recorded groceries with a JPEG receipt
    WHEN  Rabbi (owner) opens the entry
    THEN  it carries a link to the receipt and its type, image/jpeg
    """
    receipt = a_file(
        session,
        flat.maruf,
        purpose=AttachmentPurpose.RECEIPT,
        content_type="image/jpeg",
        filename="receipt.jpg",
    )
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )

    entry = service.read_entry(session, flat.rabbi, saved.id)

    assert entry.receipt_url is not None
    assert str(receipt.id) in entry.receipt_url
    assert entry.receipt_type == "image/jpeg"


def test_the_entries_waiting_for_me_carry_no_receipt_link(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf recorded groceries with a receipt; they wait for Rabbi
    WHEN  Rabbi reads the entries waiting for him
    THEN  they carry no receipt link or type (the page reads them)
    """
    service.record_groceries(
        session, flat.maruf, groceries(a_receipt(session, flat.maruf)), clock()
    )

    [entry] = service.waiting_for(session, flat.rabbi)

    assert (entry.receipt_url, entry.receipt_type) == (None, None)


@pytest.mark.parametrize(
    ("decision", "action"),
    [
        ("confirm", HistoryAction.CONFIRMED),
        ("reject", HistoryAction.REJECTED),
        ("withdraw", HistoryAction.WITHDRAWN),
    ],
)
def test_decisions_answer_the_entry_with_its_history(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    decision: str,
    action: HistoryAction,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  Rabbi (owner) confirms or rejects them, or Maruf withdraws them
    THEN  the answer's history starts with that decision, then Created
    """
    entry_id = maruf_waiting(session, flat, clock)
    reason = RejectIn(reason=RejectReason.OTHER)
    decide = {
        "confirm": lambda: confirm(session, flat.rabbi, entry_id, clock()),
        "reject": lambda: service.reject_entry(
            session, flat.rabbi, entry_id, reason, clock()
        ),
        "withdraw": lambda: service.withdraw_entry(
            session, flat.maruf, entry_id, clock()
        ),
    }[decision]

    entry = decide()

    assert [row.action for row in entry.history or []] == [
        action,
        HistoryAction.CREATED,
    ]


def edited(receipt_id: uuid.UUID, **changes: Any) -> GroceryEditIn:
    """Groceries edited into ৳450 of potatoes, onions and eggs from my pocket."""
    fields: dict[str, Any] = {
        "kind": "grocery",
        "occurred_on": TODAY,
        "amount": Decimal("450.00"),
        "items": "Potatoes, onions, eggs",
        "receipt_id": receipt_id,
        "paid_from": PaidFrom.POCKET,
    }
    return GroceryEditIn(**(fields | changes))


def test_the_sender_edits_their_waiting_groceries_and_history_keeps_old_and_new(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today, "Rice, oil", wait
    WHEN  he edits them into Rice ৳300 and Oil ৳200, with the same receipt,
          because of a "typo"
    THEN  they still wait, ৳500 with those two items and no note, and one
          history row keeps the old and new amount, items and priced items,
          with his reason
    """
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt, items="Rice, oil"), clock()
    )
    lines = [
        LineIn(name="Rice", price=Decimal("300")),
        LineIn(name="Oil", price=Decimal("200")),
    ]

    entry = service.edit_groceries(
        session,
        flat.maruf,
        saved.id,
        edited(receipt.id, amount=None, items=None, lines=lines, reason="typo"),
        clock(),
    )

    assert (entry.status, entry.amount, entry.pocket_part, entry.note) == (
        EntryStatus.WAITING,
        Decimal("500.00"),
        Decimal("500.00"),
        None,
    )
    assert [(line.name, line.price) for line in entry.lines] == [
        ("Rice", Decimal("300.00")),
        ("Oil", Decimal("200.00")),
    ]
    changes = session.exec(
        select(ChangeLog).where(ChangeLog.entity_id == saved.id)
    ).all()
    assert [
        (row.action, row.old_values, row.new_values, row.reason) for row in changes
    ] == [
        (
            ChangeAction.UPDATE,
            {"amount": "450.00", "items": "Rice, oil", "lines": []},
            {
                "amount": "500.00",
                "items": None,
                "lines": [
                    {"name": "Rice", "price": "300.00"},
                    {"name": "Oil", "price": "200.00"},
                ],
            },
            "typo",
        )
    ]


def rent_edited(
    receipt_id: uuid.UUID, holder: Membership, **changes: Any
) -> FundInEditIn:
    """Rent edited into ৳4,000 paid today by Nagad (TrxID 7N3P22), received by
    ``holder``, with changes."""
    fields: dict[str, Any] = {
        "kind": "fund_in",
        "occurred_on": TODAY,
        "amount": Decimal("4000.00"),
        "paid_for": "rent",
        "method": "nagad",
        "transaction_ref": "7N3P22",
        "holder_id": holder.id,
        "receipt_id": receipt_id,
    }
    return FundInEditIn(**(fields | changes))


def test_the_sender_edits_a_waiting_payment_and_the_history_keeps_both(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳3,887.50 rent to Hijam by bKash (TrxID 8K2Q91) waits
    WHEN  he edits it into ৳4,000 by Nagad (TrxID 7N3P22) received by Rabbi,
          with the same receipt, because of a "wrong amount"
    THEN  it still waits, now for Rabbi, and one history row keeps the old
          and new amount, method, transaction ID and who got it, with his
          reason
    """
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_fund_in(
        session, flat.maruf, rent(receipt, funds, flat.hijam), clock()
    )

    entry = service.edit_fund_in(
        session,
        flat.maruf,
        saved.id,
        rent_edited(receipt.id, flat.rabbi, reason="wrong amount"),
        clock(),
    )

    assert (entry.status, entry.amount, entry.pocket_part) == (
        EntryStatus.WAITING,
        Decimal("4000.00"),
        Decimal("4000.00"),
    )
    assert (entry.holder, entry.method, entry.transaction_ref) == (
        MemberRef(id=flat.rabbi.id, name="Rabbi Hasan"),
        "nagad",
        "7N3P22",
    )
    changes = session.exec(
        select(ChangeLog).where(ChangeLog.entity_id == saved.id)
    ).all()
    assert [
        (row.action, row.old_values, row.new_values, row.reason) for row in changes
    ] == [
        (
            ChangeAction.UPDATE,
            {
                "amount": "3887.50",
                "method": "bkash",
                "transaction_ref": "8K2Q91",
                "holder": "Hijam Shusil",
            },
            {
                "amount": "4000.00",
                "method": "nagad",
                "transaction_ref": "7N3P22",
                "holder": "Rabbi Hasan",
            },
            "wrong amount",
        )
    ]


def test_a_waiting_payment_offers_edit_to_its_sender_the_owner_and_managers(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳3,887.50 rent to Hijam waits
    WHEN  Maruf (its sender), Rabbi (owner), Hijam (manager) and Shusil
          (another member) open it
    THEN  all but Shusil may edit it
    """
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_fund_in(
        session, flat.maruf, rent(receipt, funds, flat.hijam), clock()
    )
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000444")
    entry = session.get_one(Entry, saved.id)

    may_edit = [
        service.entry_page(session, entry, viewer).can_edit
        for viewer in (flat.maruf, flat.rabbi, flat.hijam, shusil)
    ]

    assert may_edit == [True, True, True, False]


def test_editing_a_payment_the_member_confirmed_asks_them_again(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi recorded ৳3,887.50 rent of Maruf's that Hijam got, and Maruf
          confirmed it, so it waits for Hijam
    WHEN  Rabbi edits it into ৳4,000 by Nagad
    THEN  it waits for Maruf again, to confirm the new values first
    """
    receipt = a_receipt(session, flat.rabbi)
    data = rent(receipt, funds, flat.hijam, member_id=flat.maruf.id)
    saved, _ = service.record_fund_in(session, flat.rabbi, data, clock())
    confirm(session, flat.maruf, saved.id, clock())

    entry = service.edit_fund_in(
        session, flat.rabbi, saved.id, rent_edited(receipt.id, flat.hijam), clock()
    )

    assert entry.waiting_for == MemberRef(id=flat.maruf.id, name="Maruf")


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("received by Maruf", "Maruf doesn't hold the home fund."),
        ("dated after today", "Money put in can't be dated after today."),
        ("a receipt already used", "That receipt is already on another entry."),
        ("no purpose", "A payment into the home fund needs a purpose."),
    ],
)
def test_a_payment_edit_keeps_the_rules_of_a_new_one(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Hijam's ৳3,887.50 rent he paid Rabbi waits, and Maruf's groceries
          have their own receipt
    WHEN  Hijam edits it to be received by Maruf (a member), dated tomorrow,
          with Maruf's receipt, or with no purpose
    THEN  it is refused with 400 and that message, and it is still ৳3,887.50
          for Rabbi
    """
    receipt = a_receipt(session, flat.hijam)
    saved, _ = service.record_fund_in(
        session, flat.hijam, rent(receipt, funds, flat.rabbi), clock()
    )
    marufs = a_receipt(session, flat.maruf)
    service.record_groceries(session, flat.maruf, groceries(marufs), clock())
    changes: dict[str, Any] = {
        "received by Maruf": {"holder_id": flat.maruf.id},
        "dated after today": {"occurred_on": date(2026, 11, 22)},
        "a receipt already used": {"receipt_id": marufs.id},
        "no purpose": {"paid_for": None},
    }[case]

    with pytest.raises(HTTPException) as refused:
        service.edit_fund_in(
            session,
            flat.hijam,
            saved.id,
            rent_edited(changes.pop("receipt_id", receipt.id), flat.rabbi, **changes),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    entry = session.get_one(Entry, saved.id)
    assert (entry.amount, entry.holder_id) == (Decimal("3887.50"), flat.rabbi.id)


@pytest.mark.parametrize("editor_name", ["rabbi", "hijam"])
def test_the_owner_or_a_manager_edits_a_members_waiting_groceries(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, editor_name: str
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  Rabbi (owner) or Hijam (manager) edits them to ৳400
    THEN  they still wait, ৳400, still bought by Maruf
    """
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )
    editor: Membership = getattr(flat, editor_name)

    entry = service.edit_groceries(
        session, editor, saved.id, edited(receipt.id, amount=Decimal(400)), clock()
    )

    assert (entry.status, entry.amount, entry.member.name) == (
        EntryStatus.WAITING,
        Decimal("400.00"),
        "Maruf",
    )


def test_an_edit_checks_the_cap_without_counting_the_entry_itself(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳500 of it, and spent ৳450
          of it on groceries still waiting
    WHEN  he edits them to ৳501 from the grocery fund, then to ৳500
    THEN  ৳501 is refused with 400 "Can't save: not enough money." and
          nothing changes; ৳500 is saved, all from the fund
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "500", clock)
    receipt = a_receipt(session, shusil)
    saved, _ = service.record_groceries(
        session,
        shusil,
        groceries(receipt, paid_from=PaidFrom.HELD, fund_id=funds.grocery.id),
        clock(),
    )
    from_fund = {"paid_from": PaidFrom.HELD, "fund_id": funds.grocery.id}

    with pytest.raises(HTTPException) as refused:
        service.edit_groceries(
            session,
            shusil,
            saved.id,
            edited(receipt.id, amount=Decimal(501), **from_fund),
            clock(),
        )
    entry = service.edit_groceries(
        session,
        shusil,
        saved.id,
        edited(receipt.id, amount=Decimal(500), **from_fund),
        clock(),
    )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't save: not enough money.",
    )
    assert (entry.amount, entry.shared_part) == (Decimal("500.00"), Decimal("500.00"))


def test_spendable_is_what_the_buyer_can_spend_not_counting_this_entry(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and holds ৳500 of it, and spent ৳450
          of it on groceries still waiting
    WHEN  Shusil opens the entry, and Maruf (member) does
    THEN  Shusil sees he can spend ৳500 of the grocery fund on it, nothing
          given and nothing of the home fund; Maruf, who can't edit it,
          sees nothing
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "500", clock)
    saved, _ = service.record_groceries(
        session,
        shusil,
        groceries(
            a_receipt(session, shusil),
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )

    his = service.read_entry(session, shusil, saved.id)
    marufs = service.read_entry(session, flat.maruf, saved.id)

    assert his.spendable is not None
    assert his.spendable.cash == [
        FundCashOut(fund_id=funds.grocery.id, held=Decimal(500), given=Decimal(0))
    ]
    assert marufs.spendable is None


def test_an_edit_that_changes_nothing_records_no_history(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  he saves them unchanged, as a retried edit would
    THEN  their history has no edit
    """
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )

    entry = service.edit_groceries(
        session, flat.maruf, saved.id, edited(receipt.id), clock()
    )

    assert [row.action for row in entry.history or []] == [HistoryAction.CREATED]


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("after today", "Groceries can't be dated after today."),
        ("before the first month", "Groceries can be recorded from November 2026."),
        ("a receipt already used", "That receipt is already on another entry."),
    ],
)
def test_an_edit_refuses_a_bad_date_or_receipt(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait, and his other groceries have
          a receipt of their own
    WHEN  he edits them to tomorrow, to 31 Oct (before November 2026, the
          first month), or to the other groceries' receipt
    THEN  it is refused with 400 and that message, and nothing changes
    """
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )
    other, _ = service.record_groceries(
        session, flat.maruf, groceries(a_receipt(session, flat.maruf)), clock()
    )
    change = {
        "after today": {"occurred_on": TODAY + timedelta(days=1)},
        "before the first month": {"occurred_on": date(2026, 10, 31)},
        "a receipt already used": {"receipt_id": other.receipt_id},
    }[case]

    with pytest.raises(HTTPException) as refused:
        service.edit_groceries(
            session,
            flat.maruf,
            saved.id,
            edited(**({"receipt_id": receipt.id} | change)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.get_one(Entry, saved.id).receipt_id == receipt.id


def test_a_member_editing_anothers_entry_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  Shusil (member) edits them to ৳400
    THEN  it is refused with 403 "Only its sender, the owner or a manager
          edits an entry.", and they stay ৳450
    """
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")

    with pytest.raises(HTTPException) as refused:
        service.edit_groceries(
            session, shusil, saved.id, edited(receipt.id, amount=Decimal(400)), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only its sender, the owner or a manager edits an entry.",
    )
    assert session.get_one(Entry, saved.id).amount == Decimal("450.00")


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("confirmed", "This entry is already confirmed."),
        ("withdrawn", "This entry is already withdrawn."),
        ("money put in", "Only groceries can be edited."),
    ],
)
def test_editing_an_entry_not_waiting_or_not_groceries_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today, confirmed by Rabbi or withdrawn
          by Maruf; or ৳2,000 Maruf put in for Hijam, waiting (a rejected
          entry is sent again: B28)
    WHEN  Maruf edits it
    THEN  it is refused with 409 and that message
    """
    receipt = a_receipt(session, flat.maruf)
    if case == "money put in":
        saved, _ = service.record_fund_in(
            session, flat.maruf, money_in(receipt, funds, flat.hijam), clock()
        )
    else:
        saved, _ = service.record_groceries(
            session, flat.maruf, groceries(receipt), clock()
        )
    if case == "confirmed":
        confirm(session, flat.rabbi, saved.id, clock())
    if case == "withdrawn":
        service.withdraw_entry(session, flat.maruf, saved.id, clock())

    with pytest.raises(HTTPException) as refused:
        service.edit_groceries(
            session, flat.maruf, saved.id, edited(receipt.id), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (409, message)


def test_the_sender_deletes_their_waiting_groceries_with_a_reason(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today wait
    WHEN  he deletes them: entered twice, "Saved it again by mistake"
    THEN  they are deleted by him, now, with that reason and note, and one
          history row keeps it: waiting → deleted, with the reason and note
    """
    entry_id = maruf_waiting(session, flat, clock)

    entry = service.delete_entry(
        session,
        flat.maruf,
        entry_id,
        DeleteIn(reason=DeleteReason.ENTERED_TWICE, note="Saved it again by mistake"),
        clock(),
    )

    assert (entry.status, entry.delete_reason, entry.delete_note) == (
        EntryStatus.DELETED,
        DeleteReason.ENTERED_TWICE,
        "Saved it again by mistake",
    )
    assert (entry.decided_by, entry.decided_at) == ("Maruf", clock())
    changes = session.exec(
        select(ChangeLog).where(ChangeLog.entity_id == entry_id)
    ).all()
    assert [(row.action, row.old_values, row.new_values) for row in changes] == [
        (
            ChangeAction.DELETE,
            {"status": "waiting"},
            {
                "status": "deleted",
                "delete_reason": "entered_twice",
                "delete_note": "Saved it again by mistake",
            },
        )
    ]


@pytest.mark.parametrize("deleter_name", ["rabbi", "hijam"])
@pytest.mark.parametrize("status", ["waiting", "confirmed", "rejected", "withdrawn"])
def test_the_owner_or_a_manager_deletes_groceries_whatever_their_status(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    deleter_name: str,
    status: str,
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today: waiting, confirmed by Rabbi,
          rejected by Rabbi or withdrawn by Maruf
    WHEN  Rabbi (owner) or Hijam (manager) deletes them: wrong amount
    THEN  they are deleted by them, and the earlier decision stays in the
          history below the delete
    """
    entry_id = maruf_waiting(session, flat, clock)
    if status == "confirmed":
        confirm(session, flat.rabbi, entry_id, clock())
    if status == "rejected":
        reason = RejectIn(reason=RejectReason.OTHER)
        service.reject_entry(session, flat.rabbi, entry_id, reason, clock())
    if status == "withdrawn":
        service.withdraw_entry(session, flat.maruf, entry_id, clock())
    deleter: Membership = getattr(flat, deleter_name)

    entry = service.delete_entry(
        session,
        deleter,
        entry_id,
        DeleteIn(reason=DeleteReason.WRONG_AMOUNT),
        clock(),
    )

    assert (entry.status, entry.decided_by) == (EntryStatus.DELETED, deleter.name)
    earlier = [] if status == "waiting" else [HistoryAction(status)]
    assert [row.action for row in entry.history or []] == [
        HistoryAction.DELETED,
        *earlier,
        HistoryAction.CREATED,
    ]


def test_a_deleted_entry_leaves_the_months_list_and_total(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) recorded ৳500 of groceries today, saved confirmed
    WHEN  he deletes them: entered twice
    THEN  the answer says November spent ৳0 on groceries, the cost per
          meal's; November lists no entry
    """
    saved, _ = service.record_groceries(
        session,
        flat.rabbi,
        groceries(a_receipt(session, flat.rabbi), amount=Decimal(500)),
        clock(),
    )

    entry = service.delete_entry(
        session,
        flat.rabbi,
        saved.id,
        DeleteIn(reason=DeleteReason.ENTERED_TWICE),
        clock(),
    )

    assert entry.spent is not None
    assert entry.spent.groceries == Decimal(0)
    november = service.month_entries(session, flat.rabbi, date(2026, 11, 1), clock())
    cards = service.month_summary(session, flat.rabbi, date(2026, 11, 1), clock())
    assert (november.entries, cards.spent.groceries) == ([], Decimal(0))


@pytest.mark.parametrize("source", ["held cash", "money given"])
def test_deleted_fund_groceries_give_the_cash_back(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, source: str
) -> None:
    """
    GIVEN Hijam (manager) holds ৳500 of the grocery fund and spent ৳450 of
          it on groceries, saved confirmed; or Shusil gave Maruf ৳500 and
          Maruf spent ৳450 of it on groceries still waiting
    WHEN  the groceries are deleted by whoever bought them
    THEN  the buyer can spend ৳500 again
    """
    if source == "held cash":
        buyer, paid_from = flat.hijam, PaidFrom.HELD
        holding(session, funds, buyer, "500", clock)
        cash_of = service.held_cash
    else:
        buyer, paid_from = flat.maruf, PaidFrom.GIVEN
        shusil_gave_maruf_500(session, flat, funds, clock)
        cash_of = service.given_cash
    entry, _ = service.record_groceries(
        session,
        buyer,
        groceries(
            a_receipt(session, buyer), paid_from=paid_from, fund_id=funds.grocery.id
        ),
        clock(),
    )

    service.delete_entry(
        session, buyer, entry.id, DeleteIn(reason=DeleteReason.OTHER), clock()
    )

    assert cash_of(session, funds.grocery.id, buyer.id) == Decimal(500)


@pytest.mark.parametrize("case", ["another's waiting", "own confirmed", "own rejected"])
def test_a_member_deleting_anothers_or_a_decided_entry_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, case: str
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries today: waiting, confirmed by Rabbi or
          rejected by Rabbi
    WHEN  Shusil (member) deletes the waiting ones, or Maruf deletes his
          confirmed or rejected ones
    THEN  it is refused with 403, and they are not deleted
    """
    entry_id = maruf_waiting(session, flat, clock)
    deleter = flat.maruf
    if case == "another's waiting":
        deleter = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    if case == "own confirmed":
        confirm(session, flat.rabbi, entry_id, clock())
    if case == "own rejected":
        reason = RejectIn(reason=RejectReason.OTHER)
        service.reject_entry(session, flat.rabbi, entry_id, reason, clock())

    with pytest.raises(HTTPException) as refused:
        service.delete_entry(
            session, deleter, entry_id, DeleteIn(reason=DeleteReason.OTHER), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only the owner or a manager deletes this; its sender only while it waits.",
    )
    assert session.get_one(Entry, entry_id).status != EntryStatus.DELETED


@pytest.mark.parametrize(
    ("action", "message"),
    [
        ("confirm", "This entry is already deleted."),
        ("reject", "This entry is already deleted."),
        ("withdraw", "This entry is already deleted."),
        ("edit", "This entry is already deleted."),
        ("delete", "This entry is already deleted."),
        ("delete money put in", "Only groceries can be deleted."),
    ],
)
def test_a_deleted_entry_is_never_decided_edited_or_deleted_again(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    action: str,
    message: str,
) -> None:
    """
    GIVEN Maruf deleted his ৳450 of groceries while they waited; or Maruf
          put ৳2,000 in for Hijam, waiting
    WHEN  Rabbi confirms, rejects or deletes the groceries, or Maruf
          withdraws or edits them; or Rabbi deletes the money put in
    THEN  it is refused with 409 and that message
    """
    receipt = a_receipt(session, flat.maruf)
    if action == "delete money put in":
        entry, _ = service.record_fund_in(
            session, flat.maruf, money_in(receipt, funds, flat.hijam), clock()
        )
    else:
        entry, _ = service.record_groceries(
            session, flat.maruf, groceries(receipt), clock()
        )
        service.delete_entry(
            session, flat.maruf, entry.id, DeleteIn(reason=DeleteReason.OTHER), clock()
        )
    reason = RejectIn(reason=RejectReason.OTHER)
    delete = DeleteIn(reason=DeleteReason.OTHER)
    act = {
        "confirm": lambda: confirm(session, flat.rabbi, entry.id, clock()),
        "reject": lambda: service.reject_entry(
            session, flat.rabbi, entry.id, reason, clock()
        ),
        "withdraw": lambda: service.withdraw_entry(
            session, flat.maruf, entry.id, clock()
        ),
        "edit": lambda: service.edit_groceries(
            session, flat.maruf, entry.id, edited(receipt.id), clock()
        ),
        "delete": lambda: service.delete_entry(
            session, flat.rabbi, entry.id, delete, clock()
        ),
        "delete money put in": lambda: service.delete_entry(
            session, flat.rabbi, entry.id, delete, clock()
        ),
    }[action]

    with pytest.raises(HTTPException) as refused:
        act()

    assert (refused.value.status_code, refused.value.detail) == (409, message)


def test_my_entries_someone_else_rejected_or_deleted_are_my_updates_latest_first(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's three groceries wait today (21 Nov)
    WHEN  Hijam rejects the first as "Receipt not clear" with a note, two
          days later Rabbi deletes the second as entered twice, and the
          third still waits
    THEN  Maruf's updates are the second (deleted by Rabbi), then the first
          (rejected by Hijam, with the note)
    """
    first, second, _ = (maruf_waiting(session, flat, clock) for _ in range(3))
    service.reject_entry(
        session,
        flat.hijam,
        first,
        RejectIn(reason=RejectReason.RECEIPT_UNCLEAR, note="The total is cut off"),
        clock(),
    )
    clock.advance(timedelta(days=2))
    service.delete_entry(
        session,
        flat.rabbi,
        second,
        DeleteIn(reason=DeleteReason.ENTERED_TWICE),
        clock(),
    )

    updates = service.entry_updates(session, flat.maruf, clock())

    assert [
        (
            each.id,
            each.status,
            each.decided_by,
            each.reject_reason or each.delete_reason,
            each.reject_note,
        )
        for each in updates
    ] == [
        (second, EntryStatus.DELETED, "Rabbi Hasan", DeleteReason.ENTERED_TWICE, None),
        (
            first,
            EntryStatus.REJECTED,
            "Hijam Shusil",
            RejectReason.RECEIPT_UNCLEAR,
            "The total is cut off",
        ),
    ]


def recorded_at(session: Session, entry_id: uuid.UUID, when: datetime) -> None:
    """Pin when an entry was recorded: the database sets it, not the clock."""
    entry = session.get_one(Entry, entry_id)
    entry.created_at = when
    session.flush()


def test_groceries_and_money_put_in_someone_else_recorded_for_me_are_my_updates(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's own groceries wait this morning, and Rabbi records
          groceries Maruf bought
    WHEN  three hours later Hijam rejects Maruf's own groceries, and the
          next day Shusil (keeping the grocery fund) records ৳1,000 Maruf
          gave her
    THEN  Maruf's updates are, latest first: Shusil's money put in, the
          rejection, then Rabbi's groceries
    """
    own = maruf_waiting(session, flat, clock)
    bought, _ = service.record_groceries(
        session,
        flat.rabbi,
        groceries(a_receipt(session, flat.rabbi), member_id=flat.maruf.id),
        clock(),
    )
    recorded_at(session, bought.id, clock())
    clock.advance(timedelta(hours=3))
    reason = RejectIn(reason=RejectReason.RECEIPT_UNCLEAR)
    service.reject_entry(session, flat.hijam, own, reason, clock())
    clock.advance(timedelta(days=1))
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    got, _ = service.record_fund_in(
        session,
        shusil,
        money_in(
            a_receipt(session, shusil),
            funds,
            shusil,
            member_id=flat.maruf.id,
            amount=Decimal("1000.00"),
        ),
        clock(),
    )
    recorded_at(session, got.id, clock())

    updates = service.entry_updates(session, flat.maruf, clock())

    assert [(each.id, each.status, each.created_by) for each in updates] == [
        (got.id, EntryStatus.CONFIRMED, "Shusil"),
        (own, EntryStatus.REJECTED, "Maruf"),
        (bought.id, EntryStatus.CONFIRMED, "Rabbi Hasan"),
    ]


def recorded_myself(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """Maruf records his own groceries."""
    maruf_waiting(session, flat, clock)


def recorded_for_shusil(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """Rabbi records groceries Shusil bought."""
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    data = groceries(a_receipt(session, flat.rabbi), member_id=shusil.id)
    service.record_groceries(session, flat.rabbi, data, clock())


def given_to_me(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """Shusil gives Maruf ৳500 of the grocery fund."""
    shusil_gave_maruf_500(session, flat, funds, clock)


def handed_to_me(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """Maruf keeps the grocery fund; Shusil hands him ৳1,000 of it."""
    keeps(session, funds.grocery.id, flat.maruf)
    shusil = shusil_holds_1000(session, flat, funds, clock)
    data = handover(funds.grocery.id, flat.maruf)
    service.record_handover(session, shusil, data, clock())


@pytest.mark.parametrize(
    "record", [recorded_myself, recorded_for_shusil, given_to_me, handed_to_me]
)
def test_my_updates_leave_out_what_was_not_recorded_for_me(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    record: Callable[[Session, Flat, Funds, MovableClock], None],
) -> None:
    """
    GIVEN groceries Maruf recorded himself, groceries Rabbi recorded for
          Shusil, money given to Maruf, or cash handed to Maruf
    WHEN  Maruf's updates are read
    THEN  there are none (only groceries and money put in recorded for him)
    """
    record(session, flat, funds, clock)

    updates = service.entry_updates(session, flat.maruf, clock())

    assert updates == []


@pytest.mark.parametrize(
    ("age", "listed"),
    [(timedelta(days=30), True), (timedelta(days=30, minutes=1), False)],
    ids=["30 days", "30 days and a minute"],
)
def test_recorded_for_me_goes_back_30_days(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    age: timedelta,
    listed: bool,
) -> None:
    """
    GIVEN Rabbi recorded groceries Maruf bought
    WHEN  Maruf's updates are read 30 days later, or 30 days and a minute
    THEN  they list them at 30 days, and not after
    """
    data = groceries(a_receipt(session, flat.rabbi), member_id=flat.maruf.id)
    bought, _ = service.record_groceries(session, flat.rabbi, data, clock())
    recorded_at(session, bought.id, clock())
    clock.advance(age)

    updates = service.entry_updates(session, flat.maruf, clock())

    assert [each.id for each in updates] == ([bought.id] if listed else [])


def test_an_entry_recorded_for_me_and_deleted_by_someone_else_reads_as_deleted(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi recorded groceries Maruf bought
    WHEN  an hour later Hijam (manager) deletes them as entered twice
    THEN  Maruf's updates have them once: deleted by Hijam, entered twice
    """
    data = groceries(a_receipt(session, flat.rabbi), member_id=flat.maruf.id)
    bought, _ = service.record_groceries(session, flat.rabbi, data, clock())
    recorded_at(session, bought.id, clock())
    clock.advance(timedelta(hours=1))
    reason = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
    service.delete_entry(session, flat.hijam, bought.id, reason, clock())

    updates = service.entry_updates(session, flat.maruf, clock())

    assert [
        (each.id, each.status, each.decided_by, each.delete_reason) for each in updates
    ] == [(bought.id, EntryStatus.DELETED, "Hijam Shusil", DeleteReason.ENTERED_TWICE)]


def deleted_by_me(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Maruf deletes his own waiting groceries."""
    entry_id = maruf_waiting(session, flat, clock)
    reason = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
    service.delete_entry(session, flat.maruf, entry_id, reason, clock())


def anothers_rejected(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Hijam rejects Shusil's groceries."""
    shusil = new_member(session, flat.home_id, "Shusil", "+8801612345678")
    entry, _ = service.record_groceries(
        session, shusil, groceries(a_receipt(session, shusil)), clock()
    )
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    service.reject_entry(session, flat.hijam, entry.id, reason, clock())


def withdrawn(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Maruf withdraws his waiting groceries."""
    entry_id = maruf_waiting(session, flat, clock)
    service.withdraw_entry(session, flat.maruf, entry_id, clock())


def confirmed(session: Session, flat: Flat, clock: MovableClock) -> None:
    """Hijam confirms Maruf's groceries."""
    entry_id = maruf_waiting(session, flat, clock)
    confirm(session, flat.hijam, entry_id, clock())


@pytest.mark.parametrize(
    "decide", [deleted_by_me, anothers_rejected, withdrawn, confirmed]
)
def test_updates_leave_out_my_own_decisions_and_others_entries(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decide: Callable[[Session, Flat, MovableClock], None],
) -> None:
    """
    GIVEN an entry Maruf deleted himself, Shusil's entry Hijam rejected, or
          Maruf's entry withdrawn or confirmed
    WHEN  Maruf's updates are read
    THEN  there are none
    """
    decide(session, flat, clock)

    updates = service.entry_updates(session, flat.maruf, clock())

    assert updates == []


@pytest.mark.parametrize(
    ("age", "listed"),
    [(timedelta(days=30), True), (timedelta(days=30, minutes=1), False)],
    ids=["30 days", "30 days and a minute"],
)
def test_updates_go_back_30_days(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    age: timedelta,
    listed: bool,
) -> None:
    """
    GIVEN Hijam rejected Maruf's groceries
    WHEN  Maruf's updates are read 30 days later, or 30 days and a minute
    THEN  they list it at 30 days, and not after
    """
    entry_id = maruf_waiting(session, flat, clock)
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    service.reject_entry(session, flat.hijam, entry_id, reason, clock())
    clock.advance(age)

    updates = service.entry_updates(session, flat.maruf, clock())

    assert [each.id for each in updates] == ([entry_id] if listed else [])


def test_paid_by_adds_my_confirmed_money_put_in_and_my_pocket_parts(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) put ৳1,000 in the grocery fund, which he holds; he
          bought groceries of ৳500, ৳300 from that fund and ৳200 from his
          pocket, and more of ৳150 all from his pocket; Hijam (manager) put
          ৳700 in and bought ৳90 from his pocket; all of it is confirmed
    WHEN  what Rabbi paid in November is added up
    THEN  it is ৳1,350: ৳1,000 to the fund and ৳350 from his pocket, with
          nothing waiting
    """
    holding(session, funds, flat.rabbi, "1000", clock)
    holding(session, funds, flat.hijam, "700", clock)
    for buyer, amount, fields in [
        (
            flat.rabbi,
            "500",
            {
                "paid_from": PaidFrom.HELD,
                "fund_id": funds.grocery.id,
                "with_pocket": True,
                "shared_part": Decimal(300),
            },
        ),
        (flat.rabbi, "150", {}),
        (flat.hijam, "90", {}),
    ]:
        bought = groceries(a_receipt(session, buyer), amount=Decimal(amount), **fields)
        service.record_groceries(session, buyer, bought, clock())

    paid = service.paid_by(session, flat.rabbi, date(2026, 11, 1))

    assert (paid.total, paid.fund, paid.pocket, paid.waiting) == (
        Decimal("1350.00"),
        Decimal("1000.00"),
        Decimal("350.00"),
        Decimal("0.00"),
    )


def test_paid_by_counts_waiting_money_apart(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) put ৳200 in the grocery fund for Rabbi and bought
          ৳450 of groceries from his pocket; both wait
    WHEN  what he paid in November is added up
    THEN  he paid ৳0, with ৳650 waiting
    """
    put_in = money_in(
        a_receipt(session, flat.maruf), funds, flat.rabbi, amount=Decimal(200)
    )
    service.record_fund_in(session, flat.maruf, put_in, clock())
    bought = groceries(a_receipt(session, flat.maruf))
    service.record_groceries(session, flat.maruf, bought, clock())

    paid = service.paid_by(session, flat.maruf, date(2026, 11, 1))

    assert (paid.total, paid.fund, paid.pocket, paid.waiting) == (
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("650.00"),
    )


@pytest.mark.parametrize(
    "outcome", ["rejected", "withdrawn", "deleted", "bought in December"]
)
def test_paid_by_leaves_out_what_did_not_count(
    session: Session, flat: Flat, clock: MovableClock, outcome: str
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries from his pocket: Rabbi rejected or
          deleted them, or Maruf withdrew them, or he bought them on 1 Dec
    WHEN  what he paid in November is added up
    THEN  it is ৳0, with nothing waiting
    """
    if outcome == "bought in December":
        clock.now = clock.now.replace(month=12, day=1)
    bought = groceries(a_receipt(session, flat.maruf), occurred_on=clock().date())
    entry, _ = service.record_groceries(session, flat.maruf, bought, clock())
    if outcome == "rejected":
        reason = RejectIn(reason=RejectReason.OTHER)
        service.reject_entry(session, flat.rabbi, entry.id, reason, clock())
    if outcome == "withdrawn":
        service.withdraw_entry(session, flat.maruf, entry.id, clock())
    if outcome == "deleted":
        why = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
        service.delete_entry(session, flat.rabbi, entry.id, why, clock())

    paid = service.paid_by(session, flat.maruf, date(2026, 11, 1))

    assert (paid.total, paid.waiting) == (Decimal("0.00"), Decimal("0.00"))


def every_move_with(
    session: Session,
    flat: Flat,
    funds: Funds,
    member: Membership,
    bill_id: uuid.UUID,
    clock: MovableClock,
) -> None:
    """Every kind of move between Rabbi (owner) and ``member``.

    ``member`` keeps the grocery fund, put ৳2,000 of their own in it, got ৳500
    of it to spend and spent ৳100. Waiting: a correction of what they put in,
    ৳100 more to spend and ৳100 for the bill, ৳100 refunded, and ৳100 they
    hand to Rabbi.
    """
    keeps(session, funds.grocery.id, member)
    paid = money_in(a_receipt(session, member), funds, flat.rabbi, amount=Decimal(2000))
    service.record_fund_in(session, member, paid, clock())
    confirm(session, flat.rabbi, paid.id, clock())
    corrected = FundInCorrectionIn(
        id=uuid.uuid7(),
        kind="fund_in",
        occurred_on=TODAY,
        amount=Decimal(2100),
        receipt_id=a_receipt(session, member).id,
        holder_id=flat.rabbi.id,
        reason="Gave 2,100",
    )
    service.record_correction(session, member, paid.id, corrected, clock())
    give_confirmed(session, flat.rabbi, give(funds, member), clock())
    bought = groceries(
        a_receipt(session, member),
        amount=Decimal(100),
        paid_from=PaidFrom.GIVEN,
        fund_id=funds.grocery.id,
    )
    service.record_groceries(session, member, bought, clock())
    more = give(funds, member, amount=Decimal(100))
    service.record_give(session, flat.rabbi, more, clock())
    toward_it = for_bill(funds, member, bill_id, "100")
    service.record_give(session, flat.rabbi, toward_it, clock())
    refund = a_refund(session, flat.rabbi, member, amount=Decimal(100))
    service.record_refund(session, flat.rabbi, refund, clock())
    back = hand_back(funds, flat.rabbi, amount=Decimal(100))
    service.record_handover(session, member, back, clock())


def three_more_members(session: Session, flat: Flat) -> list[Membership]:
    """Shusil, Babu and Nurul, new in Our Flat."""
    return [
        new_member(session, flat.home_id, name, f"+880171100011{number}")
        for number, name in enumerate(["Shusil", "Babu", "Nurul"])
    ]


def test_reading_the_funds_takes_the_same_queries_however_many_entries_and_holders(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN every kind of move between Rabbi (owner) and Maruf, who keeps the
          grocery fund
    WHEN  3 more members keep it, each with the same moves, and the funds are
          read again
    THEN  reading them takes as many queries as before, 11 at most
    """

    def read() -> object:
        return service.home_funds(session, flat.maruf)

    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    bill_id = cooks_bill(session, flat, clock)
    every_move_with(session, flat, funds, flat.maruf, bill_id, clock)
    before = queries_of(session, read)
    for member in three_more_members(session, flat):
        every_move_with(session, flat, funds, member, bill_id, clock)

    after = queries_of(session, read)

    assert after == before
    assert after <= 11


def test_reading_a_months_moves_takes_the_same_queries_however_many(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN every kind of move between Rabbi (owner) and Maruf, in November
    WHEN  3 more members have the same moves, and November's moves are read
          again
    THEN  reading them takes as many queries as before, 11 at most
    """

    def read() -> object:
        return service.month_moves(session, flat.maruf, NOVEMBER, clock())

    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    bill_id = cooks_bill(session, flat, clock)
    every_move_with(session, flat, funds, flat.maruf, bill_id, clock)
    before = queries_of(session, read)
    for member in three_more_members(session, flat):
        every_move_with(session, flat, funds, member, bill_id, clock)

    after = queries_of(session, read)

    assert after == before
    assert after <= 11


def test_a_saves_answer_takes_the_same_queries_however_many_entries(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN every kind of move between Rabbi (owner) and Maruf
    WHEN  Rabbi gives Maruf ৳10, 3 more members have the same moves, and he
          gives Maruf ৳10 again
    THEN  the second save takes as many queries as the first, 23 at most
    """

    def save() -> object:
        data = give(funds, flat.maruf, amount=Decimal(10))
        return service.record_give(session, flat.rabbi, data, clock())

    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    bill_id = cooks_bill(session, flat, clock)
    every_move_with(session, flat, funds, flat.maruf, bill_id, clock)
    before = queries_of(session, save)
    for member in three_more_members(session, flat):
        every_move_with(session, flat, funds, member, bill_id, clock)

    after = queries_of(session, save)

    assert after == before
    assert after <= 23


def test_reading_a_months_entries_takes_the_same_queries_however_many(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN November with Maruf's groceries, 1 entry
    WHEN  19 more are recorded, by Rabbi, Hijam and Maruf in turn, every
          other one with priced items, and November is read again
    THEN  reading it takes as many queries as before
    """
    month = date(2026, 11, 1)

    def read() -> object:
        return service.month_entries(session, flat.maruf, month, clock())

    def buy(buyer: Membership, **changes: Any) -> None:
        data = groceries(a_receipt(session, buyer), **changes)
        service.record_groceries(session, buyer, data, clock())

    buy(flat.maruf)
    before = queries_of(session, read)
    buyers = (flat.rabbi, flat.hijam, flat.maruf)
    for number in range(19):
        priced = {"amount": None, "items": None, "lines": three_items()}
        buy(buyers[number % 3], **(priced if number % 2 else {}))

    assert queries_of(session, read) == before


def test_each_member_can_spend_the_cash_they_hold_and_were_given(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳1,700 of the grocery fund and ৳300 of the home fund,
          and gave Hijam ৳100 of that for the cook's bill; Shusil held
          ৳2,000, gave Maruf ৳500 and hands ৳1,000 over, not confirmed yet;
          Babu has nothing
    WHEN  what each member can spend is read
    THEN  everyone is listed by name, A to Z, with each fund's cash held and
          given: Babu nothing, Hijam ৳100 of the home fund given, Shusil ৳500,
          as the cash handed over is locked
    """
    babu = new_member(session, flat.home_id, "Babu", "+8801711445566")
    rabbi_holds_300_of_the_home_fund(session, flat, funds, clock)
    cook = cooks_bill(session, flat, clock)
    for_the_cook = for_bill(funds, flat.hijam, cook, amount="100")
    give_confirmed(session, flat.rabbi, for_the_cook, clock())
    shusil = shusil_gave_maruf_500(session, flat, funds, clock)
    sent = handover(funds.grocery.id, flat.rabbi)
    service.record_handover(session, shusil, sent, clock())

    spendable = service.spendable_by(session, flat.home_id)

    assert [
        (each.id, each.name, [(row.fund_id, row.held, row.given) for row in each.cash])
        for each in spendable.members
    ] == [
        (babu.id, "Babu", []),
        (flat.hijam.id, "Hijam Shusil", [(funds.home.id, 0, 100)]),
        (flat.maruf.id, "Maruf", [(funds.grocery.id, 0, 500)]),
        (
            flat.rabbi.id,
            "Rabbi Hasan",
            [(funds.grocery.id, 1700, 0), (funds.home.id, 200, 0)],
        ),
        (shusil.id, "Shusil", [(funds.grocery.id, 500, 0)]),
    ]


def test_someone_who_left_isnt_listed_among_who_can_pay(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN Babu lived in Our Flat and has left
    WHEN  who can pay is read
    THEN  only Hijam, Maruf and Rabbi are listed
    """
    babu = new_member(session, flat.home_id, "Babu", "+8801711445566")
    babu.status = MembershipStatus.INACTIVE
    session.add(babu)

    listed = service.spendable_by(session, flat.home_id)

    names = [each.name for each in listed.members]
    assert names == ["Hijam Shusil", "Maruf", "Rabbi Hasan"]


@pytest.mark.parametrize(
    "change",
    [
        "put in",
        "give",
        "hand over",
        "confirm",
        "reject",
        "withdraw",
        "delete",
        "send twice",
    ],
)
def test_a_change_answers_the_funds_as_a_fresh_read_does(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, change: str
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳1,500 of the grocery fund and gave Maruf ৳500,
          of which Maruf's ৳100 of groceries wait
    WHEN  Rabbi puts ৳2,000 in, gives Maruf ৳500, hands Hijam ৳1,000, or
          confirms, rejects or deletes Maruf's groceries; or Maruf withdraws
          them; or Rabbi's give is sent twice
    THEN  the answer has the grocery fund, exactly as reading it again does
    """
    rabbi, maruf = flat.rabbi, flat.maruf
    holding(session, funds, rabbi, "2000", clock)
    gave = give(funds, maruf)
    give_confirmed(session, rabbi, gave, clock())
    bought, _ = service.record_groceries(
        session,
        maruf,
        groceries(
            a_receipt(session, maruf),
            amount=Decimal(100),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        ),
        clock(),
    )
    now = clock()
    changer = maruf if change == "withdraw" else rabbi

    match change:
        case "put in":
            money = money_in(a_receipt(session, rabbi), funds, rabbi)
            answer, _ = service.record_fund_in(session, rabbi, money, now)
        case "give":
            answer, _ = service.record_give(session, rabbi, give(funds, maruf), now)
        case "hand over":
            sent = handover(funds.grocery.id, flat.hijam)
            answer, _ = service.record_handover(session, rabbi, sent, now)
        case "confirm":
            answer = confirm(session, rabbi, bought.id, now)
        case "reject":
            reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
            answer = service.reject_entry(session, rabbi, bought.id, reason, now)
        case "withdraw":
            answer = service.withdraw_entry(session, maruf, bought.id, now)
        case "delete":
            why = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
            answer = service.delete_entry(session, rabbi, bought.id, why, now)
        case _:
            answer, _ = service.record_give(session, rabbi, gave, now)

    [grocery, _] = service.home_funds(session, changer)
    assert answer.funds == [grocery]


@pytest.mark.parametrize(
    ("source", "answered"),
    [
        ("home fund", [FundKind.GROCERY, FundKind.HOME]),
        ("pocket", [FundKind.GROCERY]),
    ],
)
def test_an_edit_answers_every_fund_it_changed(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    source: str,
    answered: list[FundKind],
) -> None:
    """
    GIVEN Maruf keeps both funds and holds ৳2,000 of the grocery fund and
          ৳1,000 of the home fund, which Rabbi moved to him; his ৳450 of
          groceries from the grocery fund wait
    WHEN  he edits them to be paid from the home fund, or from his pocket
    THEN  the answer has the grocery fund, with all its ৳2,000 back, and the
          home fund too when it pays them now
    """
    maruf = flat.maruf
    keeps(session, funds.grocery.id, maruf)
    keeps(session, funds.home.id, maruf)
    holding(session, funds, maruf, "2000", clock)
    holding(session, funds, flat.rabbi, "1000", clock)
    move = handover(funds.grocery.id, maruf, to_fund_id=funds.home.id)
    moved, _ = service.record_handover(session, flat.rabbi, move, clock())
    confirm(session, maruf, moved.id, clock())
    receipt = a_receipt(session, maruf)
    bought, _ = service.record_groceries(
        session,
        maruf,
        groceries(receipt, paid_from=PaidFrom.HELD, fund_id=funds.grocery.id),
        clock(),
    )

    from_home = {"paid_from": PaidFrom.HELD, "fund_id": funds.home.id}
    changes = from_home if source == "home fund" else {}

    answer = service.edit_groceries(
        session, maruf, bought.id, edited(receipt.id, **changes), clock()
    )

    assert answer.funds is not None
    assert [fund.kind for fund in answer.funds] == answered
    fresh = service.home_funds(session, maruf)
    assert answer.funds == fresh[: len(answered)]
    assert answer.funds[0].total == 2000


def test_a_move_between_the_funds_answers_both(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund
    WHEN  he moves ৳300 of it into the home fund, to himself
    THEN  the answer has both funds: ৳1,700 and ৳300
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    move = handover(
        funds.grocery.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(300)
    )

    answer, _ = service.record_handover(session, flat.rabbi, move, clock())

    assert answer.funds is not None
    assert [(fund.kind, fund.total) for fund in answer.funds] == [
        (FundKind.GROCERY, 1700),
        (FundKind.HOME, 300),
    ]


def test_a_save_answers_its_months_totals_for_the_funds_it_changed(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026, and Rabbi put ৳2,000 in the
          grocery fund today, in November
    WHEN  he records ৳300 more, put in on 31 October
    THEN  the answer has the grocery fund alone, which holds ৳2,300 now, and
          its October: ৳300 put in
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    holding(session, funds, flat.rabbi, "2000", clock)
    late = money_in(
        a_receipt(session, flat.rabbi),
        funds,
        flat.rabbi,
        amount=Decimal(300),
        occurred_on=date(2026, 10, 31),
    )

    entry, _ = service.record_fund_in(session, flat.rabbi, late, clock())

    assert entry.funds is not None
    assert [(fund.id, fund.total) for fund in entry.funds] == [(funds.grocery.id, 2300)]
    assert entry.totals == [
        FundTotalsOut(
            fund_id=funds.grocery.id,
            put_in=Decimal(300),
            spent=Decimal(0),
            refunded=Decimal(0),
            moved=Decimal(0),
        )
    ]


def hijam_records_marufs_1000(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> tuple[Membership, uuid.UUID]:
    """Hijam (manager) records ৳1,000 of Maruf's money that Shusil, who keeps
    the grocery fund, got: Shusil, and the entry's id."""
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    receipt = a_receipt(session, flat.hijam)
    data = money_in(
        receipt, funds, shusil, member_id=flat.maruf.id, amount=Decimal(1000)
    )
    entry, _ = service.record_fund_in(session, flat.hijam, data, clock())
    return shusil, entry.id


@pytest.mark.parametrize(
    ("case", "waits_for"),
    [
        ("groceries", None),
        ("money given", "Maruf"),
        ("a handover", "Rabbi Hasan"),
        ("my own money put in", "Shusil"),
        ("someone else's money put in", "Maruf"),
        ("money given, confirmed", None),
    ],
)
def test_a_waiting_entry_says_who_it_waits_for(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    waits_for: str | None,
) -> None:
    """
    GIVEN Shusil keeps the grocery fund, and then: Maruf's groceries; money
          she gave Maruf; cash she handed Rabbi; money Maruf put in that she
          got; money of Maruf's that Hijam recorded and she got; or money
          she gave Maruf, which he confirmed
    WHEN  the entry is read
    THEN  it says whose turn it is: the shopper, the receiver, the holder,
          or the member whose money it is; nobody for groceries, which any
          owner or manager confirms, or once it is decided
    """
    if case == "groceries":
        entry_id = maruf_waiting(session, flat, clock)
    elif case == "someone else's money put in":
        _, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)
    else:
        shusil, entry_id = shusil_gives_maruf_500(session, flat, funds, clock)
        if case == "a handover":
            to_rabbi = handover(funds.grocery.id, flat.rabbi)
            service.record_handover(session, shusil, to_rabbi, clock())
            entry_id = to_rabbi.id
        if case == "my own money put in":
            mine = money_in(a_receipt(session, flat.maruf), funds, shusil)
            service.record_fund_in(session, flat.maruf, mine, clock())
            entry_id = mine.id
        if case == "money given, confirmed":
            confirm(session, flat.maruf, entry_id, clock())

    entry = service.read_entry(session, flat.rabbi, entry_id)

    assert (entry.waiting_for and entry.waiting_for.name) == waits_for


def test_the_members_confirmation_leaves_it_waiting_for_the_holder(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Hijam recorded ৳1,000 of Maruf's money that Shusil got
    WHEN  Maruf confirms it
    THEN  it still waits, now for Shusil, who has it to confirm and Maruf
          no more; it is in nobody's cash and credited to nobody yet
    """
    shusil, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)

    confirmed = confirm(session, flat.maruf, entry_id, clock())

    assert (confirmed.status, confirmed.can_confirm) == (EntryStatus.WAITING, False)
    assert [each.id for each in service.waiting_for(session, shusil)] == [entry_id]
    assert service.waiting_for(session, flat.maruf) == []
    assert service.held_cash(session, funds.grocery.id, shusil.id) == 0
    paid = service.paid_by(session, flat.maruf, date(2026, 11, 1))
    assert (paid.total, paid.waiting) == (0, 1000)


@pytest.mark.parametrize("decider_name", ["shusil", "hijam", "rabbi"])
def test_only_the_member_confirms_their_money_first(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decider_name: str,
) -> None:
    """
    GIVEN Hijam recorded ৳1,000 of Maruf's money that Shusil got
    WHEN  before Maruf, Shusil (who got it), Hijam (who recorded it) or
          Rabbi (the owner) confirms it
    THEN  it is refused with 403, naming Maruf, and it still waits for him
    """
    shusil, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)
    deciders = {"shusil": shusil, "hijam": flat.hijam, "rabbi": flat.rabbi}

    with pytest.raises(HTTPException) as refused:
        confirm(session, deciders[decider_name], entry_id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only Maruf, whose money it is, confirms this first.",
    )
    assert [each.id for each in service.waiting_for(session, flat.maruf)] == [entry_id]


@pytest.mark.parametrize("decider_name", ["maruf", "rabbi"])
def test_after_the_member_only_the_holder_confirms(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decider_name: str,
) -> None:
    """
    GIVEN Hijam recorded ৳1,000 of Maruf's money that Shusil got, and Maruf
          confirmed it
    WHEN  Maruf confirms it again, or Rabbi (the owner) does
    THEN  it is refused with 403, naming Shusil, and it still waits
    """
    _, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)
    confirm(session, flat.maruf, entry_id, clock())
    decider = {"maruf": flat.maruf, "rabbi": flat.rabbi}[decider_name]

    with pytest.raises(HTTPException) as refused:
        confirm(session, decider, entry_id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only Shusil, who got the money, confirms this.",
    )
    assert session.get_one(Entry, entry_id).status == EntryStatus.WAITING


@pytest.mark.parametrize("who", ["maruf", "shusil"])
def test_the_member_or_the_holder_rejects_it_on_their_turn(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, who: str
) -> None:
    """
    GIVEN Hijam recorded ৳1,000 of Maruf's money that Shusil got
    WHEN  Maruf rejects it as "Amount doesn't match"; or he confirms it and
          Shusil rejects it so
    THEN  it is rejected with that reason, and waits for nobody
    """
    shusil, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)
    if who == "shusil":
        confirm(session, flat.maruf, entry_id, clock())
    decider = {"maruf": flat.maruf, "shusil": shusil}[who]
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)

    rejected = service.reject_entry(session, decider, entry_id, reason, clock())

    assert (rejected.status, rejected.reject_reason, rejected.waiting_for) == (
        EntryStatus.REJECTED,
        RejectReason.AMOUNT_MISMATCH,
        None,
    )


@pytest.mark.parametrize("member_confirmed", [False, True])
def test_the_sender_withdraws_it_until_the_holder_confirms(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    member_confirmed: bool,
) -> None:
    """
    GIVEN Hijam recorded ৳1,000 of Maruf's money that Shusil got; Maruf has
          confirmed it, or not
    WHEN  Hijam withdraws it
    THEN  it is withdrawn, and Shusil never holds it
    """
    shusil, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)
    if member_confirmed:
        confirm(session, flat.maruf, entry_id, clock())

    withdrawn = service.withdraw_entry(session, flat.hijam, entry_id, clock())

    assert withdrawn.status == EntryStatus.WITHDRAWN
    assert service.held_cash(session, funds.grocery.id, shusil.id) == 0


@pytest.mark.parametrize("member_confirmed", [False, True])
def test_money_i_am_asked_to_confirm_is_not_on_my_updates(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    member_confirmed: bool,
) -> None:
    """
    GIVEN Hijam recorded ৳1,000 of Maruf's money that Shusil got; Maruf has
          confirmed it, or not
    WHEN  Maruf's updates are read
    THEN  there are none: he is asked about it instead
    """
    _, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)
    if member_confirmed:
        confirm(session, flat.maruf, entry_id, clock())

    updates = service.entry_updates(session, flat.maruf, clock())

    assert updates == []


def test_a_member_who_is_also_the_holder_confirms_once(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund; Hijam recorded ৳2,000 of Maruf's
          money that Maruf himself got
    WHEN  Maruf confirms it
    THEN  it is confirmed at once, and he holds ৳2,000
    """
    keeps(session, funds.grocery.id, flat.maruf)
    data = money_in(
        a_receipt(session, flat.hijam), funds, flat.maruf, member_id=flat.maruf.id
    )
    service.record_fund_in(session, flat.hijam, data, clock())

    confirmed = confirm(session, flat.maruf, data.id, clock())

    assert confirmed.status == EntryStatus.CONFIRMED
    assert service.held_cash(session, funds.grocery.id, flat.maruf.id) == 2000


def test_both_confirmations_are_in_the_history(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Hijam recorded ৳1,000 of Maruf's money that Shusil got
    WHEN  Maruf confirms it, then Shusil does
    THEN  its history is, latest first: confirmed by Shusil, confirmed by
          Maruf, created by Hijam
    """
    shusil, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)

    confirm(session, flat.maruf, entry_id, clock())
    confirmed = confirm(session, shusil, entry_id, clock())

    assert [(row.action, row.by) for row in confirmed.history or []] == [
        (HistoryAction.CONFIRMED, "Shusil"),
        (HistoryAction.CONFIRMED, "Maruf"),
        (HistoryAction.CREATED, "Hijam Shusil"),
    ]


@pytest.mark.parametrize(
    ("case", "who", "holds"),
    [
        ("money given to them", "maruf", 500),
        ("money given to them", "shusil", 2000),
        ("their money put in", "maruf", 1000),
        ("their money put in, confirmed by them", "maruf", 0),
    ],
)
def test_still_holds_counts_money_waiting_for_the_member_to_confirm(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    who: str,
    holds: int,
) -> None:
    """
    GIVEN Shusil holds ৳2,000 and gave Maruf ৳500 of it, waiting for him; or
          Hijam recorded ৳1,000 of Maruf's money that Shusil got, waiting
          for him, or confirmed by him
    WHEN  what Maruf, or Shusil, still holds is read
    THEN  Maruf's counts what waits for him, until he confirms it; Shusil's
          counts the ৳500 locked in her give
    """
    if case == "money given to them":
        shusil, _ = shusil_gives_maruf_500(session, flat, funds, clock)
    else:
        shusil, entry_id = hijam_records_marufs_1000(session, flat, funds, clock)
        if case == "their money put in, confirmed by them":
            confirm(session, flat.maruf, entry_id, clock())
    member = {"maruf": flat.maruf, "shusil": shusil}[who]

    assert service.still_holds(session, member) == holds


def test_an_entry_says_the_role_its_recorder_has_now(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf recorded groceries as a member, then became a manager
    WHEN  the entry is read
    THEN  it says a manager added it
    """
    entry_id = maruf_waiting(session, flat, clock)
    flat.maruf.role = Role.MANAGER
    session.flush()

    entry = service.read_entry(session, flat.rabbi, entry_id)

    assert (entry.created_by, entry.created_by_role) == ("Maruf", Role.MANAGER)


@pytest.mark.parametrize(
    "items",
    [[("Rice", 4500), ("Oil", 500)], [("Rice", 300), ("Ghee", 200)]],
    ids=["the amount", "only an item's name"],
)
def test_groceries_edited_since_they_were_seen_are_not_confirmed(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    items: list[tuple[str, int]],
) -> None:
    """
    GIVEN Rabbi (owner) saw Maruf's Rice ৳300 and Oil ৳200, and Maruf then
          edited the prices, or only an item's name
    WHEN  Rabbi confirms the version he saw
    THEN  it is refused with 409, and they still wait
    """
    receipt = a_receipt(session, flat.maruf)
    lines = [
        LineIn(name="Rice", price=Decimal(300)),
        LineIn(name="Oil", price=Decimal(200)),
    ]
    bought = groceries(receipt, amount=None, items=None, lines=lines)
    saved, _ = service.record_groceries(session, flat.maruf, bought, clock())
    seen = ConfirmEntryIn(updated_at=saved.updated_at)
    now_lines = [LineIn(name=name, price=Decimal(price)) for name, price in items]
    edit = edited(receipt.id, amount=None, items=None, lines=now_lines)
    service.edit_groceries(session, flat.maruf, saved.id, edit, clock())

    with pytest.raises(HTTPException) as refused:
        service.confirm_entry(session, flat.rabbi, saved.id, seen, clock())

    assert refused.value.status_code == 409
    assert session.get_one(Entry, saved.id).status == EntryStatus.WAITING


# Bills and Bills to pay (Phase 5, group 3).


def bill_in(category: BillCategory, **changes: Any) -> BillIn:
    """Cook's ৳2,500 for November, due 30 Nov, "November salary", with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "bill_category_id": category.id,
        "month": date(2026, 11, 1),
        "amount": Decimal("2500.00"),
        "due_on": date(2026, 11, 30),
        "note": "November salary",
    }
    return BillIn(**(fields | changes))


def test_the_owner_adds_a_bill_not_paid_yet_and_its_history_keeps_it(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Our Flat pays a cook (Postpaid)
    WHEN  Rabbi (owner) adds the cook's ৳2,500 for November, due 30 Nov,
          not paid yet
    THEN  the bill is Not paid with ৳2,500 left and nothing paid or
          waiting, and its history has Rabbi adding it
    """
    cook = a_category(session, flat.home_id)

    bill, saved_now = service.add_bill(session, flat.rabbi, bill_in(cook), clock())

    assert saved_now
    assert (bill.status, bill.paid, bill.waiting, bill.left) == (
        BillStatus.NOT_PAID,
        Decimal(0),
        Decimal(0),
        Decimal("2500.00"),
    )
    assert (bill.bill_category.name, bill.note, bill.created_by) == (
        "Cook",
        "November salary",
        "Rabbi Hasan",
    )
    [change] = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.BILL, ChangeLog.entity_id == bill.id
        )
    ).all()
    assert (change.action, change.changed_by) == (ChangeAction.CREATE, flat.rabbi.id)


@pytest.mark.parametrize(
    ("archived", "month", "message"),
    [
        (True, date(2026, 11, 1), "Cook was removed; choose a current bill."),
        (False, date(2026, 10, 1), "A bill can be added from November 2026."),
        (False, date(2027, 1, 1), "A bill can be added up to December 2026."),
    ],
)
def test_a_bill_for_an_archived_category_or_a_month_out_of_range_is_refused(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    archived: bool,
    month: date,
    message: str,
) -> None:
    """
    GIVEN Our Flat's first month is November 2026, today is 21 Nov
    WHEN  Rabbi adds a bill of a removed category, for October, or for
          January (after next month)
    THEN  it is refused (400) with what to change, and nothing is saved
    """
    cook = a_category(session, flat.home_id, archived_at=clock() if archived else None)

    with pytest.raises(HTTPException) as refused:
        service.add_bill(session, flat.rabbi, bill_in(cook, month=month), clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)


def bill_paid(
    receipt: Attachment, category: BillCategory, **changes: Any
) -> BillPaymentIn:
    """৳1,050 of ``category`` paid today from the payer's pocket, "November
    top-up", with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "occurred_on": TODAY,
        "amount": Decimal("1050.00"),
        "bill_category_id": category.id,
        "note": "November top-up",
        "receipt_id": receipt.id,
        "paid_from": PaidFrom.POCKET,
    }
    return BillPaymentIn(**(fields | changes))


def an_internet_bill(session: Session, flat: Flat) -> BillCategory:
    """Our Flat's Internet bill (Prepaid), paid to Link3."""
    link3 = a_contact(session, flat.home_id, "Link3", HomeContactKind.INTERNET)
    return a_category(
        session,
        flat.home_id,
        "Internet",
        BillClass.PREPAID,
        paid_to_contact_id=link3.id,
    )


def test_a_bill_a_member_paid_from_their_pocket_is_saved_confirmed_and_credited(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Our Flat's Internet bill is paid to Link3
    WHEN  Rabbi (owner) records the ৳1,050 internet top-up Maruf paid today
          from his pocket, naming no Paid to
    THEN  it is saved confirmed: an Internet bill paid, by Maruf, credited
          to him in full, paid to Link3
    """
    internet = an_internet_bill(session, flat)

    entry, saved_now = service.record_bill_payment(
        session,
        flat.rabbi,
        bill_paid(a_receipt(session, flat.rabbi), internet, member_id=flat.maruf.id),
        clock(),
    )

    assert saved_now
    assert (entry.kind, entry.status, entry.member.name) == (
        EntryKind.BILL,
        EntryStatus.CONFIRMED,
        "Maruf",
    )
    assert (entry.pocket_part, entry.shared_part) == (Decimal("1050.00"), Decimal(0))
    assert entry.bill_category is not None and entry.paid_to is not None
    assert (entry.bill_category.name, entry.paid_to.name) == ("Internet", "Link3")


def holds_home_fund(
    session: Session,
    funds: Funds,
    holder: Membership,
    amount: str,
    clock: MovableClock,
) -> None:
    """``holder`` paid ``amount`` of rent in cash to themselves: home fund cash held."""
    service.record_fund_in(
        session,
        holder,
        rent(
            a_receipt(session, holder),
            funds,
            holder,
            amount=Decimal(amount),
            method="cash",
            transaction_ref=None,
        ),
        clock(),
    )


def test_a_bill_paid_from_home_fund_cash_and_pocket_takes_the_shared_part(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Hijam (manager) holds ৳1,000 of the home fund
    WHEN  he records the ৳1,050 internet top-up he paid today: ৳600 from the
          home fund cash he holds, the rest from his pocket
    THEN  it is saved confirmed with ৳450 credited to him, and he holds
          ৳400 of the home fund
    """
    holds_home_fund(session, funds, flat.hijam, "1000", clock)

    entry, _ = service.record_bill_payment(
        session,
        flat.hijam,
        bill_paid(
            a_receipt(session, flat.hijam),
            an_internet_bill(session, flat),
            paid_from=PaidFrom.HELD,
            fund_id=funds.home.id,
            with_pocket=True,
            shared_part=Decimal(600),
        ),
        clock(),
    )

    assert (entry.status, entry.pocket_part, entry.shared_part) == (
        EntryStatus.CONFIRMED,
        Decimal("450.00"),
        Decimal("600.00"),
    )
    assert (kind_of(entry.fund), entry.shared_from) == (FundKind.HOME, SharedFrom.HELD)
    assert service.held_cash(session, funds.home.id, flat.hijam.id) == Decimal("400.00")


def test_a_bill_paid_keeps_the_paid_to_sent_and_refuses_a_contact_who_left(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Our Flat's Internet bill is paid to Link3; Amber IT is a current
          contact and Dot Net left on 10 Nov
    WHEN  Rabbi records the internet top-up he paid to Amber IT, then
          another paid to Dot Net
    THEN  the first is paid to Amber IT; the second is refused (400):
          Dot Net has left
    """
    internet = an_internet_bill(session, flat)
    amber = a_contact(session, flat.home_id, "Amber IT", HomeContactKind.INTERNET)
    dot_net = a_contact(
        session,
        flat.home_id,
        "Dot Net",
        HomeContactKind.INTERNET,
        ended_on=date(2026, 11, 10),
    )

    entry, _ = service.record_bill_payment(
        session,
        flat.rabbi,
        bill_paid(
            a_receipt(session, flat.rabbi), internet, paid_to_contact_id=amber.id
        ),
        clock(),
    )
    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(
            session,
            flat.rabbi,
            bill_paid(
                a_receipt(session, flat.rabbi), internet, paid_to_contact_id=dot_net.id
            ),
            clock(),
        )

    assert entry.paid_to is not None and entry.paid_to.name == "Amber IT"
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Dot Net has left; choose a current contact.",
    )


def test_the_same_bill_payment_id_with_another_amount_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi recorded the ৳1,050 internet top-up he paid
    WHEN  the same save comes again, then the same id with ৳1,100
    THEN  the first answers the saved entry, not saved again; the second is
          refused (409)
    """
    paid = bill_paid(a_receipt(session, flat.rabbi), an_internet_bill(session, flat))
    first, _ = service.record_bill_payment(session, flat.rabbi, paid, clock())

    again, saved_now = service.record_bill_payment(session, flat.rabbi, paid, clock())
    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(
            session,
            flat.rabbi,
            paid.model_copy(update={"amount": Decimal(1100)}),
            clock(),
        )

    assert (again.id, saved_now) == (first.id, False)
    assert refused.value.status_code == 409


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("not a holder", "Maruf doesn't hold the home fund."),
        ("left", "Maruf isn't a current member."),
        ("tomorrow", "A bill paid can't be dated after today."),
        ("used receipt", "That receipt is already on another entry."),
    ],
)
def test_a_bill_payment_keeps_the_rules_of_an_entry(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Maruf (member) doesn't hold the home fund
    WHEN  Rabbi records a bill Maruf paid from the home fund, or one Maruf
          paid after he left, or dated tomorrow, or with a receipt already
          on other groceries
    THEN  it is refused (400) with what is wrong
    """
    receipt = a_receipt(session, flat.rabbi)
    changes: dict[str, Any] = {"member_id": flat.maruf.id}
    if case == "not a holder":
        changes |= {"paid_from": PaidFrom.HELD, "fund_id": funds.home.id}
    if case == "left":
        flat.maruf.status = MembershipStatus.INACTIVE
        session.add(flat.maruf)
        session.flush()
    if case == "tomorrow":
        changes["occurred_on"] = TODAY + timedelta(days=1)
    if case == "used receipt":
        service.record_groceries(session, flat.rabbi, groceries(receipt), clock())

    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(
            session,
            flat.rabbi,
            bill_paid(receipt, an_internet_bill(session, flat), **changes),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)


def cooks_bill(session: Session, flat: Flat, clock: MovableClock) -> uuid.UUID:
    """Rabbi added the cook's ৳2,500 for November, due 30 Nov, paid to Rahima
    Begum (01911-223344)."""
    rahima = a_contact(session, flat.home_id, phone="+8801911223344")
    cook = a_category(session, flat.home_id, paid_to_contact_id=rahima.id)
    bill, _ = service.add_bill(session, flat.rabbi, bill_in(cook), clock())
    return bill.id


def toward(
    session: Session, payer: Membership, bill_id: uuid.UUID, amount: str
) -> BillPaymentIn:
    """``amount`` paid today toward a bill from the home fund cash ``payer`` holds."""
    return BillPaymentIn(
        id=uuid.uuid7(),
        occurred_on=TODAY,
        amount=Decimal(amount),
        bill_id=bill_id,
        receipt_id=a_receipt(session, payer).id,
        paid_from=PaidFrom.HELD,
        fund_id=service.fund_by_kind(session, payer.home_id, FundKind.HOME).id,
    )


def from_pocket(
    session: Session, payer: Membership, bill_id: uuid.UUID, amount: str
) -> BillPaymentIn:
    """``amount`` paid today toward a bill from the pocket of ``payer``."""
    return BillPaymentIn(
        id=uuid.uuid7(),
        occurred_on=TODAY,
        amount=Decimal(amount),
        bill_id=bill_id,
        receipt_id=a_receipt(session, payer).id,
        paid_from=PaidFrom.POCKET,
    )


def test_the_owner_marks_a_bill_paid_from_held_cash_saved_confirmed(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳3,000 of the home fund and added the cook's
          ৳2,500 for November, paid to Rahima Begum
    WHEN  he pays ৳1,000 of it from that cash, then the ৳1,500 left
    THEN  each is saved confirmed and paid to Rahima Begum; after the first
          the bill is Part paid with ৳1,500 left, after the second Paid
          with nothing left, and Rabbi holds ৳500
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)

    first, _ = service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1000"), clock()
    )
    part = service.bill_out(session, session.get_one(Bill, bill_id), flat.rabbi)
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1500"), clock()
    )
    paid = service.bill_out(session, session.get_one(Bill, bill_id), flat.rabbi)

    assert first.status == EntryStatus.CONFIRMED
    assert first.bill is not None and first.bill.id == bill_id
    assert first.paid_to is not None and first.paid_to.name == "Rahima Begum"
    assert (part.status, part.left) == (BillStatus.PART_PAID, Decimal("1500.00"))
    assert (paid.status, paid.left) == (BillStatus.PAID, Decimal("0.00"))
    assert service.held_cash(session, funds.home.id, flat.rabbi.id) == Decimal("500.00")


def shusil_keeps_the_home_fund(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> Membership:
    """Shusil (member) keeps the home fund and holds ৳2,000 of it."""
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.home.id, shusil)
    holds_home_fund(session, funds, shusil, "2000", clock)
    return shusil


def test_a_fund_keepers_bill_payment_waits_for_staff_with_its_cash_held(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the home fund and holds ৳2,000 of it; Rabbi added
          the cook's ৳2,500 for November
    WHEN  Shusil pays ৳1,000 of it from that cash, and Rabbi (owner)
          rejects it
    THEN  it waits for the owner or a manager, not Shusil, with ৳1,000 of
          the bill waiting and Shusil holding ৳1,000; once rejected he
          holds ৳2,000 again
    """
    shusil = shusil_keeps_the_home_fund(session, flat, funds, clock)
    bill_id = cooks_bill(session, flat, clock)

    entry, _ = service.record_bill_payment(
        session, shusil, toward(session, shusil, bill_id, "1000"), clock()
    )
    waiting = service.bill_out(session, session.get_one(Bill, bill_id), flat.rabbi)
    held_while_waiting = service.held_cash(session, funds.home.id, shusil.id)
    service.reject_entry(
        session,
        flat.rabbi,
        entry.id,
        RejectIn(reason=RejectReason.RECEIPT_UNCLEAR),
        clock(),
    )

    assert (entry.status, entry.waiting_for, entry.can_confirm) == (
        EntryStatus.WAITING,
        None,
        False,
    )
    assert (
        service.entry_out(session, session.get_one(Entry, entry.id), flat.hijam).status
        == EntryStatus.REJECTED
    )
    assert (waiting.waiting, held_while_waiting) == (
        Decimal("1000.00"),
        Decimal("1000.00"),
    )
    assert service.held_cash(session, funds.home.id, shusil.id) == Decimal("2000.00")


@pytest.mark.parametrize(
    ("case", "amount", "message"),
    [
        ("more than left", "2600", "Can't pay more than is left of this bill."),
        ("more than held", "2000", "Can't save: not enough money."),
        ("removed", "500", "This bill was removed."),
    ],
)
def test_paying_more_than_is_left_of_the_bill_or_than_is_held_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    amount: str,
    message: str,
) -> None:
    """
    GIVEN Rabbi holds ৳3,000 of the home fund (৳1,500 for the case of more
          than held); the cook's ৳2,500 for November is added
    WHEN  he pays more than the bill, more than he holds, or toward the bill
          once it was removed
    THEN  it is refused (400) with why, and nothing is paid
    """
    holds_home_fund(
        session,
        funds,
        flat.rabbi,
        "1500" if case == "more than held" else "3000",
        clock,
    )
    bill_id = cooks_bill(session, flat, clock)
    if case == "removed":
        bill = session.get_one(Bill, bill_id)
        bill.removed_at = clock()
        session.add(bill)
        session.flush()

    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(
            session, flat.rabbi, toward(session, flat.rabbi, bill_id, amount), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)


def test_a_bill_paid_from_held_cash_counts_in_what_the_home_fund_spent(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳3,000 of the home fund
    WHEN  he pays ৳1,000 of the cook's bill from it
    THEN  the home fund spent ৳1,000 in November
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    service.record_bill_payment(
        session,
        flat.rabbi,
        toward(session, flat.rabbi, cooks_bill(session, flat, clock), "1000"),
        clock(),
    )

    [_, home_fund] = totals_in(session, flat.rabbi, date(2026, 11, 1), clock())

    assert home_fund.spent == 1000


def test_the_owner_changes_a_bills_amount_due_date_and_note_and_the_history_keeps_both(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi added the cook's ৳2,500 for November, due 30 Nov, "November
          salary"
    WHEN  Hijam (manager) changes it to ৳2,800, due 5 Dec, "November salary
          and Eid bonus", because of the bonus
    THEN  the bill has the new values, and its history keeps the old and
          new ones with why
    """
    bill_id = cooks_bill(session, flat, clock)

    bill = service.edit_bill(
        session,
        flat.hijam,
        bill_id,
        BillEditIn(
            amount=Decimal(2800),
            due_on=date(2026, 12, 5),
            note="November salary and Eid bonus",
            reason="Eid bonus",
        ),
        clock(),
    )

    assert (bill.amount, bill.due_on, bill.note, bill.left) == (
        Decimal("2800.00"),
        date(2026, 12, 5),
        "November salary and Eid bonus",
        Decimal("2800.00"),
    )
    change = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == bill_id, ChangeLog.action == ChangeAction.UPDATE
        )
    ).one()
    assert (change.changed_by, change.reason) == (flat.hijam.id, "Eid bonus")
    assert (change.old_values, change.new_values) == (
        {"amount": "2500.00", "due_on": "2026-11-30", "note": "November salary"},
        {
            "amount": "2800.00",
            "due_on": "2026-12-05",
            "note": "November salary and Eid bonus",
        },
    )


def test_a_bill_cant_go_below_what_is_paid_or_waiting_on_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN the cook's ৳2,500: Rabbi paid ৳1,000 of it, and Shusil's ৳500
          from the home fund waits
    WHEN  Rabbi lowers it to ৳1,400
    THEN  it is refused (400): ৳1,500 is paid or waiting; the bill stays
          ৳2,500
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    shusil = shusil_keeps_the_home_fund(session, flat, funds, clock)
    bill_id = cooks_bill(session, flat, clock)
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1000"), clock()
    )
    service.record_bill_payment(
        session, shusil, toward(session, shusil, bill_id, "500"), clock()
    )

    with pytest.raises(HTTPException) as refused:
        service.edit_bill(
            session, flat.rabbi, bill_id, BillEditIn(amount=Decimal(1400)), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "This bill can't be less than the ৳1,500 paid or waiting on it.",
    )
    session.rollback()
    assert session.get_one(Bill, bill_id).amount == Decimal("2500.00")


def test_a_bill_is_removed_only_while_nothing_is_paid_or_waiting_on_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN the cook's ৳2,500, with Shusil's ৳500 from the home fund waiting
    WHEN  Rabbi removes it; then, once he rejected Shusil's payment, removes
          it again "Added twice", and once more
    THEN  the first is refused (400); the second removes it and its history
          keeps why; the third is refused (409): already removed
    """
    shusil = shusil_keeps_the_home_fund(session, flat, funds, clock)
    bill_id = cooks_bill(session, flat, clock)
    waiting, _ = service.record_bill_payment(
        session, shusil, toward(session, shusil, bill_id, "500"), clock()
    )

    with pytest.raises(HTTPException) as with_payment:
        service.remove_bill(session, flat.rabbi, bill_id, BillRemoveIn(), clock())
    session.rollback()
    service.reject_entry(
        session,
        flat.rabbi,
        waiting.id,
        RejectIn(reason=RejectReason.RECEIPT_UNCLEAR),
        clock(),
    )
    removed = service.remove_bill(
        session, flat.rabbi, bill_id, BillRemoveIn(reason="Added twice"), clock()
    )
    with pytest.raises(HTTPException) as again:
        service.remove_bill(session, flat.rabbi, bill_id, BillRemoveIn(), clock())

    assert with_payment.value.status_code == 400
    assert (removed.removed_at, removed.can_edit) == (clock(), False)
    change = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == bill_id, ChangeLog.action == ChangeAction.DELETE
        )
    ).one()
    assert (change.changed_by, change.reason) == (flat.rabbi.id, "Added twice")
    assert again.value.status_code == 409


def test_two_payments_of_one_bill_at_once_cannot_pay_more_than_is_left(
    engine: Engine,
) -> None:
    """
    GIVEN the owner and a manager of a home each hold ৳2,000 of its home
          fund, and its cook's ৳2,500 bill is added, all committed
    WHEN  each pays ৳1,500 of the bill at the same moment, on two
          connections
    THEN  one is saved and the other is refused "Can't pay more than is
          left of this bill."; ৳1,000 is left
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0005", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000005", Role.OWNER)
        manager = new_member(setup, home.id, "Manager", "+8801500000006", Role.MANAGER)
        service.add_starting_funds(setup, home)
        setup.flush()
        fund = service.fund_by_kind(setup, home.id, FundKind.HOME)
        for holder in (owner, manager):
            service.record_fund_in(
                setup,
                holder,
                FundInIn(
                    id=uuid.uuid7(),
                    fund_id=fund.id,
                    occurred_on=now.date(),
                    amount=Decimal(2000),
                    receipt_id=a_receipt(setup, holder).id,
                    paid_for=PaidFor.RENT,
                    method=PaymentMethod.CASH,
                ),
                now,
            )
        cook = a_category(setup, home.id)
        bill, _ = service.add_bill(
            setup,
            owner,
            BillIn(
                id=uuid.uuid7(),
                bill_category_id=cook.id,
                month=date(2026, 11, 1),
                amount=Decimal(2500),
            ),
            now,
        )
        receipts = {each.id: a_receipt(setup, each).id for each in (owner, manager)}
        setup.commit()
        home_id, bill_id, fund_id = home.id, bill.id, fund.id
    start = threading.Barrier(2)
    outcomes: list[str] = []

    def pay(payer_id: uuid.UUID) -> None:
        with Session(engine) as own:
            payer = own.get_one(Membership, payer_id)
            start.wait()
            try:
                service.record_bill_payment(
                    own,
                    payer,
                    BillPaymentIn(
                        id=uuid.uuid7(),
                        occurred_on=now.date(),
                        amount=Decimal(1500),
                        bill_id=bill_id,
                        receipt_id=receipts[payer_id],
                        paid_from=PaidFrom.HELD,
                        fund_id=fund_id,
                    ),
                    now,
                )
                outcomes.append("saved")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    try:
        threads = [threading.Thread(target=pay, args=(each,)) for each in receipts]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == [
            "Can't pay more than is left of this bill.",
            "saved",
        ]
        with Session(engine) as check:
            viewer = check.get_one(Membership, next(iter(receipts)))
            left = service.bill_out(check, check.get_one(Bill, bill_id), viewer).left
            assert left == Decimal("1000.00")
    finally:
        with engine.begin() as cleanup:
            for table in (
                "change_log",
                "entry",
                "bill",
                "bill_category",
                "attachment",
                "fund",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(
                text(
                    "DELETE FROM person"
                    " WHERE phone IN ('+8801500000005', '+8801500000006')"
                )
            )
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


def test_a_months_bills_show_what_is_paid_waiting_and_left(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN in November: the cook's ৳2,500 with Rabbi's ৳1,000 paid and
          Shusil's ৳500 waiting; Gas ৳600 paid in full; the service charge
          ৳581 untouched; a bill removed; and the cook's December bill
    WHEN  each bill's page and November's Bills to pay are read
    THEN  the cook's is Part paid with ৳1,000 left, Gas Paid and the service
          charge Not paid; the cook's and the service charge are to pay, in
          the order added
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    shusil = shusil_keeps_the_home_fund(session, flat, funds, clock)
    cook = cooks_bill(session, flat, clock)
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, cook, "1000"), clock()
    )
    service.record_bill_payment(
        session, shusil, toward(session, shusil, cook, "500"), clock()
    )
    gas_category = a_category(session, flat.home_id, "Gas", BillClass.PREPAID)
    gas, _ = service.add_bill(
        session, flat.rabbi, bill_in(gas_category, amount=Decimal(600)), clock()
    )
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, gas.id, "600"), clock()
    )
    service_charge = a_category(session, flat.home_id, "Service charge")
    charge, _ = service.add_bill(
        session, flat.rabbi, bill_in(service_charge, amount=Decimal(581)), clock()
    )
    mistake, _ = service.add_bill(session, flat.rabbi, bill_in(gas_category), clock())
    service.remove_bill(session, flat.rabbi, mistake.id, BillRemoveIn(), clock())
    cook_category = session.get_one(Bill, cook).bill_category_id
    service.add_bill(
        session,
        flat.rabbi,
        bill_in(session.get_one(BillCategory, cook_category), month=date(2026, 12, 1)),
        clock(),
    )

    pages = [
        service.read_bill(session, flat.maruf, bill_id)
        for bill_id in (cook, gas.id, charge.id)
    ]
    to_pay = service.bills_to_pay(session, flat.maruf, NOVEMBER, clock())

    assert [
        (bill.bill_category.name, bill.paid, bill.waiting, bill.left, bill.status)
        for bill in pages
    ] == [
        ("Cook", Decimal(1000), Decimal(500), Decimal(1000), BillStatus.PART_PAID),
        ("Gas", Decimal(600), Decimal(0), Decimal(0), BillStatus.PAID),
        ("Service charge", Decimal(0), Decimal(0), Decimal(581), BillStatus.NOT_PAID),
    ]
    assert [line.bill_id for line in to_pay.lines] == [cook, charge.id]


def test_bills_to_pay_lists_the_months_bills_with_something_left(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN in November: the cook's ৳2,500, due 30 Nov, paid to Rahima Begum
          (01911-223344), with ৳1,000 of it paid; Gas ৳600 paid in full
    WHEN  November's Bills to pay is read
    THEN  it lists the cook's bill alone: Postpaid, due 30 Nov, to Rahima
          Begum on 01911-223344, ৳1,500 left, entered not estimated
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    cook = cooks_bill(session, flat, clock)
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, cook, "1000"), clock()
    )
    gas_category = a_category(session, flat.home_id, "Gas", BillClass.PREPAID)
    gas, _ = service.add_bill(
        session, flat.rabbi, bill_in(gas_category, amount=Decimal(600)), clock()
    )
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, gas.id, "600"), clock()
    )

    to_pay = service.bills_to_pay(session, flat.maruf, date(2026, 11, 1), clock())

    [line] = to_pay.lines
    assert (line.bill_id, line.bill_category.bill_class, line.due_on) == (
        cook,
        BillClass.POSTPAID,
        date(2026, 11, 30),
    )
    assert line.paid_to is not None
    assert (line.paid_to.name, line.paid_to.phone) == ("Rahima Begum", "01911-223344")
    assert (line.amount, line.estimated) == (Decimal("1500.00"), False)


def test_bills_to_pay_lists_earlier_months_unpaid_bills_by_month(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN November's cook ৳2,500 with ৳1,000 paid, and November's Gas ৳600
          paid in full; today is 5 Dec and December has a cook's bill too
    WHEN  December's Bills to pay is read
    THEN  December's cook bill is in its lines, and "From November" lists
          November's cook bill with ৳1,500 left, not Gas
    """
    holds_home_fund(session, funds, flat.rabbi, "4000", clock)
    cook = cooks_bill(session, flat, clock)
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, cook, "1000"), clock()
    )
    gas_category = a_category(session, flat.home_id, "Gas", BillClass.PREPAID)
    gas, _ = service.add_bill(
        session, flat.rabbi, bill_in(gas_category, amount=Decimal(600)), clock()
    )
    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, gas.id, "600"), clock()
    )
    cook_category = session.get_one(
        BillCategory, session.get_one(Bill, cook).bill_category_id
    )
    december, _ = service.add_bill(
        session,
        flat.rabbi,
        bill_in(cook_category, month=date(2026, 12, 1), note="December salary"),
        clock(),
    )
    clock.now = datetime(2026, 12, 5, 4, 0, tzinfo=UTC)

    to_pay = service.bills_to_pay(session, flat.maruf, date(2026, 12, 1), clock())

    assert [line.bill_id for line in to_pay.lines] == [december.id]
    [november] = to_pay.earlier
    assert november.month == date(2026, 11, 1)
    assert [(line.bill_id, line.amount) for line in november.lines] == [
        (cook, Decimal("1500.00"))
    ]


@pytest.mark.parametrize(
    ("happened", "left"),
    [
        ("part paid", [Decimal("1500.00")]),
        ("paid in full, waiting", []),
        ("that payment rejected", [Decimal("2500.00")]),
        ("removed", []),
    ],
)
def test_an_earlier_bill_is_listed_while_something_is_left(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    happened: str,
    left: list[Decimal],
) -> None:
    """
    GIVEN November's cook ৳2,500: ৳1,000 of it is paid; or Maruf reported all
          of it paid, which waits, or was rejected; or it was removed
    WHEN  December's Bills to pay is read
    THEN  the bill is listed from November with ৳1,500 or ৳2,500 left, and
          isn't once nothing is left of it or it is removed
    """
    cook = cooks_bill(session, flat, clock)
    if happened == "part paid":
        part = from_pocket(session, flat.rabbi, cook, "1000")
        service.record_bill_payment(session, flat.rabbi, part, clock())
    elif happened == "removed":
        why = BillRemoveIn(reason="Entered twice")
        service.remove_bill(session, flat.rabbi, cook, why, clock())
    else:
        full = from_pocket(session, flat.maruf, cook, "2500")
        service.record_bill_payment(session, flat.maruf, full, clock())
        if happened == "that payment rejected":
            reason = RejectIn(reason=RejectReason.OTHER)
            service.reject_entry(session, flat.rabbi, full.id, reason, clock())
    clock.now = datetime(2026, 12, 5, 4, 0, tzinfo=UTC)

    to_pay = service.bills_to_pay(session, flat.maruf, date(2026, 12, 1), clock())

    assert [line.amount for each in to_pay.earlier for line in each.lines] == left


@pytest.mark.parametrize("read_name", ["the cards", "To pay"])
@pytest.mark.parametrize("bills", ["paid", "not paid", "estimated"])
def test_what_is_still_to_pay_takes_the_same_queries_however_many_bills(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    read_name: str,
    bills: str,
) -> None:
    """
    GIVEN one bill, paid to someone with a phone: November's, paid or not, or
          one estimated every month; today is 5 Dec
    WHEN  there are 4 more like it, each paid to someone else, and Expenses'
          cards or To pay are read again
    THEN  reading them takes as many queries as before
    """
    december = date(2026, 12, 1)
    reads: dict[str, Callable[..., object]] = {
        "the cards": service.month_summary,
        "To pay": service.bills_to_pay,
    }

    def read() -> object:
        return reads[read_name](session, flat.maruf, december, clock())

    def add(number: int) -> None:
        payee = a_contact(
            session, flat.home_id, f"Payee {number}", phone=f"+880191122330{number}"
        )
        category = a_category(
            session,
            flat.home_id,
            f"Bill {number}",
            paid_to_contact_id=payee.id,
            default_estimate=Decimal(2500) if bills == "estimated" else None,
        )
        if bills == "estimated":
            return
        bill, _ = service.add_bill(session, flat.rabbi, bill_in(category), clock())
        if bills == "paid":
            full = from_pocket(session, flat.rabbi, bill.id, "2500")
            service.record_bill_payment(session, flat.rabbi, full, clock())

    clock.now = datetime(2026, 12, 5, 4, 0, tzinfo=UTC)
    add(0)
    before = queries_of(session, read)
    for number in range(1, 5):
        add(number)

    assert queries_of(session, read) == before


def test_bills_to_pay_totals_the_month_and_the_earlier_ones(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN November's cook ৳2,500, unpaid; today is 5 Dec, and December has
          Internet ৳1,050 and Household ৳300 owed
    WHEN  December's Bills to pay is read
    THEN  it is ৳3,850 in all, the earlier month included
    """
    cooks_bill(session, flat, clock)
    internet = an_internet_bill(session, flat)
    household = a_category(session, flat.home_id, "Household", BillClass.OTHER)
    for category, amount in ((internet, 1050), (household, 300)):
        service.add_bill(
            session,
            flat.rabbi,
            bill_in(category, month=date(2026, 12, 1), amount=Decimal(amount)),
            clock(),
        )
    clock.now = datetime(2026, 12, 5, 4, 0, tzinfo=UTC)

    to_pay = service.bills_to_pay(session, flat.maruf, date(2026, 12, 1), clock())

    assert to_pay.total == Decimal("3850.00")


@pytest.mark.parametrize("entered", ["nothing", "a bill", "a bill paid"])
def test_landlord_rent_shows_from_the_homes_rent_until_a_rent_bill_is_entered_or_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, entered: str
) -> None:
    """
    GIVEN Our Flat's rent is ৳15,645 a month, paid to the landlord, Mr
          Karim; November has nothing of Landlord rent, or its bill, or a
          bill paid on the spot
    WHEN  November's Bills to pay is read
    THEN  with nothing entered it shows Landlord rent at ৳15,645, Estimated,
          to Mr Karim; once a bill of it is entered or paid, no such line
    """
    landlord = a_contact(session, flat.home_id, "Mr Karim", HomeContactKind.LANDLORD)
    rent_bill = a_category(
        session,
        flat.home_id,
        "Landlord rent",
        BillClass.RENT,
        starting=StartingBill.LANDLORD_RENT,
        paid_to_contact_id=landlord.id,
    )
    session.add(
        HomeRent(
            home_id=flat.home_id, starts_on=date(2026, 11, 1), amount=Decimal(15645)
        )
    )
    session.flush()
    if entered == "a bill":
        service.add_bill(
            session, flat.rabbi, bill_in(rent_bill, amount=Decimal(15645)), clock()
        )
    if entered == "a bill paid":
        service.record_bill_payment(
            session,
            flat.rabbi,
            bill_paid(
                a_receipt(session, flat.rabbi),
                rent_bill,
                amount=Decimal(15645),
                note="November rent",
            ),
            clock(),
        )

    to_pay = service.bills_to_pay(session, flat.maruf, date(2026, 11, 1), clock())

    worked_out = [
        (line.bill_category.name, line.amount, line.paid_to and line.paid_to.name)
        for line in to_pay.lines
        if line.estimated
    ]
    expected = [("Landlord rent", Decimal(15645), "Mr Karim")]
    assert worked_out == (expected if entered == "nothing" else [])


@pytest.mark.parametrize("entered", ["nothing", "a bill", "a bill paid"])
def test_a_default_estimate_shows_until_a_bill_of_that_kind_is_entered_or_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, entered: str
) -> None:
    """
    GIVEN Internet with a default estimate of ৳1,050; Gas, archived, with
          ৳500; and Cook, "Actual only"; November has nothing of Internet,
          or its bill, or a bill of it paid on the spot
    WHEN  November's Bills to pay is read
    THEN  with nothing entered only Internet shows, at ৳1,050, Estimated;
          once a bill of it is entered or paid, no estimated line
    """
    internet = a_category(
        session,
        flat.home_id,
        "Internet",
        BillClass.PREPAID,
        default_estimate=Decimal(1050),
    )
    a_category(
        session,
        flat.home_id,
        "Gas",
        default_estimate=Decimal(500),
        archived_at=clock(),
    )
    a_category(session, flat.home_id, "Cook")
    if entered == "a bill":
        service.add_bill(
            session, flat.rabbi, bill_in(internet, amount=Decimal(1100)), clock()
        )
    if entered == "a bill paid":
        service.record_bill_payment(
            session,
            flat.rabbi,
            bill_paid(a_receipt(session, flat.rabbi), internet, amount=Decimal(1100)),
            clock(),
        )

    to_pay = service.bills_to_pay(session, flat.maruf, date(2026, 11, 1), clock())

    estimated = [
        (line.bill_category.name, line.amount)
        for line in to_pay.lines
        if line.estimated
    ]
    assert estimated == ([("Internet", Decimal(1050))] if entered == "nothing" else [])


@pytest.mark.parametrize(
    ("internet", "short_by"), [(None, None), (Decimal(1050), Decimal(550))]
)
def test_free_to_spend_is_every_holders_home_fund_cash_and_short_by_the_rest(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    internet: Decimal | None,
    short_by: Decimal | None,
) -> None:
    """
    GIVEN Rabbi holds ৳1,000 of the home fund and Shusil, its keeper,
          ৳2,000; November owes the cook's ৳2,500, and maybe ৳1,050 of
          internet too
    WHEN  November's Bills to pay is read
    THEN  free to spend is ৳3,000; with the cook alone the home is not
          short; with the internet too it is short by ৳550
    """
    holds_home_fund(session, funds, flat.rabbi, "1000", clock)
    shusil_keeps_the_home_fund(session, flat, funds, clock)
    cooks_bill(session, flat, clock)
    if internet:
        service.add_bill(
            session,
            flat.rabbi,
            bill_in(an_internet_bill(session, flat), amount=internet),
            clock(),
        )

    to_pay = service.bills_to_pay(session, flat.maruf, date(2026, 11, 1), clock())

    assert (to_pay.free_to_spend, to_pay.short_by) == (Decimal(3000), short_by)


def test_october_2026_rabbis_i_paid_matches_the_spreadsheet(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN the October 2026 sheet, replayed in Our Flat's first month: Rabbi
          (owner) bought ৳3,690 of groceries from his pocket, paid the
          ৳1,050 internet bill from his pocket and paid ৳6,670 of rent
          into the home fund
    WHEN  what Rabbi paid that month is added up
    THEN  it is ৳11,410.00: ৳4,740.00 from his pocket and ৳6,670.00 to the
          fund, as the sheet says
    """
    service.record_groceries(
        session,
        flat.rabbi,
        groceries(a_receipt(session, flat.rabbi), amount=Decimal(3690)),
        clock(),
    )
    service.record_bill_payment(
        session,
        flat.rabbi,
        bill_paid(a_receipt(session, flat.rabbi), an_internet_bill(session, flat)),
        clock(),
    )
    holds_home_fund(session, funds, flat.rabbi, "6670", clock)

    paid = service.paid_by(session, flat.rabbi, date(2026, 11, 1))

    assert (paid.total, paid.pocket, paid.fund) == (
        Decimal("11410.00"),
        Decimal("4740.00"),
        Decimal("6670.00"),
    )


def for_bill(
    funds: Funds, shopper: Membership, bill_id: uuid.UUID, amount: str = "1500"
) -> GiveIn:
    """``amount`` of the home fund given to ``shopper`` today to pay a bill."""
    return give(
        funds,
        shopper,
        fund_id=funds.home.id,
        bill_id=bill_id,
        amount=Decimal(amount),
    )


def test_a_home_fund_holder_gives_money_for_a_bill_which_waits_for_the_member(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳3,000 of the home fund and added the cook's
          ৳2,500 for November
    WHEN  he gives Maruf ৳1,500 for it, and Maruf confirms it
    THEN  it waited for Maruf, naming the cook's bill, with ৳1,500 locked in
          Rabbi's cash; once confirmed, Maruf has ৳1,500 of home fund money
          given and Rabbi holds ৳1,500
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)

    entry, _ = service.record_give(
        session, flat.rabbi, for_bill(funds, flat.maruf, bill_id), clock()
    )

    assert (entry.status, entry.waiting_for) == (
        EntryStatus.WAITING,
        MemberRef(id=flat.maruf.id, name="Maruf"),
    )
    assert entry.bill is not None
    assert (entry.bill.id, entry.bill.name, entry.bill.due_on) == (
        bill_id,
        "Cook",
        date(2026, 11, 30),
    )
    assert service.held_cash(session, funds.home.id, flat.rabbi.id) == 1500
    confirm(session, flat.maruf, entry.id, clock())
    assert service.given_cash(session, funds.home.id, flat.maruf.id) == 1500


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("removed", "This bill was removed."),
        ("paid", "Nothing is left to pay of this bill."),
        ("more than held", "You can't give more than the cash you hold."),
    ],
)
def test_a_give_that_cannot_pay_a_bill_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳5,000 of the home fund and added the cook's
          ৳2,500 for November
    WHEN  he gives Maruf ৳1,500 from the home fund for the cook's bill once
          it is removed, or paid in full; or ৳6,000 for it
    THEN  it is refused with 400 and that message, and nothing is given
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    bill_id = cooks_bill(session, flat, clock)
    data = for_bill(funds, flat.maruf, bill_id)
    if case == "removed":
        service.remove_bill(session, flat.rabbi, bill_id, BillRemoveIn(), clock())
    elif case == "paid":
        service.record_bill_payment(
            session, flat.rabbi, toward(session, flat.rabbi, bill_id, "2500"), clock()
        )
    else:
        data = data.model_copy(update={"amount": Decimal(6000)})
    gives = select(Entry).where(Entry.kind == EntryKind.GIVE)

    with pytest.raises(HTTPException) as refused:
        service.record_give(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.exec(gives).all() == []


def test_only_a_home_fund_holder_gives_money_for_a_bill(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil (member) keeps the grocery fund but not the home fund; Rabbi
          added the cook's ৳2,500 for November
    WHEN  she gives Maruf ৳1,500 from the home fund for the cook's bill
    THEN  it is refused with 403 "Only someone who holds the home fund can
          give its money.", and nothing is given
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    bill_id = cooks_bill(session, flat, clock)

    with pytest.raises(HTTPException) as refused:
        service.record_give(
            session, shusil, for_bill(funds, flat.maruf, bill_id), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only someone who holds the home fund can give its money.",
    )
    assert session.exec(select(Entry).where(Entry.kind == EntryKind.GIVE)).all() == []


def test_the_same_give_id_for_another_bill_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳3,000 of the home fund and gave Maruf ৳1,500
          for the cook's November salary; the cook's December advance is
          also owed
    WHEN  the same give is sent again, then with its id naming the advance
    THEN  the first answers the saved give; the second is refused with 409
          "That entry was already saved with other details."
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    cook = session.get_one(
        BillCategory, session.get_one(Bill, bill_id).bill_category_id
    )
    advance, _ = service.add_bill(
        session, flat.rabbi, bill_in(cook, note="December advance"), clock()
    )
    data = for_bill(funds, flat.maruf, bill_id)
    service.record_give(session, flat.rabbi, data, clock())

    again, saved_now = service.record_give(session, flat.rabbi, data, clock())
    with pytest.raises(HTTPException) as refused:
        service.record_give(
            session,
            flat.rabbi,
            data.model_copy(update={"bill_id": advance.id}),
            clock(),
        )

    assert (again.id, saved_now) == (data.id, False)
    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "That entry was already saved with other details.",
    )


def maruf_given_for_the_cook(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> uuid.UUID:
    """Rabbi held ৳3,000 of the home fund, added the cook's ৳2,500 for
    November and gave Maruf ৳1,500 for it, which Maruf confirmed: the bill."""
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    give_confirmed(session, flat.rabbi, for_bill(funds, flat.maruf, bill_id), clock())
    return bill_id


def paid_with_given(
    session: Session, payer: Membership, bill_id: uuid.UUID, amount: str, **changes: Any
) -> BillPaymentIn:
    """``amount`` paid today toward a bill from the home fund money given to
    ``payer``."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "occurred_on": TODAY,
        "amount": Decimal(amount),
        "bill_id": bill_id,
        "receipt_id": a_receipt(session, payer).id,
        "paid_from": PaidFrom.GIVEN,
        "fund_id": service.fund_by_kind(session, payer.home_id, FundKind.HOME).id,
    }
    return BillPaymentIn(**(fields | changes))


def test_a_member_pays_a_bill_from_money_given_and_their_pocket_in_one_entry(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's ৳2,500
    WHEN  Maruf records ৳1,600 paid toward it from the money given and his
          pocket
    THEN  one entry waits for the owner or a manager: ৳1,500 from home fund
          money given, ৳100 from his pocket; he has ৳0 of it left
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)

    entry, _ = service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1600", with_pocket=True),
        clock(),
    )

    assert (entry.status, entry.waiting_for) == (EntryStatus.WAITING, None)
    assert (
        kind_of(entry.fund),
        entry.shared_from,
        entry.shared_part,
        entry.pocket_part,
    ) == (
        FundKind.HOME,
        SharedFrom.GIVEN,
        Decimal("1500.00"),
        Decimal("100.00"),
    )
    assert service.given_cash(session, funds.home.id, flat.maruf.id) == 0


def test_a_bills_page_lists_its_payments_not_money_given_for_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's ৳2,500, and
          Maruf paid ৳1,000 of it from that money
    WHEN  anyone reads the cook's bill
    THEN  its payments are Maruf's ৳1,000 only, and ৳1,000 waits on it
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1000"),
        clock(),
    )

    bill = service.read_bill(session, flat.maruf, bill_id)

    assert [(each.kind, each.amount) for each in bill.payments] == [
        (EntryKind.BILL, Decimal("1000.00"))
    ]
    assert (bill.paid, bill.waiting) == (0, 1000)


@pytest.mark.parametrize(
    "changes",
    [{}, {"with_pocket": True, "shared_part": Decimal(1600)}],
    ids=["money given alone", "a shared part above it"],
)
def test_paying_more_than_is_left_of_money_given_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    changes: dict[str, Any],
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's ৳2,500
    WHEN  Maruf records ৳1,600 paid toward it all from the money given, or
          with his pocket but ৳1,600 of it from the money given
    THEN  it is refused with 400 "Can't save: not enough money.", and he
          still has ৳1,500 of it
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    data = paid_with_given(session, flat.maruf, bill_id, "1600", **changes)

    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't save: not enough money.",
    )
    assert service.given_cash(session, funds.home.id, flat.maruf.id) == 1500


def test_bill_money_is_the_home_funds_money_given_not_the_grocery_funds(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳500 of the grocery fund, which he confirmed, and
          added the cook's ৳2,500 for November
    WHEN  Maruf records ৳300 paid toward the cook's bill from money given
    THEN  it is refused with 400 "Can't save: not enough money.": grocery
          money doesn't pay bills, and he still has ৳500 of it
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    bill_id = cooks_bill(session, flat, clock)
    data = paid_with_given(session, flat.maruf, bill_id, "300")

    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't save: not enough money.",
    )
    assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == 500


def test_a_members_bill_payment_counts_once_the_owner_confirms_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's ৳2,500, and
          Maruf recorded ৳2,500 paid toward it: the money given and ৳1,000
          of his pocket
    WHEN  Rabbi (owner) confirms it
    THEN  the cook's bill is Paid with nothing left
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    entry, _ = service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "2500", with_pocket=True),
        clock(),
    )

    confirm(session, flat.rabbi, entry.id, clock())

    bill = service.bill_out(session, session.get_one(Bill, bill_id), flat.rabbi)
    assert (bill.status, bill.paid, bill.left) == (BillStatus.PAID, 2500, 0)


def test_a_members_bill_paid_on_the_spot_waits_and_never_counts_in_the_cost_per_meal(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries this month, confirmed
    WHEN  he records ৳300 of bulbs he paid for on the spot (Household) from
          his pocket, and Rabbi (owner) confirms it
    THEN  it waited for the owner or a manager, all from his pocket; once
          confirmed, November's groceries for the cost per meal are still
          ৳450
    """
    groceries_id = maruf_waiting(session, flat, clock)
    confirm(session, flat.rabbi, groceries_id, clock())
    household = a_category(session, flat.home_id, "Household", BillClass.POSTPAID)

    entry, _ = service.record_bill_payment(
        session,
        flat.maruf,
        bill_paid(
            a_receipt(session, flat.maruf),
            household,
            amount=Decimal(300),
            note="Bulbs",
        ),
        clock(),
    )
    confirm(session, flat.rabbi, entry.id, clock())

    assert (entry.status, entry.pocket_part) == (EntryStatus.WAITING, 300)
    assert service.confirmed_groceries(session, flat.home_id, date(2026, 11, 1)) == 450


def test_money_given_for_a_bill_left_over_is_handed_back_to_a_home_fund_holder(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's bill, and
          Maruf paid ৳1,400 of it from that money
    WHEN  Maruf hands the ৳100 left back to Hijam (manager), who confirms it
    THEN  Hijam holds ৳100 of the home fund, and Maruf has ৳0 of it left
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1400"),
        clock(),
    )

    entry, _ = service.record_handover(
        session,
        flat.maruf,
        hand_back(funds, flat.hijam, fund_id=funds.home.id, amount=Decimal(100)),
        clock(),
    )
    confirm(session, flat.hijam, entry.id, clock())

    assert service.held_cash(session, funds.home.id, flat.hijam.id) == 100
    assert service.given_cash(session, funds.home.id, flat.maruf.id) == 0


def test_money_with_members_names_the_bill_money_was_given_for(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's bill, and
          Maruf paid ৳1,000 of it from that money
    WHEN  anyone reads the funds
    THEN  the home fund's money with members is Maruf's: for the cook's
          bill, ৳500 left
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1000"),
        clock(),
    )

    [_, home] = service.home_funds(session, flat.maruf)

    [maruf] = home.with_shoppers
    assert maruf.bill is not None
    assert (maruf.name, maruf.bill.id, maruf.bill.name) == ("Maruf", bill_id, "Cook")
    assert maruf.left == 500


def bill_paid_edited(
    receipt_id: uuid.UUID | None, amount: str, **changes: Any
) -> BillPaymentEditIn:
    """A bill paid edited into ``amount`` paid today from the payer's pocket, with
    ``receipt_id``, and any field changed."""
    fields: dict[str, Any] = {
        "kind": "bill",
        "occurred_on": TODAY,
        "amount": Decimal(amount),
        "receipt_id": receipt_id,
        "paid_from": PaidFrom.POCKET,
    }
    return BillPaymentEditIn(**(fields | changes))


def test_the_sender_edits_a_waiting_bill_paid_and_the_history_keeps_both(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's ৳2,500, and
          Maruf's ৳1,000 paid toward it from that money waits
    WHEN  he edits it into ৳1,600 from the money given and his pocket, with
          the same receipt
    THEN  it still waits on the cook's bill: ৳1,500 from the money given,
          ৳100 from his pocket; one history row keeps the old and new
          amount, Paid from and shared part
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    saved, _ = service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1000"),
        clock(),
    )

    entry = service.edit_bill_payment(
        session,
        flat.maruf,
        saved.id,
        bill_paid_edited(
            saved.receipt_id,
            "1600",
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.home.id,
            with_pocket=True,
        ),
        clock(),
    )

    assert entry.bill is not None
    assert (entry.status, entry.bill.id) == (EntryStatus.WAITING, bill_id)
    assert (entry.shared_part, entry.pocket_part) == (
        Decimal("1500.00"),
        Decimal("100.00"),
    )
    changes = session.exec(
        select(ChangeLog).where(ChangeLog.entity_id == saved.id)
    ).all()
    given = {"paid_from": "given", "fund_id": str(funds.home.id)}
    assert [(row.old_values, row.new_values) for row in changes] == [
        (
            {
                "amount": "1000.00",
                "paid_from": given | {"with_pocket": False},
                "shared_part": "1000.00",
            },
            {
                "amount": "1600.00",
                "paid_from": given | {"with_pocket": True},
                "shared_part": "1500.00",
            },
        )
    ]


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("more than the bill has left", "Can't pay more than is left of this bill."),
        ("more than the money given", "Can't save: not enough money."),
        ("the grocery fund", "Maruf doesn't hold the grocery fund."),
        ("a used receipt", "That receipt is already on another entry."),
        ("a day after today", "A bill paid can't be dated after today."),
    ],
)
def test_a_bill_paid_edit_keeps_the_rules_of_a_new_one(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's ৳2,500 and
          paid ৳500 of it himself; Maruf's ৳500 paid from the money given
          waits
    WHEN  Maruf edits his into ৳2,100 with his pocket (৳2,000 is left not
          counting his), ৳1,600 from the money given alone, ৳500 from the
          grocery fund, ৳500 with Rabbi's receipt, or ৳500 dated tomorrow
    THEN  it is refused with 400 and that message, and it is still ৳500
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    rabbis, _ = service.record_bill_payment(
        session,
        flat.rabbi,
        from_pocket(session, flat.rabbi, bill_id, "500"),
        clock(),
    )
    saved, _ = service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "500"),
        clock(),
    )
    given: dict[str, Any] = {"paid_from": PaidFrom.GIVEN, "fund_id": funds.home.id}
    data = {
        "more than the bill has left": bill_paid_edited(
            saved.receipt_id, "2100", with_pocket=True, **given
        ),
        "more than the money given": bill_paid_edited(
            saved.receipt_id, "1600", **given
        ),
        "the grocery fund": bill_paid_edited(
            saved.receipt_id,
            "500",
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
        ),
        "a used receipt": bill_paid_edited(rabbis.receipt_id, "500", **given),
        "a day after today": bill_paid_edited(
            saved.receipt_id,
            "500",
            occurred_on=clock().date() + timedelta(days=1),
            **given,
        ),
    }[case]

    with pytest.raises(HTTPException) as refused:
        service.edit_bill_payment(session, flat.maruf, saved.id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.get_one(Entry, saved.id).amount == Decimal("500.00")


def test_a_waiting_bill_paid_offers_edit_to_its_sender_the_owner_and_managers(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳1,000 paid toward the cook's bill from money given waits
    WHEN  Maruf (its sender), Rabbi (owner), Hijam (manager) and Shusil
          (another member) open it
    THEN  all but Shusil may edit it
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    saved, _ = service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1000"),
        clock(),
    )
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000444")
    entry = session.get_one(Entry, saved.id)

    may_edit = [
        service.entry_page(session, entry, viewer).can_edit
        for viewer in (flat.maruf, flat.rabbi, flat.hijam, shusil)
    ]

    assert may_edit == [True, True, True, False]


def maruf_sends(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, kind: str
) -> SavedEntryOut:
    """Maruf's waiting groceries (৳450), rent to Rabbi (৳3,887.50) or ৳1,000
    paid toward the cook's bill, all from his pocket."""
    receipt = a_receipt(session, flat.maruf)
    if kind == "groceries":
        saved, _ = service.record_groceries(
            session, flat.maruf, groceries(receipt), clock()
        )
    elif kind == "payment in":
        saved, _ = service.record_fund_in(
            session, flat.maruf, rent(receipt, funds, flat.rabbi), clock()
        )
    else:
        bill_id = cooks_bill(session, flat, clock)
        paid = from_pocket(session, flat.maruf, bill_id, "1000")
        saved, _ = service.record_bill_payment(session, flat.maruf, paid, clock())
    return saved


def sent_again(
    session: Session,
    sender: Membership,
    saved: SavedEntryOut,
    receipt_id: uuid.UUID,
    clock: MovableClock,
) -> SavedEntryOut:
    """``sender`` sends ``saved`` again as it was, with ``receipt_id``."""
    if saved.kind == EntryKind.GROCERY:
        return service.edit_groceries(
            session, sender, saved.id, edited(receipt_id), clock()
        )
    if saved.kind == EntryKind.FUND_IN:
        holder = session.get_one(Membership, saved.holder and saved.holder.id)
        data = rent_edited(
            receipt_id,
            holder,
            amount=saved.amount,
            method=saved.method,
            transaction_ref=saved.transaction_ref,
        )
        return service.edit_fund_in(session, sender, saved.id, data, clock())
    data = bill_paid_edited(receipt_id, f"{saved.amount}")
    return service.edit_bill_payment(session, sender, saved.id, data, clock())


@pytest.mark.parametrize("kind", ["groceries", "payment in", "bill paid"])
def test_a_rejected_entry_sent_again_waits_again_and_its_history_keeps_the_rejection(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, kind: str
) -> None:
    """
    GIVEN Maruf's groceries, rent or bill paid, which Rabbi rejected as
          "Amount doesn't match" with a note
    WHEN  Maruf sends it again with a new receipt
    THEN  it waits again, with no decision or reason on it; its history's
          latest rows are sent again (receipt replaced), then rejected with
          the reason and the note
    """
    saved = maruf_sends(session, flat, funds, clock, kind)
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH, note="It was ৳400")
    service.reject_entry(session, flat.rabbi, saved.id, reason, clock())
    clock.advance(timedelta(minutes=5))
    receipt = a_receipt(session, flat.maruf)

    entry = sent_again(session, flat.maruf, saved, receipt.id, clock)

    row = session.get_one(Entry, saved.id)
    assert (row.status, row.decided_by, row.decided_at) == (
        EntryStatus.WAITING,
        None,
        None,
    )
    assert (row.reject_reason, row.reject_note) == (None, None)
    assert entry.history is not None
    latest, rejected = entry.history[:2]
    assert (latest.action, [change.field for change in latest.changes]) == (
        HistoryAction.SENT_AGAIN,
        [EntryField.RECEIPT],
    )
    assert (rejected.action, rejected.reason, rejected.note) == (
        HistoryAction.REJECTED,
        RejectReason.AMOUNT_MISMATCH,
        "It was ৳400",
    )


def test_rejected_fund_groceries_sent_again_hold_the_cash_again(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and held ৳1,000 of it; his ৳800 of
          groceries from it were rejected, and since then he spent ৳500 of
          it on groceries still waiting
    WHEN  he sends the rejected ones again from the grocery fund as ৳800,
          then as ৳500
    THEN  ৳800 is refused with 400 "Can't save: not enough money." (a
          rejected entry has no cash of its own to give back); ৳500 is
          saved and he holds ৳0
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "1000", clock)
    from_fund = {"paid_from": PaidFrom.HELD, "fund_id": funds.grocery.id}
    rejected, _ = service.record_groceries(
        session,
        shusil,
        groceries(a_receipt(session, shusil), amount=Decimal(800), **from_fund),
        clock(),
    )
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    service.reject_entry(session, flat.rabbi, rejected.id, reason, clock())
    service.record_groceries(
        session,
        shusil,
        groceries(a_receipt(session, shusil), amount=Decimal(500), **from_fund),
        clock(),
    )
    receipt = a_receipt(session, shusil)

    with pytest.raises(HTTPException) as refused:
        service.edit_groceries(
            session,
            shusil,
            rejected.id,
            edited(receipt.id, amount=Decimal(800), **from_fund),
            clock(),
        )
    service.edit_groceries(
        session,
        shusil,
        rejected.id,
        edited(receipt.id, amount=Decimal(500), **from_fund),
        clock(),
    )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't save: not enough money.",
    )
    assert service.held_cash(session, funds.grocery.id, shusil.id) == 0


@pytest.mark.parametrize("kind", ["groceries", "payment in", "bill paid"])
def test_a_rejected_entry_offers_edit_to_its_sender_only(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, kind: str
) -> None:
    """
    GIVEN Maruf's groceries, rent or bill paid, which Rabbi rejected
    WHEN  Maruf (its sender), Rabbi (owner) and Hijam (manager) open it
    THEN  only Maruf may edit it: he fixes it and sends it again
    """
    saved = maruf_sends(session, flat, funds, clock, kind)
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    service.reject_entry(session, flat.rabbi, saved.id, reason, clock())
    entry = session.get_one(Entry, saved.id)

    may_edit = [
        service.entry_page(session, entry, viewer).can_edit
        for viewer in (flat.maruf, flat.rabbi, flat.hijam)
    ]

    assert may_edit == [True, False, False]


def test_a_rejected_entrys_page_offers_what_the_buyer_can_spend_now(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the grocery fund and held ৳1,000 of it; his ৳800 of
          groceries from it were rejected, and since then he spent ৳500 of
          it on groceries still waiting
    WHEN  he opens the rejected ones
    THEN  he can spend ৳500 of the grocery fund on them: a rejected entry
          has no cash of its own to give back
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    keeps(session, funds.grocery.id, shusil)
    holding(session, funds, shusil, "1000", clock)
    from_fund = {"paid_from": PaidFrom.HELD, "fund_id": funds.grocery.id}
    rejected, _ = service.record_groceries(
        session,
        shusil,
        groceries(a_receipt(session, shusil), amount=Decimal(800), **from_fund),
        clock(),
    )
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    service.reject_entry(session, flat.rabbi, rejected.id, reason, clock())
    service.record_groceries(
        session,
        shusil,
        groceries(a_receipt(session, shusil), amount=Decimal(500), **from_fund),
        clock(),
    )

    page = service.entry_page(session, session.get_one(Entry, rejected.id), shusil)

    assert page.spendable is not None
    assert page.spendable.cash == [
        FundCashOut(fund_id=funds.grocery.id, held=Decimal(500), given=Decimal(0))
    ]


def test_the_sender_withdraws_their_rejected_entry(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's groceries, which Rabbi rejected as "Amount doesn't match"
    WHEN  Maruf, who may withdraw them, withdraws them
    THEN  they are withdrawn, with no reason on them; the history reads
          withdrawn, rejected (with its reason), created
    """
    saved = maruf_sends(session, flat, funds, clock, "groceries")
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    service.reject_entry(session, flat.rabbi, saved.id, reason, clock())
    may = service.entry_page(session, session.get_one(Entry, saved.id), flat.maruf)

    entry = service.withdraw_entry(session, flat.maruf, saved.id, clock())

    row = session.get_one(Entry, saved.id)
    assert may.can_withdraw
    assert (row.status, row.reject_reason) == (EntryStatus.WITHDRAWN, None)
    assert entry.history is not None
    assert [(each.action, each.reason) for each in entry.history] == [
        (HistoryAction.WITHDRAWN, None),
        (HistoryAction.REJECTED, RejectReason.AMOUNT_MISMATCH),
        (HistoryAction.CREATED, None),
    ]


@pytest.mark.parametrize("kind", ["groceries", "payment in", "bill paid"])
def test_sending_a_rejected_entry_again_with_its_old_receipt_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, kind: str
) -> None:
    """
    GIVEN Maruf's groceries, rent or bill paid, which Rabbi rejected
    WHEN  Maruf sends it again with the same receipt
    THEN  it is refused with 400 "Add a new receipt to send it again.", and
          it stays rejected
    """
    saved = maruf_sends(session, flat, funds, clock, kind)
    reason = RejectIn(reason=RejectReason.RECEIPT_UNCLEAR)
    service.reject_entry(session, flat.rabbi, saved.id, reason, clock())
    assert saved.receipt_id is not None

    with pytest.raises(HTTPException) as refused:
        sent_again(session, flat.maruf, saved, saved.receipt_id, clock)

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Add a new receipt to send it again.",
    )
    assert session.get_one(Entry, saved.id).status == EntryStatus.REJECTED


def test_a_rejected_payment_of_a_bill_removed_since_isnt_sent_again(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳1,000 toward the cook's bill, which Rabbi rejected before
          he removed the bill
    WHEN  Maruf sends it again with a new receipt
    THEN  it is refused with 400 "This bill was removed.", and it stays
          rejected
    """
    saved = maruf_sends(session, flat, funds, clock, "bill paid")
    assert saved.bill is not None
    reason = RejectIn(reason=RejectReason.RECEIPT_UNCLEAR)
    service.reject_entry(session, flat.rabbi, saved.id, reason, clock())
    service.remove_bill(session, flat.rabbi, saved.bill.id, BillRemoveIn(), clock())
    receipt = a_receipt(session, flat.maruf)

    with pytest.raises(HTTPException) as refused:
        sent_again(session, flat.maruf, saved, receipt.id, clock)

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "This bill was removed.",
    )
    assert session.get_one(Entry, saved.id).status == EntryStatus.REJECTED


@pytest.mark.parametrize("who", ["owner", "manager"])
def test_only_its_sender_sends_a_rejected_entry_again(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, who: str
) -> None:
    """
    GIVEN Maruf's groceries, which Rabbi rejected
    WHEN  Rabbi (owner) or Hijam (manager) sends them again with a new
          receipt
    THEN  it is refused with 403 "Only its sender sends an entry again.",
          and they stay rejected
    """
    saved = maruf_sends(session, flat, funds, clock, "groceries")
    reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
    service.reject_entry(session, flat.rabbi, saved.id, reason, clock())
    editor = flat.rabbi if who == "owner" else flat.hijam
    receipt = a_receipt(session, editor)

    with pytest.raises(HTTPException) as refused:
        sent_again(session, editor, saved, receipt.id, clock)

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only its sender sends an entry again.",
    )
    assert session.get_one(Entry, saved.id).status == EntryStatus.REJECTED


def test_a_member_records_groceries_another_member_bought_from_their_pocket(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf and Hijam live in the home
    WHEN  Maruf (member) records ৳450 of groceries Hijam bought, from Hijam's
          pocket, and Rabbi (owner) confirms them
    THEN  they waited for the owner or a manager, Hijam's, recorded by
          Maruf; confirmed, they count in Hijam's I paid, not Maruf's
    """
    receipt = a_receipt(session, flat.maruf)

    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt, member_id=flat.hijam.id), clock()
    )
    confirm(session, flat.rabbi, saved.id, clock())

    assert (saved.status, saved.waiting_for) == (EntryStatus.WAITING, None)
    assert (saved.member.id, saved.created_by) == (flat.hijam.id, "Maruf")
    hijams = service.paid_by(session, flat.hijam, date(2026, 11, 1))
    marufs = service.paid_by(session, flat.maruf, date(2026, 11, 1))
    assert (hijams.pocket, marufs.pocket) == (Decimal("450.00"), Decimal("0.00"))


def test_the_buyer_cannot_confirm_groceries_recorded_for_them(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) recorded ৳450 of groceries Shusil (member) bought
    WHEN  Shusil confirms them
    THEN  it is refused with 403 "Only the owner or a manager confirms
          this.", and they still wait
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt, member_id=shusil.id), clock()
    )

    with pytest.raises(HTTPException) as refused:
        confirm(session, shusil, saved.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only the owner or a manager confirms this.",
    )
    assert session.get_one(Entry, saved.id).status == EntryStatus.WAITING


@pytest.mark.parametrize(
    ("paid_from", "kind"),
    [
        (PaidFrom.HELD, FundKind.GROCERY),
        (PaidFrom.HELD, FundKind.HOME),
        (PaidFrom.GIVEN, FundKind.GROCERY),
    ],
)
def test_groceries_a_member_records_for_someone_else_come_from_their_pocket_only(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    paid_from: PaidFrom,
    kind: FundKind,
) -> None:
    """
    GIVEN Hijam keeps the grocery fund and holds ৳1,000 of it, holds ৳1,000
          of the home fund, and has ৳500 of grocery money Rabbi gave him
    WHEN  Maruf (member) records ৳450 of groceries Hijam bought, paid from
          the grocery fund, the home fund or the money given
    THEN  it is refused with 400 "Groceries for someone else are paid from
          their pocket.", and nothing of Hijam's is spent
    """
    keeps(session, funds.grocery.id, flat.hijam)
    holding(session, funds, flat.hijam, "1000", clock)
    holds_home_fund(session, funds, flat.hijam, "1000", clock)
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.hijam), clock())
    receipt = a_receipt(session, flat.maruf)
    fund = funds.home if kind == FundKind.HOME else funds.grocery
    data = groceries(
        receipt, member_id=flat.hijam.id, paid_from=paid_from, fund_id=fund.id
    )

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Groceries for someone else are paid from their pocket.",
    )
    assert session.get(Entry, data.id) is None


def test_editing_groceries_a_member_recorded_for_someone_else_keeps_their_pocket(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Hijam keeps the grocery fund and holds ৳1,000 of it; Maruf
          (member) recorded ৳450 of groceries Hijam bought, from his pocket
    WHEN  Maruf edits them to be paid from the grocery fund
    THEN  it is refused with 400 "Groceries for someone else are paid from
          their pocket.", and they are still from Hijam's pocket
    """
    keeps(session, funds.grocery.id, flat.hijam)
    holding(session, funds, flat.hijam, "1000", clock)
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt, member_id=flat.hijam.id), clock()
    )
    data = edited(receipt.id, paid_from=PaidFrom.HELD, fund_id=funds.grocery.id)

    with pytest.raises(HTTPException) as refused:
        service.edit_groceries(session, flat.maruf, saved.id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Groceries for someone else are paid from their pocket.",
    )
    assert session.get_one(Entry, saved.id).shared_from is None


@pytest.mark.parametrize("decision", ["confirmed", "rejected"])
def test_the_sender_sees_groceries_they_recorded_for_someone_else_once_decided(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, decision: str
) -> None:
    """
    GIVEN Maruf (member) recorded ৳450 of groceries Hijam bought, and his
          own groceries
    WHEN  Rabbi confirms or rejects his own, then Hijam's
    THEN  Maruf's updates have Hijam's groceries, confirmed or rejected; his
          own only when rejected
    """
    for_hijam, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(a_receipt(session, flat.maruf), member_id=flat.hijam.id),
        clock(),
    )
    own = maruf_waiting(session, flat, clock)
    clock.advance(timedelta(hours=1))
    for entry_id in (own, for_hijam.id):
        clock.advance(timedelta(minutes=1))
        if decision == "confirmed":
            confirm(session, flat.rabbi, entry_id, clock())
        else:
            reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
            service.reject_entry(session, flat.rabbi, entry_id, reason, clock())

    updates = service.entry_updates(session, flat.maruf, clock())

    expected = [for_hijam.id] if decision == "confirmed" else [for_hijam.id, own]
    assert [each.id for each in updates] == expected


def test_the_buyer_sees_groceries_recorded_for_them_once_by_its_latest_change(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) recorded ৳450 of groceries Shusil (member) bought
          at 9:00, and Shusil's own groceries were rejected by Rabbi at 10:00
    WHEN  Rabbi confirms Maruf's for Shusil at 11:00
    THEN  Shusil's updates list them once, confirmed, first; then his own
          rejected groceries
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    for_shusil, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(a_receipt(session, flat.maruf), member_id=shusil.id),
        clock(),
    )
    recorded_at(session, for_shusil.id, clock())
    own, _ = service.record_groceries(
        session, shusil, groceries(a_receipt(session, shusil)), clock()
    )
    clock.advance(timedelta(hours=1))
    reason = RejectIn(reason=RejectReason.RECEIPT_UNCLEAR)
    service.reject_entry(session, flat.rabbi, own.id, reason, clock())
    clock.advance(timedelta(hours=1))
    confirm(session, flat.rabbi, for_shusil.id, clock())

    updates = service.entry_updates(session, shusil, clock())

    assert [(each.id, each.status) for each in updates] == [
        (for_shusil.id, EntryStatus.CONFIRMED),
        (own.id, EntryStatus.REJECTED),
    ]


def test_a_bill_paids_page_offers_the_home_fund_money_given(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi gave Maruf ৳1,500 of the home fund for the cook's bill, and
          Maruf's ৳1,000 paid toward it from that money waits
    WHEN  Maruf opens it
    THEN  he can spend ৳1,500 of money given on it: the home fund's, his
          own ৳1,000 counted as not spent
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    saved, _ = service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1000"),
        clock(),
    )

    page = service.entry_page(session, session.get_one(Entry, saved.id), flat.maruf)

    assert page.spendable is not None
    assert page.spendable.cash == [
        FundCashOut(fund_id=funds.home.id, held=Decimal(0), given=Decimal(1500))
    ]


# Return or exchange (Phase 5, group 6).


def marufs_confirmed(
    session: Session, flat: Flat, clock: MovableClock, **changes: Any
) -> uuid.UUID:
    """Maruf's ৳800 of groceries today from his pocket, with changes, which
    Rabbi confirmed; the entry's id."""
    receipt = a_receipt(session, flat.maruf)
    fields: dict[str, Any] = {"amount": Decimal("800.00"), "items": "Wire, 10 m"}
    entry, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt, **(fields | changes)), clock()
    )
    confirm(session, flat.rabbi, entry.id, clock())
    return entry.id


def a_return(session: Session, returner: Membership, **changes: Any) -> ReturnIn:
    """৳200 given back today, nothing taken, Not needed, with a new slip
    ``returner`` uploaded, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "occurred_on": TODAY,
        "returned": Decimal("200.00"),
        "reason": ReturnReason.NOT_NEEDED,
        "receipt_id": a_receipt(session, returner).id,
    }
    return ReturnIn(**(fields | changes))


def test_a_members_return_waits_and_mirrors_its_entry(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire from his pocket
    WHEN  he returns ৳200 of it, nothing taken instead
    THEN  the return waits, names the wire and Maruf, and its ৳200 money
          back is all his pocket's
    """
    wire_id = marufs_confirmed(session, flat, clock)
    data = a_return(session, flat.maruf)

    saved, created = service.record_return(session, flat.maruf, wire_id, data, clock())

    assert created
    assert (saved.kind, saved.status) == (EntryKind.RETURN, EntryStatus.WAITING)
    assert (saved.original_id, saved.member.id) == (wire_id, flat.maruf.id)
    assert (saved.amount, saved.pocket_part, saved.shared_part) == (
        Decimal("200.00"),
        Decimal("200.00"),
        Decimal("0.00"),
    )
    assert (saved.returned, saved.taken, saved.return_reason) == (
        Decimal("200.00"),
        Decimal("0.00"),
        ReturnReason.NOT_NEEDED,
    )
    assert saved.receipt_id == data.receipt_id


@pytest.mark.parametrize("whose", ["the owner on Maruf's", "a manager on his own"])
def test_a_return_the_owner_or_a_manager_records_is_saved_confirmed(
    session: Session, flat: Flat, clock: MovableClock, whose: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, and Hijam's (manager) own ৳800,
          saved confirmed
    WHEN  Rabbi (owner) records a return of Maruf's, or Hijam of his own
    THEN  the return is saved confirmed
    """
    if whose == "the owner on Maruf's":
        recorder, wire_id = flat.rabbi, marufs_confirmed(session, flat, clock)
    else:
        receipt = a_receipt(session, flat.hijam)
        hijams, _ = service.record_groceries(
            session, flat.hijam, groceries(receipt, amount=Decimal(800)), clock()
        )
        recorder, wire_id = flat.hijam, hijams.id

    saved, _ = service.record_return(
        session, recorder, wire_id, a_return(session, recorder), clock()
    )

    assert saved.status == EntryStatus.CONFIRMED


@pytest.mark.parametrize(
    "who",
    ["another member", "a grocery fund keeper", "who recorded them for Maruf"],
)
def test_only_the_payer_the_owner_or_a_manager_records_a_return(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, who: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, bought from his pocket; Shusil is
          another member, a grocery fund keeper, or recorded the wire for
          Maruf
    WHEN  Shusil records a return of it
    THEN  it is refused with 403 and nothing is saved
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    if who == "a grocery fund keeper":
        keeps(session, funds.grocery.id, shusil)
    if who == "who recorded them for Maruf":
        receipt = a_receipt(session, shusil)
        wire, _ = service.record_groceries(
            session,
            shusil,
            groceries(receipt, amount=Decimal(800), member_id=flat.maruf.id),
            clock(),
        )
        confirm(session, flat.rabbi, wire.id, clock())
        wire_id = wire.id
    else:
        wire_id = marufs_confirmed(session, flat, clock)
    data = a_return(session, shusil)

    with pytest.raises(HTTPException) as refused:
        service.record_return(session, shusil, wire_id, data, clock())

    assert refused.value.status_code == 403
    assert refused.value.detail == (
        "Only who paid for it, the owner or a manager records its return."
    )
    assert session.get(Entry, data.id) is None


def test_the_owner_or_a_manager_confirms_a_return_never_its_sender(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's waiting return of ৳200 of his confirmed wire; Shusil is
          another member
    WHEN  Maruf, then Shusil, then Rabbi (owner) confirms it
    THEN  Maruf and Shusil are refused with 403; Rabbi's confirms it
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    wire_id = marufs_confirmed(session, flat, clock)
    data = a_return(session, flat.maruf)
    service.record_return(session, flat.maruf, wire_id, data, clock())

    refusals = []
    for member in (flat.maruf, shusil):
        with pytest.raises(HTTPException) as refused:
            confirm(session, member, data.id, clock())
        refusals.append(refused.value.status_code)
    confirmed = confirm(session, flat.rabbi, data.id, clock())

    assert refusals == [403, 403]
    assert confirmed.status == EntryStatus.CONFIRMED


@pytest.mark.parametrize(
    ("day", "message"),
    [
        (TODAY - timedelta(days=1), "A return can't be dated before its entry."),
        (TODAY + timedelta(days=1), "A return can't be dated after today."),
    ],
    ids=["before the wire was bought", "after today"],
)
def test_a_return_is_dated_from_its_entrys_day_to_today(
    session: Session, flat: Flat, clock: MovableClock, day: date, message: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, bought today
    WHEN  he records a return dated the day before, or tomorrow
    THEN  it is refused with 400, saying why
    """
    wire_id = marufs_confirmed(session, flat, clock)
    data = a_return(session, flat.maruf, occurred_on=day)

    with pytest.raises(HTTPException) as refused:
        service.record_return(session, flat.maruf, wire_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)


@pytest.mark.parametrize(
    "case", ["the slip is the wire's receipt", "the plug's is", "one file for both"]
)
def test_a_return_needs_unused_receipts(
    session: Session, flat: Flat, clock: MovableClock, case: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, with its receipt
    WHEN  he returns ৳800 for a ৳350 plug with the wire's receipt as the
          slip, or as the plug's receipt, or one new file as both
    THEN  it is refused with 400: a receipt proves one thing
    """
    wire_id = marufs_confirmed(session, flat, clock)
    wires = session.get_one(Entry, wire_id).receipt_id
    slip, plugs = a_receipt(session, flat.maruf).id, a_receipt(session, flat.maruf).id
    if case == "the slip is the wire's receipt":
        slip = wires
    elif case == "the plug's is":
        plugs = wires
    else:
        plugs = slip
    data = a_return(
        session,
        flat.maruf,
        returned=Decimal(800),
        taken=Decimal(350),
        note="Plug, 2-pin",
        taken_receipt_id=plugs,
        receipt_id=slip,
    )

    with pytest.raises(HTTPException) as refused:
        service.record_return(session, flat.maruf, wire_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "That receipt is already on another entry.",
    )


def test_a_returns_taken_receipt_is_a_receipt_everyone_sees(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf returned ৳800 of wire for a ৳350 plug, with the plug's receipt
    WHEN  he records groceries with the plug's receipt
    THEN  it is refused with 400, and the plug's receipt is a receipt every
          member may open
    """
    wire_id = marufs_confirmed(session, flat, clock)
    plugs = a_receipt(session, flat.maruf)
    service.record_return(
        session,
        flat.maruf,
        wire_id,
        a_return(
            session,
            flat.maruf,
            returned=Decimal(800),
            taken=Decimal(350),
            note="Plug, 2-pin",
            taken_receipt_id=plugs.id,
        ),
        clock(),
    )

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.maruf, groceries(plugs), clock())

    assert refused.value.status_code == 400
    assert is_receipt(session, plugs.id)


def test_the_same_return_sent_twice_is_saved_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's waiting return of ৳200 of his confirmed wire
    WHEN  the same return is sent again, then its id with ৳300
    THEN  the first answers the saved return, not saved again; the second
          is refused with 409
    """
    wire_id = marufs_confirmed(session, flat, clock)
    data = a_return(session, flat.maruf)
    first, _ = service.record_return(session, flat.maruf, wire_id, data, clock())

    again, created = service.record_return(session, flat.maruf, wire_id, data, clock())
    with pytest.raises(HTTPException) as refused:
        service.record_return(
            session,
            flat.maruf,
            wire_id,
            data.model_copy(update={"returned": Decimal(300)}),
            clock(),
        )

    assert (again.id, created) == (first.id, False)
    assert refused.value.status_code == 409


def reject(
    session: Session, decider: Membership, entry_id: uuid.UUID, now: datetime
) -> None:
    """``decider`` rejects the entry as Amount doesn't match."""
    service.reject_entry(
        session, decider, entry_id, RejectIn(reason=RejectReason.AMOUNT_MISMATCH), now
    )


@pytest.mark.parametrize(
    ("earlier", "returned", "refused"),
    [
        ("waiting", "301.00", True),
        ("waiting", "300.00", False),
        ("confirmed", "301.00", True),
        ("confirmed", "300.00", False),
        ("rejected", "800.00", False),
    ],
)
def test_a_return_can_be_no_more_than_is_left_of_its_entry(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    earlier: str,
    returned: str,
    refused: bool,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, with a ৳500 return waiting,
          confirmed or rejected
    WHEN  he returns ৳301, ৳300 or ৳800 more
    THEN  more than the ৳300 left after a waiting or confirmed one is refused
          with 400; a rejected one leaves all ৳800
    """
    wire_id = marufs_confirmed(session, flat, clock)
    first = a_return(session, flat.maruf, returned=Decimal(500))
    service.record_return(session, flat.maruf, wire_id, first, clock())
    if earlier == "confirmed":
        confirm(session, flat.rabbi, first.id, clock())
    if earlier == "rejected":
        reject(session, flat.rabbi, first.id, clock())
    data = a_return(session, flat.maruf, returned=Decimal(returned))

    if refused:
        with pytest.raises(HTTPException) as refusal:
            service.record_return(session, flat.maruf, wire_id, data, clock())
        assert (refusal.value.status_code, refusal.value.detail) == (
            400,
            "Can't return more than is left on this entry.",
        )
    else:
        saved, _ = service.record_return(session, flat.maruf, wire_id, data, clock())
        assert saved.returned == Decimal(returned)


def test_taking_more_than_was_returned_is_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire
    WHEN  he returns ৳200 of it for a ৳350 plug
    THEN  it is refused with 400: the extra is a new entry
    """
    wire_id = marufs_confirmed(session, flat, clock)
    data = a_return(
        session,
        flat.maruf,
        taken=Decimal(350),
        note="Plug, 2-pin",
        taken_receipt_id=a_receipt(session, flat.maruf).id,
    )

    with pytest.raises(HTTPException) as refused:
        service.record_return(session, flat.maruf, wire_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "What was taken can't cost more than what was returned; "
        "add the extra as a new entry.",
    )


def test_an_entrys_page_says_what_is_left_to_return(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, returned ৳500 (confirmed), then
          ৳200 (rejected), then ৳100 (waiting)
    WHEN  he opens the wire's page
    THEN  ৳200 is left to return, and its three returns are listed, the
          latest first
    """
    wire_id = marufs_confirmed(session, flat, clock)
    sent = []
    for returned in ("500", "200", "100"):
        data = a_return(session, flat.maruf, returned=Decimal(returned))
        service.record_return(session, flat.maruf, wire_id, data, clock())
        sent.append(data.id)
    confirm(session, flat.rabbi, sent[0], clock())
    reject(session, flat.rabbi, sent[1], clock())

    page = service.read_entry(session, flat.maruf, wire_id)

    assert page.left_to_return == Decimal("200.00")
    assert page.returns is not None
    assert [(each.id, each.status) for each in page.returns] == [
        (sent[2], EntryStatus.WAITING),
        (sent[1], EntryStatus.REJECTED),
        (sent[0], EntryStatus.CONFIRMED),
    ]


def test_two_returns_sent_at_once_cant_return_more_than_is_left(
    engine: Engine,
) -> None:
    """
    GIVEN a member's ৳800 of wire, confirmed by the owner, all committed
    WHEN  two returns of ৳500 of it are sent at the same moment, on two
          connections
    THEN  one is saved and the other is refused "Can't return more than is
          left on this entry."; ৳300 is left
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0006", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000007", Role.OWNER)
        member = new_member(setup, home.id, "Member", "+8801500000008")
        wire, _ = service.record_groceries(
            setup,
            member,
            groceries(a_receipt(setup, member), amount=Decimal(800)),
            now,
        )
        confirm(setup, owner, wire.id, now)
        slips = [a_receipt(setup, member).id for _ in range(2)]
        setup.commit()
        home_id, member_id, wire_id = home.id, member.id, wire.id
    start = threading.Barrier(2)
    outcomes: list[str] = []

    def send(slip_id: uuid.UUID) -> None:
        with Session(engine) as own:
            returner = own.get_one(Membership, member_id)
            start.wait()
            try:
                service.record_return(
                    own,
                    returner,
                    wire_id,
                    a_return(own, returner, returned=Decimal(500), receipt_id=slip_id),
                    now,
                )
                outcomes.append("saved")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    try:
        threads = [threading.Thread(target=send, args=(each,)) for each in slips]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == [
            "Can't return more than is left on this entry.",
            "saved",
        ]
        with Session(engine) as check:
            viewer = check.get_one(Membership, member_id)
            page = service.read_entry(check, viewer, wire_id)
            assert page.left_to_return == Decimal("300.00")
    finally:
        with engine.begin() as cleanup:
            cleanup.execute(
                text("DELETE FROM entry WHERE home_id = :home AND kind = 'return'"),
                {"home": home_id},
            )
            for table in (
                "change_log",
                "entry",
                "attachment",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(
                text(
                    "DELETE FROM person"
                    " WHERE phone IN ('+8801500000007', '+8801500000008')"
                )
            )
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


def a_plug_for(session: Session, returner: Membership, **changes: Any) -> ReturnIn:
    """৳800 of wire given back today for a ৳350 plug, ৳450 back, with the
    plug's receipt, with changes."""
    fields: dict[str, Any] = {
        "returned": Decimal(800),
        "taken": Decimal(350),
        "note": "Plug, 2-pin",
        "taken_receipt_id": a_receipt(session, returner).id,
    }
    return a_return(session, returner, **(fields | changes))


@pytest.mark.parametrize(
    ("decision", "total"),
    [("waiting", "800.00"), ("confirmed", "350.00"), ("rejected", "800.00")],
)
def test_confirmed_returns_lower_the_months_groceries(
    session: Session, flat: Flat, clock: MovableClock, decision: str, total: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire on 21 Nov, returned on 1 Dec for a
          ৳350 plug, ৳450 back; the return waits, or Rabbi confirms or
          rejects it
    WHEN  November's confirmed groceries are added up
    THEN  a confirmed return makes them ৳350, in the wire's month; a waiting
          or rejected one leaves ৳800
    """
    wire_id = marufs_confirmed(session, flat, clock)
    clock.advance(timedelta(days=10))
    data = a_plug_for(session, flat.maruf, occurred_on=date(2026, 12, 1))
    service.record_return(session, flat.maruf, wire_id, data, clock())
    if decision == "confirmed":
        confirm(session, flat.rabbi, data.id, clock())
    if decision == "rejected":
        reject(session, flat.rabbi, data.id, clock())

    groceries_total = service.confirmed_groceries(
        session, flat.home_id, date(2026, 11, 1)
    )

    assert groceries_total == Decimal(total)


def test_an_entry_says_the_money_back_of_its_confirmed_returns(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, ৳700 of it returned for a ৳350
          plug (৳350 back, confirmed) and ৳100 more (waiting); his ৳800 of
          rope, with no return; November is read once
    WHEN  2 more of his entries get a confirmed return, and November is read
          again
    THEN  the wire says ৳350 back, the rope ৳0, and the second read takes as
          many queries as the first
    """
    month = date(2026, 11, 1)

    def read() -> object:
        return service.month_entries(session, flat.maruf, month, clock())

    wire_id = marufs_confirmed(session, flat, clock)
    plug = a_plug_for(session, flat.maruf, returned=Decimal(700))
    service.record_return(session, flat.maruf, wire_id, plug, clock())
    confirm(session, flat.rabbi, plug.id, clock())
    more = a_return(session, flat.maruf, returned=Decimal(100))
    service.record_return(session, flat.maruf, wire_id, more, clock())
    rope_id = marufs_confirmed(session, flat, clock, items="Rope")
    before = queries_of(session, read)
    for _ in range(2):
        other_id = marufs_confirmed(session, flat, clock)
        data = a_return(session, flat.maruf)
        service.record_return(session, flat.maruf, other_id, data, clock())
        confirm(session, flat.rabbi, data.id, clock())

    after = queries_of(session, read)
    listed = service.month_entries(session, flat.maruf, month, clock()).entries

    back = {entry.id: entry.money_back for entry in listed}
    assert (back[wire_id], back[rope_id]) == (Decimal("350.00"), Decimal("0.00"))
    assert after == before


def test_groceries_with_a_return_cant_be_deleted(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, with a waiting return of ৳200
    WHEN  Rabbi (owner) opens the wire, then deletes it
    THEN  it offers no Delete, and deleting it is refused with 409
    """
    wire_id = marufs_confirmed(session, flat, clock)
    service.record_return(
        session, flat.maruf, wire_id, a_return(session, flat.maruf), clock()
    )

    page = service.read_entry(session, flat.rabbi, wire_id)
    with pytest.raises(HTTPException) as refused:
        service.delete_entry(
            session,
            flat.rabbi,
            wire_id,
            DeleteIn(reason=DeleteReason.ENTERED_TWICE),
            clock(),
        )

    assert page.can_delete is False
    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "Groceries with a return can't be deleted.",
    )


def marufs_split_wire(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> uuid.UUID:
    """Rabbi gave Maruf ৳300 of the grocery fund, and Maruf bought ৳800 of
    wire with it and ৳500 of his pocket, which Rabbi confirmed; its id."""
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(
        session, flat.rabbi, give(funds, flat.maruf, amount=Decimal(300)), clock()
    )
    return marufs_confirmed(
        session,
        flat,
        clock,
        paid_from=PaidFrom.GIVEN,
        fund_id=funds.grocery.id,
        with_pocket=True,
    )


@pytest.mark.parametrize(
    ("taken", "pocket", "shared"),
    [("350", "450.00", "0.00"), ("150", "500.00", "150.00")],
    ids=["৳450 back", "৳650 back"],
)
def test_money_back_lowers_the_pocket_part_first(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    taken: str,
    pocket: str,
    shared: str,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire: ৳300 of grocery money Rabbi gave
          him and ৳500 of his pocket
    WHEN  he returns all of it for a ৳350 plug, or a ৳150 one
    THEN  ৳450 back is all his pocket's; of ৳650 back, ৳500 is his pocket's
          and ৳150 the money given's
    """
    wire_id = marufs_split_wire(session, flat, funds, clock)
    data = a_plug_for(session, flat.maruf, taken=Decimal(taken))

    saved, _ = service.record_return(session, flat.maruf, wire_id, data, clock())

    assert (saved.pocket_part, saved.shared_part) == (Decimal(pocket), Decimal(shared))
    if saved.shared_part:
        assert (saved.shared_from, kind_of(saved.fund)) == (
            SharedFrom.GIVEN,
            FundKind.GROCERY,
        )


@pytest.mark.parametrize(
    ("whose", "decision", "cash"),
    [
        ("Rabbi's held", "confirmed", "1850.00"),
        ("Maruf's given", "confirmed", "150.00"),
        ("Maruf's given", "waiting", "0.00"),
    ],
)
def test_a_confirmed_returns_shared_part_goes_back_to_its_cash(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    whose: str,
    decision: str,
    cash: str,
) -> None:
    """
    GIVEN ৳800 of wire, ৳300 of it from the grocery fund and ৳500 from the
          pocket: Rabbi's (owner) from the ৳2,000 he holds, saved
          confirmed; or Maruf's from ৳300 Rabbi gave him, confirmed
    WHEN  its buyer returns all of it for a ৳150 plug, ৳650 back, and the
          return is confirmed, or waits
    THEN  once confirmed the ৳150 shared part is back in that cash: Rabbi
          holds ৳1,850, or Maruf has ৳150 of money given to hand back; a
          waiting return moves nothing
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    if whose == "Rabbi's held":
        buyer = flat.rabbi
        wire, _ = service.record_groceries(
            session,
            flat.rabbi,
            groceries(
                a_receipt(session, flat.rabbi),
                amount=Decimal(800),
                paid_from=PaidFrom.HELD,
                fund_id=funds.grocery.id,
                with_pocket=True,
                shared_part=Decimal(300),
            ),
            clock(),
        )
        wire_id = wire.id
    else:
        given = give(funds, flat.maruf, amount=Decimal(300))
        give_confirmed(session, flat.rabbi, given, clock())
        buyer = flat.maruf
        wire_id = marufs_confirmed(
            session,
            flat,
            clock,
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
            with_pocket=True,
        )
    data = a_plug_for(session, buyer, taken=Decimal(150))

    service.record_return(session, buyer, wire_id, data, clock())
    if decision == "confirmed" and buyer == flat.maruf:
        confirm(session, flat.rabbi, data.id, clock())

    if whose == "Rabbi's held":
        assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == Decimal(
            cash
        )
    else:
        assert service.given_cash(session, funds.grocery.id, flat.maruf.id) == Decimal(
            cash
        )


@pytest.mark.parametrize(
    ("decision", "pocket"), [("confirmed", "50.00"), ("waiting", "500.00")]
)
def test_i_paid_counts_the_pocket_less_confirmed_returns(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decision: str,
    pocket: str,
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, ৳300 of grocery money given and
          ৳500 of his pocket, returned for a ৳350 plug, ৳450 back; the
          return is confirmed, or waits
    WHEN  his I paid for November is worked out
    THEN  a confirmed return leaves ৳50 of his pocket; a waiting one leaves
          ৳500, and nothing waiting
    """
    wire_id = marufs_split_wire(session, flat, funds, clock)
    data = a_plug_for(session, flat.maruf)
    service.record_return(session, flat.maruf, wire_id, data, clock())
    if decision == "confirmed":
        confirm(session, flat.rabbi, data.id, clock())

    paid = service.paid_by(session, flat.maruf, date(2026, 11, 1))

    assert (paid.pocket, paid.waiting) == (Decimal(pocket), Decimal("0.00"))


def test_an_earlier_returns_pocket_part_is_used_before_the_next(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, ৳300 of grocery money given and
          ৳500 of his pocket, with a waiting return of ৳400, all his pocket's
    WHEN  he returns ৳300 more
    THEN  ৳100 of it is his pocket's, the rest of it, and ৳200 the money
          given's
    """
    wire_id = marufs_split_wire(session, flat, funds, clock)
    first = a_return(session, flat.maruf, returned=Decimal(400))
    service.record_return(session, flat.maruf, wire_id, first, clock())
    data = a_return(session, flat.maruf, returned=Decimal(300))

    saved, _ = service.record_return(session, flat.maruf, wire_id, data, clock())

    assert (saved.pocket_part, saved.shared_part) == (Decimal(100), Decimal(200))


def test_an_entrys_page_says_how_much_of_its_pocket_part_is_left(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, ৳300 of grocery money given and
          ৳500 of his pocket, with a waiting return of ৳400
    WHEN  he opens the wire's page
    THEN  ৳100 of its pocket part is left
    """
    wire_id = marufs_split_wire(session, flat, funds, clock)
    data = a_return(session, flat.maruf, returned=Decimal(400))
    service.record_return(session, flat.maruf, wire_id, data, clock())

    page = service.read_entry(session, flat.maruf, wire_id)

    assert page.pocket_left == Decimal("100.00")


def an_entry_of(
    case: str, session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> uuid.UUID:
    """One entry of Our Flat that isn't confirmed groceries or a bill paid on
    the spot, named by ``case``; its id."""
    holding(session, funds, flat.rabbi, "2000", clock)
    if case in ("waiting groceries", "rejected groceries", "deleted groceries"):
        entry_id = maruf_waiting(session, flat, clock)
        if case == "rejected groceries":
            reject(session, flat.rabbi, entry_id, clock())
        if case == "deleted groceries":
            deleted = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
            service.delete_entry(session, flat.rabbi, entry_id, deleted, clock())
        return entry_id
    if case == "a payment toward a bill":
        holds_home_fund(session, funds, flat.rabbi, "3000", clock)
        bill_id = cooks_bill(session, flat, clock)
        paid, _ = service.record_bill_payment(
            session, flat.rabbi, toward(session, flat.rabbi, bill_id, "1000"), clock()
        )
        return paid.id
    if case == "money put in":
        put_in = money_in(a_receipt(session, flat.maruf), funds, flat.rabbi)
        saved, _ = service.record_fund_in(session, flat.maruf, put_in, clock())
        return saved.id
    if case == "money given":
        return give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock()).id
    if case == "a handover":
        sent = handover(funds.grocery.id, flat.hijam)
        saved, _ = service.record_handover(session, flat.rabbi, sent, clock())
        return saved.id
    wire_id = marufs_confirmed(session, flat, clock)
    returned, _ = service.record_return(
        session, flat.rabbi, wire_id, a_return(session, flat.rabbi), clock()
    )
    return returned.id


@pytest.mark.parametrize(
    "case",
    [
        "waiting groceries",
        "rejected groceries",
        "deleted groceries",
        "a payment toward a bill",
        "money put in",
        "money given",
        "a handover",
        "a return",
    ],
)
def test_a_return_on_anything_but_bought_groceries_or_bills_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, case: str
) -> None:
    """
    GIVEN waiting, rejected or deleted groceries; a payment toward the
          cook's bill; money put in, given or handed over; or a return
    WHEN  Rabbi (owner) records a return of ৳100 of it
    THEN  it is refused with 400 and nothing is saved
    """
    entry_id = an_entry_of(case, session, flat, funds, clock)
    data = a_return(session, flat.rabbi, returned=Decimal(100))

    with pytest.raises(HTTPException) as refused:
        service.record_return(session, flat.rabbi, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Only confirmed groceries or a bill paid on the spot can be returned.",
    )
    assert session.get(Entry, data.id) is None


@pytest.mark.parametrize(
    ("who", "offered"),
    [("Maruf", True), ("Rabbi", True), ("Hijam", True), ("Shusil", False)],
    ids=["the payer", "the owner", "a manager", "another member"],
)
def test_can_return_is_offered_to_the_payer_the_owner_and_managers(
    session: Session, flat: Flat, clock: MovableClock, who: str, offered: bool
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire; Shusil is another member
    WHEN  Maruf, Rabbi (owner), Hijam (manager) or Shusil opens it
    THEN  it offers a return to all but Shusil
    """
    shusil = new_member(session, flat.home_id, "Shusil", "+8801711000111")
    viewer = {
        "Maruf": flat.maruf,
        "Rabbi": flat.rabbi,
        "Hijam": flat.hijam,
        "Shusil": shusil,
    }[who]
    wire_id = marufs_confirmed(session, flat, clock)

    page = service.read_entry(session, viewer, wire_id)

    assert page.can_return is offered


@pytest.mark.parametrize("case", ["all of it returned", "a payment toward a bill"])
def test_can_return_isnt_offered_with_nothing_left_or_on_a_bill_owed(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, case: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire with a waiting return of all of it;
          or Rabbi's (owner) payment toward the cook's bill
    WHEN  Rabbi opens it
    THEN  it offers no return
    """
    if case == "all of it returned":
        entry_id = marufs_confirmed(session, flat, clock)
        whole = a_return(session, flat.maruf, returned=Decimal(800))
        service.record_return(session, flat.maruf, entry_id, whole, clock())
    else:
        entry_id = an_entry_of(case, session, flat, funds, clock)

    page = service.read_entry(session, flat.rabbi, entry_id)

    assert page.can_return is False


def test_a_return_says_what_kind_of_entry_it_returns(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳800 of wire, with a waiting return of ৳200
    WHEN  Rabbi (owner) reads what waits for him
    THEN  the return says it is on groceries, for Needs you's line
    """
    wire_id = marufs_confirmed(session, flat, clock)
    data = a_return(session, flat.maruf)
    service.record_return(session, flat.maruf, wire_id, data, clock())

    waiting = service.waiting_for(session, flat.rabbi)

    kinds = {entry.id: entry.original_kind for entry in waiting}
    assert kinds[data.id] == EntryKind.GROCERY


# Corrections (Phase 5, group 7).


def a_correction(
    session: Session, sender: Membership, **changes: Any
) -> GroceryCorrectionIn:
    """Groceries corrected to ৳430 of eggs and bread today from the pocket,
    with a new receipt ``sender`` uploaded, "Receipt says 430", with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "kind": "grocery",
        "occurred_on": TODAY,
        "amount": Decimal("430.00"),
        "items": "Eggs, bread",
        "receipt_id": a_receipt(session, sender).id,
        "paid_from": PaidFrom.POCKET,
        "reason": "Receipt says 430",
    }
    return GroceryCorrectionIn(**(fields | changes))


def test_a_members_correction_waits_as_a_new_version(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread from his pocket
    WHEN  he sends a correction to ৳430 with a new receipt
    THEN  a new grocery entry of ৳430 waits, sent by him and naming the
          entry; the entry stays confirmed
    """
    entry_id = marufs_confirmed(
        session, flat, clock, amount=Decimal("340.00"), items="Eggs, bread"
    )
    data = a_correction(session, flat.maruf)

    saved, created = service.record_correction(
        session, flat.maruf, entry_id, data, clock()
    )

    assert created
    assert (saved.kind, saved.status) == (EntryKind.GROCERY, EntryStatus.WAITING)
    assert (saved.original_id, saved.created_by) == (entry_id, "Maruf")
    assert (saved.amount, saved.pocket_part, saved.note) == (
        Decimal("430.00"),
        Decimal("430.00"),
        "Eggs, bread",
    )
    assert service.read_entry(session, flat.maruf, entry_id).status == (
        EntryStatus.CONFIRMED
    )


NOVEMBER = date(2026, 11, 1)


@pytest.mark.parametrize(
    ("paid_from", "reader"),
    [
        (PaidFrom.POCKET, "the month's groceries total"),
        (PaidFrom.HELD, "the grocery fund cash he holds"),
        (PaidFrom.GIVEN, "the money given left to him"),
        (PaidFrom.POCKET, "his waiting on Home's I paid"),
    ],
)
def test_a_waiting_correction_counts_nowhere(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    paid_from: PaidFrom,
    reader: str,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳1,000 of it; Rabbi gave
          him ৳500; he bought ৳300 of eggs and bread, confirmed
    WHEN  he sends a correction of them, paid as they were
    THEN  what the month, his cash and his I paid read doesn't change
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "1000", clock)
    holding(session, funds, flat.rabbi, "1000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    fund_id = None if paid_from == PaidFrom.POCKET else funds.grocery.id
    entry_id = marufs_confirmed(
        session,
        flat,
        clock,
        amount=Decimal(300),
        paid_from=paid_from,
        fund_id=fund_id,
    )
    read = {
        "the month's groceries total": lambda: service.confirmed_groceries(
            session, flat.home_id, NOVEMBER
        ),
        "the grocery fund cash he holds": lambda: service.held_cash(
            session, funds.grocery.id, flat.maruf.id
        ),
        "the money given left to him": lambda: service.given_cash(
            session, funds.grocery.id, flat.maruf.id
        ),
        "his waiting on Home's I paid": lambda: (
            service.paid_by(session, flat.maruf, NOVEMBER).waiting
        ),
    }[reader]
    before = read()

    data = a_correction(
        session,
        flat.maruf,
        amount=Decimal(300),
        paid_from=paid_from,
        fund_id=fund_id,
    )
    service.record_correction(session, flat.maruf, entry_id, data, clock())

    assert read() == before


def test_a_waiting_correction_of_a_bill_paid_counts_nowhere(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Shusil keeps the home fund and paid ৳1,000 of the cook's bill from
          it, which Rabbi confirmed
    WHEN  she sends a correction of it
    THEN  the bill waits on nothing more
    """
    shusil = shusil_keeps_the_home_fund(session, flat, funds, clock)
    bill_id = cooks_bill(session, flat, clock)
    paid, _ = service.record_bill_payment(
        session, shusil, toward(session, shusil, bill_id, "1000"), clock()
    )
    confirm(session, flat.rabbi, paid.id, clock())

    data = BillCorrectionIn(
        id=uuid.uuid7(),
        kind="bill",
        occurred_on=TODAY,
        amount=Decimal(1000),
        receipt_id=a_receipt(session, shusil).id,
        paid_from=PaidFrom.HELD,
        fund_id=funds.home.id,
        reason="Wrong receipt",
    )
    service.record_correction(session, shusil, paid.id, data, clock())

    _, waiting = service.paid_on_bills(session, [bill_id])
    assert waiting[bill_id] == 0


def test_a_payment_ins_correction_waits_for_its_holder(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's ৳1,000 put in the grocery fund, received by Hijam, who
          confirmed it
    WHEN  Maruf sends a correction of it to ৳1,200
    THEN  it waits on Hijam's Needs you, and Rabbi may not confirm it
    """
    keeps(session, funds.grocery.id, flat.hijam)
    data = money_in(
        a_receipt(session, flat.maruf), funds, flat.hijam, amount=Decimal(1000)
    )
    paid, _ = service.record_fund_in(session, flat.maruf, data, clock())
    confirm(session, flat.hijam, paid.id, clock())

    correction, _ = service.record_correction(
        session,
        flat.maruf,
        paid.id,
        FundInCorrectionIn(
            id=uuid.uuid7(),
            kind="fund_in",
            occurred_on=TODAY,
            amount=Decimal(1200),
            receipt_id=a_receipt(session, flat.maruf).id,
            holder_id=flat.hijam.id,
            reason="Gave 1,200",
        ),
        clock(),
    )

    assert [each.id for each in service.waiting_for(session, flat.hijam)] == [
        correction.id
    ]
    with pytest.raises(HTTPException) as refused:
        confirm(session, flat.rabbi, correction.id, clock())
    assert refused.value.status_code == 403


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        ("a new amount with the old receipt", "A new amount needs a new receipt."),
        (
            "a receipt already on another entry",
            "That receipt is already on another entry.",
        ),
        ("a new date with the old receipt", None),
    ],
)
def test_a_members_correction_checks_its_receipt(
    session: Session, flat: Flat, clock: MovableClock, change: str, refusal: str | None
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread, and his other groceries
    WHEN  he sends a correction with the receipt it names
    THEN  a new amount needs a new receipt, another entry's receipt is
          refused, and a new date keeps the old one
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    old_receipt = service.read_entry(session, flat.maruf, entry_id).receipt_id
    other_id = marufs_confirmed(session, flat, clock)
    receipt_id, amount, occurred_on = {
        "a new amount with the old receipt": (old_receipt, Decimal(430), TODAY),
        "a receipt already on another entry": (
            service.read_entry(session, flat.maruf, other_id).receipt_id,
            Decimal(430),
            TODAY,
        ),
        "a new date with the old receipt": (
            old_receipt,
            Decimal(340),
            TODAY - timedelta(days=1),
        ),
    }[change]
    data = a_correction(
        session,
        flat.maruf,
        receipt_id=receipt_id,
        amount=amount,
        occurred_on=occurred_on,
    )

    if refusal is None:
        saved, _ = service.record_correction(
            session, flat.maruf, entry_id, data, clock()
        )
        assert (saved.receipt_id, saved.occurred_on) == (old_receipt, occurred_on)
        return
    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.maruf, entry_id, data, clock())
    assert (refused.value.status_code, refused.value.detail) == (400, refusal)


def test_a_correction_sent_twice_is_saved_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf sent a correction of his confirmed ৳340 of eggs and bread
    WHEN  he sends it again with the same id, then another with an id his
          other groceries use
    THEN  the first is the same correction, not saved again; the second is
          refused
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    other_id = marufs_confirmed(session, flat, clock)
    data = a_correction(session, flat.maruf)
    first, _ = service.record_correction(session, flat.maruf, entry_id, data, clock())

    again, created = service.record_correction(
        session, flat.maruf, entry_id, data, clock()
    )

    assert (again.id, created) == (first.id, False)
    with pytest.raises(HTTPException) as refused:
        service.record_correction(
            session,
            flat.maruf,
            entry_id,
            a_correction(session, flat.maruf, id=other_id),
            clock(),
        )
    assert refused.value.status_code == 409


def test_an_entry_says_its_pending_correction(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread
    WHEN  he sends a correction to ৳430, then corrects two more groceries
    THEN  Expenses lists the entry with its pending ৳430, not the correction
          itself, and so does its page; Expenses takes as many queries with
          three pending corrections as with one
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))

    correction, _ = service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )

    def read() -> EntriesOut:
        return service.month_entries(session, flat.maruf, NOVEMBER, clock())

    pending = PendingCorrectionOut(id=correction.id, amount=Decimal("430.00"))
    assert [(each.id, each.pending_correction) for each in read().entries] == [
        (entry_id, pending)
    ]
    page = service.read_entry(session, flat.maruf, entry_id)
    assert page.pending_correction == pending
    before = queries_of(session, read)
    for _ in range(2):
        other_id = marufs_confirmed(session, flat, clock)
        data = a_correction(session, flat.maruf)
        service.record_correction(session, flat.maruf, other_id, data, clock())
    assert queries_of(session, read) == before


def test_a_correction_says_the_amount_it_replaces(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread, and ৳860 of wire
    WHEN  he sends a correction of the eggs to ৳430, and Rabbi corrects the
          wire to ৳680
    THEN  Rabbi's Needs you lists Maruf's with the ৳340 it replaces, and
          Maruf's Your entries lists Rabbi's with the ৳860
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    wire_id = marufs_confirmed(session, flat, clock, amount=Decimal(860))

    service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )
    data = a_correction(session, flat.rabbi, amount=Decimal(680))
    service.record_correction(session, flat.rabbi, wire_id, data, clock())

    assert [
        (each.amount, each.previous_amount)
        for each in service.waiting_for(session, flat.rabbi)
    ] == [(Decimal("430.00"), Decimal("340.00"))]
    assert [
        (each.amount, each.previous_amount)
        for each in service.entry_updates(session, flat.maruf, clock())
    ] == [(Decimal("680.00"), Decimal("860.00"))]


def test_confirming_a_correction_replaces_its_entry(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳1,000 of it; his
          confirmed ৳340 of eggs and bread took ৳300 of it and ৳40 of his
          pocket; he sent a correction to ৳430
    WHEN  Rabbi confirms the correction
    THEN  it counts and the entry is replaced: November's groceries are
          ৳430, and his cash lost only the correction's ৳300
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "1000", clock)
    split = {
        "paid_from": PaidFrom.HELD,
        "fund_id": funds.grocery.id,
        "with_pocket": True,
        "shared_part": Decimal(300),
    }
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"), **split)
    sent, _ = service.record_correction(
        session,
        flat.maruf,
        entry_id,
        a_correction(session, flat.maruf, **split),
        clock(),
    )

    confirm(session, flat.rabbi, sent.id, clock())

    assert service.read_entry(session, flat.rabbi, sent.id).status == (
        EntryStatus.CONFIRMED
    )
    assert service.read_entry(session, flat.rabbi, entry_id).status == (
        EntryStatus.REPLACED
    )
    assert service.confirmed_groceries(session, flat.home_id, NOVEMBER) == Decimal(
        "430.00"
    )
    assert service.held_cash(session, funds.grocery.id, flat.maruf.id) == Decimal(
        "700.00"
    )


@pytest.mark.parametrize("ending", ["rejected by Rabbi", "withdrawn by Maruf"])
def test_a_rejected_or_withdrawn_correction_leaves_its_entry(
    session: Session, flat: Flat, clock: MovableClock, ending: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread, and his correction to ৳430
    WHEN  Rabbi rejects the correction, or Maruf withdraws it
    THEN  the entry counts as it was, with no correction pending
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    sent, _ = service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )

    if ending == "rejected by Rabbi":
        reject(session, flat.rabbi, sent.id, clock())
    else:
        service.withdraw_entry(session, flat.maruf, sent.id, clock())

    entry = service.read_entry(session, flat.maruf, entry_id)
    assert (entry.status, entry.pending_correction) == (EntryStatus.CONFIRMED, None)
    assert service.confirmed_groceries(session, flat.home_id, NOVEMBER) == Decimal(
        "340.00"
    )


@pytest.mark.parametrize("version", ["old", "new"])
def test_an_entrys_history_lists_every_version(
    session: Session, flat: Flat, clock: MovableClock, version: str
) -> None:
    """
    GIVEN Maruf's ৳340 of eggs and bread, confirmed by Rabbi; Maruf's
          correction to ৳430, "Receipt says 430", confirmed by Rabbi
    WHEN  either version's page is read
    THEN  its history, latest first: Rabbi confirmed; Maruf corrected the
          amount ৳340 → ৳430 because the receipt says 430; Rabbi confirmed;
          Maruf created it
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    sent, _ = service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )
    confirm(session, flat.rabbi, sent.id, clock())

    page = service.read_entry(
        session, flat.maruf, entry_id if version == "old" else sent.id
    )

    assert page.history is not None
    assert [(row.action, row.by) for row in page.history] == [
        (HistoryAction.CONFIRMED, flat.rabbi.name),
        (HistoryAction.CORRECTED, flat.maruf.name),
        (HistoryAction.CONFIRMED, flat.rabbi.name),
        (HistoryAction.CREATED, flat.maruf.name),
    ]
    corrected = page.history[1]
    assert corrected.note == "Receipt says 430"
    assert ChangeOut(field=EntryField.AMOUNT, old="340.00", new="430.00") in (
        corrected.changes
    )


def test_my_rejected_correction_is_on_my_updates(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread, and his correction to ৳430
    WHEN  Rabbi rejects the correction as Amount doesn't match
    THEN  Maruf's Your entries lists it with that reason
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    sent, _ = service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )

    reject(session, flat.rabbi, sent.id, clock())

    assert [
        (each.id, each.reject_reason)
        for each in service.entry_updates(session, flat.maruf, clock())
    ] == [(sent.id, RejectReason.AMOUNT_MISMATCH)]


@pytest.mark.parametrize(
    "change", ["another Paid from", "another shared part", "another holder"]
)
def test_a_members_correction_keeps_where_it_was_paid_from(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, change: str
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳1,000 of it; his
          confirmed ৳340 of groceries took ৳300 of it and ৳40 of his pocket;
          his ৳1,000 put in, received by Hijam, confirmed
    WHEN  he corrects the groceries to another Paid from or shared part, or
          the money put in to another holder
    THEN  it is refused and nothing is saved
    """
    keeps(session, funds.grocery.id, flat.maruf)
    keeps(session, funds.grocery.id, flat.hijam)
    holding(session, funds, flat.maruf, "1000", clock)
    split: dict[str, Any] = {
        "paid_from": PaidFrom.HELD,
        "fund_id": funds.grocery.id,
        "with_pocket": True,
        "shared_part": Decimal(300),
    }
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"), **split)
    paid, _ = service.record_fund_in(
        session,
        flat.maruf,
        money_in(
            a_receipt(session, flat.maruf), funds, flat.hijam, amount=Decimal(1000)
        ),
        clock(),
    )
    confirm(session, flat.hijam, paid.id, clock())
    data: CorrectionIn
    if change == "another holder":
        entry_id = paid.id
        data = FundInCorrectionIn(
            id=uuid.uuid7(),
            kind="fund_in",
            occurred_on=TODAY,
            amount=Decimal(1000),
            receipt_id=a_receipt(session, flat.maruf).id,
            holder_id=flat.maruf.id,
            reason="Gave it to myself",
        )
    elif change == "another Paid from":
        data = a_correction(session, flat.maruf, paid_from=PaidFrom.POCKET)
    else:
        data = a_correction(
            session, flat.maruf, **(split | {"shared_part": Decimal(200)})
        )

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.maruf, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "A correction keeps where it was paid from and who got it.",
    )
    assert session.get(Entry, data.id) is None


def test_a_members_new_amount_moves_the_pocket_part(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and holds ৳1,000 of it; his
          confirmed ৳800 of wire took ৳300 of it and ৳500 of his pocket
    WHEN  he corrects it to ৳700, keeping the ৳300
    THEN  the correction's shared part stays ৳300 and its pocket part is ৳400
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "1000", clock)
    split: dict[str, Any] = {
        "paid_from": PaidFrom.HELD,
        "fund_id": funds.grocery.id,
        "with_pocket": True,
        "shared_part": Decimal(300),
    }
    entry_id = marufs_confirmed(session, flat, clock, **split)

    sent, _ = service.record_correction(
        session,
        flat.maruf,
        entry_id,
        a_correction(session, flat.maruf, amount=Decimal(700), **split),
        clock(),
    )

    assert (sent.shared_part, sent.pocket_part) == (
        Decimal("300.00"),
        Decimal("400.00"),
    )


@pytest.mark.parametrize("corrector", ["rabbi", "hijam"])
def test_a_correction_by_the_owner_or_a_manager_counts_at_once(
    session: Session, flat: Flat, clock: MovableClock, corrector: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread
    WHEN  Rabbi (owner) or Hijam (manager) corrects it to ৳430
    THEN  the correction is saved confirmed, the entry is replaced, and
          November's groceries are ৳430 at once
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    staff = getattr(flat, corrector)

    sent, _ = service.record_correction(
        session, staff, entry_id, a_correction(session, staff), clock()
    )

    assert sent.status == EntryStatus.CONFIRMED
    assert service.read_entry(session, staff, entry_id).status == (EntryStatus.REPLACED)
    assert service.confirmed_groceries(session, flat.home_id, NOVEMBER) == Decimal(
        "430.00"
    )


@pytest.mark.parametrize(("amount", "saved"), [("500", True), ("600", False)])
def test_the_owners_correction_checks_the_cap_without_the_old_version(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    amount: str,
    saved: bool,
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and held ৳500 of it; his confirmed
          ৳400 of groceries took ৳400 of it
    WHEN  Rabbi corrects them to ৳500, or ৳600, all from the grocery fund
    THEN  ৳500 is saved, Maruf holding nothing; ৳600 is more than he holds
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "500", clock)
    entry_id = marufs_confirmed(
        session,
        flat,
        clock,
        amount=Decimal(400),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
    )
    data = a_correction(
        session,
        flat.rabbi,
        amount=Decimal(amount),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
    )

    if saved:
        service.record_correction(session, flat.rabbi, entry_id, data, clock())
        assert service.held_cash(session, funds.grocery.id, flat.maruf.id) == 0
        return
    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.rabbi, entry_id, data, clock())
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't save: not enough money.",
    )


def test_the_owner_may_keep_the_receipt_for_a_new_amount(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread
    WHEN  Rabbi corrects it to ৳430 with the same receipt
    THEN  the correction is saved with it
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    receipt_id = service.read_entry(session, flat.rabbi, entry_id).receipt_id

    sent, _ = service.record_correction(
        session,
        flat.rabbi,
        entry_id,
        a_correction(session, flat.rabbi, receipt_id=receipt_id),
        clock(),
    )

    assert (sent.amount, sent.receipt_id) == (Decimal("430.00"), receipt_id)


@pytest.mark.parametrize("paid", ["on the spot", "toward a bill"])
def test_a_bill_paid_on_the_spot_may_change_its_category(
    session: Session, flat: Flat, clock: MovableClock, paid: str
) -> None:
    """
    GIVEN Rabbi's confirmed ৳300 of bulbs paid on the spot as Household, or
          ৳300 toward the cook's bill, both from his pocket
    WHEN  Hijam (manager) corrects it to the Repairs category
    THEN  the bulbs are saved as Repairs; the payment toward the bill is
          refused
    """
    household = a_category(session, flat.home_id, "Household", BillClass.POSTPAID)
    repairs = a_category(session, flat.home_id, "Repairs", BillClass.POSTPAID)
    changes: dict[str, Any] = {"amount": Decimal(300), "note": "Bulbs"}
    if paid == "toward a bill":
        changes |= {
            "bill_category_id": None,
            "bill_id": cooks_bill(session, flat, clock),
        }
    entry, _ = service.record_bill_payment(
        session,
        flat.rabbi,
        bill_paid(a_receipt(session, flat.rabbi), household, **changes),
        clock(),
    )
    data = BillCorrectionIn(
        id=uuid.uuid7(),
        kind="bill",
        occurred_on=TODAY,
        amount=Decimal(300),
        note="Bulbs",
        receipt_id=a_receipt(session, flat.hijam).id,
        paid_from=PaidFrom.POCKET,
        bill_category_id=repairs.id,
        reason="Repairs, not household",
    )

    if paid == "on the spot":
        sent, _ = service.record_correction(
            session, flat.hijam, entry.id, data, clock()
        )
        assert sent.bill_category is not None
        assert sent.bill_category.name == "Repairs"
        page = service.read_entry(session, flat.hijam, sent.id)
        assert page.history is not None
        category = ChangeOut(
            field=EntryField.BILL_CATEGORY, old="Household", new="Repairs"
        )
        assert category in page.history[0].changes
        return
    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.hijam, entry.id, data, clock())
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "A payment toward a bill keeps its bill's category.",
    )


def test_a_correction_by_someone_else_is_on_my_updates(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳860 of wire
    WHEN  Rabbi corrects it to ৳680
    THEN  Maruf's Your entries lists the correction; Rabbi's doesn't
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal(860))

    sent, _ = service.record_correction(
        session,
        flat.rabbi,
        entry_id,
        a_correction(session, flat.rabbi, amount=Decimal(680)),
        clock(),
    )

    assert [
        each.id for each in service.entry_updates(session, flat.maruf, clock())
    ] == [sent.id]
    assert service.entry_updates(session, flat.rabbi, clock()) == []


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        ("a bill paid from the grocery fund", "Maruf doesn't hold the grocery fund."),
        ("money put in received by Maruf", "Maruf doesn't hold the grocery fund."),
    ],
)
def test_the_owners_correction_follows_its_kinds_rules(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    change: str,
    refusal: str,
) -> None:
    """
    GIVEN Maruf's confirmed ৳300 of bulbs paid on the spot from his pocket,
          and his ৳1,000 put in the grocery fund, received by Hijam
    WHEN  Rabbi corrects the bulbs to come from the grocery fund, or the
          money put in to Maruf, who doesn't keep the grocery fund
    THEN  it is refused, as when they were saved
    """
    keeps(session, funds.grocery.id, flat.hijam)
    if change == "money put in received by Maruf":
        paid, _ = service.record_fund_in(
            session,
            flat.maruf,
            money_in(
                a_receipt(session, flat.maruf), funds, flat.hijam, amount=Decimal(1000)
            ),
            clock(),
        )
        confirm(session, flat.hijam, paid.id, clock())
        entry_id = paid.id
        data: CorrectionIn = FundInCorrectionIn(
            id=uuid.uuid7(),
            kind="fund_in",
            occurred_on=TODAY,
            amount=Decimal(1000),
            receipt_id=a_receipt(session, flat.rabbi).id,
            holder_id=flat.maruf.id,
            reason="He kept it",
        )
    else:
        household = a_category(session, flat.home_id, "Household", BillClass.POSTPAID)
        bulbs, _ = service.record_bill_payment(
            session,
            flat.maruf,
            bill_paid(a_receipt(session, flat.maruf), household, amount=Decimal(300)),
            clock(),
        )
        confirm(session, flat.rabbi, bulbs.id, clock())
        entry_id = bulbs.id
        data = BillCorrectionIn(
            id=uuid.uuid7(),
            kind="bill",
            occurred_on=TODAY,
            amount=Decimal(300),
            note="Bulbs",
            receipt_id=a_receipt(session, flat.rabbi).id,
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
            reason="Paid from the fund",
        )

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.rabbi, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, refusal)


@pytest.mark.parametrize("second", ["maruf", "rabbi"])
def test_only_one_correction_waits_at_a_time(
    session: Session, flat: Flat, clock: MovableClock, second: str
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread, and his correction to
          ৳430 waiting
    WHEN  he sends another, or Rabbi corrects it
    THEN  it is refused while the first waits
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )
    sender = getattr(flat, second)
    data = a_correction(session, sender, amount=Decimal(450))

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, sender, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "Only one correction can wait at a time.",
    )


def test_a_corrected_entry_is_corrected_again_from_its_first(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳340 of eggs and bread, which Rabbi corrected
          to ৳430
    WHEN  Rabbi corrects the ৳430 to ৳450
    THEN  the new version names the first entry; both older versions are
          replaced and only the ৳450 counts
    """
    entry_id = marufs_confirmed(session, flat, clock, amount=Decimal("340.00"))
    first, _ = service.record_correction(
        session, flat.rabbi, entry_id, a_correction(session, flat.rabbi), clock()
    )

    second, _ = service.record_correction(
        session,
        flat.rabbi,
        first.id,
        a_correction(session, flat.rabbi, amount=Decimal(450)),
        clock(),
    )

    assert second.original_id == entry_id
    assert [
        service.read_entry(session, flat.rabbi, each).status
        for each in (entry_id, first.id, second.id)
    ] == [EntryStatus.REPLACED, EntryStatus.REPLACED, EntryStatus.CONFIRMED]
    assert service.confirmed_groceries(session, flat.home_id, NOVEMBER) == Decimal(
        "450.00"
    )


@pytest.mark.parametrize(
    ("how", "amount", "saved"),
    [
        ("Rabbi corrects it", 700, False),
        ("Hijam confirms Maruf's correction", 700, False),
        ("Rabbi corrects it", 800, True),
    ],
)
def test_lowering_a_payment_in_cant_take_its_holder_below_0(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    how: str,
    amount: int,
    saved: bool,
) -> None:
    """
    GIVEN Hijam keeps the grocery fund and received Maruf's ৳1,000 put in,
          confirmed; Hijam spent ৳800 of it on groceries
    WHEN  Rabbi corrects the ৳1,000 to ৳700 or ৳800, or Hijam confirms
          Maruf's correction to ৳700, sent before he spent it
    THEN  ৳700 is refused, as Hijam would hold less than ৳0; ৳800 is saved,
          leaving him ৳0
    """
    keeps(session, funds.grocery.id, flat.hijam)
    paid, _ = service.record_fund_in(
        session,
        flat.maruf,
        money_in(
            a_receipt(session, flat.maruf), funds, flat.hijam, amount=Decimal(1000)
        ),
        clock(),
    )
    confirm(session, flat.hijam, paid.id, clock())
    sender = flat.maruf if how.startswith("Hijam") else flat.rabbi
    data = FundInCorrectionIn(
        id=uuid.uuid7(),
        kind="fund_in",
        occurred_on=TODAY,
        amount=Decimal(amount),
        receipt_id=a_receipt(session, sender).id,
        holder_id=flat.hijam.id,
        reason="Gave less",
    )
    if how.startswith("Hijam"):
        service.record_correction(session, flat.maruf, paid.id, data, clock())
    spent = groceries(
        a_receipt(session, flat.hijam),
        amount=Decimal(800),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
    )
    service.record_groceries(session, flat.hijam, spent, clock())

    def act() -> None:
        if how.startswith("Hijam"):
            confirm(session, flat.hijam, data.id, clock())
        else:
            service.record_correction(session, flat.rabbi, paid.id, data, clock())

    if saved:
        act()
        assert service.held_cash(session, funds.grocery.id, flat.hijam.id) == 0
        return
    with pytest.raises(HTTPException) as refused:
        act()
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        f"{flat.hijam.name} would hold less than ৳0.",
    )


@pytest.mark.parametrize(
    ("how", "amount", "saved"),
    [
        ("Hijam corrects it", 2600, False),
        ("Hijam confirms Maruf's correction", 2000, False),
        ("Hijam corrects it", 2500, True),
    ],
)
def test_a_correction_cant_pay_more_than_is_left_of_its_bill(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    how: str,
    amount: int,
    saved: bool,
) -> None:
    """
    GIVEN Maruf's confirmed ৳1,000 toward the cook's ৳2,500 from his pocket
    WHEN  Hijam corrects it to ৳2,600 or ৳2,500, or confirms Maruf's
          correction to ৳2,000 after Rabbi paid ৳1,000 more
    THEN  more than is left without the old version is refused; ৳2,500 is
          saved
    """
    bill_id = cooks_bill(session, flat, clock)

    def pay(payer: Membership) -> uuid.UUID:
        data = BillPaymentIn(
            id=uuid.uuid7(),
            occurred_on=TODAY,
            amount=Decimal(1000),
            bill_id=bill_id,
            receipt_id=a_receipt(session, payer).id,
            paid_from=PaidFrom.POCKET,
        )
        return service.record_bill_payment(session, payer, data, clock())[0].id

    entry_id = pay(flat.maruf)
    confirm(session, flat.rabbi, entry_id, clock())
    confirming = how.startswith("Hijam confirms")
    sender = flat.maruf if confirming else flat.hijam
    data = BillCorrectionIn(
        id=uuid.uuid7(),
        kind="bill",
        occurred_on=TODAY,
        amount=Decimal(amount),
        receipt_id=a_receipt(session, sender).id,
        paid_from=PaidFrom.POCKET,
        reason="Paid more",
    )
    if confirming:
        service.record_correction(session, flat.maruf, entry_id, data, clock())
        pay(flat.rabbi)

    def act() -> None:
        if confirming:
            confirm(session, flat.hijam, data.id, clock())
        else:
            service.record_correction(session, flat.hijam, entry_id, data, clock())

    if saved:
        act()
        assert service.paid_on_bills(session, [bill_id])[0][bill_id] == 2500
        return
    with pytest.raises(HTTPException) as refused:
        act()
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't pay more than is left of this bill.",
    )


@pytest.mark.parametrize(
    ("wrong", "status", "refusal"),
    [
        ("tomorrow", 400, "A correction can't be dated after today."),
        ("rent", 400, "Money put into the grocery fund has no purpose."),
        ("a contact who left", 400, "Rahima Begum has left; choose a current contact."),
        ("another kind", 409, "This correction is for another kind of entry."),
    ],
)
def test_a_correction_follows_the_rules_its_entry_was_saved_with(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    wrong: str,
    status: int,
    refusal: str,
) -> None:
    """
    GIVEN Maruf's confirmed groceries, ৳1,000 put in the grocery fund and
          ৳1,050 of electricity paid on the spot
    WHEN  he corrects the groceries to tomorrow or as a bill, the payment as
          rent, or the electricity as paid to someone who left
    THEN  each is refused, as when they were saved
    """
    keeps(session, funds.grocery.id, flat.hijam)
    groceries_id = marufs_confirmed(session, flat, clock)
    receipt_id = a_receipt(session, flat.maruf).id
    bill = {
        "id": uuid.uuid7(),
        "kind": "bill",
        "occurred_on": TODAY,
        "amount": Decimal(1050),
        "note": "November top-up",
        "receipt_id": receipt_id,
        "paid_from": PaidFrom.POCKET,
        "reason": "Wrong receipt",
    }
    data: CorrectionIn
    if wrong == "tomorrow":
        entry_id = groceries_id
        tomorrow = TODAY + timedelta(days=1)
        data = a_correction(session, flat.maruf, occurred_on=tomorrow)
    elif wrong == "another kind":
        entry_id = groceries_id
        data = BillCorrectionIn.model_validate(bill)
    elif wrong == "rent":
        paid = money_in(a_receipt(session, flat.maruf), funds, flat.hijam)
        entry_id = service.record_fund_in(session, flat.maruf, paid, clock())[0].id
        confirm(session, flat.hijam, entry_id, clock())
        data = FundInCorrectionIn(
            id=uuid.uuid7(),
            kind="fund_in",
            occurred_on=TODAY,
            amount=Decimal(2000),
            receipt_id=receipt_id,
            holder_id=flat.hijam.id,
            paid_for=PaidFor.RENT,
            reason="It was rent",
        )
    else:
        electricity = a_category(session, flat.home_id, "Electricity")
        sent = bill_paid(a_receipt(session, flat.maruf), electricity)
        entry_id = service.record_bill_payment(session, flat.maruf, sent, clock())[0].id
        confirm(session, flat.rabbi, entry_id, clock())
        left = a_contact(session, flat.home_id, ended_on=TODAY - timedelta(days=1))
        data = BillCorrectionIn.model_validate(bill | {"paid_to_contact_id": left.id})

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.maruf, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (status, refusal)


def test_a_correction_of_a_bill_paid_by_someone_else_is_on_my_updates(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed ৳1,050 of electricity paid on the spot
    WHEN  Rabbi corrects it to ৳1,000
    THEN  Maruf's Your entries lists the correction
    """
    electricity = a_category(session, flat.home_id, "Electricity")
    paid = bill_paid(a_receipt(session, flat.maruf), electricity)
    entry_id = service.record_bill_payment(session, flat.maruf, paid, clock())[0].id
    confirm(session, flat.rabbi, entry_id, clock())
    data = BillCorrectionIn(
        id=uuid.uuid7(),
        kind="bill",
        occurred_on=TODAY,
        amount=Decimal(1000),
        note="November top-up",
        receipt_id=a_receipt(session, flat.rabbi).id,
        paid_from=PaidFrom.POCKET,
        reason="Receipt says 1,000",
    )

    service.record_correction(session, flat.rabbi, entry_id, data, clock())

    updates = service.entry_updates(session, flat.maruf, clock())
    assert [each.id for each in updates] == [data.id]


def test_a_member_cant_correct_someone_elses_entry(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN confirmed groceries Maruf (member) recorded for Hijam
    WHEN  Maruf corrects them
    THEN  it is refused: they are Hijam's, and Maruf isn't offered it
    """
    entry_id = marufs_confirmed(session, flat, clock, member_id=flat.hijam.id)
    data = a_correction(session, flat.maruf)

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.maruf, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only whose entry it is, the owner or a manager corrects it.",
    )
    assert not service.read_entry(session, flat.maruf, entry_id).can_correct
    assert service.read_entry(session, flat.hijam, entry_id).can_correct


@pytest.mark.parametrize(
    "entry",
    [
        "waiting",
        "rejected",
        "replaced",
        "money given",
        "a handover",
        "a return",
        "with a return",
    ],
)
def test_only_current_confirmed_groceries_bills_and_payments_are_corrected(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, entry: str
) -> None:
    """
    GIVEN an entry that waits, was rejected, was replaced or has a return,
          or money given, a handover or a return
    WHEN  Rabbi (owner) corrects it
    THEN  it is refused, and he isn't offered it
    """
    keeps(session, funds.grocery.id, flat.hijam)
    holding(session, funds, flat.rabbi, "2000", clock)
    if entry == "money given":
        given = give(funds, flat.maruf)
        entry_id = give_confirmed(session, flat.rabbi, given, clock()).id
    elif entry == "a handover":
        sent = handover(funds.grocery.id, flat.hijam)
        entry_id = service.record_handover(session, flat.rabbi, sent, clock())[0].id
        confirm(session, flat.hijam, entry_id, clock())
    elif entry in ("waiting", "rejected"):
        entry_id = maruf_waiting(session, flat, clock)
        if entry == "rejected":
            reject(session, flat.rabbi, entry_id, clock())
    else:
        entry_id = marufs_confirmed(session, flat, clock)
        if entry == "replaced":
            newer = a_correction(session, flat.rabbi)
            service.record_correction(session, flat.rabbi, entry_id, newer, clock())
        else:
            back = a_return(session, flat.maruf)
            service.record_return(session, flat.maruf, entry_id, back, clock())
            if entry == "a return":
                entry_id = back.id
                confirm(session, flat.rabbi, entry_id, clock())
    data = a_correction(session, flat.rabbi)

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.rabbi, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "An entry with a return can't be corrected."
        if entry == "with a return"
        else "Only confirmed groceries, bills paid and payments can be corrected.",
    )
    assert not service.read_entry(session, flat.rabbi, entry_id).can_correct


@pytest.mark.parametrize("status", ["waiting", "rejected"])
def test_a_correction_is_never_edited(
    session: Session, flat: Flat, clock: MovableClock, status: str
) -> None:
    """
    GIVEN Maruf's correction of his confirmed groceries, waiting or rejected
    WHEN  he edits it
    THEN  it is refused, and he isn't offered it
    """
    entry_id = marufs_confirmed(session, flat, clock)
    sent, _ = service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )
    if status == "rejected":
        reject(session, flat.rabbi, sent.id, clock())
    data = GroceryEditIn(
        kind="grocery",
        occurred_on=TODAY,
        amount=Decimal(450),
        items="Eggs, bread",
        receipt_id=a_receipt(session, flat.maruf).id,
        paid_from=PaidFrom.POCKET,
    )

    with pytest.raises(HTTPException) as refused:
        service.edit_groceries(session, flat.maruf, sent.id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "A correction isn't edited; withdraw it and send a new one.",
    )
    assert not service.read_entry(session, flat.maruf, sent.id).can_edit


def test_an_entry_with_a_waiting_correction_isnt_deleted_or_returned(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed groceries with a correction waiting
    WHEN  Rabbi deletes the entry or the correction, or Maruf returns some
    THEN  each is refused, and neither is offered
    """
    entry_id = marufs_confirmed(session, flat, clock)
    sent, _ = service.record_correction(
        session, flat.maruf, entry_id, a_correction(session, flat.maruf), clock()
    )
    twice = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
    waits = "A correction of this entry is waiting."

    with pytest.raises(HTTPException) as deleted:
        service.delete_entry(session, flat.rabbi, entry_id, twice, clock())
    with pytest.raises(HTTPException) as correction_deleted:
        service.delete_entry(session, flat.rabbi, sent.id, twice, clock())
    with pytest.raises(HTTPException) as returned:
        back = a_return(session, flat.maruf)
        service.record_return(session, flat.maruf, entry_id, back, clock())

    assert (deleted.value.status_code, deleted.value.detail) == (409, waits)
    assert correction_deleted.value.status_code == 409
    assert (returned.value.status_code, returned.value.detail) == (400, waits)
    page = service.read_entry(session, flat.rabbi, entry_id)
    assert (page.can_delete, page.can_return) == (False, False)
    assert not service.read_entry(session, flat.rabbi, sent.id).can_delete


def test_a_replaced_version_isnt_deleted(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed groceries, which Rabbi corrected
    WHEN  Rabbi deletes the replaced version, then the correction
    THEN  the first is refused and isn't offered; the second is deleted
    """
    entry_id = marufs_confirmed(session, flat, clock)
    sent, _ = service.record_correction(
        session, flat.rabbi, entry_id, a_correction(session, flat.rabbi), clock()
    )
    twice = DeleteIn(reason=DeleteReason.ENTERED_TWICE)

    with pytest.raises(HTTPException) as refused:
        service.delete_entry(session, flat.rabbi, entry_id, twice, clock())
    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "Only the version that counts can be deleted.",
    )
    assert not service.read_entry(session, flat.rabbi, entry_id).can_delete

    service.delete_entry(session, flat.rabbi, sent.id, twice, clock())
    assert service.confirmed_groceries(session, flat.home_id, NOVEMBER) == 0


def test_expenses_list_the_current_version(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed groceries of 21 November
    WHEN  Rabbi corrects them, still in November
    THEN  Expenses lists the new version, not the old
    """
    entry_id = marufs_confirmed(session, flat, clock)

    sent, _ = service.record_correction(
        session, flat.rabbi, entry_id, a_correction(session, flat.rabbi), clock()
    )

    listed = service.month_entries(session, flat.maruf, NOVEMBER, clock()).entries
    assert [each.id for each in listed] == [sent.id]


def test_a_replaced_version_names_its_current_one(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's confirmed groceries, corrected twice by Rabbi
    WHEN  each version's page is read
    THEN  both older ones name the last; the last names none
    """
    entry_id = marufs_confirmed(session, flat, clock)
    versions = [entry_id]
    for _ in range(2):
        data = a_correction(session, flat.rabbi)
        service.record_correction(session, flat.rabbi, versions[-1], data, clock())
        versions.append(data.id)

    current = versions[-1]
    assert [
        service.read_entry(session, flat.maruf, each).replaced_by for each in versions
    ] == [current, current, None]


def test_a_saved_correction_answers_with_the_total_and_funds_it_changed(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and held ৳1,000 of it; his confirmed
          ৳400 of groceries took ৳400 of it
    WHEN  Rabbi corrects them to ৳430 from Maruf's pocket
    THEN  the answer has November's ৳430 and the grocery fund, whose cash is
          ৳1,000 again
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "1000", clock)
    entry_id = marufs_confirmed(
        session,
        flat,
        clock,
        amount=Decimal(400),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
    )

    saved, _ = service.record_correction(
        session, flat.rabbi, entry_id, a_correction(session, flat.rabbi), clock()
    )

    assert saved.spent is not None
    assert saved.spent.groceries == 430
    assert saved.funds is not None
    assert [(fund.kind, fund.total) for fund in saved.funds] == [
        (FundKind.GROCERY, Decimal("1000.00"))
    ]


def test_an_entrys_page_says_what_its_buyer_can_spend_on_a_correction(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps the grocery fund and held ৳1,000 of it; his confirmed
          ৳400 of groceries took ৳400 of it
    WHEN  Rabbi (owner), who may correct it, opens its page
    THEN  it says Maruf can spend ৳1,000 of the fund on it, its own ৳400
          counting as not spent
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "1000", clock)
    entry_id = marufs_confirmed(
        session,
        flat,
        clock,
        amount=Decimal(400),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
    )

    page = service.read_entry(session, flat.rabbi, entry_id)

    assert page.spendable is not None
    assert page.spendable.cash == [
        FundCashOut(fund_id=funds.grocery.id, held=Decimal(1000), given=Decimal(0))
    ]


def a_refund(
    session: Session, payer: Membership, member: Membership, **changes: Any
) -> RefundIn:
    """৳2,000 of the home fund paid back to ``member`` today by bKash, TrxID
    8K2Q91, with a receipt ``payer`` uploaded, with changes."""
    home_fund = service.fund_by_kind(session, payer.home_id, FundKind.HOME)
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "fund_id": home_fund.id,
        "member_id": member.id,
        "occurred_on": TODAY,
        "amount": Decimal("2000.00"),
        "method": PaymentMethod.BKASH,
        "transaction_ref": "8K2Q91",
        "receipt_id": a_receipt(session, payer).id,
    }
    return RefundIn(**(fields | changes))


def rabbi_refunds_hijam(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> uuid.UUID:
    """Rabbi holds ৳5,000 of the home fund and refunds Hijam ৳2,000 of it,
    waiting for him: the refund's id."""
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    refund, _ = service.record_refund(
        session, flat.rabbi, a_refund(session, flat.rabbi, flat.hijam), clock()
    )
    return refund.id


@pytest.mark.parametrize("payer_name", ["rabbi", "hijam"])
def test_a_refund_waits_for_the_member_locked_in_the_payers_cash(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    payer_name: str,
) -> None:
    """
    GIVEN Rabbi (owner) or Hijam (manager) holds ৳5,000 of the home fund
    WHEN  he refunds Maruf ৳2,000 by bKash, TrxID 8K2Q91
    THEN  a refund from his home fund cash waits for Maruf, with how it was
          paid; he still holds ৳5,000, ৳2,000 of it locked, handing to
          Maruf, and it is with the fund's money waiting to be confirmed
    """
    payer = {"rabbi": flat.rabbi, "hijam": flat.hijam}[payer_name]
    holds_home_fund(session, funds, payer, "5000", clock)

    entry, saved_now = service.record_refund(
        session, payer, a_refund(session, payer, flat.maruf), clock()
    )

    assert saved_now
    assert (entry.kind, entry.status) == (EntryKind.REFUND, EntryStatus.WAITING)
    maruf = MemberRef(id=flat.maruf.id, name="Maruf")
    assert (entry.member, entry.waiting_for) == (maruf, maruf)
    assert entry.holder == MemberRef(id=payer.id, name=payer.name)
    assert (kind_of(entry.fund), entry.shared_from) == (FundKind.HOME, SharedFrom.HELD)
    assert (entry.shared_part, entry.pocket_part) == (2000, 0)
    assert (entry.method, entry.transaction_ref) == (PaymentMethod.BKASH, "8K2Q91")
    [_, home] = service.home_funds(session, flat.rabbi)
    [holder] = [each for each in home.holders if each.id == payer.id]
    assert (holder.cash, holder.locked, holder.can_spend) == (5000, 2000, 3000)
    assert holder.handing_to == [maruf]
    assert [each.id for each in home.waiting] == [entry.id]


@pytest.mark.parametrize(("amount", "refused"), [("4000.00", False), ("4000.01", True)])
def test_a_refund_is_never_more_than_the_payer_can_spend(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    amount: str,
    refused: bool,
) -> None:
    """
    GIVEN Rabbi holds ৳5,000 of the home fund, ৳1,000 of it handed to Hijam
          and waiting for him; Hijam holds ৳3,000 himself
    WHEN  Rabbi refunds Maruf ৳4,000, or a paisa more
    THEN  ৳4,000 is saved; more is refused with 400 "You can't refund more
          than the cash you hold of the home fund."
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    holds_home_fund(session, funds, flat.hijam, "3000", clock)
    service.record_handover(
        session, flat.rabbi, handover(funds.home.id, flat.hijam), clock()
    )
    data = a_refund(session, flat.rabbi, flat.maruf, amount=Decimal(amount))

    if not refused:
        entry, _ = service.record_refund(session, flat.rabbi, data, clock())
        assert entry.amount == Decimal(amount)
        return
    with pytest.raises(HTTPException) as answer:
        service.record_refund(session, flat.rabbi, data, clock())
    assert (answer.value.status_code, answer.value.detail) == (
        400,
        "You can't refund more than the cash you hold of the home fund.",
    )
    assert session.get(Entry, data.id) is None


@pytest.mark.parametrize(("amount", "refused"), [("1000.00", False), ("1000.01", True)])
def test_a_refund_is_capped_by_the_payers_cash_of_its_fund(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    amount: str,
    refused: bool,
) -> None:
    """
    GIVEN Rabbi holds ৳1,000 of the grocery fund and ৳5,000 of the home fund
    WHEN  he refunds Maruf ৳1,000 of the grocery fund, or a paisa more
    THEN  ৳1,000 is saved; more is refused with 400 "You can't refund more
          than the cash you hold of the grocery fund."
    """
    holding(session, funds, flat.rabbi, "1000", clock)
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    data = a_refund(
        session,
        flat.rabbi,
        flat.maruf,
        fund_id=funds.grocery.id,
        amount=Decimal(amount),
    )

    if not refused:
        entry, _ = service.record_refund(session, flat.rabbi, data, clock())
        assert (kind_of(entry.fund), entry.amount) == (
            FundKind.GROCERY,
            Decimal(amount),
        )
        return
    with pytest.raises(HTTPException) as answer:
        service.record_refund(session, flat.rabbi, data, clock())
    assert (answer.value.status_code, answer.value.detail) == (
        400,
        "You can't refund more than the cash you hold of the grocery fund.",
    )
    assert session.get(Entry, data.id) is None


def test_a_refund_waiting_is_locked_in_the_cash_of_its_fund_only(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳3,000 of the grocery fund and ৳5,000 of the home fund
    WHEN  he refunds Maruf ৳2,000 of the grocery fund, waiting for him
    THEN  he can spend ৳1,000 of the grocery fund, ৳2,000 of it locked, and
          still all ৳5,000 of the home fund
    """
    holding(session, funds, flat.rabbi, "3000", clock)
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    data = a_refund(session, flat.rabbi, flat.maruf, fund_id=funds.grocery.id)

    service.record_refund(session, flat.rabbi, data, clock())

    rabbis = [
        (fund.kind, holder.cash, holder.locked, holder.can_spend)
        for fund in service.home_funds(session, flat.rabbi)
        for holder in fund.holders
        if holder.id == flat.rabbi.id
    ]
    assert rabbis == [
        (FundKind.GROCERY, 3000, 2000, 1000),
        (FundKind.HOME, 5000, 0, 5000),
    ]


def test_a_refund_of_the_grocery_fund_isnt_groceries_spent(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN in November Maruf's ৳800 of groceries, and Rabbi holds ৳3,000 of
          the grocery fund
    WHEN  Rabbi refunds Hijam ৳2,000 of the grocery fund, who confirms it
    THEN  the grocery fund refunded ৳2,000 and the home fund nothing;
          November still spent ৳800 on groceries, which the cost per meal
          uses, and nothing from either fund
    """
    marufs_confirmed(session, flat, clock)
    holding(session, funds, flat.rabbi, "3000", clock)
    data = a_refund(session, flat.rabbi, flat.hijam, fund_id=funds.grocery.id)
    service.record_refund(session, flat.rabbi, data, clock())

    confirm(session, flat.hijam, data.id, clock())

    totals = totals_in(session, flat.maruf, NOVEMBER, clock())
    assert [(fund.refunded, fund.spent) for fund in totals] == [(2000, 0), (0, 0)]
    spent = service.month_summary(session, flat.maruf, NOVEMBER, clock()).spent
    assert (spent.groceries, spent.total) == (800, 800)


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("a day after today", "A refund can't be dated after today."),
        ("a used receipt", "That receipt is already on another entry."),
    ],
)
def test_a_refund_checks_its_date_and_receipt(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    case: str,
    message: str,
) -> None:
    """
    GIVEN Rabbi holds ৳5,000 of the home fund, put in with a receipt
    WHEN  he records a refund dated tomorrow, or with that same receipt
    THEN  it is refused with 400 and that message, and nothing is saved
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    put_in = session.exec(select(Entry)).one()
    changes: dict[str, Any] = {
        "a day after today": {"occurred_on": TODAY + timedelta(days=1)},
        "a used receipt": {"receipt_id": put_in.receipt_id},
    }[case]
    data = a_refund(session, flat.rabbi, flat.maruf, **changes)

    with pytest.raises(HTTPException) as refused:
        service.record_refund(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.get(Entry, data.id) is None


def test_a_refund_sent_twice_is_saved_once(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳3,000 of the home fund and refunded Maruf ৳2,000
    WHEN  the same refund is sent again, then its id with ৳1,000
    THEN  the first answers the saved refund, not saved now; the second is
          refused with 409, and the refund is still ৳2,000
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    data = a_refund(session, flat.rabbi, flat.maruf)
    first, _ = service.record_refund(session, flat.rabbi, data, clock())

    again, saved_now = service.record_refund(session, flat.rabbi, data, clock())
    with pytest.raises(HTTPException) as refused:
        other = data.model_copy(update={"amount": Decimal("1000.00")})
        service.record_refund(session, flat.rabbi, other, clock())

    assert (again.id, saved_now) == (first.id, False)
    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "That entry was already saved with other details.",
    )
    assert session.get_one(Entry, first.id).amount == 2000


def test_a_refund_sent_again_from_the_other_fund_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi holds ৳3,000 of each fund and refunded Maruf ৳2,000 of the
          grocery fund
    WHEN  its id is sent again, from the home fund
    THEN  it is refused with 409, and the refund is still the grocery fund's
    """
    holding(session, funds, flat.rabbi, "3000", clock)
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    data = a_refund(session, flat.rabbi, flat.maruf, fund_id=funds.grocery.id)
    service.record_refund(session, flat.rabbi, data, clock())

    with pytest.raises(HTTPException) as refused:
        other = data.model_copy(update={"fund_id": funds.home.id})
        service.record_refund(session, flat.rabbi, other, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "That entry was already saved with other details.",
    )
    assert session.get_one(Entry, data.id).fund_id == funds.grocery.id


@pytest.mark.parametrize(
    ("member_name", "message"),
    [
        ("rabbi", "You can't refund yourself."),
        ("maruf", "Maruf isn't a current member."),
    ],
    ids=["himself", "a member who left"],
)
def test_a_refund_to_yourself_or_a_past_member_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    member_name: str,
    message: str,
) -> None:
    """
    GIVEN Rabbi holds ৳5,000 of the home fund; Maruf has left
    WHEN  he records a refund to himself, or to Maruf
    THEN  it is refused with 400 and that message, and nothing is saved
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    flat.maruf.status = MembershipStatus.INACTIVE
    member = {"rabbi": flat.rabbi, "maruf": flat.maruf}[member_name]
    data = a_refund(session, flat.rabbi, member)

    with pytest.raises(HTTPException) as refused:
        service.record_refund(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    assert session.get(Entry, data.id) is None


@pytest.mark.parametrize("payer_name", ["maruf", "shusil"])
def test_a_member_or_fund_keeper_cant_record_a_refund(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    payer_name: str,
) -> None:
    """
    GIVEN Maruf is a member; Shusil keeps the home fund and holds ৳2,000
    WHEN  either records a refund to Hijam
    THEN  it is refused with 403, and nothing is saved
    """
    shusil = shusil_keeps_the_home_fund(session, flat, funds, clock)
    payer = {"maruf": flat.maruf, "shusil": shusil}[payer_name]
    data = a_refund(session, payer, flat.hijam)

    with pytest.raises(HTTPException) as refused:
        service.record_refund(session, payer, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only the owner or a manager refunds a member.",
    )
    assert session.get(Entry, data.id) is None


@pytest.mark.parametrize("decider_name", ["rabbi", "tuhin"])
def test_only_the_member_confirms_their_refund(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    decider_name: str,
) -> None:
    """
    GIVEN Rabbi holds ৳5,000 of the home fund and refunded Hijam ৳2,000,
          waiting for him; Tuhin is another manager
    WHEN  Rabbi or Tuhin confirms it, then Hijam, whose Needs you has it
    THEN  theirs is refused with 403; Hijam's makes it count, and Rabbi
          holds ৳3,000
    """
    refund_id = rabbi_refunds_hijam(session, flat, funds, clock)
    tuhin = new_member(
        session, flat.home_id, "Tuhin", "+8801711000222", role=Role.MANAGER
    )
    decider = {"rabbi": flat.rabbi, "tuhin": tuhin}[decider_name]

    with pytest.raises(HTTPException) as refused:
        confirm(session, decider, refund_id, clock())
    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only Hijam Shusil, who got the money, confirms this.",
    )
    [mine] = service.waiting_for(session, flat.hijam)
    assert (mine.id, mine.can_confirm) == (refund_id, True)
    confirmed = confirm(session, flat.hijam, refund_id, clock())

    assert confirmed.status == EntryStatus.CONFIRMED
    [_, home] = service.home_funds(session, flat.rabbi)
    [holder] = [each for each in home.holders if each.id == flat.rabbi.id]
    assert (holder.cash, holder.locked) == (3000, 0)


@pytest.mark.parametrize("answer", ["not received", "withdrawn"])
def test_a_refund_not_received_or_withdrawn_gives_the_cash_back(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, answer: str
) -> None:
    """
    GIVEN Rabbi holds ৳5,000 of the home fund and refunded Hijam ৳2,000,
          waiting for him
    WHEN  Hijam says he didn't get it, or Rabbi withdraws it
    THEN  Rabbi can spend all ৳5,000 again
    """
    refund_id = rabbi_refunds_hijam(session, flat, funds, clock)

    if answer == "not received":
        reason = RejectIn(reason=RejectReason.NOT_RECEIVED)
        service.reject_entry(session, flat.hijam, refund_id, reason, clock())
    else:
        service.withdraw_entry(session, flat.rabbi, refund_id, clock())

    assert service.held_cash(session, funds.home.id, flat.rabbi.id) == 5000


def test_a_refund_not_received_is_on_its_payers_updates(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi refunded Hijam ৳2,000, waiting for him
    WHEN  Hijam answers Not received, "Nothing on my bKash"
    THEN  Rabbi's updates have it, with that reason and note; Hijam's don't
    """
    refund_id = rabbi_refunds_hijam(session, flat, funds, clock)
    reason = RejectIn(reason=RejectReason.NOT_RECEIVED, note="Nothing on my bKash")
    service.reject_entry(session, flat.hijam, refund_id, reason, clock())

    [update] = service.entry_updates(session, flat.rabbi, clock())

    assert (update.id, update.reject_reason, update.reject_note) == (
        refund_id,
        RejectReason.NOT_RECEIVED,
        "Nothing on my bKash",
    )
    assert service.entry_updates(session, flat.hijam, clock()) == []


@pytest.mark.parametrize("status", ["waiting", "rejected", "confirmed"])
def test_a_refund_isnt_edited_corrected_or_deleted(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, status: str
) -> None:
    """
    GIVEN Rabbi's ৳2,000 refund to Hijam, waiting, not received or confirmed
    WHEN  Rabbi opens it, then edits, corrects or deletes it
    THEN  none is offered, and each is refused with 409
    """
    refund_id = rabbi_refunds_hijam(session, flat, funds, clock)
    if status == "rejected":
        reason = RejectIn(reason=RejectReason.NOT_RECEIVED)
        service.reject_entry(session, flat.hijam, refund_id, reason, clock())
    if status == "confirmed":
        confirm(session, flat.hijam, refund_id, clock())
    receipt = a_receipt(session, flat.rabbi)

    page = service.read_entry(session, flat.rabbi, refund_id)
    edit = rent_edited(receipt.id, flat.rabbi)
    correction = a_correction(session, flat.rabbi)
    delete = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
    tries: list[Callable[[], object]] = [
        lambda: service.edit_fund_in(session, flat.rabbi, refund_id, edit, clock()),
        lambda: service.record_correction(
            session, flat.rabbi, refund_id, correction, clock()
        ),
        lambda: service.delete_entry(session, flat.rabbi, refund_id, delete, clock()),
    ]

    assert (page.can_edit, page.can_correct, page.can_delete) == (False, False, False)
    for attempt in tries:
        with pytest.raises(HTTPException) as refused:
            attempt()
        assert refused.value.status_code == 409


def test_a_refund_doesnt_change_what_the_member_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Hijam paid ৳3,000 into the home fund; Rabbi refunded him ৳2,000
    WHEN  Hijam confirms the refund
    THEN  his I paid is still ৳3,000, with nothing waiting, and Rabbi's is
          what he put in himself
    """
    refund_id = rabbi_refunds_hijam(session, flat, funds, clock)
    holds_home_fund(session, funds, flat.hijam, "3000", clock)

    confirm(session, flat.hijam, refund_id, clock())

    hijams = service.paid_by(session, flat.hijam, date(2026, 11, 1))
    assert (hijams.total, hijams.waiting) == (3000, 0)
    assert service.paid_by(session, flat.rabbi, date(2026, 11, 1)).total == 5000


def test_a_refund_not_received_isnt_withdrawn(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi refunded Hijam ৳2,000, who answered Not received
    WHEN  Rabbi withdraws it
    THEN  it isn't offered, and is refused with 409: it stays rejected
    """
    refund_id = rabbi_refunds_hijam(session, flat, funds, clock)
    reason = RejectIn(reason=RejectReason.NOT_RECEIVED)
    service.reject_entry(session, flat.hijam, refund_id, reason, clock())

    page = service.read_entry(session, flat.rabbi, refund_id)
    with pytest.raises(HTTPException) as refused:
        service.withdraw_entry(session, flat.rabbi, refund_id, clock())

    assert not page.can_withdraw
    assert refused.value.status_code == 409
    assert session.get_one(Entry, refund_id).status == EntryStatus.REJECTED


@pytest.mark.parametrize(
    ("viewer_name", "landlords_phone"),
    [("maruf", None), ("hijam", "01711-998877")],
    ids=["member", "manager"],
)
def test_only_the_owner_and_managers_see_the_landlords_phone_on_bills(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    viewer_name: str,
    landlords_phone: str | None,
) -> None:
    """
    GIVEN the landlord, Mr Karim, is paid November's Service charge bill and
          Landlord rent, which shows Estimated; each contact has a phone,
          and Rahima, the cook, is paid the Cook bill
    WHEN  Maruf (member) or Hijam (manager) reads the Service charge bill and
          Bills to pay
    THEN  each names Mr Karim, with his phone for the manager only; Rahima's
          phone shows for both (FR-112)
    """
    landlord = a_contact(
        session,
        flat.home_id,
        "Mr Karim",
        HomeContactKind.LANDLORD,
        phone="+8801711998877",
    )
    rahima = a_contact(session, flat.home_id, phone="+8801911223344")
    a_category(
        session,
        flat.home_id,
        "Landlord rent",
        BillClass.RENT,
        default_estimate=None,
        starting=StartingBill.LANDLORD_RENT,
        paid_to_contact_id=landlord.id,
    )
    session.add(
        HomeRent(
            home_id=flat.home_id, starts_on=date(2026, 11, 1), amount=Decimal(15645)
        )
    )
    session.flush()
    service_charge = a_category(
        session, flat.home_id, "Service charge", paid_to_contact_id=landlord.id
    )
    cook = a_category(session, flat.home_id, "Cook", paid_to_contact_id=rahima.id)
    charged, _ = service.add_bill(session, flat.rabbi, bill_in(service_charge), clock())
    service.add_bill(session, flat.rabbi, bill_in(cook), clock())
    viewer = {"maruf": flat.maruf, "hijam": flat.hijam}[viewer_name]
    november = date(2026, 11, 1)

    page = service.read_bill(session, viewer, charged.id)
    to_pay = service.bills_to_pay(session, viewer, november, clock())

    assert page.paid_to is not None
    assert (page.paid_to.name, page.paid_to.phone) == ("Mr Karim", landlords_phone)
    assert {
        line.bill_category.name: line.paid_to
        and (line.paid_to.name, line.paid_to.phone)
        for line in to_pay.lines
    } == {
        "Service charge": ("Mr Karim", landlords_phone),
        "Cook": ("Rahima Begum", "01911-223344"),
        "Landlord rent": ("Mr Karim", landlords_phone),
    }


@pytest.mark.parametrize(
    ("whose", "status", "message"),
    [
        ("another home's", 404, "Contact not found."),
        ("one who left", 400, "Their ISP has left; choose a current contact."),
    ],
)
def test_a_bill_paid_edited_to_name_a_contact_the_home_cant_pay_is_refused(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    whose: str,
    status: int,
    message: str,
) -> None:
    """
    GIVEN Maruf's ৳1,000 for the cook's bill waits; an internet provider of
          Old Fort, another home, or one of Our Flat who has left
    WHEN  he edits it to say it was paid to that provider
    THEN  it is refused, 404 or 400 as when it was saved, and nothing changes
    """
    bill_id = maruf_given_for_the_cook(session, flat, funds, clock)
    saved, _ = service.record_bill_payment(
        session,
        flat.maruf,
        paid_with_given(session, flat.maruf, bill_id, "1000"),
        clock(),
    )
    if whose == "another home's":
        contact = a_contact(session, member_of_old_fort(session).home_id, "Their ISP")
    else:
        contact = a_contact(
            session, flat.home_id, "Their ISP", ended_on=date(2026, 11, 2)
        )
    before = session.get_one(Entry, saved.id).paid_to_contact_id
    edit = bill_paid_edited(saved.receipt_id, "1000", paid_to_contact_id=contact.id)

    with pytest.raises(HTTPException) as refused:
        service.edit_bill_payment(session, flat.maruf, saved.id, edit, clock())

    assert (refused.value.status_code, refused.value.detail) == (status, message)
    assert session.get_one(Entry, saved.id).paid_to_contact_id == before


# Expenses in one place (Phase 5, group 10).


def household(session: Session, flat: Flat, name: str = "Household") -> BillCategory:
    """Our Flat's starting bill for things bought for the home."""
    return a_category(
        session,
        flat.home_id,
        name,
        BillClass.OTHER,
        starting=StartingBill.HOUSEHOLD,
    )


def test_a_months_spent_is_confirmed_groceries_and_bills_less_returns(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN in November: ৳800 of confirmed groceries and ৳300 waiting; ৳1,050
          of internet; ৳1,000 paid of the cook's ৳2,500; ৳800 of wire for the
          home, returned for a ৳350 plug, ৳450 back
    WHEN  November's cards are read
    THEN  ৳800 was spent on groceries and ৳2,400 on bills: ৳3,200 in all
    """
    marufs_confirmed(session, flat, clock)
    waiting = groceries(a_receipt(session, flat.maruf), amount=Decimal(300))
    service.record_groceries(session, flat.maruf, waiting, clock())
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    cook = cooks_bill(session, flat, clock)
    wire = bill_paid(
        a_receipt(session, flat.rabbi),
        household(session, flat),
        amount=Decimal(800),
        note="Wire, 10 m",
    )
    for paid in (
        bill_paid(a_receipt(session, flat.rabbi), an_internet_bill(session, flat)),
        toward(session, flat.rabbi, cook, "1000"),
        wire,
    ):
        service.record_bill_payment(session, flat.rabbi, paid, clock())
    plug = a_plug_for(session, flat.rabbi)
    service.record_return(session, flat.rabbi, wire.id, plug, clock())

    spent = service.month_summary(session, flat.maruf, NOVEMBER, clock()).spent

    assert (spent.groceries, spent.bills, spent.total) == (800, 2400, 3200)


def test_a_bill_counts_in_the_month_it_was_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026; October's cook's bill is ৳2,500
    WHEN  Rabbi pays ৳1,000 of it on 21 November
    THEN  it is in what November spent, and October spent nothing
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    holds_home_fund(session, funds, flat.rabbi, "1000", clock)
    october = date(2026, 10, 1)
    cook = bill_in(a_category(session, flat.home_id), month=october)
    service.add_bill(session, flat.rabbi, cook, clock())

    service.record_bill_payment(
        session, flat.rabbi, toward(session, flat.rabbi, cook.id, "1000"), clock()
    )

    spent = [
        service.month_summary(session, flat.maruf, month, clock()).spent.bills
        for month in (october, NOVEMBER)
    ]
    assert spent == [0, 1000]


@pytest.mark.parametrize("change", ["saved", "confirmed", "corrected"])
def test_a_change_to_a_bill_paid_answers_what_its_month_spent(
    session: Session, flat: Flat, clock: MovableClock, change: str
) -> None:
    """
    GIVEN ৳800 of confirmed groceries in November
    WHEN  Rabbi saves ৳1,050 of internet he paid; or confirms the ৳1,050 Maruf
          paid; or corrects it from ৳900 to ৳1,050
    THEN  the answer says November spent ৳800 on groceries and ৳1,050 on
          bills: ৳1,850 in all
    """
    marufs_confirmed(session, flat, clock)
    payer = flat.maruf if change == "confirmed" else flat.rabbi
    paid = bill_paid(
        a_receipt(session, payer),
        an_internet_bill(session, flat),
        amount=Decimal(900 if change == "corrected" else 1050),
    )

    answer, _ = service.record_bill_payment(session, payer, paid, clock())
    if change == "confirmed":
        answer = confirm(session, flat.rabbi, paid.id, clock())
    if change == "corrected":
        correction = BillCorrectionIn(
            id=uuid.uuid7(),
            kind="bill",
            occurred_on=TODAY,
            amount=Decimal(1050),
            note="November top-up",
            receipt_id=paid.receipt_id,
            paid_from=PaidFrom.POCKET,
            reason="Receipt says 1,050",
        )
        answer, _ = service.record_correction(
            session, flat.rabbi, paid.id, correction, clock()
        )

    assert answer.spent is not None
    assert (answer.spent.groceries, answer.spent.bills, answer.spent.total) == (
        800,
        1050,
        1850,
    )


def household_things(
    session: Session, payer: Membership, category: BillCategory, **changes: Any
) -> BillPaymentIn:
    """Bulb ৳300, Wire ৳180.50 and Plug ৳420, ৳900.50 in all, paid today from
    ``payer``'s pocket, with changes."""
    lines = [
        LineIn(name="Bulb", price=Decimal("300")),
        LineIn(name="Wire", price=Decimal("180.50")),
        LineIn(name="Plug", price=Decimal("420")),
    ]
    fields: dict[str, Any] = {"amount": None, "note": None, "lines": lines}
    return bill_paid(a_receipt(session, payer), category, **(fields | changes))


def test_household_things_as_priced_items_are_saved_with_their_sum(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi bought a bulb for ৳300, wire for ৳180.50 and a plug for ৳420
    WHEN  he records them as priced items, with no amount and no description
    THEN  the entry is ৳900.50 with those items in that order, and no note
    """
    things = household_things(session, flat.rabbi, household(session, flat))

    saved, _ = service.record_bill_payment(session, flat.rabbi, things, clock())

    assert (saved.amount, saved.pocket_part) == (Decimal("900.50"), Decimal("900.50"))
    assert [(line.name, line.price) for line in saved.lines] == [
        ("Bulb", Decimal("300.00")),
        ("Wire", Decimal("180.50")),
        ("Plug", Decimal("420.00")),
    ]
    assert saved.note is None


def test_household_things_sent_twice_are_saved_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi saved a bulb, wire and a plug for the home, ৳900.50 in all
    WHEN  the same save is sent again; then its id with one ৳900.50 lamp
    THEN  the first answers the saved entry; the second is refused, 409; one
          entry is saved
    """
    things = household_things(session, flat.rabbi, household(session, flat))
    first, _ = service.record_bill_payment(session, flat.rabbi, things, clock())

    again, saved_now = service.record_bill_payment(session, flat.rabbi, things, clock())
    lamp = things.model_copy(
        update={"lines": [LineIn(name="Lamp", price=Decimal("900.50"))]}
    )
    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(session, flat.rabbi, lamp, clock())

    assert (again.id, again.lines, saved_now) == (first.id, first.lines, False)
    assert refused.value.status_code == 409
    assert len(session.exec(select(Entry)).all()) == 1


@pytest.mark.parametrize("change", ["edited", "corrected"])
def test_household_items_change_by_edit_or_correction_and_history_keeps_both(
    session: Session, flat: Flat, clock: MovableClock, change: str
) -> None:
    """
    GIVEN Maruf's bulb, wire and plug for the home, ৳900.50 in all, waiting;
          or Rabbi's, confirmed
    WHEN  he edits them, or corrects them, into a ৳300 bulb and ৳200 of wire
    THEN  they are ৳500 with those two items, and the history has the old
          and new items and amounts
    """
    payer = flat.maruf if change == "edited" else flat.rabbi
    things = household_things(session, payer, household(session, flat))
    saved, _ = service.record_bill_payment(session, payer, things, clock())
    fields: dict[str, Any] = {
        "kind": "bill",
        "occurred_on": TODAY,
        "lines": [
            LineIn(name="Bulb", price=Decimal(300)),
            LineIn(name="Wire", price=Decimal(200)),
        ],
        "receipt_id": saved.receipt_id,
        "paid_from": PaidFrom.POCKET,
        "reason": "No plug",
    }

    if change == "edited":
        edit = BillPaymentEditIn(**fields)
        service.edit_bill_payment(session, payer, saved.id, edit, clock())
        page = service.read_entry(session, payer, saved.id)
    else:
        data = BillCorrectionIn(id=uuid.uuid7(), **fields)
        service.record_correction(session, payer, saved.id, data, clock())
        page = service.read_entry(session, payer, data.id)

    assert page.amount == 500
    assert [(line.name, line.price) for line in page.lines] == [
        ("Bulb", 300),
        ("Wire", 200),
    ]
    assert page.history is not None
    assert [(each.field, each.old, each.new) for each in page.history[0].changes] == [
        (EntryField.AMOUNT, "900.50", "500.00"),
        (EntryField.LINES, saved.lines, page.lines),
    ]


@pytest.mark.parametrize("bill", ["household", "internet"])
@pytest.mark.parametrize("change", ["saved", "edited", "corrected"])
def test_household_things_say_what_they_were(
    session: Session, flat: Flat, clock: MovableClock, change: str, bill: str
) -> None:
    """
    GIVEN household things, or the internet top-up, Maruf or Rabbi paid
    WHEN  they are saved, edited or corrected with no description and no
          items
    THEN  household things are refused, 400; the internet says enough by its
          name
    """
    payer = flat.rabbi if change == "corrected" else flat.maruf
    category = (
        household(session, flat)
        if bill == "household"
        else an_internet_bill(session, flat)
    )
    paid = bill_paid(a_receipt(session, payer), category)
    unsaid = {
        "kind": "bill",
        "occurred_on": TODAY,
        "amount": Decimal(1000),
        "receipt_id": paid.receipt_id,
        "paid_from": PaidFrom.POCKET,
        "reason": "No note",
    }

    def act() -> None:
        if change == "saved":
            new = bill_paid(a_receipt(session, payer), category, note=None)
            service.record_bill_payment(session, payer, new, clock())
            return
        service.record_bill_payment(session, payer, paid, clock())
        if change == "edited":
            edit = BillPaymentEditIn(**unsaid)
            service.edit_bill_payment(session, payer, paid.id, edit, clock())
        else:
            data = BillCorrectionIn(id=uuid.uuid7(), **unsaid)
            service.record_correction(session, payer, paid.id, data, clock())

    if bill == "internet":
        act()
        return
    with pytest.raises(HTTPException) as refused:
        act()
    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Say what was paid.",
    )


@pytest.mark.parametrize("change", ["edited", "corrected"])
def test_a_payment_of_an_owed_bill_cant_be_changed_to_items(
    session: Session, flat: Flat, clock: MovableClock, change: str
) -> None:
    """
    GIVEN ৳1,000 of the cook's ৳2,500, paid from Maruf's pocket, waiting; or
          from Rabbi's, confirmed
    WHEN  he edits it, or corrects it, into priced items
    THEN  it is refused, 400, and stays ৳1,000
    """
    payer = flat.maruf if change == "edited" else flat.rabbi
    paid = from_pocket(session, payer, cooks_bill(session, flat, clock), "1000")
    service.record_bill_payment(session, payer, paid, clock())
    fields: dict[str, Any] = {
        "kind": "bill",
        "occurred_on": TODAY,
        "lines": [LineIn(name="Rice", price=Decimal(1000))],
        "receipt_id": paid.receipt_id,
        "paid_from": PaidFrom.POCKET,
        "reason": "As items",
    }

    with pytest.raises(HTTPException) as refused:
        if change == "edited":
            edit = BillPaymentEditIn(**fields)
            service.edit_bill_payment(session, payer, paid.id, edit, clock())
        else:
            data = BillCorrectionIn(id=uuid.uuid7(), **fields)
            service.record_correction(session, payer, paid.id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "A bill the home owes is paid with an amount.",
    )
    assert service.read_entry(session, payer, paid.id).lines == []


def test_a_one_off_bill_shows_by_its_own_name(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Our Flat renamed Household to "Home things"; Rabbi paid a "Door
          lock repair" under it, then a bulb, wire and a plug as items, then
          the internet, noted "November top-up"
    WHEN  November's entries are read
    THEN  they show as "Door lock repair", "Bulb, Wire, Plug" and "Internet"
    """
    things = household(session, flat, "Home things")
    internet = an_internet_bill(session, flat)
    for paid in (
        bill_paid(a_receipt(session, flat.rabbi), things, note="Door lock repair"),
        household_things(session, flat.rabbi, things),
        bill_paid(a_receipt(session, flat.rabbi), internet),
    ):
        service.record_bill_payment(session, flat.rabbi, paid, clock())

    entries = service.month_entries(session, flat.maruf, NOVEMBER, clock()).entries

    assert {entry.bill_name for entry in entries} == {
        "Door lock repair",
        "Bulb, Wire, Plug",
        "Internet",
    }


def test_a_one_off_bill_not_paid_yet_shows_by_its_name(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi added a ৳2,500 "Door lock repair" under Household, not paid
          yet, gave Maruf ৳1,500 of the home fund for it, and Maruf paid
          ৳1,000 of it from that money
    WHEN  To pay, the bill's page and November's moves are read
    THEN  its line, its page, that payment and the money given all show
          "Door lock repair"
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    repair = bill_in(household(session, flat), note="Door lock repair")
    service.add_bill(session, flat.rabbi, repair, clock())
    given = for_bill(funds, flat.maruf, repair.id)
    give_confirmed(session, flat.rabbi, given, clock())
    paid = paid_with_given(session, flat.maruf, repair.id, "1000")
    service.record_bill_payment(session, flat.maruf, paid, clock())

    [line] = service.bills_to_pay(session, flat.maruf, NOVEMBER, clock()).lines
    page = service.read_bill(session, flat.maruf, repair.id)
    moves = service.month_moves(session, flat.maruf, NOVEMBER, clock()).entries

    [money_given] = [entry for entry in moves if entry.id == given.id]
    assert money_given.bill is not None
    assert (line.name, page.name, page.payments[0].bill_name) == (
        "Door lock repair",
        "Door lock repair",
        "Door lock repair",
    )
    assert (money_given.bill_name, money_given.bill.name) == (
        "Door lock repair",
        "Door lock repair",
    )


def a_water_filter(
    receipt: Attachment, bill_class: BillClass = BillClass.POSTPAID, **changes: Any
) -> BillPaymentIn:
    """৳1,050 paid today from the payer's pocket for "Water filter", saved to
    our bills with it, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "occurred_on": TODAY,
        "amount": Decimal("1050.00"),
        "new_bill": {"name": "Water filter", "bill_class": bill_class},
        "receipt_id": receipt.id,
        "paid_from": PaidFrom.POCKET,
    }
    return BillPaymentIn(**(fields | changes))


@pytest.mark.parametrize(
    "bill_class", [BillClass.PREPAID, BillClass.POSTPAID, BillClass.OTHER]
)
def test_a_new_bill_is_saved_with_its_payment(
    session: Session, flat: Flat, clock: MovableClock, bill_class: BillClass
) -> None:
    """
    GIVEN Our Flat has no "Water filter" in its bills
    WHEN  Rabbi (owner) pays ৳1,050 for it, saving it to our bills as
          Prepaid, Postpaid or Other
    THEN  the payment is of the new bill "Water filter", of that type, and
          the bill's history says he added it
    """
    paid = a_water_filter(a_receipt(session, flat.rabbi), bill_class)

    saved, _ = service.record_bill_payment(session, flat.rabbi, paid, clock())

    [bill] = session.exec(select(BillCategory)).all()
    assert (bill.name, bill.bill_class) == ("Water filter", bill_class)
    assert saved.bill_category is not None
    assert (saved.bill_category.id, saved.bill_name) == (bill.id, "Water filter")
    [added] = session.exec(select(ChangeLog).where(ChangeLog.entity_id == bill.id))
    assert (added.action, added.changed_by) == (ChangeAction.CREATE, flat.rabbi.id)


def test_a_refused_payment_saves_no_new_bill(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳500 of the home fund
    WHEN  he pays ৳1,050 from it for "Water filter", saving it to our bills
    THEN  it is refused, 400, and neither the bill nor the payment is saved
    """
    holds_home_fund(session, funds, flat.rabbi, "500", clock)
    paid = a_water_filter(
        a_receipt(session, flat.rabbi), paid_from=PaidFrom.HELD, fund_id=funds.home.id
    )

    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(session, flat.rabbi, paid, clock())

    assert refused.value.status_code == 400
    assert session.exec(select(BillCategory)).all() == []
    assert session.get(Entry, paid.id) is None


def test_a_payment_with_a_new_bill_sent_twice_saves_both_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) paid ৳1,050 for "Water filter", saved to our bills
    WHEN  the same save is sent again; then its id with "Gas cylinder"
    THEN  the first answers the saved payment; the second is refused, 409;
          one bill and one payment are saved
    """
    paid = a_water_filter(a_receipt(session, flat.rabbi))
    first, _ = service.record_bill_payment(session, flat.rabbi, paid, clock())

    again, saved_now = service.record_bill_payment(session, flat.rabbi, paid, clock())
    gas = NewBillIn(name="Gas cylinder", bill_class=BillClass.POSTPAID)
    with pytest.raises(HTTPException) as refused:
        other = paid.model_copy(update={"new_bill": gas})
        service.record_bill_payment(session, flat.rabbi, other, clock())

    assert (again.id, saved_now) == (first.id, False)
    assert refused.value.status_code == 409
    assert len(session.exec(select(BillCategory)).all()) == 1
    assert len(session.exec(select(Entry)).all()) == 1


def test_a_new_bill_is_added_not_paid_yet(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Our Flat has no "Water filter" in its bills
    WHEN  Rabbi (owner) adds ৳1,200 for it for November, not paid yet, saving
          it to our bills as Postpaid; and the same save is sent again
    THEN  November owes one "Water filter", of the one new bill of that name
    """
    owed = BillIn.model_validate(
        {
            "id": uuid.uuid7(),
            "new_bill": {"name": "Water filter", "bill_class": "postpaid"},
            "month": NOVEMBER,
            "amount": Decimal(1200),
        }
    )

    first, _ = service.add_bill(session, flat.rabbi, owed, clock())
    again, saved_now = service.add_bill(session, flat.rabbi, owed, clock())

    [bill] = session.exec(select(BillCategory)).all()
    assert (bill.name, bill.bill_class) == ("Water filter", BillClass.POSTPAID)
    assert (first.bill_category.id, first.name) == (bill.id, "Water filter")
    assert (again.id, saved_now) == (first.id, False)
    assert len(session.exec(select(Bill)).all()) == 1


@pytest.mark.parametrize("ours", ["still ours", "removed"])
@pytest.mark.parametrize("paid", [True, False], ids=["paid", "not paid yet"])
def test_a_new_bill_named_like_one_of_ours_is_refused(
    session: Session, flat: Flat, clock: MovableClock, paid: bool, ours: str
) -> None:
    """
    GIVEN "Water Filter" is one of Our Flat's bills, or was removed
    WHEN  Rabbi (owner) saves "water filter" as a new bill, paid or not paid
          yet
    THEN  while it is ours it is refused, 409, and nothing is saved; a
          removed bill's name is free
    """
    removed_at = clock() if ours == "removed" else None
    a_category(session, flat.home_id, "Water Filter", archived_at=removed_at)
    new_bill = NewBillIn(name="water filter", bill_class=BillClass.POSTPAID)

    def act() -> None:
        if paid:
            payment = a_water_filter(a_receipt(session, flat.rabbi), new_bill=new_bill)
            service.record_bill_payment(session, flat.rabbi, payment, clock())
        else:
            owed = BillIn(
                id=uuid.uuid7(),
                new_bill=new_bill,
                month=NOVEMBER,
                amount=Decimal(1200),
            )
            service.add_bill(session, flat.rabbi, owed, clock())

    if ours == "removed":
        act()
        assert len(session.exec(select(BillCategory)).all()) == 2
        return
    with pytest.raises(HTTPException) as refused:
        act()

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "There's already a bill called Water Filter.",
    )
    assert len(session.exec(select(BillCategory)).all()) == 1
    assert session.exec(select(Entry)).all() == []
    assert session.exec(select(Bill)).all() == []


# Funds in one place (Phase 5, group 11).


def for_eid(session: Session, flat: Flat, funds: Funds, **changes: Any) -> FundInIn:
    """Maruf's ৳500 into the home fund today by bKash, received by Rabbi, a
    general payment for "Eid cleaning", with changes."""
    fields: dict[str, Any] = {
        "amount": Decimal(500),
        "paid_for": "general",
        "note": "Eid cleaning",
    }
    receipt = a_receipt(session, flat.maruf)
    return rent(receipt, funds, flat.rabbi, **(fields | changes))


def test_a_general_payment_keeps_its_own_words(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) paid Rabbi ৳500 for "Eid cleaning"
    WHEN  he records it as a general payment with those words; then sends it
          again as it was, and with the words "Eid gift"
    THEN  it is a general payment that says "Eid cleaning"; the second answers
          the saved one, and the third is refused, 409
    """
    data = for_eid(session, flat, funds)

    saved, _ = service.record_fund_in(session, flat.maruf, data, clock())
    again, saved_now = service.record_fund_in(session, flat.maruf, data, clock())
    with pytest.raises(HTTPException) as refused:
        other = data.model_copy(update={"note": "Eid gift"})
        service.record_fund_in(session, flat.maruf, other, clock())

    assert (saved.paid_for, saved.note) == (PaidFor.GENERAL, "Eid cleaning")
    assert (again.id, saved_now) == (saved.id, False)
    assert refused.value.status_code == 409


@pytest.mark.parametrize("change", ["edited", "corrected"])
def test_a_payments_words_change_by_edit_or_correction_and_history_keeps_both(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, change: str
) -> None:
    """
    GIVEN Maruf's ৳500 to Rabbi for "Eid cleaning", waiting or confirmed
    WHEN  Maruf edits it, or Rabbi corrects it, to say "Eid gift"
    THEN  it says "Eid gift", and its history has the old and new words
    """
    data = for_eid(session, flat, funds)
    service.record_fund_in(session, flat.maruf, data, clock())
    fields: dict[str, Any] = {
        "kind": "fund_in",
        "occurred_on": TODAY,
        "amount": Decimal(500),
        "paid_for": "general",
        "note": "Eid gift",
        "method": "bkash",
        "transaction_ref": "8K2Q91",
        "holder_id": flat.rabbi.id,
        "receipt_id": data.receipt_id,
        "reason": "It was a gift",
    }

    if change == "edited":
        edit = FundInEditIn(**fields)
        page = service.edit_fund_in(session, flat.maruf, data.id, edit, clock())
    else:
        confirm(session, flat.rabbi, data.id, clock())
        correction = FundInCorrectionIn(id=uuid.uuid7(), **fields)
        service.record_correction(session, flat.rabbi, data.id, correction, clock())
        page = service.read_entry(session, flat.rabbi, correction.id)

    assert page.note == "Eid gift"
    assert page.history is not None
    assert [(each.field, each.old, each.new) for each in page.history[0].changes] == [
        (EntryField.NOTE, "Eid cleaning", "Eid gift")
    ]


def for_the_plumber(funds: Funds, shopper: Membership, **changes: Any) -> GiveIn:
    """৳800 of the home fund given to ``shopper`` today for "Plumber", with changes."""
    fields: dict[str, Any] = {
        "fund_id": funds.home.id,
        "amount": Decimal(800),
        "note": "Plumber",
    }
    return give(funds, shopper, **(fields | changes))


def test_money_given_from_the_home_fund_says_what_it_is_for(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the home fund, and a plumber isn't in
          Our Flat's bills
    WHEN  he gives Maruf ৳800 for "Plumber"
    THEN  it waits for Maruf and says "Plumber", of no bill; To pay owes
          nothing for it
    """
    holds_home_fund(session, funds, flat.rabbi, "2000", clock)
    data = for_the_plumber(funds, flat.maruf)

    entry, _ = service.record_give(session, flat.rabbi, data, clock())

    assert (entry.status, entry.bill_name, entry.bill) == (
        EntryStatus.WAITING,
        "Plumber",
        None,
    )
    assert service.bills_to_pay(session, flat.maruf, NOVEMBER, clock()).lines == []


def test_the_same_give_id_with_other_words_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) gave Maruf ৳800 of the home fund for "Plumber"
    WHEN  the same id is sent again for "Painter"
    THEN  it is refused, 409, and the money given still says "Plumber"
    """
    holds_home_fund(session, funds, flat.rabbi, "2000", clock)
    data = for_the_plumber(funds, flat.maruf)
    service.record_give(session, flat.rabbi, data, clock())

    with pytest.raises(HTTPException) as refused:
        other = data.model_copy(update={"note": "Painter"})
        service.record_give(session, flat.rabbi, other, clock())

    assert refused.value.status_code == 409
    assert session.get_one(Entry, data.id).note == "Plumber"


def for_a_new_plumber(funds: Funds, shopper: Membership, **changes: Any) -> GiveIn:
    """৳800 of the home fund given to ``shopper`` today for "Plumber", saved to
    our bills as Other with it, with changes."""
    new_bill = {"name": "Plumber", "bill_class": BillClass.OTHER}
    fields: dict[str, Any] = {"note": None, "new_bill": new_bill}
    return for_the_plumber(funds, shopper, **(fields | changes))


def test_a_new_bill_is_saved_with_the_money_given_for_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the home fund, and Our Flat has no
          "Plumber" in its bills
    WHEN  he gives Maruf ৳800 for it, saving it to our bills as Other; and
          the same give is sent again
    THEN  the money says "Plumber", our bills have the one new bill, and
          ৳800 was given once
    """
    holds_home_fund(session, funds, flat.rabbi, "2000", clock)
    data = for_a_new_plumber(funds, flat.maruf)

    saved, _ = service.record_give(session, flat.rabbi, data, clock())
    again, saved_now = service.record_give(session, flat.rabbi, data, clock())

    assert (saved.bill_name, again.id, saved_now) == ("Plumber", saved.id, False)
    [bill] = session.exec(select(BillCategory)).all()
    assert (bill.name, bill.bill_class) == ("Plumber", BillClass.OTHER)
    assert service.held_cash(session, funds.home.id, flat.rabbi.id) == 1200


@pytest.mark.parametrize(
    ("refused_for", "status"), [("more than he holds", 400), ("a name of ours", 409)]
)
def test_a_refused_give_saves_no_new_bill(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    refused_for: str,
    status: int,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳500 of the home fund, or ৳2,000 of it with
          "PLUMBER" already in Our Flat's bills
    WHEN  he gives Maruf ৳800 for a new bill "Plumber"
    THEN  it is refused, 400 or 409, and neither the bill nor the give is
          saved
    """
    ours: list[str] = []
    if refused_for == "a name of ours":
        ours = [a_category(session, flat.home_id, "PLUMBER").name]
    held = "2000" if ours else "500"
    holds_home_fund(session, funds, flat.rabbi, held, clock)
    data = for_a_new_plumber(funds, flat.maruf)

    with pytest.raises(HTTPException) as refused:
        service.record_give(session, flat.rabbi, data, clock())

    assert refused.value.status_code == status
    assert [bill.name for bill in session.exec(select(BillCategory))] == ours
    assert session.get(Entry, data.id) is None


def test_a_fund_says_what_it_refunded_in_the_month(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026; Rabbi (owner) refunded Hijam
          ৳100 of the home fund on 31 October and ৳2,000 in November, both
          confirmed, and Maruf ৳300 in November, waiting for him
    WHEN  November's moves are read
    THEN  the home fund refunded ৳2,000, and the grocery fund nothing
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    october = a_refund(
        session,
        flat.rabbi,
        flat.hijam,
        amount=Decimal(100),
        occurred_on=date(2026, 10, 31),
    )
    november = a_refund(session, flat.rabbi, flat.hijam)
    waiting = a_refund(session, flat.rabbi, flat.maruf, amount=Decimal(300))
    for refund in (october, november, waiting):
        service.record_refund(session, flat.rabbi, refund, clock())
    for refund in (october, november):
        confirm(session, flat.hijam, refund.id, clock())

    [grocery, home_fund] = totals_in(session, flat.maruf, NOVEMBER, clock())

    assert (grocery.refunded, home_fund.refunded) == (0, 2000)


def test_spent_from_a_fund_counts_money_given_and_less_returns(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026; on 31 October Rabbi (owner)
          bought ৳800 of groceries from the grocery fund he holds, and Maruf
          ৳420 from the ৳500 of it given to him
    WHEN  on 21 November ৳200 comes back for Rabbi's, and ৳100 for Maruf's,
          waiting for Rabbi
    THEN  the grocery fund spent ৳1,020 in October, the month of the
          groceries, and nothing in November
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    october = {"occurred_on": date(2026, 10, 31)}
    held = groceries(
        a_receipt(session, flat.rabbi),
        amount=Decimal(800),
        paid_from=PaidFrom.HELD,
        fund_id=funds.grocery.id,
        **october,
    )
    service.record_groceries(session, flat.rabbi, held, clock())
    given_id = marufs_confirmed(
        session,
        flat,
        clock,
        amount=Decimal(420),
        paid_from=PaidFrom.GIVEN,
        fund_id=funds.grocery.id,
        **october,
    )

    back = a_return(session, flat.rabbi)
    service.record_return(session, flat.rabbi, held.id, back, clock())
    waiting = a_return(session, flat.maruf, returned=Decimal(100))
    service.record_return(session, flat.maruf, given_id, waiting, clock())

    spent = [
        totals_in(session, flat.maruf, month, clock())[0].spent
        for month in (date(2026, 10, 1), NOVEMBER)
    ]
    assert spent == [1020, 0]


def test_money_with_members_says_what_it_was_last_given_for(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) gave Maruf ৳500 of the home fund for the cook's bill
          on 19 November, ৳800 for "Plumber" on the 20th, and ৳500 for the
          cook's bill again on the 21st
    WHEN  the funds are read after each one is confirmed
    THEN  Maruf's money is for the cook's bill, then "Plumber" and no bill,
          then the cook's bill again
    """
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    bill_id = cooks_bill(session, flat, clock)
    cook: dict[str, Any] = {"note": None, "bill_id": bill_id, "amount": Decimal(500)}
    seen = []

    for day, said in ((19, cook), (20, {}), (21, cook)):
        given_on = date(2026, 11, day)
        data = for_the_plumber(funds, flat.maruf, occurred_on=given_on, **said)
        give_confirmed(session, flat.rabbi, data, clock())
        [_, home] = service.home_funds(session, flat.maruf)
        [maruf] = home.with_shoppers
        seen.append((maruf.bill and maruf.bill.name, maruf.given_for))

    assert seen == [("Cook", None), (None, "Plumber"), ("Cook", None)]


def test_a_fund_lists_payments_in_waiting_whatever_their_month(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026; Maruf, who keeps the grocery
          fund, put ৳2,000 in it on 31 October, waiting for Rabbi, and
          corrects the ৳1,000 he put in in November, confirmed, to ৳1,200
    WHEN  the funds are read
    THEN  both wait in the grocery fund, the oldest first; Rabbi holds the
          ৳1,000, and nothing is locked in his cash or Maruf's
    """
    keeps(session, funds.grocery.id, flat.maruf)
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    october = money_in(
        a_receipt(session, flat.maruf),
        funds,
        flat.rabbi,
        occurred_on=date(2026, 10, 31),
    )
    november = money_in(
        a_receipt(session, flat.maruf), funds, flat.rabbi, amount=Decimal(1000)
    )
    for data in (october, november):
        service.record_fund_in(session, flat.maruf, data, clock())
    confirm(session, flat.rabbi, november.id, clock())
    correction = FundInCorrectionIn(
        id=uuid.uuid7(),
        kind="fund_in",
        occurred_on=TODAY,
        amount=Decimal(1200),
        receipt_id=a_receipt(session, flat.maruf).id,
        holder_id=flat.rabbi.id,
        reason="Gave 1,200",
    )
    service.record_correction(session, flat.maruf, november.id, correction, clock())

    [grocery, home_fund] = service.home_funds(session, flat.maruf)

    assert [each.id for each in grocery.waiting] == [october.id, correction.id]
    assert home_fund.waiting == []
    cash = {each.id: (each.cash, each.locked) for each in grocery.holders}
    assert (cash[flat.rabbi.id], cash[flat.maruf.id]) == ((1000, 0), (0, 0))


def test_a_refund_is_not_in_what_was_spent(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN in November Maruf's ৳800 of groceries, and ৳1,000 of the cook's
          bill Rabbi (owner) paid from the home fund
    WHEN  Rabbi refunds Hijam ৳2,000 of the home fund, and Hijam confirms it
    THEN  November still spent ৳800 on groceries, which the cost per meal
          uses, and ৳1,000 on bills; the home fund still spent ৳1,000
    """
    marufs_confirmed(session, flat, clock)
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    bill = toward(session, flat.rabbi, cooks_bill(session, flat, clock), "1000")
    service.record_bill_payment(session, flat.rabbi, bill, clock())

    refund = a_refund(session, flat.rabbi, flat.hijam)
    service.record_refund(session, flat.rabbi, refund, clock())
    confirm(session, flat.hijam, refund.id, clock())

    spent = service.month_summary(session, flat.maruf, NOVEMBER, clock()).spent
    assert (spent.groceries, spent.bills, spent.total) == (800, 1000, 1800)
    [_, home] = totals_in(session, flat.maruf, NOVEMBER, clock())
    assert home.spent == 1000


# Each page reads only what it shows (Phase 5, group 12).


def test_a_months_summary_says_what_is_still_to_pay(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026 and still owes October's gas,
          ৳600; Rabbi paid ৳1,000 of the cook's ৳2,500 for November; and
          Internet has a default estimate of ৳1,050
    WHEN  November's cards are read
    THEN  they say 3 bills and ৳3,150 are still to pay, as To pay does
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    gas = a_category(session, flat.home_id, "Gas")
    october = bill_in(
        gas, month=date(2026, 10, 1), amount=Decimal(600), due_on=None, note=None
    )
    service.add_bill(session, flat.rabbi, october, clock())
    a_category(
        session,
        flat.home_id,
        "Internet",
        BillClass.PREPAID,
        default_estimate=Decimal(1050),
    )
    holds_home_fund(session, funds, flat.rabbi, "3000", clock)
    part = toward(session, flat.rabbi, cooks_bill(session, flat, clock), "1000")
    service.record_bill_payment(session, flat.rabbi, part, clock())

    cards = service.month_summary(session, flat.maruf, NOVEMBER, clock())

    assert (cards.to_pay.total, cards.to_pay.count) == (Decimal(3150), 3)
    listed = service.bills_to_pay(session, flat.maruf, NOVEMBER, clock())
    assert listed.total == cards.to_pay.total


def money_of_every_kind(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """November has one entry of each kind, latest last: Rabbi's ৳5,000 of
    rent, ৳500 given to Maruf, ৳300 handed to Hijam and ৳200 refunded to him;
    Maruf's ৳800 of wire with ৳100 returned; ৳1,000 of the cook's bill."""
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    cook = cooks_bill(session, flat, clock)
    given = for_bill(funds, flat.maruf, cook, amount="500")
    service.record_give(session, flat.rabbi, given, clock())
    handed = handover(funds.home.id, flat.hijam, amount=Decimal(300))
    service.record_handover(session, flat.rabbi, handed, clock())
    refund = a_refund(session, flat.rabbi, flat.hijam, amount=Decimal(200))
    service.record_refund(session, flat.rabbi, refund, clock())
    wire_id = marufs_confirmed(session, flat, clock)
    back = a_return(session, flat.maruf, returned=Decimal(100))
    service.record_return(session, flat.maruf, wire_id, back, clock())
    paid = toward(session, flat.rabbi, cook, "1000")
    service.record_bill_payment(session, flat.rabbi, paid, clock())


def test_a_months_entries_are_only_groceries_and_bills_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN November has money put in, given, handed over and refunded,
          groceries with a return, and a bill paid
    WHEN  November's entries are read
    THEN  they are only the groceries and the bill paid
    """
    money_of_every_kind(session, flat, funds, clock)

    entries = service.month_entries(session, flat.maruf, NOVEMBER, clock()).entries

    assert {each.kind for each in entries} == {EntryKind.GROCERY, EntryKind.BILL}
    assert len(entries) == 2


def test_a_months_moves_are_only_money_still_at_home(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN November has groceries with a return, a bill paid, and money put
          in, given, handed over and refunded; Hijam rejected Maruf's rent,
          and Rabbi corrected his own ৳5,000 of rent to ৳5,500
    WHEN  November's moves are read
    THEN  they are the rent as it is now, ৳5,500, once; Maruf's rejected
          one; and the money refunded, handed over and given, latest first
    """
    money_of_every_kind(session, flat, funds, clock)
    marufs = rent(a_receipt(session, flat.maruf), funds, flat.hijam)
    service.record_fund_in(session, flat.maruf, marufs, clock())
    reason = RejectIn(reason=RejectReason.NOT_RECEIVED)
    service.reject_entry(session, flat.hijam, marufs.id, reason, clock())
    own = select(Entry.id).where(Entry.amount == 5000)
    corrected = FundInCorrectionIn(
        id=uuid.uuid7(),
        kind="fund_in",
        occurred_on=TODAY,
        amount=Decimal(5500),
        paid_for=PaidFor.RENT,
        method=PaymentMethod.CASH,
        receipt_id=a_receipt(session, flat.rabbi).id,
        holder_id=flat.rabbi.id,
        reason="Paid 5,500",
    )
    service.record_correction(
        session, flat.rabbi, session.exec(own).one(), corrected, clock()
    )

    moves = service.month_moves(session, flat.maruf, NOVEMBER, clock())

    assert moves.month == NOVEMBER
    assert [(each.kind, each.status, each.amount) for each in moves.entries] == [
        (EntryKind.FUND_IN, EntryStatus.CONFIRMED, 5500),
        (EntryKind.FUND_IN, EntryStatus.REJECTED, Decimal("3887.50")),
        (EntryKind.REFUND, EntryStatus.WAITING, 200),
        (EntryKind.HANDOVER, EntryStatus.WAITING, 300),
        (EntryKind.GIVE, EntryStatus.WAITING, 500),
    ]


# A long month comes in pages (Phase 5, group 14).


def rabbis_groceries(
    session: Session, flat: Flat, clock: MovableClock, count: int, **changes: Any
) -> list[uuid.UUID]:
    """``count`` of Rabbi's (owner) ৳100 groceries today, confirmed, made a
    minute apart, with changes; their ids, latest first."""
    ids: list[uuid.UUID] = []
    for number in range(count):
        data = groceries(
            a_receipt(session, flat.rabbi), **({"amount": Decimal(100)} | changes)
        )
        service.record_groceries(session, flat.rabbi, data, clock())
        entry = session.get_one(Entry, data.id)
        entry.created_at = clock() + timedelta(minutes=number)
        session.add(entry)
        ids.insert(0, data.id)
    session.flush()
    return ids


def test_an_expense_added_meanwhile_neither_repeats_nor_skips_a_row(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi's (owner) 31 groceries of today, made a minute apart
    WHEN  Maruf reads the first page, Rabbi adds groceries of today, and Maruf
          reads the page after it
    THEN  the first has the latest 30 and the second the one left: each of
          the 31 once
    """
    ids = rabbis_groceries(session, flat, clock, 31)

    first = service.month_entries(session, flat.maruf, NOVEMBER, clock())
    clock.advance(timedelta(hours=1))
    rabbis_groceries(session, flat, clock, 1)
    second = service.month_entries(
        session, flat.maruf, NOVEMBER, clock(), cursor=first.next_cursor
    )

    assert [each.id for each in first.entries] == ids[:30]
    assert [each.id for each in second.entries] == ids[30:]


def test_rows_made_at_the_same_moment_are_split_between_pages(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi's (owner) 31 groceries of today, all made at the same moment
    WHEN  Maruf reads the first page and the one after it
    THEN  each of the 31 is on one of them, once
    """
    ids = rabbis_groceries(session, flat, clock, 31)
    for entry_id in ids:
        session.get_one(Entry, entry_id).created_at = clock()
    session.flush()

    first = service.month_entries(session, flat.maruf, NOVEMBER, clock())
    second = service.month_entries(
        session, flat.maruf, NOVEMBER, clock(), cursor=first.next_cursor
    )

    seen = [each.id for each in [*first.entries, *second.entries]]
    assert sorted(seen) == sorted(ids)


def test_a_page_takes_the_same_queries_however_many_entries_follow_it(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi's (owner) 31 groceries of today: a page, and 1 after it
    WHEN  10 more are recorded, and Maruf reads the first page again
    THEN  it still has 30, and takes as many queries as before
    """
    listed: list[int] = []

    def read() -> None:
        page = service.month_entries(session, flat.maruf, NOVEMBER, clock())
        listed.append(len(page.entries))

    rabbis_groceries(session, flat, clock, 31)
    before = queries_of(session, read)
    rabbis_groceries(session, flat, clock, 10)

    after = queries_of(session, read)

    assert (listed, after) == ([30, 30], before)


def an_expense_from_each_source(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> dict[str, uuid.UUID]:
    """November's expenses by name: Rabbi's (owner) groceries from his pocket,
    from the grocery fund, and from the home fund with some of his pocket;
    his Internet from his pocket; Maruf's groceries from money given, waiting,
    and others from his pocket, rejected."""
    holding(session, funds, flat.rabbi, "2000", clock)
    holds_home_fund(session, funds, flat.rabbi, "300", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    bought = {
        "pocket": (flat.rabbi, {}),
        "grocery fund": (
            flat.rabbi,
            {"paid_from": PaidFrom.HELD, "fund_id": funds.grocery.id},
        ),
        "home fund": (
            flat.rabbi,
            {"paid_from": PaidFrom.HELD, "fund_id": funds.home.id, "with_pocket": True},
        ),
        "given, waiting": (
            flat.maruf,
            {"paid_from": PaidFrom.GIVEN, "fund_id": funds.grocery.id},
        ),
        "rejected": (flat.maruf, {}),
    }
    ids: dict[str, uuid.UUID] = {}
    for name, (buyer, changes) in bought.items():
        data = groceries(a_receipt(session, buyer), **changes)
        service.record_groceries(session, buyer, data, clock())
        ids[name] = data.id
    reject(session, flat.rabbi, ids["rejected"], clock())
    internet = bill_paid(
        a_receipt(session, flat.rabbi), an_internet_bill(session, flat)
    )
    service.record_bill_payment(session, flat.rabbi, internet, clock())
    return ids | {"internet": internet.id}


MARUF = "Maruf"


def filters_of(flat: Flat, funds: Funds, asked: dict[str, Any]) -> ExpenseFilters:
    """The filters ``asked``, with ``MARUF`` as his id and a fund by its kind."""
    if asked.get("member_id") == MARUF:
        asked = asked | {"member_id": flat.maruf.id}
    if "fund" in asked:
        fund = funds.home if asked["fund"] == FundKind.HOME else funds.grocery
        asked = asked | {"fund": fund.id}
    return ExpenseFilters(**asked)


@pytest.mark.parametrize(
    ("asked", "kept"),
    [
        ({"member_id": MARUF}, {"given, waiting", "rejected"}),
        ({"source": PaidFrom.POCKET}, {"pocket", "internet", "rejected"}),
        ({"fund": FundKind.GROCERY}, {"grocery fund"}),
        ({"source": PaidFrom.GIVEN}, {"given, waiting"}),
        ({"fund": FundKind.HOME}, {"home fund"}),
        ({"status": EntryStatus.WAITING}, {"given, waiting"}),
        ({"status": EntryStatus.REJECTED}, {"rejected"}),
        ({"member_id": MARUF, "source": PaidFrom.POCKET}, {"rejected"}),
    ],
)
def test_each_filter_keeps_only_its_expenses(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    asked: dict[str, Any],
    kept: set[str],
) -> None:
    """
    GIVEN November's expenses: groceries from the pocket, the grocery fund,
          the home fund and some pocket, and money given (waiting); others
          rejected; and Internet from the pocket
    WHEN  Hijam reads them by who paid, paid from, status, or two together
    THEN  he gets only those; an expense the pocket paid a part of is the
          fund's, as its row says
    """
    ids = an_expense_from_each_source(session, flat, funds, clock)

    page = service.month_entries(
        session, flat.hijam, NOVEMBER, clock(), filters_of(flat, funds, asked)
    )

    names = {entry_id: name for name, entry_id in ids.items()}
    assert {names[each.id] for each in page.entries} == kept


@pytest.mark.parametrize(
    ("kind", "kept"),
    [
        (EntryKind.BILL, {"internet"}),
        (
            EntryKind.GROCERY,
            {"pocket", "grocery fund", "home fund", "given, waiting", "rejected"},
        ),
    ],
)
def test_a_tab_keeps_only_its_kind(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    kind: ExpenseKind,
    kept: set[str],
) -> None:
    """
    GIVEN November's groceries, from every source, and an Internet bill paid
    WHEN  Hijam reads the bills, or the groceries
    THEN  he gets only those
    """
    ids = an_expense_from_each_source(session, flat, funds, clock)

    page = service.month_entries(session, flat.hijam, NOVEMBER, clock(), kind=kind)

    names = {entry_id: name for name, entry_id in ids.items()}
    assert {names[each.id] for each in page.entries} == kept


def test_filters_and_the_cursor_work_together(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi's (owner) 31 groceries of today, and between his oldest two
          and before them, Maruf's
    WHEN  Hijam reads Rabbi's first page and the one after it
    THEN  they have his latest 30, then his oldest, and nothing of Maruf's
    """
    ids = rabbis_groceries(session, flat, clock, 31)
    for minutes in (-1, 0.5):
        entry = session.get_one(Entry, maruf_waiting(session, flat, clock))
        entry.created_at = clock() + timedelta(minutes=minutes)
    session.flush()
    rabbis = ExpenseFilters(member_id=flat.rabbi.id)

    first = service.month_entries(session, flat.hijam, NOVEMBER, clock(), rabbis)
    second = service.month_entries(
        session, flat.hijam, NOVEMBER, clock(), rabbis, cursor=first.next_cursor
    )

    assert [each.id for each in first.entries] == ids[:30]
    assert [each.id for each in second.entries] == ids[30:]
    assert second.next_cursor is None


@pytest.mark.parametrize(
    ("asked", "spent"),
    [
        ({"member_id": MARUF}, ("600", "600", "0")),
        ({"source": PaidFrom.POCKET}, ("2100", "1050", "1050")),
        ({"fund": FundKind.GROCERY}, ("450", "450", "0")),
        ({"status": EntryStatus.CONFIRMED}, ("3000", "1950", "1050")),
        ({"member_id": MARUF, "source": PaidFrom.GIVEN}, ("0", "0", "0")),
    ],
)
def test_a_filters_first_page_says_what_its_expenses_come_to(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    asked: dict[str, Any],
    spent: tuple[str, str, str],
) -> None:
    """
    GIVEN November's confirmed expenses: Rabbi's (owner) ৳450 of groceries
          from each of his pocket, the grocery fund and the home fund, and
          ৳1,050 of Internet from his pocket; Maruf's ৳800 from his, with
          ৳200 back confirmed and ৳100 more waiting; others wait or were
          rejected
    WHEN  Hijam reads November's expenses by who paid, paid from, status, or
          two together: all of them, the groceries, then the bills
    THEN  each answer counts the confirmed ones kept, less their confirmed
          returns, whichever kind it lists
    """
    an_expense_from_each_source(session, flat, funds, clock)
    wire_id = marufs_confirmed(session, flat, clock)
    back = a_return(session, flat.maruf)
    service.record_return(session, flat.maruf, wire_id, back, clock())
    confirm(session, flat.rabbi, back.id, clock())
    more = a_return(session, flat.maruf, returned=Decimal("100.00"))
    service.record_return(session, flat.maruf, wire_id, more, clock())

    kinds: list[ExpenseKind | None] = [None, EntryKind.GROCERY, EntryKind.BILL]
    pages = [
        service.month_entries(
            session, flat.hijam, NOVEMBER, clock(), filters_of(flat, funds, asked), kind
        )
        for kind in kinds
    ]

    total, food, bills = (Decimal(each) for each in spent)
    comes_to = SpentOut(total=total, groceries=food, bills=bills)
    assert [page.spent for page in pages] == [comes_to] * 3


@pytest.mark.parametrize(
    ("status", "spent"),
    [
        (EntryStatus.WAITING, ("550", "450", "100")),
        (EntryStatus.REJECTED, ("300", "300", "0")),
        (EntryStatus.WITHDRAWN, ("450", "450", "0")),
    ],
)
def test_a_filter_on_a_status_that_doesnt_count_adds_the_amounts(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    status: ListedStatus,
    spent: tuple[str, str, str],
) -> None:
    """
    GIVEN Maruf's groceries in November: ৳450 waiting, ৳300 rejected and ৳450
          withdrawn; his ৳100 of Internet, waiting; and his ৳800, confirmed,
          with a correction to ৳430 waiting
    WHEN  Hijam reads November's expenses of one of those statuses
    THEN  the answer adds up their amounts, the correction not among them, as
          it isn't in the list
    """
    maruf_waiting(session, flat, clock)
    refused = groceries(a_receipt(session, flat.maruf), amount=Decimal(300))
    service.record_groceries(session, flat.maruf, refused, clock())
    reject(session, flat.rabbi, refused.id, clock())
    withdrawn(session, flat, clock)
    internet = bill_paid(
        a_receipt(session, flat.maruf),
        an_internet_bill(session, flat),
        amount=Decimal(100),
    )
    service.record_bill_payment(session, flat.maruf, internet, clock())
    wire_id = marufs_confirmed(session, flat, clock)
    correction = a_correction(session, flat.maruf)
    service.record_correction(session, flat.maruf, wire_id, correction, clock())

    page = service.month_entries(
        session, flat.hijam, NOVEMBER, clock(), ExpenseFilters(status=status)
    )

    total, food, bills = (Decimal(each) for each in spent)
    assert page.spent == SpentOut(total=total, groceries=food, bills=bills)


@pytest.mark.parametrize("asked", ["no filter", "the page after a filter's first"])
def test_no_other_page_says_what_its_expenses_come_to(
    session: Session, flat: Flat, clock: MovableClock, asked: str
) -> None:
    """
    GIVEN Rabbi (owner) bought groceries 31 times in November
    WHEN  Hijam reads the month with no filter, or the page after the first of
          Rabbi's
    THEN  the answer doesn't say what they come to
    """
    rabbis_groceries(session, flat, clock, 31)

    def read(filters: ExpenseFilters, cursor: str | None = None) -> EntriesOut:
        return service.month_entries(
            session, flat.hijam, NOVEMBER, clock(), filters, cursor=cursor
        )

    if asked == "no filter":
        page = read(ExpenseFilters())
    else:
        rabbis = ExpenseFilters(member_id=flat.rabbi.id)
        page = read(rabbis, read(rabbis).next_cursor)

    assert page.entries != []
    assert page.spent is None


def test_a_summary_names_everyone_who_paid(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN in November Rabbi's (owner) groceries are confirmed and Maruf's
          rejected; the ones Hijam bought were deleted
    WHEN  Hijam reads November's cards
    THEN  they name Maruf then Rabbi, not him
    """
    rabbis_groceries(session, flat, clock, 1)
    reject(session, flat.rabbi, maruf_waiting(session, flat, clock), clock())
    twice = groceries(a_receipt(session, flat.hijam))
    service.record_groceries(session, flat.hijam, twice, clock())
    why = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
    service.delete_entry(session, flat.rabbi, twice.id, why, clock())

    summary = service.month_summary(session, flat.hijam, NOVEMBER, clock())

    assert [(each.id, each.name) for each in summary.payers] == [
        (flat.maruf.id, "Maruf"),
        (flat.rabbi.id, "Rabbi Hasan"),
    ]


# What a saved expense answers (Phase 5, group 15).


@pytest.mark.parametrize(
    ("change", "total", "count"),
    [
        ("pay the owed bill", "1500.00", 2),
        ("pay the estimated one on the spot", "1500.00", 1),
        ("send twice", "1500.00", 2),
        ("edit", "1900.00", 2),
        ("confirm", "2500.00", 2),
        ("reject", "3500.00", 2),
        ("withdraw", "3500.00", 2),
        ("correct", "1900.00", 2),
    ],
)
def test_a_bill_paid_answers_what_is_still_to_pay_as_a_fresh_read_does(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    change: str,
    total: str,
    count: int,
) -> None:
    """
    GIVEN Our Flat owes the cook ৳2,500 and its Internet is estimated at
          ৳1,000; Maruf's ৳1,000 toward the cook's bill waits
    WHEN  Rabbi (owner) pays ৳1,000 more of the cook's bill, once or twice
          with one id, or ৳1,050 of Internet; or confirms or rejects Maruf's,
          or corrects it to ৳1,600; or Maruf edits it to ৳1,600 or withdraws it
    THEN  the answer says what November still has to pay, and of how many
          bills, as its cards do
    """
    rabbi, maruf = flat.rabbi, flat.maruf
    cook = cooks_bill(session, flat, clock)
    internet = a_category(
        session, flat.home_id, "Internet", default_estimate=Decimal(1000)
    )

    def pocket(payer: Membership) -> BillPaymentIn:
        return from_pocket(session, payer, cook, "1000")

    marufs, _ = service.record_bill_payment(session, maruf, pocket(maruf), clock())
    now = clock()

    match change:
        case "pay the owed bill":
            answer, _ = service.record_bill_payment(session, rabbi, pocket(rabbi), now)
        case "pay the estimated one on the spot":
            on_the_spot = bill_paid(a_receipt(session, rabbi), internet)
            answer, _ = service.record_bill_payment(session, rabbi, on_the_spot, now)
        case "send twice":
            sent = pocket(rabbi)
            service.record_bill_payment(session, rabbi, sent, now)
            answer, _ = service.record_bill_payment(session, rabbi, sent, now)
        case "edit":
            edit = bill_paid_edited(marufs.receipt_id, "1600")
            answer = service.edit_bill_payment(session, maruf, marufs.id, edit, now)
        case "confirm":
            answer = confirm(session, rabbi, marufs.id, now)
        case "reject":
            reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
            answer = service.reject_entry(session, rabbi, marufs.id, reason, now)
        case "withdraw":
            answer = service.withdraw_entry(session, maruf, marufs.id, now)
        case _:
            confirm(session, rabbi, marufs.id, now)
            correction = BillCorrectionIn(
                id=uuid.uuid7(),
                kind="bill",
                occurred_on=TODAY,
                amount=Decimal(1600),
                receipt_id=a_receipt(session, rabbi).id,
                paid_from=PaidFrom.POCKET,
                reason="Receipt says 1,600",
            )
            answer, _ = service.record_correction(
                session, rabbi, marufs.id, correction, now
            )

    cards = service.month_summary(session, rabbi, date(2026, 11, 1), now)
    assert answer.to_pay == cards.to_pay
    assert cards.to_pay == ToPaySummaryOut(total=Decimal(total), count=count)


@pytest.mark.parametrize("sends", [1, 2])
@pytest.mark.parametrize("bought", ["pocket", "grocery fund", "bill"])
def test_a_saved_expense_answers_no_funds(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    bought: str,
    sends: int,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund and ৳3,000 of the
          home fund, and Our Flat owes the cook ৳2,500
    WHEN  he records groceries from his pocket or the grocery fund, or ৳1,000
          of the cook's bill from the home fund, once or twice with one id
    THEN  the answer has no funds and no totals of theirs, as Expenses shows
          none, and only the bill's says what is still to pay
    """
    rabbi = flat.rabbi
    holding(session, funds, rabbi, "2000", clock)
    holds_home_fund(session, funds, rabbi, "3000", clock)
    cook = cooks_bill(session, flat, clock)
    from_fund = {"paid_from": PaidFrom.HELD, "fund_id": funds.grocery.id}
    source = {} if bought == "pocket" else from_fund
    shopping = groceries(a_receipt(session, rabbi), **source)
    paid = toward(session, rabbi, cook, "1000")

    def send() -> SavedEntryOut:
        if bought == "bill":
            return service.record_bill_payment(session, rabbi, paid, clock())[0]
        return service.record_groceries(session, rabbi, shopping, clock())[0]

    *_, answer = [send() for _ in range(sends)]

    assert (answer.funds, answer.totals) == (None, None)
    assert (answer.to_pay is not None) == (bought == "bill")


# Paid to on every expense (Phase 5, group 16).


def karim_store(session: Session, flat: Flat, **changes: Any) -> Contact:
    """Karim Store, a shop among Our Flat's contacts."""
    return a_contact(
        session, flat.home_id, "Karim Store", HomeContactKind.OTHER, **changes
    )


@pytest.mark.parametrize("named", [True, False], ids=["a contact", "no one"])
def test_groceries_say_whom_they_were_paid_to_or_no_one(
    session: Session, flat: Flat, clock: MovableClock, named: bool
) -> None:
    """
    GIVEN Karim Store is one of Our Flat's contacts
    WHEN  Maruf records ৳450 of groceries paid to Karim Store, or to no one
          named
    THEN  they say Karim Store, or no one
    """
    store = karim_store(session, flat)
    paid_to = {"paid_to_contact_id": store.id} if named else {}

    entry, _ = service.record_groceries(
        session,
        flat.maruf,
        groceries(a_receipt(session, flat.maruf), **paid_to),
        clock(),
    )

    assert (entry.paid_to and entry.paid_to.name) == ("Karim Store" if named else None)


def test_groceries_paid_to_a_contact_who_left_are_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Karim Store left Our Flat's contacts on 10 Nov
    WHEN  Maruf records groceries paid to Karim Store
    THEN  it is refused (400) and nothing is saved
    """
    store = karim_store(session, flat, ended_on=date(2026, 11, 10))
    data = groceries(a_receipt(session, flat.maruf), paid_to_contact_id=store.id)

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Karim Store has left; choose a current contact.",
    )
    assert session.get(Entry, data.id) is None


@pytest.mark.parametrize("how", ["edited", "corrected"])
def test_a_change_of_whom_groceries_were_paid_to_is_in_their_history(
    session: Session, flat: Flat, clock: MovableClock, how: str
) -> None:
    """
    GIVEN Maruf's ৳450 of groceries name no one, waiting or confirmed
    WHEN  Rabbi (owner) edits, or corrects, them to say Karim Store
    THEN  they say Karim Store, and the history has Paid to from no one to
          Karim Store, and nothing else changed
    """
    store = karim_store(session, flat)
    entry_id = maruf_waiting(session, flat, clock)
    receipt_id = session.get_one(Entry, entry_id).receipt_id
    assert receipt_id is not None
    if how == "edited":
        saved = service.edit_groceries(
            session,
            flat.rabbi,
            entry_id,
            edited(receipt_id, paid_to_contact_id=store.id),
            clock(),
        )
    else:
        confirm(session, flat.rabbi, entry_id, clock())
        saved, _ = service.record_correction(
            session,
            flat.rabbi,
            entry_id,
            a_correction(
                session,
                flat.rabbi,
                amount=Decimal("450.00"),
                items="Potatoes, onions, eggs",
                receipt_id=receipt_id,
                paid_to_contact_id=store.id,
            ),
            clock(),
        )

    assert saved.paid_to is not None and saved.paid_to.name == "Karim Store"
    [change] = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == saved.id, col(ChangeLog.old_values).is_not(None)
        )
    ).all()
    assert (change.old_values, change.new_values) == (
        {"paid_to": None},
        {"paid_to": "Karim Store"},
    )


@pytest.mark.parametrize(
    ("sent", "paid_to"),
    [({"paid_to_contact_id": None}, None), ({}, "Link3")],
    ids=["no one named", "nothing said"],
)
def test_a_bill_paid_to_no_one_named_doesnt_get_its_usual_contact(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    sent: dict[str, Any],
    paid_to: str | None,
) -> None:
    """
    GIVEN Our Flat's Internet bill is usually paid to Link3
    WHEN  Rabbi records it paid to no one named, or says nothing about it
    THEN  it names no one; or, with nothing said, Link3
    """
    internet = an_internet_bill(session, flat)

    entry, _ = service.record_bill_payment(
        session,
        flat.rabbi,
        bill_paid(a_receipt(session, flat.rabbi), internet, **sent),
        clock(),
    )

    assert (entry.paid_to and entry.paid_to.name) == paid_to


@pytest.mark.parametrize("how", ["edited", "corrected"])
@pytest.mark.parametrize(
    ("sent", "paid_to"),
    [({"paid_to_contact_id": None}, None), ({}, "Link3")],
    ids=["no one named", "nothing said"],
)
def test_a_changed_bill_paid_can_name_no_one(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    how: str,
    sent: dict[str, Any],
    paid_to: str | None,
) -> None:
    """
    GIVEN Maruf's internet top-up paid to Link3, waiting or confirmed
    WHEN  Rabbi (owner) edits, or corrects, it to no one named, or says
          nothing about it
    THEN  it names no one; or, with nothing said, still Link3
    """
    internet = an_internet_bill(session, flat)
    paid, _ = service.record_bill_payment(
        session,
        flat.maruf,
        bill_paid(a_receipt(session, flat.maruf), internet),
        clock(),
    )
    fields: dict[str, Any] = {
        "kind": "bill",
        "occurred_on": TODAY,
        "amount": Decimal("1050.00"),
        "note": "November top-up",
        "receipt_id": paid.receipt_id,
        "paid_from": PaidFrom.POCKET,
        "reason": "Wrong name",
    }
    if how == "edited":
        data = BillPaymentEditIn(**(fields | sent))
        saved = service.edit_bill_payment(session, flat.rabbi, paid.id, data, clock())
    else:
        confirm(session, flat.rabbi, paid.id, clock())
        saved, _ = service.record_correction(
            session,
            flat.rabbi,
            paid.id,
            BillCorrectionIn(id=uuid.uuid7(), **(fields | sent)),
            clock(),
        )

    assert (saved.paid_to and saved.paid_to.name) == paid_to


@pytest.mark.parametrize(
    ("phone", "saved_phones"),
    [({"phone": "01911223344"}, ["+8801911223344"]), ({}, [])],
    ids=["with a phone", "without"],
)
def test_someone_new_is_saved_to_contacts_with_the_expense(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    phone: dict[str, str],
    saved_phones: list[str],
) -> None:
    """
    GIVEN Our Flat has no contacts
    WHEN  Rabbi records groceries paid to someone new, Karim Store, with a
          phone or without
    THEN  Karim Store is a contact of the home, Other, from today, with that
          phone as the primary one, added by Rabbi in its history; the
          groceries are paid to them
    """
    data = groceries(
        a_receipt(session, flat.rabbi), new_paid_to={"name": "Karim Store"} | phone
    )

    entry, _ = service.record_groceries(session, flat.rabbi, data, clock())

    contact = session.exec(select(Contact)).one()
    assert (contact.name, contact.kind, contact.home_id, contact.started_on) == (
        "Karim Store",
        HomeContactKind.OTHER,
        flat.home_id,
        TODAY,
    )
    methods = session.exec(select(ContactMethod)).all()
    assert [each.value for each in methods] == saved_phones
    assert all(each.is_primary for each in methods)
    change = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.CONTACT)
    ).one()
    assert (change.entity_id, change.action, change.changed_by) == (
        contact.id,
        ChangeAction.CREATE,
        flat.rabbi.id,
    )
    assert entry.paid_to is not None
    assert entry.paid_to.id == contact.id


def test_a_refused_save_adds_no_contact(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Our Flat already has a bill called Internet
    WHEN  Rabbi records a bill paid to someone new, saved to our bills as
          another Internet
    THEN  it is refused (409), and Contacts has no one new
    """
    a_category(session, flat.home_id, "Internet", BillClass.PREPAID)
    data = BillPaymentIn(
        id=uuid.uuid7(),
        occurred_on=TODAY,
        amount=Decimal("1050.00"),
        receipt_id=a_receipt(session, flat.rabbi).id,
        paid_from=PaidFrom.POCKET,
        new_bill=NewBillIn(name="Internet", bill_class=BillClass.PREPAID),
        new_paid_to=NewPaidToIn(name="Karim Store"),
    )
    session.commit()

    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(session, flat.rabbi, data, clock())
    # As a refused request ends.
    session.rollback()

    assert refused.value.status_code == 409
    assert session.exec(select(Contact)).all() == []


@pytest.mark.parametrize(
    ("sent", "owed_to"),
    [
        ("nothing", "Rahima Begum"),
        ("a contact", "Karim Store"),
        ("no one", None),
        ("someone new", "Selina"),
    ],
)
def test_a_bill_not_paid_yet_starts_with_whom_it_is_owed_to(
    session: Session, flat: Flat, clock: MovableClock, sent: str, owed_to: str | None
) -> None:
    """
    GIVEN the cook is usually paid to Rahima Begum
    WHEN  Rabbi adds the cook's November bill saying nothing about whom it is
          owed to, naming Karim Store, no one, or someone new, Selina
    THEN  the bill is owed to Rahima Begum, Karim Store, no one or Selina
    """
    rahima = a_contact(session, flat.home_id)
    cook = a_category(session, flat.home_id, paid_to_contact_id=rahima.id)
    fields: dict[str, dict[str, Any]] = {
        "nothing": {},
        "a contact": {"paid_to_contact_id": karim_store(session, flat).id},
        "no one": {"paid_to_contact_id": None},
        "someone new": {"new_paid_to": {"name": "Selina"}},
    }

    bill, _ = service.add_bill(
        session, flat.rabbi, bill_in(cook, **fields[sent]), clock()
    )

    assert (bill.paid_to and bill.paid_to.name) == owed_to


def test_a_new_usual_contact_leaves_a_bill_already_added_as_it_is(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi added the cook's November bill, owed to Rahima Begum
    WHEN  the cook is usually paid to Selina from now on
    THEN  November's bill is still owed to Rahima Begum
    """
    bill_id = cooks_bill(session, flat, clock)
    cook = session.exec(select(BillCategory)).one()

    cook.paid_to_contact_id = a_contact(session, flat.home_id, "Selina").id
    session.add(cook)
    session.commit()

    bill = service.read_bill(session, flat.rabbi, bill_id)
    assert bill.paid_to is not None
    assert bill.paid_to.name == "Rahima Begum"


@pytest.mark.parametrize(
    ("left", "paid_to"),
    [(False, "Karim Store"), (True, None)],
    ids=["still a contact", "left"],
)
def test_a_bills_payment_gets_whom_it_is_owed_to_unless_they_left(
    session: Session, flat: Flat, clock: MovableClock, left: bool, paid_to: str | None
) -> None:
    """
    GIVEN the cook, usually paid to Rahima Begum, whose November bill is owed
          to Karim Store, still a contact or one who left
    WHEN  Rabbi pays ৳500 of it, saying nothing about whom it was paid to
    THEN  the payment names Karim Store, or no one
    """
    rahima = a_contact(session, flat.home_id)
    cook = a_category(session, flat.home_id, paid_to_contact_id=rahima.id)
    store = karim_store(session, flat)
    bill, _ = service.add_bill(
        session, flat.rabbi, bill_in(cook, paid_to_contact_id=store.id), clock()
    )
    if left:
        store.ended_on = TODAY
        session.add(store)
        session.commit()
    data = BillPaymentIn(
        id=uuid.uuid7(),
        occurred_on=TODAY,
        amount=Decimal("500.00"),
        bill_id=bill.id,
        receipt_id=a_receipt(session, flat.rabbi).id,
        paid_from=PaidFrom.POCKET,
    )

    paid, _ = service.record_bill_payment(session, flat.rabbi, data, clock())

    assert (paid.paid_to and paid.paid_to.name) == paid_to


@pytest.mark.parametrize(
    ("sent", "owed_to", "changes"),
    [
        (
            {"new_paid_to": {"name": "Selina"}},
            "Selina",
            [({"paid_to": "Rahima Begum"}, {"paid_to": "Selina"})],
        ),
        (
            {"paid_to_contact_id": None},
            None,
            [({"paid_to": "Rahima Begum"}, {"paid_to": None})],
        ),
        ({}, "Rahima Begum", []),
    ],
    ids=["someone new", "no one", "nothing said"],
)
def test_an_edit_changes_whom_a_bill_is_owed_to_and_the_history_keeps_both(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    sent: dict[str, Any],
    owed_to: str | None,
    changes: list[tuple[dict[str, Any], dict[str, Any]]],
) -> None:
    """
    GIVEN the cook's November bill, owed to Rahima Begum
    WHEN  Rabbi edits it to be owed to someone new, Selina, or to no one, or
          says nothing about it
    THEN  it is owed to them, and its history keeps the old and new name; or
          nothing changed
    """
    bill_id = cooks_bill(session, flat, clock)
    same: dict[str, Any] = {
        "amount": Decimal("2500.00"),
        "due_on": date(2026, 11, 30),
        "note": "November salary",
    }

    bill = service.edit_bill(
        session, flat.rabbi, bill_id, BillEditIn(**(same | sent)), clock()
    )

    assert (bill.paid_to and bill.paid_to.name) == owed_to
    history = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == bill_id, ChangeLog.action == ChangeAction.UPDATE
        )
    ).all()
    assert [(each.old_values, each.new_values) for each in history] == changes


@pytest.mark.parametrize("paid", [True, False], ids=["paid", "not paid yet"])
@pytest.mark.parametrize("someone_new", [True, False], ids=["someone new", "a contact"])
def test_a_bill_saved_to_our_bills_keeps_whom_it_was_paid_to_as_usual(
    session: Session, flat: Flat, clock: MovableClock, paid: bool, someone_new: bool
) -> None:
    """
    GIVEN Our Flat has no Gas bill, and Karim Store is one of its contacts
    WHEN  Rabbi records a gas bill paid, or not paid yet, to Karim Store or to
          someone new, Selina, and saves Gas to our bills
    THEN  Gas is usually paid to them from then on
    """
    store = karim_store(session, flat)
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "amount": Decimal("980.00"),
        "new_bill": NewBillIn(name="Gas", bill_class=BillClass.POSTPAID),
    } | (
        {"new_paid_to": NewPaidToIn(name="Selina")}
        if someone_new
        else {"paid_to_contact_id": store.id}
    )

    if paid:
        data = BillPaymentIn(
            occurred_on=TODAY,
            receipt_id=a_receipt(session, flat.rabbi).id,
            paid_from=PaidFrom.POCKET,
            **fields,
        )
        service.record_bill_payment(session, flat.rabbi, data, clock())
    else:
        owed = BillIn(month=date(2026, 11, 1), **fields)
        service.add_bill(session, flat.rabbi, owed, clock())

    gas = session.exec(select(BillCategory)).one()
    usual = session.get_one(Contact, gas.paid_to_contact_id)
    assert usual.name == ("Selina" if someone_new else "Karim Store")


# Funds' list comes in pages (Phase 5, group 17).


def test_a_months_moves_name_everyone_who_paid_or_got_money(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN in November Rabbi (owner) got ৳5,000 of rent, his own, and handed
          Hijam ৳300 of it; then he put in 30 more. Maruf only bought
          groceries
    WHEN  Maruf reads the moves, then the page after them
    THEN  both name Hijam and Rabbi, A to Z, and not Maruf
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    handed = handover(funds.home.id, flat.hijam, amount=Decimal(300))
    service.record_handover(session, flat.rabbi, handed, clock())
    maruf_waiting(session, flat, clock)
    clock.advance(timedelta(hours=1))
    for _ in range(30):
        holding(session, funds, flat.rabbi, "100", clock)

    first = service.month_moves(session, flat.maruf, NOVEMBER, clock())
    second = service.month_moves(
        session, flat.maruf, NOVEMBER, clock(), cursor=first.next_cursor
    )

    assert {each.holder.name for each in first.entries if each.holder} == {
        flat.rabbi.name
    }
    named = [[each.name for each in page.people] for page in (first, second)]
    assert named == [[flat.hijam.name, flat.rabbi.name]] * 2


@pytest.mark.parametrize(
    ("asked", "kept"),
    [
        ({"fund": "home"}, {"rent", "to the home fund", "refund"}),
        ({"fund": "grocery"}, {"put in", "to the home fund", "given"}),
        ({"member_id": "Hijam"}, {"refund"}),
        ({"member_id": MARUF}, {"rent", "given"}),
        ({"fund": "grocery", "member_id": MARUF}, {"given"}),
    ],
)
def test_each_filter_keeps_only_its_moves(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    asked: dict[str, Any],
    kept: set[str],
) -> None:
    """
    GIVEN in November Rabbi (owner) got Maruf's rent for the home fund and put
          ৳2,000 in the grocery fund; he moved ৳300 of that to the home fund,
          gave Maruf ৳500 for groceries and refunded Hijam ৳200 of the home
          fund
    WHEN  Hijam reads the moves by fund, by person, or by both
    THEN  he gets only those: money moved between the funds is in both, and
          a person's are those they paid and those they got; the people are
          everyone's, whatever the filters
    """
    paid = rent(a_receipt(session, flat.rabbi), funds, flat.rabbi)
    paid = paid.model_copy(update={"member_id": flat.maruf.id})
    service.record_fund_in(session, flat.rabbi, paid, clock())
    put_in = money_in(a_receipt(session, flat.rabbi), funds, flat.rabbi)
    service.record_fund_in(session, flat.rabbi, put_in, clock())
    moved = handover(
        funds.grocery.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(300)
    )
    service.record_handover(session, flat.rabbi, moved, clock())
    given = give(funds, flat.maruf)
    service.record_give(session, flat.rabbi, given, clock())
    refund = a_refund(session, flat.rabbi, flat.hijam, amount=Decimal(200))
    service.record_refund(session, flat.rabbi, refund, clock())
    names = {
        paid.id: "rent",
        put_in.id: "put in",
        moved.id: "to the home fund",
        given.id: "given",
        refund.id: "refund",
    }
    ids = {MARUF: flat.maruf.id, "Hijam": flat.hijam.id}
    if "member_id" in asked:
        asked = asked | {"member_id": ids[asked["member_id"]]}
    if "fund" in asked:
        asked = asked | {"fund": getattr(funds, asked["fund"]).id}

    moves = service.month_moves(
        session, flat.hijam, NOVEMBER, clock(), MoveFilters(**asked)
    )

    assert {names[each.id] for each in moves.entries} == kept
    assert len(moves.people) == 3


# Expenses asks for less, and stays fast (Phase 5, group 18).


def test_the_choices_name_current_contacts_and_our_bills(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rahima Begum (cook) and "karim store" (other) are contacts, and a
          caretaker who left; our bills are Wi-Fi, "cook", paid to Rahima, and a
          removed one
    WHEN  Rabbi (owner) reads Add expense's choices
    THEN  they are Karim's store and Rahima with their kinds, then cook with
          Rahima as its usual payee and Wi-Fi with none, A to Z
    """
    home_id = flat.rabbi.home_id
    rahima = a_contact(session, home_id)
    a_contact(session, home_id, "karim store", HomeContactKind.OTHER)
    left = date(2026, 11, 20)
    a_contact(session, home_id, "Asma", HomeContactKind.CARETAKER, ended_on=left)
    a_category(session, home_id, "Wi-Fi")
    a_category(session, home_id, "cook", paid_to_contact_id=rahima.id)
    a_category(session, home_id, "Dish line", archived_at=clock())

    choices = service.expense_choices(session, flat.rabbi)

    assert [(each.name, each.kind) for each in choices.payees] == [
        ("karim store", "other"),
        ("Rahima Begum", "cook"),
    ]
    assert [
        (each.name, each.paid_to and each.paid_to.name) for each in choices.bills
    ] == [("cook", "Rahima Begum"), ("Wi-Fi", None)]


def test_a_bill_whose_usual_contact_left_starts_with_no_one(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN Cook is usually paid to Rahima, who left
    WHEN  Rabbi (owner) reads Add expense's choices
    THEN  Cook is there, with no usual payee
    """
    home_id = flat.rabbi.home_id
    rahima = a_contact(session, home_id, ended_on=date(2026, 11, 20))
    a_category(session, home_id, paid_to_contact_id=rahima.id)

    [cook] = service.expense_choices(session, flat.rabbi).bills

    assert (cook.name, cook.paid_to) == ("Cook", None)


@pytest.mark.parametrize(
    ("reader", "payees"),
    [
        ("the owner", ["Mr. Karim", "Rahima Begum"]),
        ("a manager", ["Mr. Karim", "Rahima Begum"]),
        ("a member", ["Rahima Begum"]),
    ],
)
def test_the_landlord_is_a_choice_for_the_owner_and_managers_only(
    session: Session, flat: Flat, reader: str, payees: list[str]
) -> None:
    """
    GIVEN Mr. Karim is the landlord, whom Landlord rent is usually paid to, and
          Rahima Begum the cook
    WHEN  Rabbi (owner), Hijam (manager) or Maruf (member) reads the choices
    THEN  Mr. Karim is among the payees for Rabbi and Hijam only; Landlord rent
          names him to all three, as To pay does
    """
    home_id = flat.rabbi.home_id
    karim = a_contact(session, home_id, "Mr. Karim", HomeContactKind.LANDLORD)
    a_contact(session, home_id)
    a_category(
        session,
        home_id,
        "Landlord rent",
        BillClass.RENT,
        starting=StartingBill.LANDLORD_RENT,
        paid_to_contact_id=karim.id,
    )
    readers = {
        "the owner": flat.rabbi,
        "a manager": flat.hijam,
        "a member": flat.maruf,
    }

    choices = service.expense_choices(session, readers[reader])

    assert [each.name for each in choices.payees] == payees
    [rent] = choices.bills
    assert rent.starting == StartingBill.LANDLORD_RENT
    assert rent.paid_to is not None
    assert rent.paid_to.name == "Mr. Karim"


def test_the_choices_take_the_same_queries_however_many(
    session: Session, flat: Flat
) -> None:
    """
    GIVEN the Cook bill, usually paid to Rahima
    WHEN  the home has 4 more bills, each usually paid to someone else, and
          Rabbi (owner) reads the choices again
    THEN  reading them takes as many queries as before
    """
    home_id = flat.rabbi.home_id

    def read() -> object:
        return service.expense_choices(session, flat.rabbi)

    def add(name: str) -> None:
        payee = a_contact(session, home_id, f"{name} payee")
        a_category(session, home_id, name, paid_to_contact_id=payee.id)

    add("Cook")
    before = queries_of(session, read)
    for name in ("Gas", "Internet", "Water", "Garbage"):
        add(name)

    assert queries_of(session, read) == before


# Funds asks for less (Phase 5, group 19).


@pytest.mark.parametrize("chosen", ["the grocery fund", "Hijam"])
def test_a_months_totals_are_the_same_whatever_the_filters(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, chosen: str
) -> None:
    """
    GIVEN in November Rabbi (owner) put ৳1,000 in the grocery fund and ৳5,000
          in the home fund
    WHEN  Maruf reads November's moves of the grocery fund only, or of Hijam,
          who has none
    THEN  the totals are still both funds': ৳1,000 and ৳5,000 put in
    """
    holding(session, funds, flat.rabbi, "1000", clock)
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    filters = {
        "the grocery fund": MoveFilters(fund=funds.grocery.id),
        "Hijam": MoveFilters(member_id=flat.hijam.id),
    }

    moves = service.month_moves(session, flat.maruf, NOVEMBER, clock(), filters[chosen])

    assert moves.totals is not None
    assert [each.put_in for each in moves.totals] == [1000, 5000]


def test_only_the_first_page_of_a_months_moves_has_its_totals(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) put ৳100 in the grocery fund 31 times in November
    WHEN  Maruf reads the moves, then the page after them
    THEN  the first page says ৳3,100 was put in, and the second has no totals
    """
    for _ in range(31):
        holding(session, funds, flat.rabbi, "100", clock)

    first = service.month_moves(session, flat.maruf, NOVEMBER, clock())
    second = service.month_moves(
        session, flat.maruf, NOVEMBER, clock(), cursor=first.next_cursor
    )

    assert first.totals is not None
    assert first.totals[0].put_in == 3100
    assert second.totals is None


def test_a_funds_in_and_out_lists_this_month_latest_first(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026. On 31 October Rabbi (owner) put
          ৳2,000 in the grocery fund and gave Hijam ৳300 of it, which she still
          has. In November Maruf put ৳200 in on the 9th, waiting, and ৳100 on
          the 12th, rejected; Rabbi spent ৳620 on the 10th; and on the 11th he
          gave Maruf ৳500, who spent ৳450 of it the next day, put ৳1,000 in and
          spent ৳300
    WHEN  Maruf reads the grocery fund's in and out
    THEN  it has the 11th's spend, money put in and money given with ৳50 left,
          then the 10th and the 9th; not October's money, the rejected one, or
          Maruf's own spend, which is said with the money given to him
    """
    home = session.get_one(Home, flat.home_id)
    home.first_month = date(2026, 10, 1)
    session.add(home)
    rabbi, maruf = flat.rabbi, flat.maruf

    def puts_in(giver: Membership, amount: int, day: date) -> uuid.UUID:
        receipt = a_receipt(session, giver)
        changes = {"amount": Decimal(amount), "occurred_on": day}
        data = money_in(receipt, funds, rabbi, **changes)
        service.record_fund_in(session, giver, data, clock())
        return data.id

    def gives(shopper: Membership, amount: int, day: date) -> None:
        data = give(funds, shopper, amount=Decimal(amount), occurred_on=day)
        give_confirmed(session, rabbi, data, clock())

    def spends(buyer: Membership, amount: int, day: date, source: PaidFrom) -> None:
        receipt = a_receipt(session, buyer)
        changes = {"amount": Decimal(amount), "occurred_on": day}
        data = groceries(receipt, paid_from=source, fund_id=funds.grocery.id, **changes)
        service.record_groceries(session, buyer, data, clock())

    puts_in(rabbi, 2000, date(2026, 10, 31))
    gives(flat.hijam, 300, date(2026, 10, 31))
    puts_in(maruf, 200, date(2026, 11, 9))
    refused = puts_in(maruf, 100, date(2026, 11, 12))
    reason = RejectIn(reason=RejectReason.NOT_RECEIVED)
    service.reject_entry(session, rabbi, refused, reason, clock())
    spends(rabbi, 620, date(2026, 11, 10), PaidFrom.HELD)
    gives(maruf, 500, date(2026, 11, 11))
    spends(maruf, 450, date(2026, 11, 12), PaidFrom.GIVEN)
    puts_in(rabbi, 1000, date(2026, 11, 11))
    spends(rabbi, 300, date(2026, 11, 11), PaidFrom.HELD)

    rows = service.in_out(session, maruf, funds.grocery.id, clock())

    assert [
        (row.occurred_on.day, row.kind, row.who, row.amount, row.left) for row in rows
    ] == [
        (11, InOutKind.SPENT, "Rabbi Hasan", 300, None),
        (11, InOutKind.PUT_IN, "Rabbi Hasan", 1000, None),
        (11, InOutKind.GIVEN, "Maruf", 450, 50),
        (10, InOutKind.SPENT, "Rabbi Hasan", 620, None),
        (9, InOutKind.PUT_IN, "Maruf", 200, None),
    ]


@pytest.mark.parametrize(
    ("bought", "what"),
    [
        ("items written out", "Potatoes, onions, eggs"),
        ("priced items", "Rice, Oil, Chicken"),
        ("a bill", "Cook"),
    ],
)
def test_a_funds_in_and_out_says_what_was_bought(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    bought: str,
    what: str,
) -> None:
    """
    GIVEN Rabbi (owner) holds cash of both funds
    WHEN  he buys groceries from the grocery fund, their items written out or
          priced, or pays the cook's bill from the home fund, and Maruf reads
          that fund's in and out
    THEN  its latest row says the items, or the bill's name
    """
    rabbi = flat.rabbi
    if bought == "a bill":
        fund = funds.home
        holds_home_fund(session, funds, rabbi, "3000", clock)
        paid = toward(session, rabbi, cooks_bill(session, flat, clock), "1000")
        service.record_bill_payment(session, rabbi, paid, clock())
    else:
        fund = funds.grocery
        holding(session, funds, rabbi, "2000", clock)
        priced = {"amount": None, "items": None, "lines": three_items()}
        data = groceries(
            a_receipt(session, rabbi),
            paid_from=PaidFrom.HELD,
            fund_id=funds.grocery.id,
            **(priced if bought == "priced items" else {}),
        )
        service.record_groceries(session, rabbi, data, clock())

    spent, _ = service.in_out(session, flat.maruf, fund.id, clock())

    assert (spent.kind, spent.what) == (InOutKind.SPENT, what)


@pytest.mark.parametrize(
    ("since", "not_spent"),
    [
        ("nothing spent", True),
        ("spent some", False),
        ("spent some, then given more", True),
        ("a spend rejected", True),
    ],
)
def test_money_given_says_whether_any_was_spent_since_the_last_give(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    since: str,
    not_spent: bool,
) -> None:
    """
    GIVEN Rabbi (owner) gave Maruf ৳500 of the grocery fund
    WHEN  Maruf spends none of it, or ৳100 an hour later; and then Rabbi gives
          him ৳500 more, or rejects the ৳100
    THEN  the funds say it isn't spent, except once some was spent since the
          money last given
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    first = give(funds, flat.maruf)
    give_confirmed(session, flat.rabbi, first, clock())
    session.get_one(Entry, first.id).created_at = clock()
    clock.advance(timedelta(hours=1))
    if since != "nothing spent":
        receipt = a_receipt(session, flat.maruf)
        data = groceries(
            receipt,
            amount=Decimal(100),
            paid_from=PaidFrom.GIVEN,
            fund_id=funds.grocery.id,
        )
        service.record_groceries(session, flat.maruf, data, clock())
        session.get_one(Entry, data.id).created_at = clock()
        clock.advance(timedelta(hours=1))
        if since == "a spend rejected":
            reason = RejectIn(reason=RejectReason.AMOUNT_MISMATCH)
            service.reject_entry(session, flat.rabbi, data.id, reason, clock())
        if since == "spent some, then given more":
            more = give(funds, flat.maruf)
            give_confirmed(session, flat.rabbi, more, clock())
            session.get_one(Entry, more.id).created_at = clock()

    [grocery, _] = service.home_funds(session, flat.maruf)

    assert [each.not_spent for each in grocery.with_shoppers] == [not_spent]


# New funds (Phase 5, group 21).


def for_the_sofa(
    session: Session, giver: Membership, holder: Membership, **changes: Any
) -> FundInIn:
    """৳2,000 ``giver`` put in a new fund, "New sofa", in cash today, received
    by ``holder``, with changes."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "new_fund": {"name": "New sofa"},
        "holder_id": holder.id,
        "occurred_on": TODAY,
        "amount": Decimal(2000),
        "receipt_id": a_receipt(session, giver).id,
        "method": PaymentMethod.CASH,
    }
    return FundInIn(**(fields | changes))


def new_sofa(session: Session, flat: Flat, clock: MovableClock) -> Fund:
    """The new fund "New sofa", ৳2,000 of it held by Rabbi (owner)."""
    data = for_the_sofa(session, flat.rabbi, flat.rabbi)
    service.record_fund_in(session, flat.rabbi, data, clock())
    return fund_named(session, "New sofa")


def closed_sofa(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> Fund:
    """New sofa, closed after Rabbi moved its ৳2,000 to the home fund."""
    sofa = new_sofa(session, flat, clock)
    moved = handover(
        sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(2000)
    )
    service.record_handover(session, flat.rabbi, moved, clock())
    service.close_fund(session, flat.rabbi, sofa.id, clock())
    return sofa


def fund_named(session: Session, name: str) -> Fund:
    """The home's fund called ``name``."""
    return session.exec(select(Fund).where(Fund.name == name)).one()


def funds_and_entries(session: Session) -> tuple[list[str | None], int]:
    """The names of the new funds, and how many entries there are."""
    names = session.exec(select(Fund.name).where(Fund.kind == FundKind.CUSTOM)).all()
    return list(names), len(session.exec(select(Entry.id)).all())


def test_money_put_in_makes_a_new_fund_with_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Our Flat has a grocery fund and a home fund
    WHEN  Rabbi (owner) puts ৳2,000 of his in a new fund, "New sofa", in cash
    THEN  both are saved: he holds ৳2,000 of New sofa, and the answer has the
          fund as it is now
    """
    data = for_the_sofa(session, flat.rabbi, flat.rabbi)

    entry, saved_now = service.record_fund_in(session, flat.rabbi, data, clock())

    sofa = fund_named(session, "New sofa")
    assert (saved_now, entry.status) == (True, EntryStatus.CONFIRMED)
    assert entry.fund is not None
    assert (entry.fund.id, entry.fund.kind, entry.fund.name) == (
        sofa.id,
        FundKind.CUSTOM,
        "New sofa",
    )
    assert entry.funds is not None
    assert [(each.id, each.name, each.total) for each in entry.funds] == [
        (sofa.id, "New sofa", 2000)
    ]
    assert service.held_cash(session, sofa.id, flat.rabbi.id) == 2000


def test_cash_handed_into_a_new_fund_makes_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳5,000 of the home fund
    WHEN  he moves ৳3,000 of it to a new fund, "New sofa", which he keeps
    THEN  he holds ৳2,000 of the home fund and ৳3,000 of New sofa
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    data = handover(
        funds.home.id, flat.rabbi, new_fund={"name": "New sofa"}, amount=Decimal(3000)
    )

    entry, _ = service.record_handover(session, flat.rabbi, data, clock())

    sofa = fund_named(session, "New sofa")
    assert entry.to_fund is not None
    assert (entry.status, entry.to_fund.id) == (EntryStatus.CONFIRMED, sofa.id)
    held = [
        service.held_cash(session, fund.id, flat.rabbi.id)
        for fund in (funds.home, sofa)
    ]
    assert held == [2000, 3000]


@pytest.mark.parametrize("refused_for", ["a used receipt", "more cash than he holds"])
def test_a_refused_save_makes_no_new_fund(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, refused_for: str
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳500 of the home fund, put in with a receipt
    WHEN  he puts money in a new fund with the same receipt, or hands ৳800
          of that cash into one
    THEN  it is refused, 400, and neither the fund nor the entry is saved
    """
    receipt = a_receipt(session, flat.rabbi)
    paid = rent(receipt, funds, flat.rabbi, amount=Decimal(500))
    service.record_fund_in(session, flat.rabbi, paid, clock())

    with pytest.raises(HTTPException) as refused:
        if refused_for == "a used receipt":
            data = for_the_sofa(session, flat.rabbi, flat.rabbi, receipt_id=receipt.id)
            service.record_fund_in(session, flat.rabbi, data, clock())
        else:
            into_new: dict[str, Any] = {"new_fund": {"name": "New sofa"}}
            moved = handover(funds.home.id, flat.rabbi, amount=Decimal(800), **into_new)
            service.record_handover(session, flat.rabbi, moved, clock())

    assert refused.value.status_code == 400
    assert funds_and_entries(session) == ([], 1)


def test_a_new_funds_first_money_goes_to_the_owner_or_a_manager(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf is a member; a new fund has no keepers yet
    WHEN  Rabbi (owner) puts money in a new fund, "New sofa", which Maruf got
    THEN  it is refused with 400 "Maruf doesn't hold New sofa."
    """
    data = for_the_sofa(session, flat.rabbi, flat.maruf)

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Maruf doesn't hold New sofa.",
    )


@pytest.mark.parametrize("money", ["put in", "handed over"])
def test_the_same_save_again_makes_no_second_fund(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, money: str
) -> None:
    """
    GIVEN Rabbi (owner) put money in a new fund, or moved home fund cash into
          one
    WHEN  the same save is sent again
    THEN  it answers with the saved entry; there is one new fund, and no
          other entry
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    paid = for_the_sofa(session, flat.rabbi, flat.rabbi)
    moved = handover(funds.home.id, flat.rabbi, new_fund={"name": "New sofa"})

    def save() -> tuple[SavedEntryOut, bool]:
        if money == "put in":
            return service.record_fund_in(session, flat.rabbi, paid, clock())
        return service.record_handover(session, flat.rabbi, moved, clock())

    first, _ = save()
    again, saved_now = save()

    assert (again.id, saved_now) == (first.id, False)
    assert funds_and_entries(session) == (["New sofa"], 2)


def test_the_same_id_with_another_new_fund_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) put money in a new fund, "New sofa"
    WHEN  the same id is sent again for a new fund "New fridge"
    THEN  it is refused, 409, and there is still only New sofa
    """
    data = for_the_sofa(session, flat.rabbi, flat.rabbi)
    service.record_fund_in(session, flat.rabbi, data, clock())
    other = data.model_copy(update={"new_fund": FundNameIn(name="New fridge")})

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(session, flat.rabbi, other, clock())

    assert refused.value.status_code == 409
    assert funds_and_entries(session) == (["New sofa"], 1)


@pytest.mark.parametrize("saving", ["making", "renaming"])
@pytest.mark.parametrize("name", ["new SOFA", "home FUND", "Grocery fund"])
def test_a_funds_name_is_used_once(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    name: str,
    saving: str,
) -> None:
    """
    GIVEN Our Flat has "New sofa" and "New fridge"
    WHEN  Rabbi (owner) makes another fund with a name in use, in other
          letter case or the home fund's or the grocery fund's, or renames
          New fridge so
    THEN  it is refused with 409, naming it, and the funds stay as they are
    """
    new_sofa(session, flat, clock)
    fridge = for_the_sofa(
        session, flat.rabbi, flat.rabbi, new_fund={"name": "New fridge"}
    )
    service.record_fund_in(session, flat.rabbi, fridge, clock())

    with pytest.raises(HTTPException) as refused:
        if saving == "making":
            data = for_the_sofa(
                session, flat.rabbi, flat.rabbi, new_fund={"name": name}
            )
            service.record_fund_in(session, flat.rabbi, data, clock())
        else:
            fund_id = fund_named(session, "New fridge").id
            service.rename_fund(session, flat.rabbi, fund_id, FundNameIn(name=name))

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        f"There's already a fund called {name}.",
    )
    assert funds_and_entries(session) == (["New sofa", "New fridge"], 2)


@pytest.mark.parametrize(
    ("move", "rabbis", "hijams"),
    [("handed over", 1000, 1000), ("moved", 1000, 0), ("refunded", 1000, 0)],
)
def test_a_new_funds_cash_is_handed_over_moved_and_refunded(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    move: str,
    rabbis: int,
    hijams: int,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of New sofa
    WHEN  he hands ৳1,000 of it to Hijam (manager), moves it to the grocery
          fund, or refunds Maruf with it, each confirmed
    THEN  he holds ৳1,000 of New sofa, and Hijam only what he was handed
    """
    sofa = new_sofa(session, flat, clock)

    if move == "refunded":
        refund = a_refund(
            session, flat.rabbi, flat.maruf, fund_id=sofa.id, amount=Decimal(1000)
        )
        service.record_refund(session, flat.rabbi, refund, clock())
        confirm(session, flat.maruf, refund.id, clock())
    else:
        into: dict[str, Any] = (
            {"to_fund_id": funds.grocery.id} if move == "moved" else {}
        )
        handed = handover(sofa.id, flat.hijam, **into)
        service.record_handover(session, flat.rabbi, handed, clock())
        confirm(session, flat.hijam, handed.id, clock())

    held = [
        service.held_cash(session, sofa.id, who.id) for who in (flat.rabbi, flat.hijam)
    ]
    assert held == [rabbis, hijams]


def test_a_keeper_who_holds_a_new_funds_cash_cant_be_removed(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps New sofa and holds ৳300 of it
    WHEN  Rabbi (owner) takes him off its keepers
    THEN  it is refused with 400 "Maruf still holds ৳300. They hand it over
          first."
    """
    sofa = new_sofa(session, flat, clock)
    service.set_keepers(session, flat.rabbi, sofa.id, keepers(flat.maruf), clock())
    handed = handover(sofa.id, flat.maruf, amount=Decimal(300))
    service.record_handover(session, flat.rabbi, handed, clock())
    confirm(session, flat.maruf, handed.id, clock())

    with pytest.raises(HTTPException) as refused:
        service.set_keepers(session, flat.rabbi, sofa.id, keepers(), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Maruf still holds ৳300. They hand it over first.",
    )


def test_reading_the_funds_takes_the_same_queries_however_many_there_are(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳5,000 of the home fund
    WHEN  the home makes 3 more funds, and Maruf reads the funds again
    THEN  reading all 5 takes as many queries as reading 2
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)

    def read() -> object:
        return service.home_funds(session, flat.maruf)

    before = queries_of(session, read)
    for name in ("New sofa", "New fridge", "Eid"):
        data = for_the_sofa(session, flat.rabbi, flat.rabbi, new_fund={"name": name})
        service.record_fund_in(session, flat.rabbi, data, clock())

    assert queries_of(session, read) == before
    assert len(service.home_funds(session, flat.maruf)) == 5


def test_money_put_in_a_new_fund_is_what_its_member_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) put ৳2,000 of his in a new fund
    WHEN  what he paid in November is read
    THEN  it is ৳2,000, all put in a fund
    """
    new_sofa(session, flat, clock)

    paid = service.paid_by(session, flat.rabbi, NOVEMBER)

    assert (paid.total, paid.fund, paid.pocket) == (2000, 2000, 0)


@pytest.mark.parametrize(
    ("said", "refusal"),
    [
        (
            {"paid_for": PaidFor.RENT},
            "Money put into New sofa doesn't say what it is for.",
        ),
        ({"method": None}, "A payment into New sofa needs a method."),
    ],
    ids=["a purpose", "no method"],
)
def test_money_put_in_a_new_fund_says_only_how_it_was_paid(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    said: dict[str, Any],
    refusal: str,
) -> None:
    """
    GIVEN Our Flat's new fund, "New sofa"
    WHEN  Maruf puts money in it for rent, or without saying how he paid
    THEN  it is refused, 400
    """
    sofa = new_sofa(session, flat, clock)
    into = {"fund_id": sofa.id, "new_fund": None}
    data = for_the_sofa(session, flat.maruf, flat.rabbi, **(into | said))

    with pytest.raises(HTTPException) as refused:
        service.record_fund_in(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, refusal)


def test_a_renamed_funds_old_entries_show_its_new_name(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) put ৳2,000 in "New sofa"
    WHEN  he renames it "Sofa and table"
    THEN  the fund and the ৳2,000 say "Sofa and table"
    """
    sofa = new_sofa(session, flat, clock)

    renamed = service.rename_fund(
        session, flat.rabbi, sofa.id, FundNameIn(name="Sofa and table")
    )

    [entry] = service.month_moves(session, flat.maruf, NOVEMBER, clock()).entries
    assert entry.fund is not None
    assert (renamed.name, entry.fund.name) == ("Sofa and table", "Sofa and table")


def test_a_fund_with_money_left_cant_close(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of New sofa
    WHEN  Hijam (manager) closes it
    THEN  it is refused with 400, saying what is left, and it stays open
    """
    sofa = new_sofa(session, flat, clock)

    with pytest.raises(HTTPException) as refused:
        service.close_fund(session, flat.hijam, sofa.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "New sofa still has ৳2,000. Move it to another fund or refund it first.",
    )
    assert session.get_one(Fund, sofa.id).closed_at is None


@pytest.mark.parametrize("waiting", ["a payment", "cash of the home fund"])
def test_a_fund_with_money_on_its_way_in_cant_close(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, waiting: str
) -> None:
    """
    GIVEN New sofa has ৳0; Maruf's ৳500 for it waits for Hijam (manager), or
          ৳500 Rabbi (owner) moves into it from the home fund does
    WHEN  Rabbi closes it
    THEN  it is refused with 400 "Money in New sofa is still waiting to be
          confirmed."
    """
    holds_home_fund(session, funds, flat.rabbi, "500", clock)
    if waiting == "a payment":
        paid = for_the_sofa(session, flat.maruf, flat.hijam, amount=Decimal(500))
        service.record_fund_in(session, flat.maruf, paid, clock())
    else:
        moved = handover(
            funds.home.id,
            flat.hijam,
            new_fund={"name": "New sofa"},
            amount=Decimal(500),
        )
        service.record_handover(session, flat.rabbi, moved, clock())
    sofa = fund_named(session, "New sofa")

    with pytest.raises(HTTPException) as refused:
        service.close_fund(session, flat.rabbi, sofa.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Money in New sofa is still waiting to be confirmed.",
    )


@pytest.mark.parametrize(
    "change",
    [
        "put in",
        "moved in",
        "corrected",
        "sent again",
        "new keepers",
        "renamed",
        "closed again",
    ],
)
def test_a_closed_fund_takes_nothing(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, change: str
) -> None:
    """
    GIVEN Rabbi (owner) closed New sofa: its ৳2,000 went to the home fund, and
          Maruf's ৳500 for it was rejected
    WHEN  money is put or moved into it, its ৳2,000 is corrected to ৳2,500,
          Maruf sends his ৳500 again, or it gets keepers, another name or is
          closed again
    THEN  each is refused with 400 "New sofa is closed. It takes no money."
    """
    sofa = new_sofa(session, flat, clock)
    put_in = session.exec(select(Entry).where(Entry.fund_id == sofa.id)).one().id
    into: dict[str, Any] = {"fund_id": sofa.id, "new_fund": None}
    marufs = for_the_sofa(session, flat.maruf, flat.rabbi, amount=Decimal(500), **into)
    rejected, _ = service.record_fund_in(session, flat.maruf, marufs, clock())
    reject(session, flat.rabbi, rejected.id, clock())
    out = handover(sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(2000))
    service.record_handover(session, flat.rabbi, out, clock())
    service.close_fund(session, flat.rabbi, sofa.id, clock())
    corrected = FundInCorrectionIn(
        id=uuid.uuid7(),
        kind="fund_in",
        occurred_on=TODAY,
        amount=Decimal(2500),
        receipt_id=a_receipt(session, flat.rabbi).id,
        holder_id=flat.rabbi.id,
        method=PaymentMethod.CASH,
        reason="Gave 2,500",
    )
    again = FundInEditIn(
        kind="fund_in",
        occurred_on=TODAY,
        amount=Decimal(500),
        receipt_id=a_receipt(session, flat.maruf).id,
        holder_id=flat.rabbi.id,
        method=PaymentMethod.CASH,
    )
    changes: dict[str, Callable[[], object]] = {
        "put in": lambda: service.record_fund_in(
            session,
            flat.maruf,
            for_the_sofa(session, flat.maruf, flat.rabbi, **into),
            clock(),
        ),
        "moved in": lambda: service.record_handover(
            session,
            flat.rabbi,
            handover(funds.home.id, flat.rabbi, to_fund_id=sofa.id),
            clock(),
        ),
        "corrected": lambda: service.record_correction(
            session, flat.rabbi, put_in, corrected, clock()
        ),
        "sent again": lambda: service.edit_fund_in(
            session, flat.maruf, rejected.id, again, clock()
        ),
        "new keepers": lambda: service.set_keepers(
            session, flat.rabbi, sofa.id, keepers(flat.maruf), clock()
        ),
        "renamed": lambda: service.rename_fund(
            session, flat.rabbi, sofa.id, FundNameIn(name="Sofa")
        ),
        "closed again": lambda: service.close_fund(
            session, flat.rabbi, sofa.id, clock()
        ),
    }

    with pytest.raises(HTTPException) as refused:
        changes[change]()

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "New sofa is closed. It takes no money.",
    )


def test_a_closed_funds_entries_still_name_it_and_offer_no_change(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) put ৳2,000 in New sofa, moved it to the home fund and
          closed New sofa; before, Maruf's ৳500 for it was rejected
    WHEN  each reads his own entry
    THEN  both say New sofa; Rabbi isn't offered a correction, nor Maruf to
          send his again
    """
    sofa = new_sofa(session, flat, clock)
    marufs = for_the_sofa(
        session, flat.maruf, flat.rabbi, fund_id=sofa.id, new_fund=None
    )
    service.record_fund_in(session, flat.maruf, marufs, clock())
    reject(session, flat.rabbi, marufs.id, clock())
    out = handover(sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(2000))
    service.record_handover(session, flat.rabbi, out, clock())
    service.close_fund(session, flat.rabbi, sofa.id, clock())
    put_in = session.exec(
        select(Entry.id).where(
            Entry.member_id == flat.rabbi.id, Entry.kind == EntryKind.FUND_IN
        )
    ).one()

    rabbis = service.read_entry(session, flat.rabbi, put_in)
    his = service.read_entry(session, flat.maruf, marufs.id)

    assert [each.fund and each.fund.name for each in (rabbis, his)] == ["New sofa"] * 2
    assert (rabbis.can_correct, his.can_edit) == (False, False)


def test_closing_a_fund_ends_its_keepers_roles(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf keeps New sofa, which has ৳0
    WHEN  Rabbi (owner) closes it on 21 November
    THEN  Maruf stops keeping it that day, kept in history as Rabbi's change
    """
    sofa = new_sofa(session, flat, clock)
    service.set_keepers(session, flat.rabbi, sofa.id, keepers(flat.maruf), clock())
    out = handover(sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(2000))
    service.record_handover(session, flat.rabbi, out, clock())

    service.close_fund(session, flat.rabbi, sofa.id, clock())

    [link] = links_of(session, sofa.id)
    assert (link.membership_id, link.ended_on) == (flat.maruf.id, TODAY)
    [_, ended] = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity_id == link.id)
        .order_by(col(ChangeLog.id))
    ).all()
    assert (ended.changed_by, ended.new_values) == (
        flat.rabbi.id,
        {"ended_on": "2026-11-21"},
    )


def test_a_fund_never_closes_with_a_payment_on_its_way_in(engine: Engine) -> None:
    """
    GIVEN a home's fund "New sofa" with ৳0, committed
    WHEN  the owner closes it on one connection while ৳500 a manager puts in
          it is being saved on another
    THEN  the close waits for the payment, then is refused: the fund stays
          open with its ৳500
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0021", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000021", Role.OWNER)
        payer = new_member(setup, home.id, "Payer", "+8801500000022", Role.MANAGER)
        sofa = Fund(home_id=home.id, kind=FundKind.CUSTOM, name="New sofa")
        setup.add(sofa)
        receipt = a_receipt(setup, payer)
        setup.commit()
        home_id, owner_id, payer_id = home.id, owner.id, payer.id
        sofa_id = sofa.id
        paid = FundInIn(
            id=uuid.uuid7(),
            fund_id=sofa_id,
            occurred_on=now.date(),
            amount=Decimal(500),
            receipt_id=receipt.id,
            method=PaymentMethod.CASH,
        )
    outcomes: list[str] = []

    def close() -> None:
        with Session(engine) as own:
            closer = own.get_one(Membership, owner_id)
            try:
                service.close_fund(own, closer, sofa_id, now)
                outcomes.append("closed")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    closing = threading.Thread(target=close)

    def close_meanwhile(_: object) -> None:
        # The payment is checked, not written: the close runs now if it can.
        closing.start()
        closing.join(timeout=0.5)

    try:
        with Session(engine) as own:
            payer = own.get_one(Membership, payer_id)
            event.listen(own, "before_commit", close_meanwhile)
            service.record_fund_in(own, payer, paid, now)
        closing.join()

        assert outcomes == [
            "New sofa still has ৳500. Move it to another fund or refund it first."
        ]
        with Session(engine) as check:
            assert check.get_one(Fund, sofa_id).closed_at is None
            assert service.held_cash(check, sofa_id, payer_id) == 500
    finally:
        with engine.begin() as cleanup:
            for table in (
                "change_log",
                "entry",
                "attachment",
                "fund",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(
                text("DELETE FROM person WHERE phone LIKE '+880150000002%'")
            )
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


@pytest.mark.parametrize(
    ("change", "action", "old", "new"),
    [
        ("made", ChangeAction.CREATE, None, {"name": "New sofa"}),
        ("renamed", ChangeAction.UPDATE, {"name": "New sofa"}, {"name": "Sofa"}),
        (
            "closed",
            ChangeAction.UPDATE,
            {"closed_at": None},
            {"closed_at": "2026-11-21T04:00:00+00:00"},
        ),
    ],
)
def test_a_funds_changes_are_kept_in_history(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    change: str,
    action: ChangeAction,
    old: dict[str, Any] | None,
    new: dict[str, Any],
) -> None:
    """
    GIVEN Our Flat's owner, Rabbi, and Hijam, a manager
    WHEN  Rabbi makes New sofa, then Hijam renames or closes it
    THEN  history keeps who did it, and the old and new values
    """
    sofa = (
        closed_sofa(session, flat, funds, clock)
        if change == "closed"
        else new_sofa(session, flat, clock)
    )
    if change == "renamed":
        service.rename_fund(session, flat.hijam, sofa.id, FundNameIn(name="Sofa"))

    kept = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.FUND, ChangeLog.entity_id == sofa.id)
        .order_by(col(ChangeLog.id))
    ).all()

    who = flat.hijam if change == "renamed" else flat.rabbi
    last = kept[-1]
    assert (last.changed_by, last.action, last.old_values, last.new_values) == (
        who.id,
        action,
        old,
        new,
    )
    assert last.created_at is not None


def test_a_month_says_what_was_moved_between_funds(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳5,000 of the home fund. In November he moved
          ৳3,000 of it to a new fund, and ৳500 of that back. ৳200 more he
          moves there waits for Hijam (manager), as does ৳100 of the home
          fund he hands him
    WHEN  November's moves are read
    THEN  the home fund moved out ৳2,500, New sofa's ৳2,500 and the grocery
          fund's ৳0; nothing was put in New sofa
    """
    holds_home_fund(session, funds, flat.rabbi, "5000", clock)
    into = handover(
        funds.home.id, flat.rabbi, new_fund={"name": "New sofa"}, amount=Decimal(3000)
    )
    service.record_handover(session, flat.rabbi, into, clock())
    sofa = fund_named(session, "New sofa")
    for fund, holder, amount, changes in (
        (sofa, flat.rabbi, 500, {"to_fund_id": funds.home.id}),
        (funds.home, flat.hijam, 200, {"to_fund_id": sofa.id}),
        (funds.home, flat.hijam, 100, {}),
    ):
        handed = handover(fund.id, holder, amount=Decimal(amount), **changes)
        service.record_handover(session, flat.rabbi, handed, clock())

    totals = service.month_moves(session, flat.maruf, NOVEMBER, clock()).totals

    assert totals is not None
    assert [(each.fund_id, each.put_in, each.moved) for each in totals] == [
        (funds.grocery.id, 0, 0),
        (funds.home.id, 5000, -2500),
        (sofa.id, 0, 2500),
    ]


# Money from any fund (Phase 5, group 23).


def held_from(fund: Fund) -> dict[str, Any]:
    """Paid from the cash of ``fund`` the payer holds."""
    return {"paid_from": PaidFrom.HELD, "fund_id": fund.id}


def given_from(fund: Fund) -> dict[str, Any]:
    """Paid from the money of ``fund`` given to the payer."""
    return {"paid_from": PaidFrom.GIVEN, "fund_id": fund.id}


@pytest.mark.parametrize(
    ("source", "purpose", "name"),
    [
        ("Grocery fund", "the cook's bill", "Cook"),
        ("Grocery fund", "his own words", "Plumber"),
        ("Home fund", "groceries", None),
        ("New sofa", "groceries", None),
        ("New sofa", "the cook's bill", "Cook"),
        ("New sofa", "his own words", "Plumber"),
    ],
)
def test_any_fund_gives_money_for_anything(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    source: str,
    purpose: str,
    name: str | None,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund, the home fund and
          New sofa, and added the cook's bill
    WHEN  he gives Maruf ৳500 of one of them for groceries, naming nothing,
          for the cook's bill or for "Plumber", and Maruf confirms it
    THEN  it says that fund and what it is for; Rabbi holds ৳1,500 of it and
          Maruf has ৳500 to spend
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    holds_home_fund(session, funds, flat.rabbi, "2000", clock)
    sofa = new_sofa(session, flat, clock)
    fund = {"Grocery fund": funds.grocery, "Home fund": funds.home}.get(source, sofa)
    said: dict[str, Any] = {
        "groceries": {},
        "the cook's bill": {"bill_id": cooks_bill(session, flat, clock)},
        "his own words": {"note": "Plumber"},
    }[purpose]
    data = give(funds, flat.maruf, fund_id=fund.id, **said)

    entry = give_confirmed(session, flat.rabbi, data, clock())

    assert entry.fund is not None
    assert (entry.fund.name, entry.bill_name) == (source, name)
    assert service.held_cash(session, fund.id, flat.rabbi.id) == 1500
    assert service.given_cash(session, fund.id, flat.maruf.id) == 500


def test_more_than_i_hold_of_the_fund_isnt_given_whatever_i_hold_of_others(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund and ৳200 of the home
          fund
    WHEN  he gives Maruf ৳500 of the home fund
    THEN  it is refused with 400, and he still holds ৳200 of it
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    holds_home_fund(session, funds, flat.rabbi, "200", clock)
    data = give(funds, flat.maruf, fund_id=funds.home.id)

    with pytest.raises(HTTPException) as refused:
        service.record_give(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "You can't give more than the cash you hold.",
    )
    assert service.held_cash(session, funds.home.id, flat.rabbi.id) == 200


def test_only_someone_who_holds_a_new_fund_gives_its_money(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) keeps the grocery fund, not New sofa
    WHEN  he gives Hijam ৳500 of New sofa
    THEN  it is refused with 403, and nothing is given
    """
    sofa = new_sofa(session, flat, clock)
    keeps(session, funds.grocery.id, flat.maruf)
    data = give(funds, flat.hijam, fund_id=sofa.id)

    with pytest.raises(HTTPException) as refused:
        service.record_give(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only someone who holds New sofa can give its money.",
    )
    assert session.get(Entry, data.id) is None


def test_a_closed_fund_gives_no_money(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN New sofa is closed
    WHEN  Rabbi (owner) gives Maruf ৳500 of it
    THEN  it is refused with 400: New sofa is closed
    """
    sofa = closed_sofa(session, flat, funds, clock)
    data = give(funds, flat.maruf, fund_id=sofa.id)

    with pytest.raises(HTTPException) as refused:
        service.record_give(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "New sofa is closed. It takes no money.",
    )


@pytest.mark.parametrize("given_for", ["groceries", "the cook's bill"])
def test_money_given_pays_any_expense_whatever_it_was_given_for(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, given_for: str
) -> None:
    """
    GIVEN Rabbi (owner) gave Maruf ৳500 of New sofa for groceries, or for the
          cook's bill
    WHEN  Maruf pays ৳500 of the other with it
    THEN  it waits, all of it from the money of New sofa given, with ৳0 left
    """
    sofa = new_sofa(session, flat, clock)
    bill_id = cooks_bill(session, flat, clock)
    said = {"bill_id": bill_id} if given_for == "the cook's bill" else {}
    gave = give(funds, flat.maruf, fund_id=sofa.id, **said)
    give_confirmed(session, flat.rabbi, gave, clock())

    if given_for == "groceries":
        paid = from_pocket(session, flat.maruf, bill_id, "500")
        entry, _ = service.record_bill_payment(
            session, flat.maruf, paid.model_copy(update=given_from(sofa)), clock()
        )
    else:
        receipt = a_receipt(session, flat.maruf)
        bought = groceries(receipt, amount=Decimal(500), **given_from(sofa))
        entry, _ = service.record_groceries(session, flat.maruf, bought, clock())

    assert entry.fund is not None
    assert (entry.status, entry.shared_from, entry.fund.name, entry.shared_part) == (
        EntryStatus.WAITING,
        SharedFrom.GIVEN,
        "New sofa",
        500,
    )
    assert service.given_cash(session, sofa.id, flat.maruf.id) == 0


def test_money_given_from_two_funds_is_counted_apart(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) gave Maruf ৳300 of New sofa and ৳300 of the grocery
          fund
    WHEN  Maruf records ৳500 of groceries from New sofa's
    THEN  it is refused with 400, and he has ৳300 of each left
    """
    sofa = new_sofa(session, flat, clock)
    holding(session, funds, flat.rabbi, "2000", clock)
    for fund in (sofa, funds.grocery):
        gave = give(funds, flat.maruf, fund_id=fund.id, amount=Decimal(300))
        give_confirmed(session, flat.rabbi, gave, clock())
    receipt = a_receipt(session, flat.maruf)
    data = groceries(receipt, amount=Decimal(500), **given_from(sofa))

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.maruf, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't save: not enough money.",
    )
    assert [
        service.given_cash(session, fund.id, flat.maruf.id)
        for fund in (sofa, funds.grocery)
    ] == [300, 300]


@pytest.mark.parametrize(
    ("what", "source"),
    [
        ("groceries", "New sofa"),
        ("the cook's bill", "Grocery fund"),
        ("household things", "New sofa"),
    ],
)
def test_a_holder_pays_any_expense_from_any_fund_they_hold(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    what: str,
    source: str,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund and of New sofa, and
          added the cook's bill
    WHEN  he pays ৳500 of groceries or household things from New sofa, or of
          the cook's bill from the grocery fund
    THEN  it is saved from that fund, of which he holds ৳1,500
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    sofa = new_sofa(session, flat, clock)
    fund = sofa if source == "New sofa" else funds.grocery
    paid = {"amount": Decimal(500), **held_from(fund)}
    receipt = a_receipt(session, flat.rabbi)

    if what == "groceries":
        entry, _ = service.record_groceries(
            session, flat.rabbi, groceries(receipt, **paid), clock()
        )
    elif what == "household things":
        curtains = bill_paid(receipt, household(session, flat), note="Curtains", **paid)
        entry, _ = service.record_bill_payment(session, flat.rabbi, curtains, clock())
    else:
        bill_id = cooks_bill(session, flat, clock)
        cook = from_pocket(session, flat.rabbi, bill_id, "500")
        entry, _ = service.record_bill_payment(
            session, flat.rabbi, cook.model_copy(update=paid), clock()
        )

    assert entry.fund is not None
    assert (entry.fund.name, entry.shared_from, entry.pocket_part) == (
        source,
        SharedFrom.HELD,
        0,
    )
    assert service.held_cash(session, fund.id, flat.rabbi.id) == 1500


@pytest.mark.parametrize(
    "what",
    [
        "groceries",
        "groceries with his pocket",
        "a bill",
        "groceries edited",
        "a bill edited",
        "groceries corrected",
    ],
)
def test_a_payer_who_doesnt_hold_the_fund_is_refused_by_name(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, what: str
) -> None:
    """
    GIVEN Maruf (member) doesn't hold New sofa
    WHEN  ৳450 he paid is saved, edited or corrected as paid from it, alone
          or with his pocket
    THEN  it is refused with 400 "Maruf doesn't hold New sofa."
    """
    maruf, receipt = flat.maruf, a_receipt(session, flat.maruf)
    sofa = held_from(new_sofa(session, flat, clock))
    amount = Decimal(450)
    if what in ("groceries", "groceries with his pocket"):
        split = {"with_pocket": True} if what != "groceries" else {}
        data = groceries(receipt, **sofa, **split)
        save = partial(service.record_groceries, session, maruf, data)
    elif what == "a bill":
        paid = bill_paid(receipt, household(session, flat), amount=amount, **sofa)
        save = partial(service.record_bill_payment, session, maruf, paid)
    elif what == "a bill edited":
        paid = bill_paid(receipt, household(session, flat), amount=amount)
        service.record_bill_payment(session, maruf, paid, clock())
        edit = bill_paid_edited(receipt.id, "450", note="Curtains", **sofa)
        save = partial(service.edit_bill_payment, session, maruf, paid.id, edit)
    else:
        data = groceries(receipt)
        service.record_groceries(session, maruf, data, clock())
        change = edited(receipt.id, **sofa)
        save = partial(service.edit_groceries, session, maruf, data.id, change)
        if what == "groceries corrected":
            confirm(session, flat.rabbi, data.id, clock())
            corrected = a_correction(session, flat.rabbi, **sofa)
            save = partial(
                service.record_correction, session, flat.rabbi, data.id, corrected
            )

    with pytest.raises(HTTPException) as refused:
        save(clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Maruf doesn't hold New sofa.",
    )


@pytest.mark.parametrize("change", ["edited", "corrected"])
def test_an_expense_moved_to_another_fund_leaves_both_right(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, change: str
) -> None:
    """
    GIVEN Maruf (member) keeps the grocery fund and New sofa, holding ৳500 of
          each, and paid ৳450 of groceries from the grocery fund
    WHEN  he edits them while they wait, or Rabbi (owner) corrects them once
          confirmed, into New sofa's
    THEN  he holds ৳500 of the grocery fund and ৳50 of New sofa, and the
          answer has both funds
    """
    maruf = flat.maruf
    sofa = new_sofa(session, flat, clock)
    for fund in (funds.grocery, sofa):
        keeps(session, fund.id, maruf)
    holding(session, funds, maruf, "500", clock)
    moved = handover(sofa.id, maruf, amount=Decimal(500))
    service.record_handover(session, flat.rabbi, moved, clock())
    confirm(session, maruf, moved.id, clock())
    receipt = a_receipt(session, maruf)
    bought = groceries(receipt, **held_from(funds.grocery))
    service.record_groceries(session, maruf, bought, clock())

    if change == "edited":
        data = edited(receipt.id, **held_from(sofa))
        saved = service.edit_groceries(session, maruf, bought.id, data, clock())
    else:
        confirm(session, flat.rabbi, bought.id, clock())
        corrected = a_correction(
            session, flat.rabbi, amount=Decimal(450), **held_from(sofa)
        )
        saved, _ = service.record_correction(
            session, flat.rabbi, bought.id, corrected, clock()
        )

    assert [
        service.held_cash(session, fund.id, maruf.id) for fund in (funds.grocery, sofa)
    ] == [500, 50]
    assert saved.funds is not None
    assert [fund.name for fund in saved.funds] == ["Grocery fund", "New sofa"]


def test_an_expense_of_someone_who_stopped_keeping_its_fund_can_be_corrected(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf kept the grocery fund and spent all ৳450 he held of it on
          groceries, confirmed; then he stopped keeping it
    WHEN  Rabbi (owner) corrects what they were, still from the grocery fund
    THEN  the correction is saved, from the grocery fund
    """
    keeps(session, funds.grocery.id, flat.maruf)
    holding(session, funds, flat.maruf, "450", clock)
    entry_id = marufs_confirmed(
        session, flat, clock, amount=Decimal(450), **held_from(funds.grocery)
    )
    service.set_keepers(session, flat.rabbi, funds.grocery.id, keepers(), clock())
    data = a_correction(
        session, flat.rabbi, amount=Decimal(450), **held_from(funds.grocery)
    )

    saved, _ = service.record_correction(session, flat.rabbi, entry_id, data, clock())

    assert (saved.status, saved.shared_part) == (EntryStatus.CONFIRMED, 450)


def test_a_members_correction_cant_name_another_fund(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) holds ৳500 of the grocery fund and of the home fund,
          and his confirmed ৳450 of groceries came from the grocery fund
    WHEN  he sends a correction of them from the home fund
    THEN  it is refused with 400, and nothing is sent
    """
    for fund in (funds.grocery, funds.home):
        keeps(session, fund.id, flat.maruf)
    holding(session, funds, flat.maruf, "500", clock)
    holds_home_fund(session, funds, flat.maruf, "500", clock)
    entry_id = marufs_confirmed(
        session, flat, clock, amount=Decimal(450), **held_from(funds.grocery)
    )
    data = a_correction(
        session, flat.maruf, amount=Decimal(450), **held_from(funds.home)
    )

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.maruf, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "A correction keeps where it was paid from and who got it.",
    )
    assert session.get(Entry, data.id) is None


def test_a_closed_fund_pays_no_expense(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN New sofa is closed
    WHEN  Rabbi (owner) records groceries from it and his pocket
    THEN  it is refused with 400: New sofa is closed
    """
    sofa = closed_sofa(session, flat, funds, clock)
    receipt = a_receipt(session, flat.rabbi)
    data = groceries(receipt, with_pocket=True, **held_from(sofa))

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "New sofa is closed. It takes no money.",
    )
    assert session.get(Entry, data.id) is None


def test_the_cost_per_meal_counts_groceries_from_any_fund_and_never_a_bill(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund and of New sofa
    WHEN  he pays ৳450 of groceries from New sofa, and ৳1,050 of Internet from
          the grocery fund
    THEN  November's groceries, which the cost per meal divides, are ৳450
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    sofa = new_sofa(session, flat, clock)
    bought = groceries(a_receipt(session, flat.rabbi), **held_from(sofa))
    internet = bill_paid(
        a_receipt(session, flat.rabbi),
        an_internet_bill(session, flat),
        **held_from(funds.grocery),
    )

    service.record_groceries(session, flat.rabbi, bought, clock())
    service.record_bill_payment(session, flat.rabbi, internet, clock())

    assert service.confirmed_groceries(session, flat.home_id, NOVEMBER) == 450


def sofa_with_members(session: Session, flat: Flat, clock: MovableClock) -> Fund:
    """New sofa: Rabbi (owner) holds ৳1,500 of it, and Maruf was given ৳500."""
    sofa = new_sofa(session, flat, clock)
    gave = GiveIn(
        id=uuid.uuid7(),
        fund_id=sofa.id,
        member_id=flat.maruf.id,
        occurred_on=TODAY,
        amount=Decimal(500),
    )
    give_confirmed(session, flat.rabbi, gave, clock())
    return sofa


def test_who_can_pay_has_a_row_per_fund_with_money(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund and ৳1,500 of New
          sofa, of which Maruf was given ৳500; Hijam has nothing
    WHEN  who can pay is read, then again once the home has two more funds
    THEN  the open funds are named once; everyone is listed, with a row only
          for a fund they have money of; it takes the same queries
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    sofa = sofa_with_members(session, flat, clock)

    who = service.spendable_by(session, flat.home_id)

    assert [fund.name for fund in who.funds] == [
        "Grocery fund",
        "Home fund",
        "New sofa",
    ]
    assert [
        (each.name, [(row.fund_id, row.held, row.given) for row in each.cash])
        for each in who.members
    ] == [
        ("Hijam Shusil", []),
        ("Maruf", [(sofa.id, 0, 500)]),
        ("Rabbi Hasan", [(funds.grocery.id, 2000, 0), (sofa.id, 1500, 0)]),
    ]

    def read() -> object:
        return service.spendable_by(session, flat.home_id)

    before = queries_of(session, read)
    for name in ("Trip", "Fridge"):
        data = for_the_sofa(session, flat.rabbi, flat.rabbi, new_fund={"name": name})
        service.record_fund_in(session, flat.rabbi, data, clock())
    assert queries_of(session, read) == before


def test_an_expenses_page_says_what_its_payer_can_spend_of_a_new_fund(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf was given ৳500 of New sofa and spent ৳450 of it on groceries
          still waiting; another fund, Trip, is closed
    WHEN  he opens them
    THEN  he can spend ৳500 of New sofa's money given on them, and the open
          funds are named for the form
    """
    sofa = sofa_with_members(session, flat, clock)
    trip = Fund(home_id=flat.home_id, kind=FundKind.CUSTOM, name="Trip")
    session.add(trip)
    session.flush()
    service.close_fund(session, flat.rabbi, trip.id, clock())
    bought = groceries(a_receipt(session, flat.maruf), **given_from(sofa))
    service.record_groceries(session, flat.maruf, bought, clock())

    page = service.read_entry(session, flat.maruf, bought.id)

    assert page.spendable is not None
    assert [(row.fund_id, row.held, row.given) for row in page.spendable.cash] == [
        (sofa.id, 0, 500)
    ]
    assert [fund.name for fund in page.spendable.funds] == [
        "Grocery fund",
        "Home fund",
        "New sofa",
    ]


@pytest.mark.parametrize(
    ("asked", "kept"),
    [
        ("New sofa", ["Rabbi's from New sofa"]),
        ("money given", ["Maruf's from New sofa", "Maruf's from the grocery fund"]),
    ],
)
def test_a_new_funds_filter_keeps_what_its_held_cash_paid(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    asked: str,
    kept: list[str],
) -> None:
    """
    GIVEN Rabbi (owner) paid groceries from the New sofa cash he holds and from
          the grocery fund's; Maruf paid some from the money of each given to
          him
    WHEN  November's expenses are filtered by New sofa, or by money given
    THEN  New sofa keeps only Rabbi's; money given keeps both of Maruf's
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    sofa = sofa_with_members(session, flat, clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    names: dict[uuid.UUID, str] = {}
    for name, payer, source in (
        ("Rabbi's from New sofa", flat.rabbi, held_from(sofa)),
        ("Rabbi's from the grocery fund", flat.rabbi, held_from(funds.grocery)),
        ("Maruf's from New sofa", flat.maruf, given_from(sofa)),
        ("Maruf's from the grocery fund", flat.maruf, given_from(funds.grocery)),
    ):
        data = groceries(a_receipt(session, payer), **source)
        service.record_groceries(session, payer, data, clock())
        names[data.id] = name
    filters = (
        ExpenseFilters(fund=sofa.id)
        if asked == "New sofa"
        else ExpenseFilters(source=PaidFrom.GIVEN)
    )

    page = service.month_entries(session, flat.hijam, NOVEMBER, clock(), filters)

    assert sorted(names[each.id] for each in page.entries) == sorted(kept)


def test_a_months_summary_names_the_funds_whose_cash_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in October 2026, when Rabbi (owner) paid from the
          home fund; in November he paid the last of New sofa and closed it,
          and paid from his pocket; Maruf paid from grocery money given to him
    WHEN  November's cards are read
    THEN  they name New sofa only: the grocery fund only gave money, and the
          home fund paid in October
    """
    session.get_one(Home, flat.home_id).first_month = date(2026, 10, 1)
    holding(session, funds, flat.rabbi, "2000", clock)
    holds_home_fund(session, funds, flat.rabbi, "2000", clock)
    sofa = new_sofa(session, flat, clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    october = {"occurred_on": date(2026, 10, 31)}
    for payer, paid in (
        (flat.rabbi, held_from(funds.home) | october),
        (flat.rabbi, held_from(sofa) | {"amount": Decimal(2000)}),
        (flat.rabbi, {}),
        (flat.maruf, given_from(funds.grocery)),
    ):
        data = groceries(a_receipt(session, payer), **paid)
        service.record_groceries(session, payer, data, clock())
    service.close_fund(session, flat.rabbi, sofa.id, clock())

    cards = service.month_summary(session, flat.maruf, NOVEMBER, clock())

    assert [(fund.id, fund.name) for fund in cards.funds] == [(sofa.id, "New sofa")]
    assert [payer.name for payer in cards.payers] == ["Maruf", "Rabbi Hasan"]


def test_a_new_funds_spent_counts_cash_held_and_given_less_returns(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) bought ৳800 of groceries from New sofa, and Maruf ৳420
          from the money of it given to him
    WHEN  ৳200 comes back for Rabbi's
    THEN  New sofa spent ৳1,020 in November, and the others nothing
    """
    sofa = sofa_with_members(session, flat, clock)
    held = groceries(
        a_receipt(session, flat.rabbi), amount=Decimal(800), **held_from(sofa)
    )
    service.record_groceries(session, flat.rabbi, held, clock())
    given = groceries(
        a_receipt(session, flat.maruf), amount=Decimal(420), **given_from(sofa)
    )
    service.record_groceries(session, flat.maruf, given, clock())

    back = a_return(session, flat.rabbi)
    service.record_return(session, flat.rabbi, held.id, back, clock())

    totals = totals_in(session, flat.maruf, NOVEMBER, clock())
    spent = {each.fund_id: each.spent for each in totals}
    assert spent == {funds.grocery.id: 0, funds.home.id: 0, sofa.id: 1020}


def test_the_grocery_funds_in_and_out_names_a_bill_it_paid(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund
    WHEN  he pays ৳500 of the cook's bill from it
    THEN  its in and out on Home says ৳500 went on "Cook"
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    bill_id = cooks_bill(session, flat, clock)
    paid = from_pocket(session, flat.rabbi, bill_id, "500")
    data = paid.model_copy(update=held_from(funds.grocery))
    service.record_bill_payment(session, flat.rabbi, data, clock())

    rows = service.in_out(session, flat.maruf, funds.grocery.id, clock())

    spent = [(row.what, row.amount) for row in rows if row.kind == InOutKind.SPENT]
    assert spent == [("Cook", 500)]


@pytest.mark.parametrize(
    ("purposes", "what"),
    [
        (["groceries"], None),
        (["Cook"], "Cook"),
        (["Curtains", "Curtains"], "Curtains"),
        (["groceries", "Cook"], "Cook, groceries"),
    ],
)
def test_the_grocery_funds_in_and_out_says_what_money_was_given_for(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    purposes: list[str],
    what: str | None,
) -> None:
    """
    GIVEN Rabbi (owner) gave Maruf ৳500 of the grocery fund for each purpose:
          groceries, the cook's bill or curtains, a day apart
    WHEN  its in and out is read
    THEN  Maruf's one row says each purpose once, latest first; none when it
          was all for groceries
    """
    holding(session, funds, flat.rabbi, "2000", clock)
    for day, purpose in enumerate(purposes, start=10):
        given_for: dict[str, Any] = {"note": purpose}
        if purpose == "groceries":
            given_for = {}
        elif purpose == "Cook":
            given_for = {"bill_id": cooks_bill(session, flat, clock)}
        data = give(funds, flat.maruf, occurred_on=date(2026, 11, day), **given_for)
        give_confirmed(session, flat.rabbi, data, clock())

    rows = service.in_out(session, flat.maruf, funds.grocery.id, clock())

    given = [(row.who, row.what) for row in rows if row.kind == InOutKind.GIVEN]
    assert given == [("Maruf", what)]


def test_a_fund_with_money_given_out_cant_close(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) gave Maruf ৳500 and Hijam ৳300 of New sofa, and moved
          the ৳1,200 left to the home fund
    WHEN  he closes New sofa
    THEN  it is refused with 400, saying what Hijam, the first of them A to Z,
          still has; it stays open
    """
    sofa = sofa_with_members(session, flat, clock)
    hijams = give(funds, flat.hijam, fund_id=sofa.id, amount=Decimal(300))
    give_confirmed(session, flat.rabbi, hijams, clock())
    out = handover(sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(1200))
    service.record_handover(session, flat.rabbi, out, clock())

    with pytest.raises(HTTPException) as refused:
        service.close_fund(session, flat.rabbi, sofa.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Hijam Shusil still has ৳300 of New sofa. "
        "It must be spent or handed back first.",
    )
    assert session.get_one(Fund, sofa.id).closed_at is None


CLOSED_PAID = "New sofa is closed, so what it paid for can't change."


def rabbis_from_closed_sofa(
    session: Session, flat: Flat, clock: MovableClock
) -> GroceryIn:
    """Rabbi's (owner) ৳2,000 of groceries, all New sofa had; then he closed it."""
    sofa = new_sofa(session, flat, clock)
    receipt = a_receipt(session, flat.rabbi)
    bought = groceries(receipt, amount=Decimal(2000), **held_from(sofa))
    service.record_groceries(session, flat.rabbi, bought, clock())
    service.close_fund(session, flat.rabbi, sofa.id, clock())
    return bought


def marufs_rejected_by_closed_sofa(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> GroceryIn:
    """Maruf's ৳450 from money of New sofa given to him, rejected; then he handed
    the money back, Rabbi (owner) moved it out and closed New sofa."""
    sofa = sofa_with_members(session, flat, clock)
    bought = groceries(a_receipt(session, flat.maruf), **given_from(sofa))
    service.record_groceries(session, flat.maruf, bought, clock())
    reject(session, flat.rabbi, bought.id, clock())
    back = hand_back(funds, flat.rabbi, fund_id=sofa.id, amount=Decimal(500))
    service.record_handover(session, flat.maruf, back, clock())
    confirm(session, flat.rabbi, back.id, clock())
    out = handover(sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(2000))
    service.record_handover(session, flat.rabbi, out, clock())
    service.close_fund(session, flat.rabbi, sofa.id, clock())
    return bought


@pytest.mark.parametrize("change", ["returned", "deleted", "corrected", "sent again"])
def test_what_a_closed_fund_paid_for_cant_change(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, change: str
) -> None:
    """
    GIVEN Rabbi's (owner) groceries from New sofa, confirmed, or Maruf's from
          money of it given to him, rejected; then New sofa was closed
    WHEN  Rabbi returns, deletes or corrects his, or Maruf sends his again from
          his pocket
    THEN  it is refused with 400, and New sofa has no money
    """
    if change == "sent again":
        bought = marufs_rejected_by_closed_sofa(session, flat, funds, clock)
        data = edited(a_receipt(session, flat.maruf).id)
        save = partial(service.edit_groceries, session, flat.maruf, bought.id, data)
    else:
        bought = rabbis_from_closed_sofa(session, flat, clock)
        rabbi = flat.rabbi
        save = {
            "returned": partial(
                service.record_return,
                session,
                rabbi,
                bought.id,
                a_return(session, rabbi),
            ),
            "deleted": partial(
                service.delete_entry,
                session,
                rabbi,
                bought.id,
                DeleteIn(reason=DeleteReason.ENTERED_TWICE),
            ),
            "corrected": partial(
                service.record_correction,
                session,
                rabbi,
                bought.id,
                a_correction(session, rabbi),
            ),
        }[change]

    with pytest.raises(HTTPException) as refused:
        save(clock())

    assert (refused.value.status_code, refused.value.detail) == (400, CLOSED_PAID)
    assert bought.fund_id is not None
    cash = [
        service.held_cash(session, bought.fund_id, flat.rabbi.id),
        service.given_cash(session, bought.fund_id, flat.maruf.id),
    ]
    assert cash == [0, 0]


@pytest.mark.parametrize("whose", ["Rabbi's", "Maruf's rejected"])
def test_the_page_of_what_a_closed_fund_paid_offers_no_change_and_says_why(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, whose: str
) -> None:
    """
    GIVEN Rabbi's (owner) groceries from New sofa, or Maruf's rejected ones;
          then New sofa was closed; and Rabbi's from his pocket
    WHEN  each opens his own
    THEN  New sofa's offer no return, edit, correction or delete and say why;
          the pocket's offer them and say nothing
    """
    if whose == "Rabbi's":
        bought, reader = rabbis_from_closed_sofa(session, flat, clock), flat.rabbi
    else:
        bought = marufs_rejected_by_closed_sofa(session, flat, funds, clock)
        reader = flat.maruf
    pocket = groceries(a_receipt(session, flat.rabbi))
    service.record_groceries(session, flat.rabbi, pocket, clock())

    page = service.read_entry(session, reader, bought.id)
    others = service.read_entry(session, flat.rabbi, pocket.id)

    offered = (page.can_return, page.can_edit, page.can_correct, page.can_delete)
    assert (offered, page.cant_change) == ((False,) * 4, CLOSED_PAID)
    assert (others.can_return, others.can_delete, others.cant_change) == (
        True,
        True,
        None,
    )


def test_a_fund_never_closes_with_a_return_on_its_way_back(engine: Engine) -> None:
    """
    GIVEN the owner's confirmed ৳500 of groceries, all that New sofa had,
          committed
    WHEN  the owner closes New sofa on one connection while a manager's return
          of ৳200 of them is being saved on another
    THEN  the close waits for the return, then is refused: New sofa stays open
          with its ৳200
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0031", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000031", Role.OWNER)
        manager = new_member(setup, home.id, "Mina", "+8801500000032", Role.MANAGER)
        sofa = Fund(home_id=home.id, kind=FundKind.CUSTOM, name="New sofa")
        setup.add(sofa)
        setup.flush()
        put_in = FundInIn(
            id=uuid.uuid7(),
            fund_id=sofa.id,
            occurred_on=now.date(),
            amount=Decimal(500),
            receipt_id=a_receipt(setup, owner).id,
            method=PaymentMethod.CASH,
        )
        service.record_fund_in(setup, owner, put_in, now)
        bought = groceries(
            a_receipt(setup, owner),
            occurred_on=now.date(),
            amount=Decimal(500),
            **held_from(sofa),
        )
        service.record_groceries(setup, owner, bought, now)
        back = a_return(setup, manager, occurred_on=now.date())
        setup.commit()
        home_id, owner_id, manager_id = home.id, owner.id, manager.id
        sofa_id = sofa.id
    outcomes: list[str] = []

    def close() -> None:
        with Session(engine) as own:
            closer = own.get_one(Membership, owner_id)
            try:
                service.close_fund(own, closer, sofa_id, now)
                outcomes.append("closed")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    closing = threading.Thread(target=close)

    def close_meanwhile(_: object) -> None:
        closing.start()
        closing.join(timeout=0.5)

    try:
        with Session(engine) as own:
            returner = own.get_one(Membership, manager_id)
            event.listen(own, "before_commit", close_meanwhile)
            service.record_return(own, returner, bought.id, back, now)
        closing.join()

        assert outcomes == [
            "New sofa still has ৳200. Move it to another fund or refund it first."
        ]
        with Session(engine) as check:
            assert check.get_one(Fund, sofa_id).closed_at is None
            assert service.held_cash(check, sofa_id, owner_id) == 200
    finally:
        with engine.begin() as cleanup:
            for table in (
                "change_log",
                "entry",
                "attachment",
                "fund",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(
                text("DELETE FROM person WHERE phone LIKE '+880150000003%'")
            )
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


def test_an_expenses_history_names_the_fund_it_was_paid_from(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Maruf (member) was given ৳500 of New sofa and ৳500 of the grocery
          fund, and his ৳450 of groceries from the grocery fund's wait
    WHEN  he edits them to ৳600 from New sofa's and his pocket, and Rabbi then
          renames New sofa "Sofa set"
    THEN  the history says they were from grocery money given, and are from
          Sofa set's and his pocket
    """
    sofa = sofa_with_members(session, flat, clock)
    holding(session, funds, flat.rabbi, "2000", clock)
    give_confirmed(session, flat.rabbi, give(funds, flat.maruf), clock())
    receipt = a_receipt(session, flat.maruf)
    bought = groceries(receipt, **given_from(funds.grocery))
    service.record_groceries(session, flat.maruf, bought, clock())
    data = edited(receipt.id, amount=Decimal(600), with_pocket=True, **given_from(sofa))
    service.edit_groceries(session, flat.maruf, bought.id, data, clock())
    name = FundNameIn(name="Sofa set")
    service.rename_fund(session, flat.rabbi, sofa.id, name)

    page = service.read_entry(session, flat.hijam, bought.id)

    assert page.history is not None
    [change] = [
        each for each in page.history[0].changes if each.field == EntryField.PAID_FROM
    ]
    assert [
        (side.paid_from, side.fund and side.fund.name, side.with_pocket)
        for side in (change.old, change.new)
        if isinstance(side, PaidFromOut)
    ] == [
        (PaidFrom.GIVEN, "Grocery fund", False),
        (PaidFrom.GIVEN, "Sofa set", True),
    ]


@pytest.mark.parametrize(
    ("kept", "read"),
    [
        ("pocket", (PaidFrom.POCKET, None, False)),
        ("grocery_fund", (PaidFrom.HELD, "Grocery fund", False)),
        ("home_fund+pocket", (PaidFrom.HELD, "Home fund", True)),
        ("given", (PaidFrom.GIVEN, "Grocery fund", False)),
        ("given+pocket", (PaidFrom.GIVEN, "Grocery fund", True)),
        ("a bill's given", (PaidFrom.GIVEN, "Home fund", False)),
    ],
)
def test_a_change_kept_before_any_fund_could_pay_is_still_read(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    kept: str,
    read: tuple[PaidFrom, str | None, bool],
) -> None:
    """
    GIVEN an edit of Maruf's groceries, or of a bill he paid, kept when the
          history had only words: "given" was the grocery fund's for groceries
          and the home fund's for a bill
    WHEN  the entry is read
    THEN  its history names the fund the words meant
    """
    receipt = a_receipt(session, flat.maruf)
    if kept == "a bill's given":
        paid = bill_paid(receipt, an_internet_bill(session, flat))
        service.record_bill_payment(session, flat.maruf, paid, clock())
        entry_id, words = paid.id, "given"
    else:
        bought = groceries(receipt)
        service.record_groceries(session, flat.maruf, bought, clock())
        entry_id, words = bought.id, kept
    record_change(
        session,
        home_id=flat.home_id,
        changed_by=flat.maruf.id,
        entity=ChangeEntity.ENTRY,
        entity_id=entry_id,
        action=ChangeAction.UPDATE,
        old_values={"paid_from": words},
        new_values={"paid_from": "pocket"},
    )
    session.flush()

    page = service.read_entry(session, flat.maruf, entry_id)

    assert page.history is not None
    side = page.history[0].changes[0].old
    assert isinstance(side, PaidFromOut)
    assert (side.paid_from, side.fund and side.fund.name, side.with_pocket) == read


@pytest.mark.parametrize(
    ("who", "can_pay"),
    [
        ("the owner", True),
        ("a keeper of New sofa", True),
        ("a member", False),
        ("a keeper until New sofa closed", False),
    ],
)
def test_whoever_holds_any_fund_can_pay_a_bill(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    who: str,
    can_pay: bool,
) -> None:
    """
    GIVEN Rabbi is the owner; Maruf (member) keeps New sofa, or nothing, or
          kept New sofa until it was closed
    WHEN  each reads what there is to pay
    THEN  it says he can pay a bill while he holds any fund
    """
    sofa = new_sofa(session, flat, clock)
    if who.startswith("a keeper"):
        service.set_keepers(session, flat.rabbi, sofa.id, keepers(flat.maruf), clock())
    if who == "a keeper until New sofa closed":
        out = handover(
            sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(2000)
        )
        service.record_handover(session, flat.rabbi, out, clock())
        service.close_fund(session, flat.rabbi, sofa.id, clock())
    reader = flat.rabbi if who == "the owner" else flat.maruf

    answer = service.bills_to_pay(session, reader, NOVEMBER, clock())

    assert answer.can_pay is can_pay


# An expense paid by several people (Phase 5, group 25).


def part(payer: Membership, amount: str, **changes: Any) -> PartIn:
    """``amount`` paid from ``payer``'s pocket, or from what ``changes`` say."""
    fields: dict[str, Any] = {
        "member_id": payer.id,
        "paid_from": PaidFrom.POCKET,
        "amount": Decimal(amount),
    }
    return PartIn(**(fields | changes))


def fish(
    session: Session, sender: Membership, *parts: PartIn, **changes: Any
) -> GroceryIn:
    """Fish bought today, paid in these parts, with a receipt ``sender`` uploaded."""
    fields: dict[str, Any] = {
        "id": uuid.uuid7(),
        "occurred_on": TODAY,
        "amount": sum(each.amount for each in parts),
        "items": "Fish",
        "receipt_id": a_receipt(session, sender).id,
        "parts": list(parts),
    }
    return GroceryIn(**(fields | changes))


def fish_edited(
    receipt_id: uuid.UUID | None, *parts: PartIn, **changes: Any
) -> GroceryEditIn:
    """Fish edited to be paid in these parts."""
    fields: dict[str, Any] = {
        "kind": "grocery",
        "occurred_on": TODAY,
        "amount": sum(each.amount for each in parts),
        "items": "Fish",
        "receipt_id": receipt_id,
        "parts": list(parts),
    }
    return GroceryEditIn(**(fields | changes))


def marufs_and_hijams_fish(
    session: Session, flat: Flat, clock: MovableClock, **changes: Any
) -> SavedEntryOut:
    """Fish for ৳150 Maruf added, waiting: ৳100 of his, ৳50 of Hijam's pocket."""
    data = fish(
        session, flat.maruf, part(flat.maruf, "100"), part(flat.hijam, "50"), **changes
    )
    saved, _ = service.record_groceries(session, flat.maruf, data, clock())
    return saved


def paid_in(entry: EntryOut) -> list[tuple[str, Decimal]]:
    """Who paid each part of an expense, and how much."""
    assert entry.split is not None
    return [(each.member.name, each.amount) for each in entry.split.parts]


def second_part(entry: EntryOut) -> uuid.UUID:
    """The id of an expense's second part."""
    assert entry.split is not None
    return entry.split.parts[1].id


def a_parts_correction(
    session: Session, sender: Membership, amount: str, **changes: Any
) -> PartCorrectionIn:
    """A part corrected to ``amount`` from the pocket, with a new receipt."""
    fields: dict[str, Any] = {
        "kind": "part",
        "id": uuid.uuid7(),
        "amount": Decimal(amount),
        "paid_from": PaidFrom.POCKET,
        "receipt_id": a_receipt(session, sender).id,
        "reason": "Typed it wrong",
    }
    return PartCorrectionIn(**(fields | changes))


@pytest.mark.parametrize("kind", ["groceries", "bill"])
def test_every_part_of_an_expense_says_the_same_of_it(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, kind: str
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳100 of the grocery fund
    WHEN  he adds groceries, or internet, for ৳150 paid by Maruf's pocket, his
          own and that fund, ৳50 each
    THEN  there are three entries with one date, name, Paid to, receipt and
          status, in the order he typed them
    """
    holding(session, funds, flat.rabbi, "100", clock)
    parts = [
        part(flat.maruf, "50"),
        part(flat.rabbi, "50"),
        part(flat.rabbi, "50", **held_from(funds.grocery)),
    ]
    shop = a_contact(session, flat.home_id, "Karim Store")
    if kind == "groceries":
        data = fish(session, flat.rabbi, *parts, paid_to_contact_id=shop.id)
        saved, _ = service.record_groceries(session, flat.rabbi, data, clock())
    else:
        bill = BillPaymentIn(
            id=uuid.uuid7(),
            occurred_on=TODAY,
            amount=Decimal(150),
            note="November top-up",
            bill_category_id=an_internet_bill(session, flat).id,
            receipt_id=a_receipt(session, flat.rabbi).id,
            paid_to_contact_id=shop.id,
            parts=parts,
        )
        saved, _ = service.record_bill_payment(session, flat.rabbi, bill, clock())

    assert saved.split is not None
    rows = [session.get_one(Entry, each.id) for each in saved.split.parts]
    assert [(row.member_id, row.fund_id) for row in rows] == [
        (flat.maruf.id, None),
        (flat.rabbi.id, None),
        (flat.rabbi.id, funds.grocery.id),
    ]
    whole = {
        (
            row.occurred_on,
            row.note,
            row.paid_to_contact_id,
            row.receipt_id,
            row.status,
            row.split_id,
        )
        for row in rows
    }
    assert whole == {
        (TODAY, saved.note, shop.id, saved.receipt_id, "confirmed", saved.id)
    }


def test_an_expense_with_one_part_refused_saves_nothing(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳30 of the grocery fund
    WHEN  he adds fish paid ৳100 by his pocket and ৳50 by that fund
    THEN  it is refused, and no part is saved
    """
    holding(session, funds, flat.rabbi, "30", clock)
    before = len(session.exec(select(Entry)).all())
    data = fish(
        session,
        flat.rabbi,
        part(flat.rabbi, "100"),
        part(flat.maruf, "50"),
        part(flat.rabbi, "50", **held_from(funds.grocery)),
    )

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.rabbi, data, clock())

    assert refused.value.status_code == 400
    assert len(session.exec(select(Entry)).all()) == before


@pytest.mark.parametrize("again", ["the same", "other parts"])
def test_an_expense_in_parts_sent_twice_is_saved_once(
    session: Session, flat: Flat, clock: MovableClock, again: str
) -> None:
    """
    GIVEN Maruf's fish, ৳100 of his pocket and ৳50 of Hijam's, is saved
    WHEN  the same save comes again, or one with its id and ৳90 and ৳60
    THEN  the first answers the saved expense, the other is refused (409);
          there are two entries either way
    """
    parts = (part(flat.maruf, "100"), part(flat.hijam, "50"))
    data = fish(session, flat.maruf, *parts)
    first, _ = service.record_groceries(session, flat.maruf, data, clock())

    if again == "the same":
        second, saved_now = service.record_groceries(session, flat.maruf, data, clock())
        assert (second.id, paid_in(second), saved_now) == (
            first.id,
            paid_in(first),
            False,
        )
    else:
        others = [part(flat.maruf, "90"), part(flat.hijam, "60")]
        with pytest.raises(HTTPException) as refused:
            service.record_groceries(
                session,
                flat.maruf,
                data.model_copy(update={"parts": others}),
                clock(),
            )
        assert refused.value.status_code == 409
    assert len(session.exec(select(Entry)).all()) == 2


def test_one_persons_pocket_and_one_fund_are_one_entry(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳100 of the grocery fund
    WHEN  he adds fish paid ৳100 by his pocket and ৳50 by that fund
    THEN  it is one entry of ৳150, ৳100 of it his pocket's, not in parts
    """
    holding(session, funds, flat.rabbi, "100", clock)
    data = fish(
        session,
        flat.rabbi,
        part(flat.rabbi, "100"),
        part(flat.rabbi, "50", **held_from(funds.grocery)),
    )

    saved, _ = service.record_groceries(session, flat.rabbi, data, clock())

    assert (saved.amount, saved.pocket_part, saved.split) == (150, 100, None)


@pytest.mark.parametrize("source", ["held", "given"])
@pytest.mark.parametrize("sender_name", ["maruf", "rabbi"])
def test_a_member_names_anothers_pocket_only(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    source: str,
    sender_name: str,
) -> None:
    """
    GIVEN Hijam holds ৳100 of the grocery fund, or Rabbi gave him ৳100 of it
    WHEN  Maruf (member), then Rabbi (owner), adds fish paid ৳50 of it and the
          rest by their own pocket
    THEN  Maruf is refused (400) and told to ask; Rabbi's is saved
    """
    sender: Membership = getattr(flat, sender_name)
    if source == "held":
        holding(session, funds, flat.hijam, "100", clock)
        money = held_from(funds.grocery)
    else:
        holding(session, funds, flat.rabbi, "100", clock)
        given = give(funds, flat.hijam, amount=Decimal(100))
        give_confirmed(session, flat.rabbi, given, clock())
        money = given_from(funds.grocery)
    data = fish(session, sender, part(sender, "100"), part(flat.hijam, "50", **money))

    if sender_name == "maruf":
        with pytest.raises(HTTPException) as refused:
            service.record_groceries(session, sender, data, clock())
        assert (refused.value.status_code, refused.value.detail) == (
            400,
            "You can add another member's pocket only. "
            "Ask them to add what they paid from a fund.",
        )
    else:
        saved, _ = service.record_groceries(session, sender, data, clock())
        assert paid_in(saved) == [("Rabbi Hasan", 100), ("Hijam Shusil", 50)]


def test_a_part_of_a_member_who_left_is_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Hijam has left the home
    WHEN  Rabbi (owner) adds fish he and Hijam paid
    THEN  it is refused with 400 "Hijam Shusil isn't a current member."
    """
    flat.hijam.status = MembershipStatus.INACTIVE
    session.add(flat.hijam)
    data = fish(session, flat.rabbi, part(flat.rabbi, "100"), part(flat.hijam, "50"))

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Hijam Shusil isn't a current member.",
    )


@pytest.mark.parametrize(
    ("source", "words"),
    [
        ("held", "Hijam Shusil holds only ৳30 of the grocery fund."),
        (
            "given",
            "Hijam Shusil has only ৳30 left of the money given from the grocery fund.",
        ),
    ],
)
def test_a_part_over_what_its_payer_has_is_refused_by_name(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    source: str,
    words: str,
) -> None:
    """
    GIVEN Hijam holds ৳30 of the grocery fund, or was given ৳30 of it
    WHEN  Rabbi (owner) adds fish with ৳50 of that and ৳100 of his pocket
    THEN  it is refused (400), saying who has how much
    """
    if source == "held":
        holding(session, funds, flat.hijam, "30", clock)
        money = held_from(funds.grocery)
    else:
        holding(session, funds, flat.rabbi, "30", clock)
        given = give(funds, flat.hijam, amount=Decimal(30))
        give_confirmed(session, flat.rabbi, given, clock())
        money = given_from(funds.grocery)
    data = fish(
        session,
        flat.rabbi,
        part(flat.rabbi, "100"),
        part(flat.hijam, "50", **money),
    )

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.rabbi, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, words)


def test_two_saves_naming_the_same_people_both_finish_and_spend_once(
    engine: Engine,
) -> None:
    """
    GIVEN the owner and a manager hold ৳100 of the grocery fund each, committed
    WHEN  two fish of ৳160 are saved at the same moment, on two connections, ৳80
          from each of them, named in the opposite order
    THEN  neither waits forever: one is saved, the other refused; ৳20 is left
          with each
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0025", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        service.add_starting_funds(setup, home)
        setup.flush()
        fund = service.fund_by_kind(setup, home.id, FundKind.GROCERY)
        people = [
            new_member(setup, home.id, "Owner", "+8801500000251", Role.OWNER),
            new_member(setup, home.id, "Manager", "+8801500000252", Role.MANAGER),
        ]
        for person in people:
            put_in = FundInIn(
                id=uuid.uuid7(),
                fund_id=fund.id,
                occurred_on=now.date(),
                amount=Decimal(100),
                receipt_id=a_receipt(setup, person).id,
            )
            service.record_fund_in(setup, person, put_in, now)
        half = [part(person, "80", **held_from(fund)) for person in people]
        saves = [
            (people[0].id, fish(setup, people[0], *half)),
            (people[1].id, fish(setup, people[1], *half[::-1])),
        ]
        setup.commit()
        home_id, fund_id = home.id, fund.id
        people_ids = [person.id for person in people]
    start = threading.Barrier(2)
    outcomes: list[int] = []

    def save(sender_id: uuid.UUID, data: GroceryIn) -> None:
        with Session(engine) as own:
            # A circle of waits would end here with an error, not a refusal.
            own.exec(text("SET lock_timeout = '10s'"))  # pyright: ignore[reportCallIssue, reportArgumentType]
            sender = own.get_one(Membership, sender_id)
            start.wait()
            try:
                service.record_groceries(own, sender, data, now)
                outcomes.append(200)
            except HTTPException as refused:
                outcomes.append(refused.status_code)

    try:
        threads = [threading.Thread(target=save, args=each) for each in saves]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == [200, 400]
        with Session(engine) as check:
            assert [
                service.held_cash(check, fund_id, person_id) for person_id in people_ids
            ] == [20, 20]
    finally:
        forget_home(engine, home_id)


def test_parts_pay_a_bill_in_full_together(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN the cook is owed ৳2,500
    WHEN  Rabbi (owner) pays it, ৳1,500 of his pocket and ৳1,000 of Maruf's
    THEN  the bill is paid, with nothing left, and it is no longer to pay
    """
    bill_id = cooks_bill(session, flat, clock)

    service.record_bill_payment(
        session,
        flat.rabbi,
        cook_in_parts(session, flat, bill_id, "1500", "1000"),
        clock(),
    )

    bill = service.read_bill(session, flat.rabbi, bill_id)
    assert (bill.status, bill.left) == (BillStatus.PAID, 0)
    to_pay = service.bills_to_pay(session, flat.rabbi, NOVEMBER, clock())
    assert bill_id not in [line.bill_id for line in to_pay.lines]


def cook_in_parts(
    session: Session, flat: Flat, bill_id: uuid.UUID, rabbis: str, marufs: str
) -> BillPaymentIn:
    """The cook's bill paid by Rabbi's pocket and Maruf's."""
    return BillPaymentIn(
        id=uuid.uuid7(),
        occurred_on=TODAY,
        amount=Decimal(rabbis) + Decimal(marufs),
        bill_id=bill_id,
        receipt_id=a_receipt(session, flat.rabbi).id,
        parts=[part(flat.rabbi, rabbis), part(flat.maruf, marufs)],
    )


def test_parts_together_over_what_is_left_of_a_bill_are_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN the cook is owed ৳2,500
    WHEN  Rabbi (owner) pays ৳1,500 of his pocket and ৳1,001 of Maruf's
    THEN  it is refused (400), though neither part is over it alone
    """
    bill_id = cooks_bill(session, flat, clock)

    with pytest.raises(HTTPException) as refused:
        service.record_bill_payment(
            session,
            flat.rabbi,
            cook_in_parts(session, flat, bill_id, "1500", "1001"),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Can't pay more than is left of this bill.",
    )


def test_every_parts_page_has_the_items_and_the_receipt(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's rice, oil and chicken, ৳900.50, paid ৳900 by him and ৳0.50 by
          Hijam
    WHEN  Hijam's part is opened
    THEN  its page has the three items and the receipt
    """
    saved, _ = service.record_groceries(
        session,
        flat.maruf,
        fish(
            session,
            flat.maruf,
            part(flat.maruf, "900"),
            part(flat.hijam, "0.50"),
            amount=None,
            items=None,
            lines=three_items(),
        ),
        clock(),
    )

    page = service.read_entry(session, flat.rabbi, second_part(saved))

    assert [line.name for line in page.lines] == ["Rice", "Oil", "Chicken"]
    assert (page.amount, page.receipt_id) == (Decimal("0.50"), saved.receipt_id)


def test_an_expenses_receipt_is_refused_on_another(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's fish in two parts, with its receipt
    WHEN  he adds groceries with that receipt
    THEN  it is refused (400)
    """
    saved = marufs_and_hijams_fish(session, flat, clock)
    receipt = session.get_one(Attachment, saved.receipt_id)

    with pytest.raises(HTTPException) as refused:
        service.record_groceries(session, flat.maruf, groceries(receipt), clock())

    assert refused.value.detail == "That receipt is already on another entry."


@pytest.mark.parametrize("decision", ["confirmed", "rejected", "withdrawn", "deleted"])
def test_one_decision_on_any_part_covers_every_part(
    session: Session, flat: Flat, clock: MovableClock, decision: str
) -> None:
    """
    GIVEN Maruf's fish, paid by him and Hijam, waits
    WHEN  Rabbi (owner) confirms, rejects or deletes it, or Maruf withdraws it,
          from the page of Hijam's part
    THEN  both parts are decided, by the same person, and each part's page says
          so once
    """
    saved = marufs_and_hijams_fish(session, flat, clock)
    from_part = second_part(saved)

    match decision:
        case "confirmed":
            confirm(session, flat.rabbi, from_part, clock())
        case "rejected":
            reject(session, flat.rabbi, from_part, clock())
        case "withdrawn":
            service.withdraw_entry(session, flat.maruf, from_part, clock())
        case _:
            why = DeleteIn(reason=DeleteReason.ENTERED_TWICE)
            service.delete_entry(session, flat.rabbi, from_part, why, clock())

    decider = "Maruf" if decision == "withdrawn" else "Rabbi Hasan"
    for part_id in (saved.id, from_part):
        page = service.read_entry(session, flat.maruf, part_id)
        assert (page.status, page.decided_by) == (decision, decider)
        assert page.history is not None
        assert [row.action for row in page.history] == [decision, "created"]


def test_an_edit_since_it_was_seen_refuses_the_confirmation(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) opened Maruf's part of the fish Hijam paid ৳50 of, then
          Maruf made Hijam's part ৳60
    WHEN  Rabbi confirms what he saw
    THEN  it is refused (409), and both parts still wait
    """
    saved = marufs_and_hijams_fish(session, flat, clock)
    seen = service.read_entry(session, flat.rabbi, saved.id)
    clock.advance(timedelta(minutes=1))
    service.edit_groceries(
        session,
        flat.maruf,
        saved.id,
        fish_edited(saved.receipt_id, part(flat.maruf, "100"), part(flat.hijam, "60")),
        clock(),
    )

    with pytest.raises(HTTPException) as refused:
        service.confirm_entry(
            session,
            flat.rabbi,
            saved.id,
            ConfirmEntryIn(updated_at=seen.updated_at),
            clock(),
        )

    assert refused.value.status_code == 409
    statuses = session.exec(select(Entry.status)).all()
    assert statuses == ["waiting", "waiting"]


@pytest.mark.parametrize("held_up_by", ["a return", "a correction"])
def test_an_expense_isnt_deleted_while_a_part_has_a_return_or_a_correction(
    session: Session, flat: Flat, clock: MovableClock, held_up_by: str
) -> None:
    """
    GIVEN Maruf's and Hijam's confirmed fish, with a return, or a waiting
          correction, of Hijam's part
    WHEN  Rabbi (owner) deletes it from Maruf's part
    THEN  it is refused (409), and the page doesn't offer it
    """
    saved = marufs_and_hijams_fish(session, flat, clock)
    confirm(session, flat.rabbi, saved.id, clock())
    hijams = second_part(saved)
    shusil_and_maruf = session.get_one(Entry, hijams)
    assert shusil_and_maruf.member_id == flat.hijam.id
    if held_up_by == "a return":
        given_back = a_return(session, flat.hijam, returned=Decimal(10))
        service.record_return(session, flat.hijam, hijams, given_back, clock())
    else:
        # Only a member's correction waits.
        flat.hijam.role = Role.MEMBER
        session.add(flat.hijam)
        corrected = a_parts_correction(session, flat.hijam, "40")
        service.record_correction(session, flat.hijam, hijams, corrected, clock())

    page = service.read_entry(session, flat.rabbi, saved.id)
    with pytest.raises(HTTPException) as refused:
        service.delete_entry(
            session,
            flat.rabbi,
            saved.id,
            DeleteIn(reason=DeleteReason.ENTERED_TWICE),
            clock(),
        )

    assert (refused.value.status_code, page.can_delete) == (409, False)


def test_a_confirm_and_a_reject_from_two_parts_at_once_decide_it_once(
    engine: Engine,
) -> None:
    """
    GIVEN a member's fish, paid by them and a manager, waits, committed
    WHEN  the owner confirms it from one part and the manager rejects it from the
          other at the same moment, on two connections
    THEN  one wins and the other is refused (409); both parts say the same
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0026", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        service.add_starting_funds(setup, home)
        owner = new_member(setup, home.id, "Owner", "+8801500000261", Role.OWNER)
        boss = new_member(setup, home.id, "Manager", "+8801500000262", Role.MANAGER)
        member = new_member(setup, home.id, "Member", "+8801500000263")
        data = fish(setup, member, part(member, "100"), part(boss, "50"))
        saved, _ = service.record_groceries(setup, member, data, now)
        first_id, second_id = saved.id, second_part(saved)
        seen = ConfirmEntryIn(updated_at=saved.updated_at)
        home_id, owner_id, boss_id = home.id, owner.id, boss.id
    start = threading.Barrier(2)
    outcomes: list[int] = []

    def decide(decider_id: uuid.UUID, confirms: bool) -> None:
        with Session(engine) as own:
            decider = own.get_one(Membership, decider_id)
            start.wait()
            try:
                if confirms:
                    service.confirm_entry(own, decider, first_id, seen, now)
                else:
                    reject(own, decider, second_id, now)
                outcomes.append(200)
            except HTTPException as refused:
                outcomes.append(refused.status_code)

    try:
        threads = [
            threading.Thread(target=decide, args=each)
            for each in ((owner_id, True), (boss_id, False))
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == [200, 409]
        with Session(engine) as check:
            of_home = select(Entry.status).where(Entry.home_id == home_id)
            assert len(set(check.exec(of_home).all())) == 1
    finally:
        forget_home(engine, home_id)


@pytest.mark.parametrize(
    ("before", "after", "left"),
    [
        (["m100", "f50"], ["m100", "f60"], 40),
        (["m100", "f50"], ["m100", "f50", "h10"], 50),
        (["m100", "f50", "h10"], ["m100", "h10"], 100),
        (["m150"], ["m100", "f50"], 50),
        (["m100", "f50"], ["f150"], None),
        (["m100", "f50"], ["m150"], 100),
        (["m100", "h50"], ["h50", "f20"], 80),
    ],
    ids=[
        "an amount",
        "a part added",
        "a part taken away",
        "one payer to two",
        "one part more than the fund has",
        "two to one payer",
        "the first part taken away",
    ],
)
def test_an_edit_changes_the_whole_expense(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    before: list[str],
    after: list[str],
    left: int | None,
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳100 of the grocery fund, and Maruf's fish, paid
          by his pocket (m), Hijam's (h) and that fund (f), waits
    WHEN  Rabbi edits it to be paid another way
    THEN  the expense is what he sent, still waiting, and that fund has what the
          parts leave it; more than it has is refused and changes nothing
    """
    holding(session, funds, flat.rabbi, "100", clock)

    def parts(codes: list[str]) -> list[PartIn]:
        payers = {
            "m": (flat.maruf, {}),
            "h": (flat.hijam, {}),
            "f": (flat.rabbi, held_from(funds.grocery)),
        }
        return [
            part(payers[code[0]][0], code[1:], **payers[code[0]][1]) for code in codes
        ]

    # A member can't name the owner's fund cash: Rabbi put it there.
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt, items="Fish"), clock()
    )
    service.edit_groceries(
        session, flat.rabbi, saved.id, fish_edited(receipt.id, *parts(before)), clock()
    )
    data = fish_edited(receipt.id, *parts(after))

    if left is None:
        with pytest.raises(HTTPException):
            service.edit_groceries(session, flat.rabbi, saved.id, data, clock())
        after, left = before, 50
    else:
        service.edit_groceries(session, flat.rabbi, saved.id, data, clock())

    names = {"m": "Maruf", "h": "Hijam Shusil", "f": "Rabbi Hasan"}
    page = service.read_entry(session, flat.rabbi, saved.id)
    now_paid = paid_in(page) if page.split else [(page.member.name, page.amount)]
    assert sorted(now_paid) == sorted(
        (names[code[0]], Decimal(code[1:])) for code in after
    )
    rows = session.exec(select(Entry).where(Entry.kind == EntryKind.GROCERY)).all()
    assert [row.status for row in rows] == ["waiting"] * len(after)
    assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == left


def test_the_items_and_the_receipt_stay_when_the_first_part_is_taken_away(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's rice, oil and chicken, ৳900.50, paid ৳900 by him and ৳0.50 by
          Hijam
    WHEN  he takes his own part away, as Hijam and Rabbi paid it
    THEN  the expense has the same id, items and receipt, and their two parts
    """
    priced: dict[str, Any] = {"amount": None, "items": None, "lines": three_items()}
    saved, _ = service.record_groceries(
        session,
        flat.maruf,
        fish(
            session,
            flat.maruf,
            part(flat.maruf, "900"),
            part(flat.hijam, "0.50"),
            **priced,
        ),
        clock(),
    )

    edited_now = service.edit_groceries(
        session,
        flat.maruf,
        saved.id,
        fish_edited(
            saved.receipt_id,
            part(flat.hijam, "0.50"),
            part(flat.rabbi, "900"),
            **priced,
        ),
        clock(),
    )

    assert (edited_now.id, edited_now.receipt_id) == (saved.id, saved.receipt_id)
    assert [line.name for line in edited_now.lines] == ["Rice", "Oil", "Chicken"]
    assert sorted(paid_in(edited_now)) == [
        ("Hijam Shusil", Decimal("0.50")),
        ("Rabbi Hasan", Decimal(900)),
    ]


def test_a_parts_own_cash_is_there_for_its_edit(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) held ৳100 of the grocery fund, and it all went into the
          fish he edited, with Maruf's ৳50
    WHEN  he moves ৳10 of the fund's part to Maruf's
    THEN  it is saved: the ৳100 is his to spend again on it
    """
    holding(session, funds, flat.rabbi, "100", clock)
    receipt = a_receipt(session, flat.maruf)
    saved, _ = service.record_groceries(
        session, flat.maruf, groceries(receipt), clock()
    )
    fund = held_from(funds.grocery)
    service.edit_groceries(
        session,
        flat.rabbi,
        saved.id,
        fish_edited(
            receipt.id, part(flat.maruf, "50"), part(flat.rabbi, "100", **fund)
        ),
        clock(),
    )

    edited_now = service.edit_groceries(
        session,
        flat.rabbi,
        saved.id,
        fish_edited(receipt.id, part(flat.maruf, "60"), part(flat.rabbi, "90", **fund)),
        clock(),
    )

    assert paid_in(edited_now) == [("Maruf", 60), ("Rabbi Hasan", 90)]


def test_a_rejected_expense_in_parts_is_sent_again_whole(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) rejected Maruf's fish, paid by him and Hijam
    WHEN  Maruf sends it again from Hijam's part, with a new receipt
    THEN  every part waits again with the new receipt, its rejection gone
    """
    saved = marufs_and_hijams_fish(session, flat, clock)
    reject(session, flat.rabbi, saved.id, clock())
    receipt = a_receipt(session, flat.maruf)

    service.edit_groceries(
        session,
        flat.maruf,
        second_part(saved),
        fish_edited(receipt.id, part(flat.maruf, "100"), part(flat.hijam, "50")),
        clock(),
    )

    rows = session.exec(select(Entry)).all()
    assert [(row.status, row.receipt_id, row.reject_reason) for row in rows] == [
        ("waiting", receipt.id, None)
    ] * 2


def test_an_edit_is_told_once_on_every_part_with_who_paid_before_and_after(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's fish, ৳100 of his and ৳50 of Hijam's
    WHEN  he edits it to ৳90 of his, ৳50 of Hijam's and ৳20 of Rabbi's
    THEN  the page of every part tells it once: the total, and the parts before
          and after
    """
    saved = marufs_and_hijams_fish(session, flat, clock)

    edited_now = service.edit_groceries(
        session,
        flat.maruf,
        saved.id,
        fish_edited(
            saved.receipt_id,
            part(flat.maruf, "90"),
            part(flat.hijam, "50"),
            part(flat.rabbi, "20"),
        ),
        clock(),
    )

    def of(name: str, amount: int) -> PartPaidOut:
        return PartPaidOut(
            member=name, paid_from=PaidFrom.POCKET, fund=None, amount=Decimal(amount)
        )

    assert edited_now.split is not None
    for each in edited_now.split.parts:
        page = service.read_entry(session, flat.rabbi, each.id)
        assert page.history is not None
        assert [row.action for row in page.history] == ["edited", "created"]
        assert page.history[0].changes == [
            ChangeOut(field=EntryField.AMOUNT, old="150.00", new="160.00"),
            ChangeOut(
                field=EntryField.PARTS,
                old=[of("Maruf", 100), of("Hijam Shusil", 50)],
                new=[of("Maruf", 90), of("Hijam Shusil", 50), of("Rabbi Hasan", 20)],
            ),
        ]


@pytest.mark.parametrize("decision", [None, "confirmed", "rejected"])
@pytest.mark.parametrize("kind", ["groceries", "bill"])
def test_each_person_named_is_told_of_their_part(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    kind: str,
    decision: str | None,
) -> None:
    """
    GIVEN Maruf added fish, or internet, that he paid ৳100 and Hijam ৳50 of
    WHEN  nobody decided it yet, or Rabbi (owner) confirmed or rejected it
    THEN  Hijam's updates have one line for it, his part of ৳50, in its status
    """
    parts = [part(flat.maruf, "100"), part(flat.hijam, "50")]
    if kind == "groceries":
        saved = marufs_and_hijams_fish(session, flat, clock)
    else:
        bill = BillPaymentIn(
            id=uuid.uuid7(),
            occurred_on=TODAY,
            amount=Decimal(150),
            bill_category_id=an_internet_bill(session, flat).id,
            receipt_id=a_receipt(session, flat.maruf).id,
            parts=parts,
        )
        saved, _ = service.record_bill_payment(session, flat.maruf, bill, clock())
    if decision == "confirmed":
        confirm(session, flat.rabbi, saved.id, clock())
    elif decision == "rejected":
        reject(session, flat.rabbi, saved.id, clock())

    [line] = service.entry_updates(session, flat.hijam, clock())

    assert (line.id, line.amount) == (second_part(saved), 50)
    assert line.status == (decision or "waiting")


@pytest.mark.parametrize("decision", ["confirmed", "rejected"])
def test_whoever_added_an_expense_in_parts_is_told_once(
    session: Session, flat: Flat, clock: MovableClock, decision: str
) -> None:
    """
    GIVEN Maruf added fish that he, Hijam and Rabbi paid ৳50 each of
    WHEN  Rabbi (owner) confirms or rejects it
    THEN  Maruf's updates have one line for it
    """
    data = fish(
        session,
        flat.maruf,
        *(part(payer, "50") for payer in (flat.maruf, flat.hijam, flat.rabbi)),
    )
    saved, _ = service.record_groceries(session, flat.maruf, data, clock())
    if decision == "confirmed":
        confirm(session, flat.rabbi, saved.id, clock())
    else:
        reject(session, flat.rabbi, saved.id, clock())

    [line] = service.entry_updates(session, flat.maruf, clock())

    assert (line.status, line.split and line.split.amount) == (decision, 150)


def test_a_month_lists_an_expense_in_parts_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's fish, ৳100 of his and ৳50 of Hijam's, and Rabbi's rice
    WHEN  November is read
    THEN  it has two rows: the rice, and the fish with ৳150 and its two parts
    """
    saved = marufs_and_hijams_fish(session, flat, clock)
    recorded_at(session, saved.id, clock() - timedelta(hours=1))
    [rice] = rabbis_groceries(session, flat, clock, 1)

    month = service.month_entries(session, flat.maruf, NOVEMBER, clock())

    assert [row.id for row in month.entries] == [rice, saved.id]
    split = month.entries[1].split
    assert split is not None
    assert (split.amount, split.kept) == (150, 150)
    assert [each.amount for each in split.parts] == [100, 50]


def test_a_page_counts_an_expense_in_parts_once_and_the_next_misses_nothing(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN 31 fish of today, made a minute apart, each in two parts
    WHEN  the first page and the one after it are read
    THEN  the first has the latest 30 and the second the one left
    """
    ids = []
    for number in range(31):
        parts = (part(flat.rabbi, "100"), part(flat.maruf, "50"))
        data = fish(session, flat.rabbi, *parts)
        saved, _ = service.record_groceries(session, flat.rabbi, data, clock())
        assert saved.split is not None
        for each in saved.split.parts:
            recorded_at(session, each.id, clock() + timedelta(minutes=number))
        ids.insert(0, saved.id)

    first = service.month_entries(session, flat.maruf, NOVEMBER, clock())
    second = service.month_entries(
        session, flat.maruf, NOVEMBER, clock(), cursor=first.next_cursor
    )

    assert [row.id for row in first.entries] == ids[:30]
    assert [row.id for row in second.entries] == ids[30:]
    assert second.next_cursor is None


@pytest.mark.parametrize(
    ("asked", "kept"),
    [
        ({"member_id": MARUF}, 50),
        ({"source": PaidFrom.POCKET}, 100),
        ({"fund": FundKind.GROCERY}, 50),
        ({"member_id": MARUF, "source": PaidFrom.POCKET}, 50),
        ({"member_id": MARUF, "fund": FundKind.GROCERY}, None),
        ({"source": PaidFrom.GIVEN}, None),
        ({"status": EntryStatus.CONFIRMED}, 150),
    ],
    ids=[
        "a person",
        "the pocket",
        "a fund",
        "a person's pocket",
        "a person without that fund",
        "money given",
        "a status",
    ],
)
def test_a_filter_keeps_an_expense_when_any_part_fits(
    session: Session,
    flat: Flat,
    funds: Funds,
    clock: MovableClock,
    asked: dict[str, Any],
    kept: int | None,
) -> None:
    """
    GIVEN fish of ৳150: ৳50 of Rabbi's pocket, ৳50 of the grocery fund's cash he
          holds and ৳50 of Maruf's pocket
    WHEN  November is read with a filter
    THEN  the fish is listed once if any of its parts fits, and both its row and
          the month say how much of it does
    """
    holding(session, funds, flat.rabbi, "50", clock)
    data = fish(
        session,
        flat.rabbi,
        part(flat.rabbi, "50"),
        part(flat.rabbi, "50", **held_from(funds.grocery)),
        part(flat.maruf, "50"),
    )
    service.record_groceries(session, flat.rabbi, data, clock())

    month = service.month_entries(
        session, flat.maruf, NOVEMBER, clock(), filters_of(flat, funds, asked)
    )

    listed = [row.split and (row.split.amount, row.split.kept) for row in month.entries]
    assert listed == ([(150, kept)] if kept else [])
    assert month.spent is not None
    assert month.spent.total == (kept or 0)


def test_a_return_is_capped_by_its_part(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi's (owner) fish, ৳100 of his and ৳50 of Hijam's
    WHEN  he returns ৳60 of it on Hijam's part
    THEN  it is refused (400): only ৳50 of it is that part's
    """
    parts = (part(flat.rabbi, "100"), part(flat.hijam, "50"))
    data = fish(session, flat.rabbi, *parts)
    saved, _ = service.record_groceries(session, flat.rabbi, data, clock())

    with pytest.raises(HTTPException) as refused:
        service.record_return(
            session,
            flat.rabbi,
            second_part(saved),
            a_return(session, flat.rabbi, returned=Decimal(60)),
            clock(),
        )

    assert refused.value.detail == "Can't return more than is left on this entry."


@pytest.mark.parametrize("corrector_name", ["maruf", "rabbi"])
def test_a_parts_correction_changes_the_part_and_the_total(
    session: Session, flat: Flat, clock: MovableClock, corrector_name: str
) -> None:
    """
    GIVEN rice, oil and chicken for ৳900.50, paid ৳900 by Rabbi (owner) and ৳0.50
          by Maruf
    WHEN  Maruf's part is corrected to ৳10, by him and once confirmed, or by
          Rabbi at once
    THEN  the month's one row is ৳910, his part ৳10, with the same items; until
          it is confirmed the row says the correction waits
    """
    corrector: Membership = getattr(flat, corrector_name)
    data = fish(
        session,
        flat.rabbi,
        part(flat.rabbi, "900"),
        part(flat.maruf, "0.50"),
        amount=None,
        items=None,
        lines=three_items(),
    )
    saved, _ = service.record_groceries(session, flat.rabbi, data, clock())
    corrected = a_parts_correction(session, corrector, "10")

    service.record_correction(
        session, corrector, second_part(saved), corrected, clock()
    )
    if corrector_name == "maruf":
        [waiting] = service.month_entries(
            session, flat.rabbi, NOVEMBER, clock()
        ).entries
        assert waiting.split is not None
        assert waiting.split.amount == Decimal("900.50")
        assert waiting.split.parts[1].pending_correction == PendingCorrectionOut(
            id=corrected.id, amount=Decimal(10)
        )
        confirm(session, flat.rabbi, corrected.id, clock())

    [row] = service.month_entries(session, flat.rabbi, NOVEMBER, clock()).entries
    assert row.split is not None
    assert row.split.amount == 910
    assert paid_in(service.read_entry(session, flat.rabbi, corrected.id)) == [
        ("Rabbi Hasan", 900),
        ("Maruf", 10),
    ]
    assert [line.name for line in row.lines] == ["Rice", "Oil", "Chicken"]


@pytest.mark.parametrize("sent", ["groceries for a part", "a part for groceries"])
def test_a_correction_of_the_wrong_kind_for_a_part_is_refused(
    session: Session, flat: Flat, clock: MovableClock, sent: str
) -> None:
    """
    GIVEN Rabbi's (owner) fish in two parts, and his rice with one payer
    WHEN  a grocery correction is sent for a part, or a part's for the rice
    THEN  it is refused (400), saying why
    """
    data: CorrectionIn
    if sent == "groceries for a part":
        parts = (part(flat.rabbi, "100"), part(flat.hijam, "50"))
        saved, _ = service.record_groceries(
            session, flat.rabbi, fish(session, flat.rabbi, *parts), clock()
        )
        entry_id, data = saved.id, a_correction(session, flat.rabbi)
        words = (
            "The date, name, items and bill belong to the whole expense, "
            "so a part can't change them."
        )
    else:
        [entry_id] = rabbis_groceries(session, flat, clock, 1)
        data = a_parts_correction(session, flat.rabbi, "10")
        words = "This expense has one payer. Correct all of it."

    with pytest.raises(HTTPException) as refused:
        service.record_correction(session, flat.rabbi, entry_id, data, clock())

    assert (refused.value.status_code, refused.value.detail) == (400, words)


def test_a_correction_listing_a_payers_source_twice_is_refused(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN fish paid by Rabbi's (owner) pocket, the grocery fund's cash he holds
          and Hijam's pocket, ৳50 each
    WHEN  he corrects the fund's part to come from his pocket
    THEN  it is refused (400) "Rabbi Hasan's pocket is listed twice."
    """
    holding(session, funds, flat.rabbi, "50", clock)
    data = fish(
        session,
        flat.rabbi,
        part(flat.rabbi, "50"),
        part(flat.rabbi, "50", **held_from(funds.grocery)),
        part(flat.hijam, "50"),
    )
    saved, _ = service.record_groceries(session, flat.rabbi, data, clock())

    with pytest.raises(HTTPException) as refused:
        service.record_correction(
            session,
            flat.rabbi,
            second_part(saved),
            a_parts_correction(session, flat.rabbi, "50"),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Rabbi Hasan's pocket is listed twice.",
    )


@pytest.mark.parametrize("change", ["correct its part", "edit the expense"])
def test_a_part_a_closed_fund_paid_cant_change(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock, change: str
) -> None:
    """
    GIVEN fish paid by Rabbi's (owner) pocket and ৳2,000 of New sofa, which is
          closed since, rejected when it was Maruf's to edit
    WHEN  the sofa's part is corrected, or the expense is sent again
    THEN  it is refused (400), and the page of the other part offers no Edit
    """
    sofa = new_sofa(session, flat, clock)
    parts = (
        part(flat.maruf, "100"),
        part(flat.rabbi, "2000", **held_from(sofa)),
    )
    if change == "correct its part":
        data = fish(session, flat.rabbi, *parts)
        saved, _ = service.record_groceries(session, flat.rabbi, data, clock())
    else:
        receipt = a_receipt(session, flat.maruf)
        saved, _ = service.record_groceries(
            session, flat.maruf, groceries(receipt), clock()
        )
        edit = fish_edited(receipt.id, *parts)
        service.edit_groceries(session, flat.rabbi, saved.id, edit, clock())
        reject(session, flat.rabbi, saved.id, clock())
        moved = handover(
            sofa.id, flat.rabbi, to_fund_id=funds.home.id, amount=Decimal(2000)
        )
        service.record_handover(session, flat.rabbi, moved, clock())
    service.close_fund(session, flat.rabbi, sofa.id, clock())
    page = service.read_entry(session, flat.maruf, saved.id)

    with pytest.raises(HTTPException) as refused:
        if change == "correct its part":
            sofas = [p.id for p in page.split.parts if p.fund] if page.split else []
            corrected = a_parts_correction(session, flat.rabbi, "1900")
            service.record_correction(session, flat.rabbi, sofas[0], corrected, clock())
        else:
            again = fish_edited(
                a_receipt(session, flat.maruf).id,
                part(flat.maruf, "100"),
                part(flat.hijam, "2000"),
            )
            service.edit_groceries(session, flat.maruf, saved.id, again, clock())

    assert refused.value.detail == (
        "New sofa is closed, so what it paid for can't change."
    )
    assert page.can_edit is False


def test_an_expense_in_parts_counts_once_everywhere(
    session: Session, flat: Flat, funds: Funds, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi (owner) holds ৳100 of the grocery fund
    WHEN  he adds fish for ৳150: ৳50 of his pocket, ৳50 of that fund and ৳50 of
          Maruf's pocket
    THEN  November spent ৳150 on groceries, which is what the cost per meal
          divides; the fund has ৳50 left; Rabbi paid ৳150 himself, ৳100 of it
          into the fund, and Maruf ৳50
    """
    holding(session, funds, flat.rabbi, "100", clock)
    data = fish(
        session,
        flat.rabbi,
        part(flat.rabbi, "50"),
        part(flat.rabbi, "50", **held_from(funds.grocery)),
        part(flat.maruf, "50"),
    )

    service.record_groceries(session, flat.rabbi, data, clock())

    assert service.confirmed_groceries(session, flat.home_id, NOVEMBER) == 150
    assert service.held_cash(session, funds.grocery.id, flat.rabbi.id) == 50
    rabbis = service.paid_by(session, flat.rabbi, NOVEMBER)
    marufs = service.paid_by(session, flat.maruf, NOVEMBER)
    assert (rabbis.fund, rabbis.pocket, marufs.pocket) == (100, 50, 50)


def test_a_page_takes_the_same_queries_however_many_parts(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN November with one fish in two parts
    WHEN  five more in three parts are added, and November is read again
    THEN  reading it takes as many queries as before
    """

    def read() -> object:
        return service.month_entries(session, flat.maruf, NOVEMBER, clock())

    marufs_and_hijams_fish(session, flat, clock)
    before = queries_of(session, read)
    people = (flat.rabbi, flat.hijam, flat.maruf)
    for _ in range(5):
        data = fish(session, flat.rabbi, *(part(payer, "50") for payer in people))
        service.record_groceries(session, flat.rabbi, data, clock())

    assert queries_of(session, read) == before


def forget_home(engine: Engine, home_id: uuid.UUID) -> None:
    """Delete a home committed by a test on two connections, and its people."""
    with engine.begin() as cleanup:
        people = (
            cleanup.execute(
                text("SELECT person_id FROM membership WHERE home_id = :home"),
                {"home": home_id},
            )
            .scalars()
            .all()
        )
        for table in (
            "change_log",
            "entry",
            "attachment",
            "fund",
            "membership_period",
            "membership",
        ):
            cleanup.execute(
                text(f"DELETE FROM {table} WHERE home_id = :home"), {"home": home_id}
            )
        cleanup.execute(
            text("DELETE FROM person WHERE id = ANY(:ids)"), {"ids": [*people]}
        )
        cleanup.execute(text("DELETE FROM home WHERE id = :home"), {"home": home_id})
