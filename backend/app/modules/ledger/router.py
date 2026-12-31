"""The ledger's endpoints: groceries, confirming, entries and funds (Phase 4)."""

import uuid
from collections.abc import Sequence
from datetime import date
from typing import Annotated

from fastapi import Depends, Request, Response
from starlette.exceptions import HTTPException

from app.api.deps import CurrentMemberDep, OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.accounts.models import STAFF, Membership
from app.modules.homes.dates import month_or_this
from app.modules.ledger import service
from app.modules.ledger.constants import (
    MOVE_FOR_STAFF,
    NEW_BILL_FOR_STAFF,
    NEW_FUND_FOR_STAFF,
    NOT_YOUR_BILL,
)
from app.modules.ledger.schemas import (
    BillEditIn,
    BillIn,
    BillOut,
    BillPageOut,
    BillPaymentEditIn,
    BillPaymentIn,
    BillRemoveIn,
    BillsToPayOut,
    ChoicesOut,
    ConfirmEntryIn,
    CorrectionIn,
    DeleteIn,
    EntriesOut,
    EntryEditIn,
    EntryOut,
    ExpenseFilters,
    ExpenseKind,
    FundInEditIn,
    FundInIn,
    FundNameIn,
    FundOut,
    GiveIn,
    GroceryIn,
    HandoverFrom,
    HandoverIn,
    InOutRowOut,
    KeepersIn,
    MoveFilters,
    MovesOut,
    PartIn,
    RefundIn,
    RejectIn,
    ReturnIn,
    SavedEntryOut,
    SummaryOut,
    WhoCanPayOut,
)

router = CoreRouter()


def check_own_bill(
    membership: Membership, paid: Sequence[BillPaymentIn | PartIn]
) -> None:
    """Refuse a member's bill they paid nothing of (B24; Phase 5, B160).

    Args:
        membership: Who sends it.
        paid: What names who paid it: itself, or its parts.

    Raises:
        HTTPException: 403 for a member who isn't among them.
    """
    mine = any(part.member_id in (None, membership.id) for part in paid)
    if not mine and membership.role not in STAFF:
        raise HTTPException(403, NOT_YOUR_BILL)


@router.post("/entries/groceries")
def record_groceries(
    request: Request,
    response: Response,
    data: GroceryIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Record groceries: 201, or 200 with the saved entry for a retry (B1, B9)."""
    entry, saved_now = service.record_groceries(session, membership, data, clock())
    set_response_message(request, "Groceries saved")
    response.status_code = 201 if saved_now else 200
    return entry


@router.post("/entries/fund-in")
def record_fund_in(
    request: Request,
    response: Response,
    data: FundInIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Record money put in a fund, anyone's: 201, or 200 for a retry (B16, B54).

    Only the owner or a manager makes a new fund with it (Phase 5, B127).
    """
    if data.new_fund is not None and membership.role not in STAFF:
        raise HTTPException(403, NEW_FUND_FOR_STAFF)
    entry, saved_now = service.record_fund_in(session, membership, data, clock())
    set_response_message(request, "Money put in saved")
    response.status_code = 201 if saved_now else 200
    return entry


@router.post("/entries/bills")
def record_bill_payment(
    request: Request,
    response: Response,
    data: BillPaymentIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Record a bill paid: 201, or 200 with the saved entry for a retry (B11, B16).

    A member records their own; the owner or a manager anyone's (B24), and
    only they save a new bill with it (B59).
    """
    check_own_bill(membership, data.parts or [data])
    if data.new_bill is not None and membership.role not in STAFF:
        raise HTTPException(403, NEW_BILL_FOR_STAFF)
    entry, saved_now = service.record_bill_payment(session, membership, data, clock())
    set_response_message(request, "Bill paid saved")
    response.status_code = 201 if saved_now else 200
    return entry


@router.post("/entries/{entry_id}/returns")
def record_return(
    request: Request,
    response: Response,
    entry_id: uuid.UUID,
    data: ReturnIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Record a return or exchange: 201, or 200 for a retry (Phase 5, B34).

    Who may record it depends on its entry: checked in the service.
    """
    entry, saved_now = service.record_return(
        session, membership, entry_id, data, clock()
    )
    set_response_message(request, "Return saved")
    response.status_code = 201 if saved_now else 200
    return entry


@router.post("/entries/{entry_id}/corrections")
def record_correction(
    request: Request,
    response: Response,
    entry_id: uuid.UUID,
    data: CorrectionIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Correct a confirmed entry: 201, or 200 for a retry (Phase 5, B39).

    Who may correct it, and whether it waits, is checked in the service.
    """
    entry, saved_now = service.record_correction(
        session, membership, entry_id, data, clock()
    )
    set_response_message(request, "Correction sent")
    response.status_code = 201 if saved_now else 200
    return entry


@router.post("/entries/give")
def record_give(
    request: Request,
    response: Response,
    data: GiveIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Give a member money of a fund: 201, or 200 for a retry (B25; Phase 5 B67).

    Who holds the fund is checked in the service: it depends on its keepers.
    Only the owner or a manager saves a new bill with it (B69).
    """
    if data.new_bill is not None and membership.role not in STAFF:
        raise HTTPException(403, NEW_BILL_FOR_STAFF)
    entry, saved_now = service.record_give(session, membership, data, clock())
    set_response_message(request, "Money given")
    response.status_code = 201 if saved_now else 200
    return entry


@router.post("/entries/refund")
def record_refund(
    request: Request,
    response: Response,
    data: RefundIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Pay a member back from a fund: 201, or 200 for a retry (B47, B125)."""
    entry, saved_now = service.record_refund(session, membership, data, clock())
    set_response_message(request, "Refund recorded")
    response.status_code = 201 if saved_now else 200
    return entry


@router.post("/entries/handover")
def record_handover(
    request: Request,
    response: Response,
    data: HandoverIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Hand cash or money given to a holder: 201, or 200 for a retry (B28, B30).

    Only the owner or a manager moves cash between the funds (B31), or into a
    new one saved with it (Phase 5, B127).
    """
    if data.to_fund_id is not None and membership.role not in STAFF:
        raise HTTPException(403, MOVE_FOR_STAFF)
    if data.new_fund is not None and membership.role not in STAFF:
        raise HTTPException(403, NEW_FUND_FOR_STAFF)
    entry, saved_now = service.record_handover(session, membership, data, clock())
    handed_back = data.source == HandoverFrom.GIVEN
    set_response_message(
        request, "Money handed back" if handed_back else "Cash handed over"
    )
    response.status_code = 201 if saved_now else 200
    return entry


@router.get("/entries/waiting")
def waiting_for(membership: CurrentMemberDep, session: SessionDep) -> list[EntryOut]:
    """The entries waiting for me to confirm, oldest first: Needs you (B3)."""
    return service.waiting_for(session, membership)


# Before /entries/{entry_id}, which would read "updates" as an id.
@router.get("/entries/updates")
def entry_updates(
    membership: CurrentMemberDep, session: SessionDep, clock: ClockDep
) -> list[EntryOut]:
    """My entries someone else rejected or deleted in 30 days: Your entries (B44)."""
    return service.entry_updates(session, membership, clock())


# Before /entries/{entry_id} too, as "updates".
@router.get("/entries/moves")
def month_moves(
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
    filters: Annotated[MoveFilters, Depends()],
    month: date | None = None,
    cursor: str | None = None,
) -> MovesOut:
    """A page of a month's money put in, given, handed over and refunded: Funds.

    The latest the filters keep, or the ones after `cursor` (B76, B104,
    B105). By its 1st; this month's when none is asked for.
    """
    now = clock()
    chosen = month_or_this(session, membership.home_id, month, now)
    return service.month_moves(session, membership, chosen, now, filters, cursor)


@router.get("/entries")
def month_entries(
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
    filters: Annotated[ExpenseFilters, Depends()],
    month: date | None = None,
    kind: ExpenseKind | None = None,
    cursor: str | None = None,
) -> EntriesOut:
    """A page of a month's groceries and bills paid: Expenses (B6, B76, B82).

    The latest the filters keep, or the ones after `cursor`. By its 1st; this
    month's when none is asked for.
    """
    now = clock()
    chosen = month_or_this(session, membership.home_id, month, now)
    return service.month_entries(
        session, membership, chosen, now, filters, kind, cursor
    )


# Before /entries/{entry_id} too, as "updates".
@router.get("/entries/spendable")
def spendable_by(membership: CurrentMemberDep, session: SessionDep) -> WhoCanPayOut:
    """Who can pay and what each can spend now, for Add expense (B60, B147)."""
    return service.spendable_by(session, membership.home_id)


# Before /entries/{entry_id} too, as "updates".
@router.get("/entries/choices")
def expense_choices(membership: CurrentMemberDep, session: SessionDep) -> ChoicesOut:
    """Whom an expense can be paid to, and our bills, for Add expense (B107)."""
    return service.expense_choices(session, membership)


@router.get("/entries/summary")
def month_summary(
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
    month: date | None = None,
) -> SummaryOut:
    """Expenses' cards: what the month spent, and what is to pay (B84).

    By its 1st; this month's when none is asked for.
    """
    now = clock()
    chosen = month_or_this(session, membership.home_id, month, now)
    return service.month_summary(session, membership, chosen, now)


@router.get("/entries/{entry_id}")
def read_entry(
    entry_id: uuid.UUID, membership: CurrentMemberDep, session: SessionDep
) -> EntryOut:
    """One entry with its history, for its page; deleted ones too (B40)."""
    return service.read_entry(session, membership, entry_id)


@router.put("/entries/{entry_id}")
def edit_entry(
    request: Request,
    entry_id: uuid.UUID,
    data: EntryEditIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Edit waiting groceries, money put in or a bill paid (B41, B8, B28).

    Who may edit them is checked in the service: it depends on the entry.
    """
    if isinstance(data, FundInEditIn):
        edited = service.edit_fund_in(session, membership, entry_id, data, clock())
        set_response_message(request, "Payment saved")
    elif isinstance(data, BillPaymentEditIn):
        if data.parts is not None:
            check_own_bill(membership, data.parts)
        edited = service.edit_bill_payment(session, membership, entry_id, data, clock())
        set_response_message(request, "Bill paid saved")
    else:
        edited = service.edit_groceries(session, membership, entry_id, data, clock())
        set_response_message(request, "Groceries saved")
    return edited


@router.post("/entries/{entry_id}/delete")
def delete_entry(
    request: Request,
    response: Response,
    entry_id: uuid.UUID,
    data: DeleteIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Delete groceries with a reason; they leave every total (B42).

    Who may delete them is checked in the service: it depends on the entry.
    """
    deleted = service.delete_entry(session, membership, entry_id, data, clock())
    set_response_message(request, "Entry deleted")
    response.status_code = 200
    return deleted


@router.post("/entries/{entry_id}/confirm")
def confirm_entry(
    request: Request,
    response: Response,
    entry_id: uuid.UUID,
    data: ConfirmEntryIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Confirm a waiting entry: from now on it counts; its confirmer only (B3).

    It names the version they saw, so an edit since is refused (B77).
    """
    confirmed = service.confirm_entry(session, membership, entry_id, data, clock())
    set_response_message(request, "Entry confirmed")
    response.status_code = 200
    return confirmed


@router.post("/entries/{entry_id}/reject")
def reject_entry(
    request: Request,
    response: Response,
    entry_id: uuid.UUID,
    data: RejectIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Reject a waiting entry with a reason; its confirmer only (B3)."""
    rejected = service.reject_entry(session, membership, entry_id, data, clock())
    set_response_message(request, "Entry rejected")
    response.status_code = 200
    return rejected


@router.post("/entries/{entry_id}/withdraw")
def withdraw_entry(
    request: Request,
    response: Response,
    entry_id: uuid.UUID,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> SavedEntryOut:
    """Take back one's own waiting entry; its sender only (B4)."""
    withdrawn = service.withdraw_entry(session, membership, entry_id, clock())
    set_response_message(request, "Entry withdrawn")
    response.status_code = 200
    return withdrawn


@router.get("/funds")
def funds(membership: CurrentMemberDep, session: SessionDep) -> list[FundOut]:
    """The home's open funds, grocery first: who has their cash now (B23)."""
    return service.home_funds(session, membership)


@router.get("/funds/{fund_id}/in-out")
def fund_in_out(
    fund_id: uuid.UUID,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[InOutRowOut]:
    """This month's money in and out of a fund, for Home (Phase 5, B121)."""
    return service.in_out(session, membership, fund_id, clock())


@router.put("/funds/{fund_id}")
def rename_fund(
    request: Request,
    fund_id: uuid.UUID,
    data: FundNameIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
) -> FundOut:
    """Rename a fund the home made (Phase 5, B133)."""
    fund = service.rename_fund(session, membership, fund_id, data)
    set_response_message(request, "Fund renamed")
    return fund


@router.post("/funds/{fund_id}/close")
def close_fund(
    request: Request,
    response: Response,
    fund_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> FundOut:
    """Close a fund the home made, with ৳0 and nothing waiting (Phase 5, B134)."""
    fund = service.close_fund(session, membership, fund_id, clock())
    set_response_message(request, "Fund closed")
    response.status_code = 200
    return fund


@router.put("/funds/{fund_id}/keepers")
def set_keepers(
    request: Request,
    fund_id: uuid.UUID,
    data: KeepersIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> FundOut:
    """Choose a fund's keepers: the whole list; the owner or a manager (B52)."""
    fund = service.set_keepers(session, membership, fund_id, data, clock())
    set_response_message(request, "Fund keepers saved")
    return fund


@router.post("/bills")
def add_bill(
    request: Request,
    response: Response,
    data: BillIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> BillOut:
    """Add a bill not paid yet: 201, or 200 for a retry (B10)."""
    bill, saved_now = service.add_bill(session, membership, data, clock())
    set_response_message(request, "Bill added")
    response.status_code = 201 if saved_now else 200
    return bill


@router.put("/bills/{bill_id}")
def edit_bill(
    request: Request,
    bill_id: uuid.UUID,
    data: BillEditIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> BillOut:
    """Change a bill's amount, due date or note (B18)."""
    bill = service.edit_bill(session, membership, bill_id, data, clock())
    set_response_message(request, "Bill changed")
    return bill


@router.post("/bills/{bill_id}/remove")
def remove_bill(
    request: Request,
    bill_id: uuid.UUID,
    data: BillRemoveIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> BillOut:
    """Remove a bill while nothing is paid or waiting on it (B18)."""
    bill = service.remove_bill(session, membership, bill_id, data, clock())
    set_response_message(request, "Bill removed")
    return bill


# Before /bills/{bill_id}, which would read "to-pay" as a bill's id.
@router.get("/bills/to-pay")
def bills_to_pay(
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
    month: date | None = None,
) -> BillsToPayOut:
    """What the home still owes in a month, by its 1st; this month when none (B13)."""
    now = clock()
    chosen = month_or_this(session, membership.home_id, month, now)
    return service.bills_to_pay(session, membership, chosen, now)


@router.get("/bills/{bill_id}")
def read_bill(
    bill_id: uuid.UUID, membership: CurrentMemberDep, session: SessionDep
) -> BillPageOut:
    """A bill the home owes, with its payments and history; everyone (B18)."""
    return service.read_bill(session, membership, bill_id)
