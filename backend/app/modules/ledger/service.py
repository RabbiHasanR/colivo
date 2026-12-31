"""Money entries, funds and cash per holder (Phase 4).

Every balance is summed from entries, never stored. See
specs/data-model.md → Money storage and → Groceries and funds.
"""

import uuid
from base64 import urlsafe_b64decode, urlsafe_b64encode
from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, NamedTuple

from sqlalchemy import (
    ColumnElement,
    Text,
    case,
    false,
    func,
    literal,
    true,
    tuple_,
    union_all,
)
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased
from sqlmodel import Session, and_, col, or_, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import MEMBER_NOT_FOUND, get_member
from app.modules.accounts.models import STAFF, Membership, MembershipStatus, Role
from app.modules.bills import service as bills_service
from app.modules.bills.models import Bill, BillCategory, StartingBill
from app.modules.bills.schemas import NewBillIn
from app.modules.contacts import service as contacts_service
from app.modules.contacts.models import Contact, HomeContactKind, MethodKind
from app.modules.contacts.schemas import ContactIn, ContactMethodIn
from app.modules.files.models import Attachment, AttachmentPurpose
from app.modules.files.service import file_url, is_receipt, ready_attachment
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes import service as homes_service
from app.modules.homes.dates import (
    check_month,
    home_today,
    month_start,
    month_text,
    next_month_start,
)
from app.modules.homes.models import Home
from app.modules.ledger.constants import (
    AFTER_TODAY,
    BEFORE_FIRST_MONTH,
    BELOW_ZERO,
    BILL_AFTER_NEXT_MONTH,
    BILL_ALREADY_REMOVED,
    BILL_BEFORE_FIRST_MONTH,
    BILL_BELOW_PAID,
    BILL_HAS_PAYMENTS,
    BILL_KEEPS_CATEGORY,
    BILL_NOT_FOUND,
    BILL_REMOVED,
    CATEGORY_REMOVED,
    CORRECTION_NOT_EDITED,
    CORRECTION_PENDING,
    CORRECTION_WAITING,
    ENTRY_EDITED,
    ENTRY_NOT_FOUND,
    ENTRY_UPDATES_DAYS,
    FUND_CLOSED,
    FUND_HAS_GIVEN,
    FUND_HAS_MONEY,
    FUND_HAS_WAITING,
    FUND_NAME_TAKEN,
    FUND_NOT_FOUND,
    GIVE_MORE_THAN_HELD,
    GIVE_TO_YOURSELF,
    GIVEN_ONLY,
    GROCERIES_ONLY,
    GROCERY_FUND_LOW,
    HAND_TO_YOURSELF,
    HAS_RETURNS,
    HOLDS_ONLY,
    ID_USED,
    KEEPS_SOURCE,
    METHOD_NEEDED,
    MORE_THAN_BILL_LEFT,
    MORE_THAN_LEFT_TO_RETURN,
    NAME_SAYS_PURPOSE,
    NEW_PAID_TO_FOR_STAFF,
    NEW_RECEIPT,
    NEW_RECEIPT_NEEDED,
    NO_PURPOSE,
    NOT_A_BILL_PAID,
    NOT_A_CURSOR,
    NOT_A_GIVER,
    NOT_A_HOLDER,
    NOT_A_PAYMENT,
    NOT_CONFIRMER,
    NOT_CORRECTABLE,
    NOT_CURRENT_MEMBER,
    NOT_ENOUGH_MONEY,
    NOT_IN_PARTS,
    NOT_PAYER_RETURN,
    NOT_RECEIVER,
    NOT_RETURNABLE,
    NOT_SENDER,
    NOT_SENDER_AGAIN,
    NOT_THEIRS,
    NOT_WAITING,
    NOT_YOUR_BILL,
    NOT_YOUR_CORRECTION,
    NOT_YOUR_DELETE,
    NOT_YOUR_EDIT,
    NOTHING_LEFT_OF_BILL,
    ONLY_CURRENT_DELETED,
    OTHER_KIND,
    OTHERS_POCKET_ONLY,
    OWED_BILL_NO_ITEMS,
    OWN_ENTRY,
    PAGE_ROWS,
    PAID_BY_CLOSED_FUND,
    PART_KEEPS_THE_REST,
    PART_TWICE,
    POCKET_FOR_OTHERS,
    PURPOSE_NEEDED,
    RECEIPT_USED,
    REFUND_FOR_STAFF,
    REFUND_MORE_THAN_HELD,
    REFUND_TO_YOURSELF,
    RETURN_BEFORE_ENTRY,
    RETURNED_NOT_CORRECTED,
    SAY_WHAT_WAS_PAID,
    SEND_MORE_THAN_HELD,
    SOURCE_OR_FUND,
    STARTING_FUNDS_STAY,
    STILL_HOLDS,
    TAKEN_ABOVE_RETURNED,
)
from app.modules.ledger.models import (
    Entry,
    EntryItem,
    EntryKind,
    EntryStatus,
    Fund,
    FundKeeper,
    FundKind,
    PaidFor,
    PaymentMethod,
    SharedFrom,
)
from app.modules.ledger.schemas import (
    BillCategoryRef,
    BillChoiceOut,
    BillCorrectionIn,
    BillEditIn,
    BillIn,
    BillOut,
    BillPageOut,
    BillPaymentEditIn,
    BillPaymentFields,
    BillPaymentIn,
    BillRef,
    BillRemoveIn,
    BillStatus,
    BillsToPayOut,
    ChoicesOut,
    ConfirmEntryIn,
    CorrectionIn,
    DeleteIn,
    EarlierMonthOut,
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
    FundOut,
    FundRef,
    FundTotalsOut,
    GiveIn,
    GroceryCorrectionIn,
    GroceryEditIn,
    GroceryIn,
    HandoverIn,
    HistoryAction,
    HistoryOut,
    HolderOut,
    HolderRole,
    InOutKind,
    InOutRowOut,
    KeepersIn,
    LineOut,
    MemberRef,
    MemberSpendableOut,
    MoveFilters,
    MovesOut,
    NewPaidToIn,
    PaidFrom,
    PaidFromOut,
    PaidOut,
    PaidToFields,
    PaidToRef,
    PartCorrectionIn,
    PartOut,
    PartPaidOut,
    PartsFields,
    PayeeOut,
    PendingCorrectionOut,
    RefundIn,
    RejectIn,
    ReturnIn,
    SavedEntryOut,
    ShopperOut,
    SpendableOut,
    SpendFields,
    SpentOut,
    SplitOut,
    SummaryOut,
    ToPayLine,
    ToPaySummaryOut,
    WhoCanPayOut,
)

# Entries any owner or manager confirms, never their sender (FR-75).
# What counts: confirmed entries, and waiting ones, which hold their cash at
# once; never a waiting correction, as the version it corrects counts until it
# is confirmed (Phase 5, B39; FR-103).
COUNTED = or_(
    col(Entry.status) == EntryStatus.CONFIRMED,
    and_(
        col(Entry.status) == EntryStatus.WAITING,
        or_(col(Entry.original_id).is_(None), col(Entry.kind) == EntryKind.RETURN),
    ),
)
# Money a holder gives a member from the cash they hold: for groceries or a
# bill, or a refund (Phase 5, B47). The member confirms it.
FROM_HOLDER = (EntryKind.GIVE, EntryKind.REFUND)
# What Expenses lists, money that left the home, and what Funds lists, money
# still with someone in it; a return is on its entry's page (Phase 5, B76).
EXPENSES = (EntryKind.GROCERY, EntryKind.BILL)
MOVES = (EntryKind.FUND_IN, EntryKind.GIVE, EntryKind.HANDOVER, EntryKind.REFUND)
# What corrections are for (Phase 5, B45).
CORRECTED = (*EXPENSES, EntryKind.FUND_IN)
STAFF_CONFIRMS = (EntryKind.GROCERY, EntryKind.BILL, EntryKind.RETURN)
# Entries someone else may record in my name, which my updates tell me of
# (B50); and the decisions that take an entry away, which they show (B44).
RECORDED_FOR_YOU = (EntryKind.GROCERY, EntryKind.FUND_IN)
# Or their part of any expense several people paid (Phase 5, B166).
IN_PARTS = col(Entry.split_id).is_not(None)
GONE = (EntryStatus.REJECTED, EntryStatus.DELETED)
# Every expense of a month (Phase 5, B83).
NO_FILTERS = ExpenseFilters()
# Every money move of a month (Phase 5, B105).
EVERY_MOVE = MoveFilters()
# The order of a month's lists, which a page's cursor follows (Phase 5, B82).
LATEST_FIRST = (
    col(Entry.occurred_on).desc(),
    col(Entry.created_at).desc(),
    col(Entry.id).desc(),
)

# Cash by (fund, member); an entry's fund and holder may be none.
type Cash = dict[tuple[uuid.UUID | None, uuid.UUID | None], Decimal]
# The latest money given, by (fund, member): the bill the home owes or the words
# it was for, and whether nothing was spent since.
type LastGiven = dict[
    tuple[uuid.UUID | None, uuid.UUID], tuple[BillRef | None, str | None, bool]
]

# The starting funds' names; a new fund has its own (Phase 5, B130).
FUND_NAMES = {FundKind.GROCERY: "Grocery fund", FundKind.HOME: "Home fund"}
# The grocery fund, the home fund, then the new ones A to Z (Phase 5, B131).
FUND_ORDER = (
    col(Fund.kind) == FundKind.CUSTOM,
    col(Fund.kind),
    func.lower(col(Fund.name)),
)

# A holder's role word on the funds page; anyone else holds as a keeper.
HOLDER_ROLES = {Role.OWNER: HolderRole.OWNER, Role.MANAGER: HolderRole.MANAGER}


def add_starting_funds(session: Session, home: Home) -> None:
    """Give a new home its grocery fund and home fund (not committed, B12).

    Args:
        session: The database session.
        home: The new home.
    """
    for kind in (FundKind.GROCERY, FundKind.HOME):
        session.add(Fund(home_id=home.id, kind=kind))


def fund_name(fund: Fund) -> str:
    """A fund's name: "Grocery fund", "Home fund" or a new fund's (Phase 5, B131).

    Args:
        fund: The fund.

    Returns:
        Its name.
    """
    return fund.name or FUND_NAMES[fund.kind]


def in_words(fund: Fund) -> str:
    """A fund in a sentence: "the home fund", or "New sofa" (Phase 5, B131).

    Args:
        fund: The fund.

    Returns:
        The words.
    """
    return fund.name or f"the {FUND_NAMES[fund.kind].lower()}"


def fund_ref(fund: Fund) -> FundRef:
    """A fund as an entry names it (Phase 5, B131).

    Args:
        fund: The fund.

    Returns:
        Its id, kind and name.
    """
    return FundRef(id=fund.id, kind=fund.kind, name=fund_name(fund))


def home_funds(session: Session, viewer: Membership) -> list[FundOut]:
    """A home's open funds, the grocery fund first: the cash now (B12, B23).

    Args:
        session: The database session.
        viewer: Who is asking.

    Returns:
        The grocery fund, the home fund, then the new ones A to Z.
    """
    return funds_out(session, open_funds(session, viewer.home_id), viewer)


def open_funds(session: Session, home_id: uuid.UUID) -> Sequence[Fund]:
    """A home's open funds.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The grocery fund, the home fund, then the new ones A to Z.
    """
    return session.exec(
        select(Fund)
        .where(Fund.home_id == home_id, col(Fund.closed_at).is_(None))
        .order_by(*FUND_ORDER)
    ).all()


def funds_out(
    session: Session, funds: Sequence[Fund], viewer: Membership
) -> list[FundOut]:
    """Funds with their keepers, who has their cash now, and what waits.

    Everything is read for all of them together, so the number of queries
    doesn't grow with holders, shoppers or entries (B62; Phase 5, B119).

    Args:
        session: The database session.
        funds: The funds, all of the viewer's home.
        viewer: Who is asking.

    Returns:
        The funds in the same order; a fund's total is what its holders hold
        and the money with shoppers.
    """
    fund_ids = [fund.id for fund in funds]
    members = members_of(session, viewer.home_id)
    keepers = keepers_of(session, fund_ids)
    held, given = cash_of(session, fund_ids)
    last = last_given(session, fund_ids)
    moves = waiting_moves(session, fund_ids)
    rows = {row.id: row for row in entries_out(session, moves, viewer, members)}
    answer = []
    for fund in funds:
        holders = [
            holder_out(fund.id, holder, held, moves, members)
            for holder in holders_among(members, keepers[fund.id])
        ]
        shoppers = with_shoppers(fund.id, members, given, last, moves)
        cash = sum((holder.cash for holder in holders), Decimal("0.00"))
        # The money given out not yet spent, a hand-back waiting included.
        out = sum((shopper.left for shopper in shoppers), Decimal("0.00"))
        answer.append(
            FundOut(
                id=fund.id,
                kind=fund.kind,
                name=fund_name(fund),
                keepers=[
                    MemberRef(id=keeper.id, name=keeper.name)
                    for keeper in keepers[fund.id]
                ],
                total=cash + out,
                with_shoppers_total=out,
                running_low=fund.kind == FundKind.GROCERY and cash < GROCERY_FUND_LOW,
                holders=holders,
                with_shoppers=shoppers,
                waiting=[rows[entry.id] for entry in moves if entry.fund_id == fund.id],
            )
        )
    return answer


def month_totals(
    session: Session, fund_ids: Sequence[uuid.UUID], month: date
) -> list[FundTotalsOut]:
    """What funds took in, spent, refunded and moved in a month (B120, B137).

    In two queries, whatever the number of funds and entries.

    Args:
        session: The database session.
        fund_ids: The funds.
        month: The 1st of the month.

    Returns:
        Each fund's totals, in the same order, 0 with nothing.
    """
    confirmed = col(Entry.status) == EntryStatus.CONFIRMED
    sums: list[Any] = [
        func.sum(Entry.amount).filter(col(Entry.kind) == EntryKind.FUND_IN, confirmed),
        func.sum(Entry.amount - Entry.pocket_part).filter(
            col(Entry.kind).in_(EXPENSES)
        ),
        func.sum(Entry.amount).filter(col(Entry.kind) == EntryKind.REFUND, confirmed),
        # Only a move between two funds has another fund.
        func.sum(
            case((col(Entry.to_fund_id) == Fund.id, Entry.amount), else_=-Entry.amount)
        ).filter(col(Entry.to_fund_id).is_not(None), confirmed),
    ]
    rows = session.exec(
        select(Fund.id, *sums)
        # A move is both its funds': the one it left and the one it went to.
        .join(Entry, or_(col(Entry.fund_id) == Fund.id, Entry.to_fund_id == Fund.id))
        .where(
            col(Fund.id).in_(fund_ids),
            Entry.home_id == Fund.home_id,
            COUNTED,
            Entry.occurred_on >= month,
            Entry.occurred_on < next_month_start(month),
        )
        .group_by(col(Fund.id))
    )
    by_fund = {fund_id: totals for fund_id, *totals in rows}
    returned = returned_to_funds(session, fund_ids, month)
    nothing = Decimal("0.00")
    answer = []
    for fund_id in fund_ids:
        put_in, spent, refunded, moved = by_fund.get(fund_id, [None] * 4)
        answer.append(
            FundTotalsOut(
                fund_id=fund_id,
                put_in=put_in or nothing,
                spent=(spent or nothing) - returned.get(fund_id, nothing),
                refunded=refunded or nothing,
                moved=moved or nothing,
            )
        )
    return answer


def in_out(
    session: Session, viewer: Membership, fund_id: uuid.UUID, now: datetime
) -> list[InOutRowOut]:
    """This month's money in and out of a fund, for Home (B24; Phase 5, B121).

    Args:
        session: The database session.
        viewer: Who is asking.
        fund_id: The fund.
        now: The current time.

    Returns:
        The money put in, what was spent from the cash held, and the money
        given with what is left of it; latest first, and in the order spent,
        put in, given on the same day.

    Raises:
        HTTPException: 404 for another home's fund.
    """
    fund = get_fund(session, viewer.home_id, fund_id)
    month = month_start(home_today(session, viewer.home_id, now))
    entries = session.exec(
        select(Entry)
        .where(
            Entry.fund_id == fund.id,
            COUNTED,
            Entry.occurred_on >= month,
            Entry.occurred_on < next_month_start(month),
        )
        .order_by(*LATEST_FIRST)
    ).all()
    members = members_of(session, viewer.home_id)
    spends = [entry for entry in entries if entry.kind in EXPENSES]
    from_held = [entry for entry in spends if entry.shared_from == SharedFrom.HELD]
    # Until its member confirms it, money given is still with its giver (B65).
    gives = [
        entry
        for entry in entries
        if entry.kind == EntryKind.GIVE and entry.status == EntryStatus.CONFIRMED
    ]
    rows = [
        InOutRowOut(
            id=row.id,
            occurred_on=row.occurred_on,
            kind=InOutKind.SPENT,
            what=row.bill_name or row.note or ", ".join(x.name for x in row.lines),
            who=row.member.name,
            amount=row.shared_part,
            left=None,
        )
        for row in entries_out(session, from_held, viewer, members)
    ]
    rows += [
        InOutRowOut(
            id=entry.id,
            occurred_on=entry.occurred_on,
            kind=InOutKind.PUT_IN,
            what=None,
            who=members[entry.member_id].name,
            amount=entry.amount,
            left=None,
        )
        for entry in entries
        if entry.kind == EntryKind.FUND_IN
    ]
    # The day of each member's latest, which comes first, and what each was for.
    given_on: dict[uuid.UUID, date] = {}
    given_for: dict[uuid.UUID, list[str | None]] = {}
    for row in entries_out(session, gives, viewer, members):
        given_on.setdefault(row.member.id, row.occurred_on)
        given_for.setdefault(row.member.id, []).append(row.bill_name)
    _, given = cash_of(session, [fund.id])
    moves = waiting_moves(session, [fund.id])
    rows += [
        InOutRowOut(
            id=member_id,
            occurred_on=day,
            kind=InOutKind.GIVEN,
            what=purposes_text(given_for[member_id]),
            who=members[member_id].name,
            amount=sum(
                (
                    entry.amount - entry.pocket_part
                    for entry in spends
                    if entry.shared_from == SharedFrom.GIVEN
                    and entry.member_id == member_id
                ),
                Decimal("0.00"),
            ),
            left=given[fund.id, member_id]
            + locked_from(moves, fund.id, member_id, SharedFrom.GIVEN),
        )
        for member_id, day in given_on.items()
    ]
    # Sorting keeps the order of one day's rows.
    return sorted(rows, key=lambda row: row.occurred_on, reverse=True)


def purposes_text(purposes: Sequence[str | None]) -> str | None:
    """What a month's money given was for: "Cook, groceries" (Phase 5, B150).

    Args:
        purposes: The bill or the words of each, latest first; none for
            groceries.

    Returns:
        Each of them once, or none when it was all for groceries.
    """
    if not any(purposes):
        return None
    return ", ".join(dict.fromkeys(purpose or "groceries" for purpose in purposes))


def returned_to_funds(
    session: Session, fund_ids: Sequence[uuid.UUID], month: date
) -> dict[uuid.UUID, Decimal]:
    """What confirmed returns brought back to each fund (Phase 5, B62).

    A return counts in its entry's month, whenever it was given back (B36).

    Args:
        session: The database session.
        fund_ids: The funds.
        month: The 1st of the month of the entries.

    Returns:
        The money by fund; funds with none aren't in it.
    """
    original = aliased(Entry)
    rows = session.exec(
        select(Entry.fund_id, func.sum(Entry.amount - Entry.pocket_part))
        .join(original, col(Entry.original_id) == original.id)
        .where(
            col(Entry.fund_id).in_(fund_ids),
            Entry.kind == EntryKind.RETURN,
            Entry.status == EntryStatus.CONFIRMED,
            original.occurred_on >= month,
            original.occurred_on < next_month_start(month),
        )
        .group_by(col(Entry.fund_id))
    )
    return {fund_id: back for fund_id, back in rows if fund_id is not None}


def members_of(session: Session, home_id: uuid.UUID) -> dict[uuid.UUID, Membership]:
    """Everyone who lives or lived in a home, A to Z.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        Each member by id.
    """
    members = session.exec(
        select(Membership)
        .where(Membership.home_id == home_id)
        .order_by(Membership.name)
    )
    return {member.id: member for member in members}


def keepers_of(
    session: Session, fund_ids: Sequence[uuid.UUID]
) -> Mapping[uuid.UUID, list[Membership]]:
    """The members keeping each fund now, A to Z.

    Args:
        session: The database session.
        fund_ids: The funds.

    Returns:
        Each fund's keepers, none for a fund nobody keeps.
    """
    keepers: dict[uuid.UUID, list[Membership]] = defaultdict(list)
    rows = session.exec(
        select(FundKeeper.fund_id, Membership)
        .join(Membership, col(FundKeeper.membership_id) == Membership.id)
        .where(
            col(FundKeeper.fund_id).in_(fund_ids), col(FundKeeper.ended_on).is_(None)
        )
        .order_by(Membership.name)
    )
    for fund_id, keeper in rows:
        keepers[fund_id].append(keeper)
    return keepers


def holders_among(
    members: Mapping[uuid.UUID, Membership], keepers: Sequence[Membership]
) -> list[Membership]:
    """Who holds a fund (FR-65).

    Args:
        members: The home's members.
        keepers: The fund's keepers.

    Returns:
        The fund's keepers first, then the owner and managers, each A to Z
        (B53).
    """
    keeper_ids = {each.id for each in keepers}
    staff = [
        each
        for each in members.values()
        if each.role in STAFF and each.status == MembershipStatus.ACTIVE
    ]
    return sorted(
        {each.id: each for each in [*staff, *keepers]}.values(),
        key=lambda each: (each.id not in keeper_ids, each.name),
    )


def holders_of(session: Session, fund: Fund) -> list[HolderOut]:
    """Who holds a fund, and the cash each holds now (B23).

    Args:
        session: The database session.
        fund: The fund.

    Returns:
        The fund's keepers first, then the owner and managers.
    """
    members = members_of(session, fund.home_id)
    held, _ = cash_of(session, [fund.id])
    moves = waiting_moves(session, [fund.id])
    return [
        holder_out(fund.id, holder, held, moves, members)
        for holder in holders_among(members, keepers_of(session, [fund.id])[fund.id])
    ]


def paid_by(session: Session, member: Membership, month: date) -> PaidOut:
    """What a member paid for the home in a month, for Home's I paid (B58).

    Their own money (BR-6): what they put in a fund, and the pocket part of
    the groceries and bills they paid (B22), less what their confirmed
    returns gave back to it. What they paid with a fund's cash isn't in it:
    that money was counted when it was put in.

    Args:
        session: The database session.
        member: Who paid.
        month: The 1st of the month.

    Returns:
        What they paid.
    """
    entries = session.exec(
        select(Entry).where(
            Entry.member_id == member.id,
            col(Entry.kind).in_([EntryKind.FUND_IN, EntryKind.GROCERY, EntryKind.BILL]),
            # A rejected, withdrawn or deleted one paid nothing.
            COUNTED,
            Entry.occurred_on >= month,
            Entry.occurred_on < next_month_start(month),
        )
    ).all()
    # Money put in is all the member's own: its pocket part is its amount.
    fund, pocket, waiting = Decimal("0.00"), Decimal("0.00"), Decimal("0.00")
    for entry in entries:
        if entry.status == EntryStatus.WAITING:
            waiting += entry.pocket_part
        elif entry.kind == EntryKind.FUND_IN:
            fund += entry.pocket_part
        else:
            pocket += entry.pocket_part
    # Confirmed returns give back their pocket part, in their entry's month
    # (Phase 5, B37).
    original = aliased(Entry)
    back = session.exec(
        select(func.sum(Entry.pocket_part))
        .join(original, col(Entry.original_id) == original.id)
        .where(
            Entry.member_id == member.id,
            Entry.kind == EntryKind.RETURN,
            Entry.status == EntryStatus.CONFIRMED,
            original.occurred_on >= month,
            original.occurred_on < next_month_start(month),
        )
    ).one()
    pocket -= back or Decimal(0)
    return PaidOut(total=fund + pocket, fund=fund, pocket=pocket, waiting=waiting)


def holder_out(
    fund_id: uuid.UUID,
    holder: Membership,
    held: Cash,
    moves: Sequence[Entry],
    members: Mapping[uuid.UUID, Membership],
) -> HolderOut:
    """A holder of a fund: what they hold, and what of it is locked (B23, B30).

    Args:
        fund_id: The fund.
        holder: The holder.
        held: The cash each member can spend.
        moves: The gives and handovers waiting to be confirmed.
        members: The home's members, by id.

    Returns:
        The holder with their cash; what waits stays in it, locked.
    """
    can_spend = held[fund_id, holder.id]
    locked = locked_from(moves, fund_id, holder.id, SharedFrom.HELD)
    waiting = sent_from(moves, fund_id, holder.id, SharedFrom.HELD)
    receivers = {waits_for(entry) for entry in waiting}
    return HolderOut(
        id=holder.id,
        name=holder.name,
        role=HOLDER_ROLES.get(holder.role, HolderRole.KEEPER),
        cash=can_spend + locked,
        locked=locked,
        can_spend=can_spend,
        handing_to=[
            MemberRef(id=each.id, name=each.name)
            for each in members.values()
            if each.id in receivers
        ],
    )


def last_given(session: Session, fund_ids: Sequence[uuid.UUID]) -> LastGiven:
    """Each member's latest money given from a fund (B27, B62; Phase 5, B118).

    In one query: the database keeps the latest of each member's gives.

    Args:
        session: The database session.
        fund_ids: The funds.

    Returns:
        By fund and member, the bill or the words it was for, neither for
        grocery money, and whether nothing was spent since they got it.
    """
    give = aliased(Entry)
    spent_since = (
        select(Entry.id)
        .where(
            Entry.fund_id == give.fund_id,
            Entry.member_id == give.member_id,
            col(Entry.kind).in_(EXPENSES),
            Entry.shared_from == SharedFrom.GIVEN,
            COUNTED,
            col(Entry.created_at) > col(give.decided_at),
        )
        .exists()
    )
    rows = session.exec(
        select(give, Bill, BillCategory, spent_since)
        .outerjoin(Bill, col(give.bill_id) == Bill.id)
        .outerjoin(BillCategory, col(Bill.bill_category_id) == BillCategory.id)
        .where(
            col(give.fund_id).in_(fund_ids),
            give.kind == EntryKind.GIVE,
            give.status == EntryStatus.CONFIRMED,
        )
        .order_by(
            col(give.fund_id),
            col(give.member_id),
            col(give.occurred_on).desc(),
            col(give.created_at).desc(),
        )
        .ext(distinct_on(col(give.fund_id), col(give.member_id)))
    )
    return {
        (last.fund_id, last.member_id): (
            bill and bill_ref(bill, category),
            last.note,
            not spent,
        )
        for last, bill, category, spent in rows
    }


def with_shoppers(
    fund_id: uuid.UUID,
    members: Mapping[uuid.UUID, Membership],
    given: Cash,
    last: LastGiven,
    moves: Sequence[Entry],
) -> list[ShopperOut]:
    """The members with some of a fund's money given to them left, A to Z.

    B27, B29; Phase 5, B118.

    Args:
        fund_id: The fund.
        members: The home's members, A to Z.
        given: The money given each member can spend.
        last: Each member's latest money given.
        moves: The gives and handovers waiting to be confirmed.

    Returns:
        Each one with what it was given for and what they have now.
    """
    rows = []
    for shopper in members.values():
        can_spend = given[fund_id, shopper.id]
        locked = locked_from(moves, fund_id, shopper.id, SharedFrom.GIVEN)
        if not (can_spend or locked):
            continue
        bill, words, not_spent = last[fund_id, shopper.id]
        rows.append(
            ShopperOut(
                id=shopper.id,
                name=shopper.name,
                bill=bill,
                given_for=words,
                not_spent=not_spent,
                left=can_spend + locked,
                handing_back=locked,
                can_spend=can_spend,
            )
        )
    return rows


def waiting_moves(session: Session, fund_ids: Sequence[uuid.UUID]) -> list[Entry]:
    """Money that moves in or out of funds, not confirmed yet, of any month.

    B28, B30, B65; Phase 5 B47, B63. What is given, refunded or handed over
    is locked in its sender's cash (``sent_from``); money put in, corrections
    of it too, comes from nobody's.

    Args:
        session: The database session.
        fund_ids: The funds it goes into or comes from.

    Returns:
        The waiting payments in, gives, refunds, handovers and hand-backs,
        oldest first.
    """
    return list(
        session.exec(
            select(Entry)
            .where(
                col(Entry.fund_id).in_(fund_ids),
                col(Entry.kind).in_(
                    [*FROM_HOLDER, EntryKind.HANDOVER, EntryKind.FUND_IN]
                ),
                Entry.status == EntryStatus.WAITING,
            )
            .order_by(col(Entry.created_at), col(Entry.id))
        )
    )


def sender_of(entry: Entry) -> uuid.UUID | None:
    """Whose cash money given, refunded or handed over leaves.

    Args:
        entry: A give, a refund or a handover.

    Returns:
        A give's or a refund's holder; a handover's member.
    """
    return entry.holder_id if entry.kind in FROM_HOLDER else entry.member_id


def sent_from(
    moves: Sequence[Entry],
    fund_id: uuid.UUID,
    member_id: uuid.UUID,
    source: SharedFrom,
) -> list[Entry]:
    """Of these gives and handovers, one member's from a fund.

    Args:
        moves: Gives and handovers.
        fund_id: The fund.
        member_id: Who sent them.
        source: From the cash they hold, or the money given to them.

    Returns:
        Theirs.
    """
    return [
        entry
        for entry in moves
        if (entry.fund_id, sender_of(entry), entry.shared_from)
        == (fund_id, member_id, source)
    ]


def locked_from(
    moves: Sequence[Entry],
    fund_id: uuid.UUID,
    member_id: uuid.UUID,
    source: SharedFrom,
) -> Decimal:
    """What waiting gives and handovers lock of one member's money from a fund.

    Args:
        moves: The waiting gives and handovers.
        fund_id: The fund.
        member_id: Who sent them.
        source: From the cash they hold, or the money given to them.

    Returns:
        The money, 0 with none.
    """
    sent = sent_from(moves, fund_id, member_id, source)
    return sum((entry.amount for entry in sent), Decimal("0.00"))


def fund_by_kind(session: Session, home_id: uuid.UUID, kind: FundKind) -> Fund:
    """The home's grocery fund or home fund.

    Args:
        session: The database session.
        home_id: The home.
        kind: Which fund.

    Returns:
        The fund.
    """
    return session.exec(
        select(Fund).where(Fund.home_id == home_id, Fund.kind == kind)
    ).one()


def get_fund(session: Session, home_id: uuid.UUID, fund_id: uuid.UUID) -> Fund:
    """One of the home's funds.

    Args:
        session: The database session.
        home_id: The home the request is for.
        fund_id: The fund.

    Returns:
        The fund.

    Raises:
        HTTPException: 404 for another home's fund or an unknown id.
    """
    fund = session.get(Fund, fund_id)
    if fund is None or fund.home_id != home_id:
        raise HTTPException(404, FUND_NOT_FOUND)
    return fund


def check_open(session: Session, fund: Fund, refusal: str = FUND_CLOSED) -> None:
    """Refuse a closed fund, and keep an open one so until the commit (B134).

    Every way for money to go into a fund, or back into it, asks this.
    Payments share the fund's row; a close waits for them, and they for it.
    Hold the member's row first, as a close does.

    Args:
        session: The database session.
        fund: The fund.
        refusal: What to say of a closed one, by its name.

    Raises:
        HTTPException: 400 for a closed fund.
    """
    # The starting two never close.
    if fund.kind != FundKind.CUSTOM:
        return
    session.refresh(fund, with_for_update={"read": True})
    if fund.closed_at is not None:
        raise HTTPException(400, refusal.format(name=fund.name))


def check_paid_by_open_fund(session: Session, entry: Entry) -> None:
    """Refuse to change what a closed fund paid a part of (Phase 5, B151).

    A return, a delete, an edit and a correction give its money back, and a
    closed fund takes none.

    Args:
        session: The database session.
        entry: The groceries or the bill paid.

    Raises:
        HTTPException: 400 for a closed fund's.
    """
    if entry.fund_id is not None:
        fund = session.get_one(Fund, entry.fund_id)
        check_open(session, fund, PAID_BY_CLOSED_FUND)


def fund_to_fill(
    session: Session,
    home_id: uuid.UUID,
    fund_id: uuid.UUID | None,
    new_fund: FundNameIn | None,
) -> Fund:
    """The fund money goes into: one of the home's, or a new one (B127).

    Args:
        session: The database session.
        home_id: The home.
        fund_id: The fund, when it isn't a new one.
        new_fund: The new fund.

    Returns:
        The fund; a new one isn't saved yet (``save_new_fund``).

    Raises:
        HTTPException: 404 for another home's fund or an unknown id.
    """
    if new_fund is not None:
        return Fund(home_id=home_id, kind=FundKind.CUSTOM, name=new_fund.name)
    assert fund_id is not None
    return get_fund(session, home_id, fund_id)


def same_fund(
    session: Session,
    saved_id: uuid.UUID | None,
    fund_id: uuid.UUID | None,
    new_fund: FundNameIn | None,
) -> bool:
    """Whether a retried save names the fund it was saved with (Phase 5, B128).

    Args:
        session: The database session.
        saved_id: The saved entry's fund.
        fund_id: The fund sent again, if any.
        new_fund: The new fund sent again, if any.

    Returns:
        True when it does.
    """
    if new_fund is None:
        return saved_id == fund_id
    if saved_id is None:
        return False
    return session.get_one(Fund, saved_id).name == new_fund.name


def save_new_fund(session: Session, maker: Membership, fund: Fund) -> None:
    """Save a new fund with the money that goes into it (Phase 5, B127).

    Not committed: it is saved with that, or not at all.

    Args:
        session: The database session.
        maker: The owner or a manager.
        fund: The fund, from ``fund_to_fill``.

    Raises:
        HTTPException: 409 for a name in use.
    """
    assert fund.name is not None
    save_fund_name(session, fund, fund.name)
    history.record_change(
        session,
        home_id=fund.home_id,
        changed_by=maker.id,
        entity=ChangeEntity.FUND,
        entity_id=fund.id,
        action=ChangeAction.CREATE,
        new_values={"name": fund.name},
    )


def save_fund_name(session: Session, fund: Fund, name: str) -> None:
    """Save a fund under a name no other open fund of the home has (B130).

    The database's unique index says whether it is free, so of two funds
    saved under one name at the same moment, one is.

    Args:
        session: The database session.
        fund: The fund, new or renamed.
        name: Its name from now on.

    Raises:
        HTTPException: 409 for a name in use, or a starting fund's.
    """
    taken = HTTPException(409, FUND_NAME_TAKEN.format(name=name))
    if name.lower() in {each.lower() for each in FUND_NAMES.values()}:
        raise taken
    try:
        with session.begin_nested():
            fund.name = name
            session.add(fund)
    except IntegrityError as error:
        raise taken from error


def fund_to_change(session: Session, editor: Membership, fund_id: uuid.UUID) -> Fund:
    """A new fund to rename or close, locked until the commit (B133, B134).

    Args:
        session: The database session.
        editor: The owner or a manager.
        fund_id: The fund.

    Returns:
        The fund.

    Raises:
        HTTPException: 404 for another home's fund; 400 for the grocery fund,
            the home fund or a closed one.
    """
    fund = get_fund(session, editor.home_id, fund_id)
    if fund.kind != FundKind.CUSTOM:
        raise HTTPException(400, STARTING_FUNDS_STAY)
    # Its history names the editor: their row is held before the fund's, as
    # money put in holds its people's, so the two never wait for each other.
    session.refresh(editor, with_for_update={"read": True, "key_share": True})
    session.refresh(fund, with_for_update=True)
    if fund.closed_at is not None:
        raise HTTPException(400, FUND_CLOSED.format(name=fund.name))
    return fund


def rename_fund(
    session: Session, editor: Membership, fund_id: uuid.UUID, data: FundNameIn
) -> FundOut:
    """Give a new fund another name; its entries show it too (Phase 5, B133).

    Args:
        session: The database session.
        editor: The owner or a manager.
        fund_id: The fund.
        data: Its new name.

    Returns:
        The fund.

    Raises:
        HTTPException: 409 for a name in use; 404 and 400 as
            ``fund_to_change``.
    """
    fund = fund_to_change(session, editor, fund_id)
    old_name = fund.name
    save_fund_name(session, fund, data.name)
    if data.name != old_name:
        history.record_change(
            session,
            home_id=fund.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.FUND,
            entity_id=fund.id,
            action=ChangeAction.UPDATE,
            old_values={"name": old_name},
            new_values={"name": data.name},
        )
    session.commit()
    [answer] = funds_out(session, [fund], editor)
    return answer


def close_fund(
    session: Session, closer: Membership, fund_id: uuid.UUID, now: datetime
) -> FundOut:
    """Close a new fund with ৳0 and nothing given out or waiting (B134, B151).

    Its entries stay, its name is free, and its keepers stop keeping it today.

    Args:
        session: The database session.
        closer: The owner or a manager.
        fund_id: The fund.
        now: The current time.

    Returns:
        The closed fund.

    Raises:
        HTTPException: 400 with money left, given out or waiting; 404 and 400 as
            ``fund_to_change``.
    """
    fund = fund_to_change(session, closer, fund_id)
    # What waits first, then the cash: what is confirmed in between is cash.
    waiting = session.exec(
        select(Entry.id).where(
            Entry.home_id == fund.home_id,
            Entry.status == EntryStatus.WAITING,
            # Cash moving in is its other fund's until it is confirmed.
            or_(Entry.fund_id == fund.id, Entry.to_fund_id == fund.id),
        )
    ).first()
    held, given = cash_of(session, [fund.id])
    left = sum(held.values(), Decimal(0))
    if left > 0:
        raise HTTPException(
            400, FUND_HAS_MONEY.format(name=fund.name, amount=taka_text(left))
        )
    # Then what members still have of the money given from it (B151), A to Z.
    for member in members_of(session, fund.home_id).values():
        amount = given[fund.id, member.id]
        if amount > 0:
            raise HTTPException(
                400,
                FUND_HAS_GIVEN.format(
                    name=member.name, amount=taka_text(amount), fund=fund.name
                ),
            )
    if waiting is not None:
        raise HTTPException(400, FUND_HAS_WAITING.format(name=fund.name))
    today = home_today(session, fund.home_id, now)
    for link in current_links(session, fund):
        end_keeping(session, link, closer, today)
    fund.closed_at = now
    session.add(fund)
    history.record_change(
        session,
        home_id=fund.home_id,
        changed_by=closer.id,
        entity=ChangeEntity.FUND,
        entity_id=fund.id,
        action=ChangeAction.UPDATE,
        old_values={"closed_at": None},
        new_values={"closed_at": now.isoformat()},
    )
    session.commit()
    [answer] = funds_out(session, [fund], closer)
    return answer


def current_links(session: Session, fund: Fund) -> Sequence[FundKeeper]:
    """A fund's current keepers' links (B13).

    Args:
        session: The database session.
        fund: The fund.

    Returns:
        The links that haven't ended.
    """
    return session.exec(
        select(FundKeeper).where(
            FundKeeper.fund_id == fund.id, col(FundKeeper.ended_on).is_(None)
        )
    ).all()


def end_keeping(
    session: Session, link: FundKeeper, changer: Membership, today: date
) -> None:
    """End a keeper's link today, kept in history (B13; not committed).

    Args:
        session: The database session.
        link: The link.
        changer: Who ends it.
        today: The home's today.
    """
    link.ended_on = today
    session.add(link)
    history.record_change(
        session,
        home_id=link.home_id,
        changed_by=changer.id,
        entity=ChangeEntity.FUND_KEEPER,
        entity_id=link.id,
        action=ChangeAction.UPDATE,
        old_values={"ended_on": None},
        new_values={"ended_on": today.isoformat()},
    )


def set_keepers(
    session: Session,
    chooser: Membership,
    fund_id: uuid.UUID,
    data: KeepersIn,
    now: datetime,
) -> FundOut:
    """Make these members a fund's keepers from the home's today (B13).

    The list is the whole new set: a member not on it stops keeping the fund
    today (their link is ended, never deleted); one already keeping it keeps
    the same link; a new one gets a link from today.

    Args:
        session: The database session.
        chooser: The owner or a manager choosing (B52).
        fund_id: The fund.
        data: Who keeps it from now on.
        now: The current time.

    Returns:
        The fund with its keepers.

    Raises:
        HTTPException: 400 for a member who isn't current or a closed fund;
            404 for another home's fund or member.
    """
    fund = get_fund(session, chooser.home_id, fund_id)
    check_open(session, fund)
    chosen = list(dict.fromkeys(data.membership_ids))
    for membership_id in chosen:
        keeper = get_member(session, chooser.home_id, membership_id)
        if keeper.status != MembershipStatus.ACTIVE:
            raise HTTPException(400, NOT_CURRENT_MEMBER.format(name=keeper.name))
    today = home_today(session, chooser.home_id, now)
    current = current_links(session, fund)
    ending = [link for link in current if link.membership_id not in chosen]
    for link in ending:
        check_holds_nothing(session, session.get_one(Membership, link.membership_id))
    for link in ending:
        end_keeping(session, link, chooser, today)
    kept = {link.membership_id for link in current}
    for membership_id in chosen:
        if membership_id not in kept:
            link = FundKeeper(
                home_id=fund.home_id,
                fund_id=fund.id,
                membership_id=membership_id,
                started_on=today,
            )
            session.add(link)
            history.record_change(
                session,
                home_id=link.home_id,
                changed_by=chooser.id,
                entity=ChangeEntity.FUND_KEEPER,
                entity_id=link.id,
                action=ChangeAction.CREATE,
                new_values={
                    "fund_id": str(fund.id),
                    "membership_id": str(membership_id),
                    "started_on": today.isoformat(),
                },
            )
    session.commit()
    [answer] = funds_out(session, [fund], chooser)
    return answer


def payee_of(
    session: Session,
    saver: Membership,
    data: PaidToFields,
    kept: uuid.UUID | None,
    now: datetime,
) -> uuid.UUID | None:
    """Whom something is paid to, once saved (Phase 5, B99 to B101).

    Someone new is added to Contacts, not committed: saved with it or not at
    all.

    Args:
        session: The database session.
        saver: Who saves it.
        data: What was sent.
        kept: Whom it is paid to when that says nothing: the contact it has
            now, or a new one's usual contact.
        now: The current time.

    Returns:
        The contact, or None for no one.

    Raises:
        HTTPException: 404 for another home's contact; 400 for one who left,
            unless they are the one it has; 403 for someone new from a member.
    """
    if data.new_paid_to is not None:
        if saver.role not in STAFF:
            raise HTTPException(403, NEW_PAID_TO_FOR_STAFF)
        return add_payee(session, saver, data.new_paid_to, now)
    if "paid_to_contact_id" not in data.model_fields_set:
        return kept
    if data.paid_to_contact_id != kept:
        bills_service.check_paid_to(session, saver.home_id, data.paid_to_contact_id)
    return data.paid_to_contact_id


def add_payee(
    session: Session, editor: Membership, someone: NewPaidToIn, now: datetime
) -> uuid.UUID:
    """Add someone new to Contacts, as Other from today (Phase 5, B101).

    Args:
        session: The database session.
        editor: The owner or manager adding them.
        someone: Their name, and phone if known.
        now: The current time.

    Returns:
        The new contact's id; not committed.
    """
    methods = []
    if someone.phone is not None:
        methods.append(
            ContactMethodIn(kind=MethodKind.PHONE, value=someone.phone, is_primary=True)
        )
    contact = contacts_service.create_contact(
        session,
        editor,
        ContactIn(
            kind=HomeContactKind.OTHER,
            name=someone.name,
            started_on=home_today(session, editor.home_id, now),
            methods=methods,
        ),
    )
    return contact.id


class Paid(NamedTuple):
    """What one entry of an expense says of its money, by its columns."""

    member_id: uuid.UUID
    amount: Decimal
    pocket_part: Decimal
    shared_from: SharedFrom | None
    fund_id: uuid.UUID | None


# Who paid a part and from where: once in an expense (Phase 5, B158).
type PartKey = tuple[uuid.UUID, SharedFrom | None, uuid.UUID | None]


def part_key(part: Entry | Paid) -> PartKey:
    """Who paid a part and from where (Phase 5, B158).

    Args:
        part: The part, saved or about to be.

    Returns:
        Its payer and its source, the pocket's none.
    """
    return part.member_id, part.shared_from, part.fund_id


def payments_of(
    sender: Membership, data: PartsFields, alone: uuid.UUID
) -> list[tuple[uuid.UUID, SpendFields]]:
    """Who paid what of an expense sent, one for each entry it is (B157, B159).

    One person's pocket and one fund, and nobody else, are one entry, as they
    were before parts.

    Args:
        sender: Who sends it: a part with no name is theirs.
        data: The expense.
        alone: Who paid it when it names no parts.

    Returns:
        Each payer with what they paid, in the order sent.
    """
    if data.parts is None:
        return [(alone, data)]
    sent = [
        (
            part.member_id or sender.id,
            SpendFields(
                amount=part.amount, paid_from=part.paid_from, fund_id=part.fund_id
            ),
        )
        for part in data.parts
    ]
    payers = {payer_id for payer_id, _ in sent}
    funds = [paid for _, paid in sent if paid.fund_id is not None]
    if len(sent) == 2 and len(payers) == 1 and len(funds) == 1:
        [shared] = funds
        both = SpendFields(
            amount=data.total,
            paid_from=shared.paid_from,
            fund_id=shared.fund_id,
            with_pocket=True,
            shared_part=shared.amount,
        )
        return [(payers.pop(), both)]
    return sent


def lock_payers(
    session: Session, home_id: uuid.UUID, payer_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, Membership]:
    """The people who paid an expense, locked until the commit (B22, B161).

    In the order of their ids, so two saves naming the same people never wait
    for each other. Naming someone in a new row is allowed meanwhile, as another
    save does with who sent it.

    Args:
        session: The database session.
        home_id: The home the request is for.
        payer_ids: Who paid.

    Returns:
        The members by id.

    Raises:
        HTTPException: 404 for another home's member or an unknown id.
    """
    members = session.exec(
        select(Membership)
        .where(col(Membership.id).in_(payer_ids), Membership.home_id == home_id)
        .order_by(col(Membership.id))
        .with_for_update(key_share=True)
    ).all()
    if len(members) < len(set(payer_ids)):
        raise HTTPException(404, MEMBER_NOT_FOUND)
    return {member.id: member for member in members}


def check_current(payers: Collection[Membership]) -> None:
    """Refuse an expense paid by someone who left (B31).

    Args:
        payers: Who paid.

    Raises:
        HTTPException: 400 naming the first who left.
    """
    for payer in payers:
        if payer.status != MembershipStatus.ACTIVE:
            raise HTTPException(400, NOT_CURRENT_MEMBER.format(name=payer.name))


def check_may_name(
    sender: Membership, sent: Sequence[tuple[uuid.UUID, SpendFields]]
) -> None:
    """Refuse a member naming anyone else's money but their pocket (B32, B160).

    Args:
        sender: Who sends the expense.
        sent: Who paid what of it.

    Raises:
        HTTPException: 400 for a member naming what another holds of a fund.
    """
    if sender.role in STAFF:
        return
    for payer_id, paid in sent:
        if payer_id != sender.id and paid.paid_from != PaidFrom.POCKET:
            alone = len(sent) == 1
            raise HTTPException(400, POCKET_FOR_OTHERS if alone else OTHERS_POCKET_ONLY)


def pay(
    session: Session,
    payers: Mapping[uuid.UUID, Membership],
    sent: Sequence[tuple[uuid.UUID, SpendFields]],
    own: Sequence[Entry] = (),
) -> list[Paid]:
    """Where the money of an expense comes from, one for each entry it is.

    Called with its payers locked, so two spends at once take turns (B22).

    Args:
        session: The database session.
        payers: The locked payers, by id.
        sent: Who paid what of it.
        own: The entries of an expense being edited: their cash is the payers'
            to spend again (B41, B165); none for a new one.

    Returns:
        What each entry says of its money, in the order sent.

    Raises:
        HTTPException: 422 for a payer and a source listed twice; 400 and 404 as
            ``spend``, a part's refusal naming its payer.
    """
    in_parts = len(sent) > 1
    paid = []
    for payer_id, data in sent:
        payer = payers[payer_id]
        its_own = next(
            (
                entry
                for entry in own
                if part_key(entry) == (payer_id, data.paid_from, data.fund_id)
            ),
            None,
        )
        shared, fund_id, source = spend(
            session, payer.home_id, payer, data, its_own, in_parts=in_parts
        )
        paid.append(Paid(payer_id, data.total, data.total - shared, source, fund_id))
    keys = [part_key(part) for part in paid]
    for index, part in enumerate(paid):
        if part_key(part) in keys[:index]:
            raise HTTPException(422, twice_text(session, payers[part.member_id], part))
    return paid


def twice_text(session: Session, payer: Membership, part: Entry | Paid) -> str:
    """The refusal of a payer and a source listed twice (B158, B169).

    Args:
        session: The database session.
        payer: Who paid the part.
        part: The part.

    Returns:
        "Rabbi's pocket is listed twice.", or the fund's money by its name.
    """
    words = f"{payer.name}'s pocket"
    if part.fund_id is not None:
        fund = in_words(session.get_one(Fund, part.fund_id))
        given = part.shared_from == SharedFrom.GIVEN
        money = "money given from" if given else "cash of"
        words = f"{payer.name}'s {money} {fund}"
    return PART_TWICE.format(part=words)


def save_payments(
    session: Session, first_id: uuid.UUID, paid: Sequence[Paid], **whole: Any
) -> Entry:
    """Save a new expense: an entry for each who paid (B159; not committed).

    Args:
        session: The database session.
        first_id: The id sent, the first one's.
        paid: What each entry says of its money.
        **whole: The columns that are the whole expense's.

    Returns:
        The first entry, which keeps the items.
    """
    split_id = first_id if len(paid) > 1 else None
    # Later ids sort later, so the parts stay in the order they were sent.
    ids = [first_id, *(uuid.uuid7() for _ in paid[1:])]
    entries = [
        Entry(id=entry_id, split_id=split_id, **part._asdict(), **whole)
        for entry_id, part in zip(ids, paid, strict=True)
    ]
    session.add_all(entries)
    return entries[0]


def same_payments(
    session: Session, saved: Entry, sent: Sequence[tuple[uuid.UUID, SpendFields]]
) -> bool:
    """Whether an expense sent again was paid as the one saved (NFR-08, B159).

    Args:
        session: The database session.
        saved: The entry with the id sent.
        sent: Who paid what of the one sent again.

    Returns:
        True when the same people paid the same amounts, of parts from the same
        place too.
    """
    rows = parts_of(session, saved)
    if [(row.member_id, row.amount) for row in rows] != [
        (payer_id, paid.total) for payer_id, paid in sent
    ]:
        return False
    return len(sent) == 1 or [part_key(row) for row in rows] == [
        (
            payer_id,
            None if paid.paid_from == PaidFrom.POCKET else paid.paid_from,
            paid.fund_id,
        )
        for payer_id, paid in sent
    ]


def parts_of(session: Session, entry: Entry) -> Sequence[Entry]:
    """The entries an expense is, as they count now (Phase 5, B159, B169).

    Args:
        session: The database session.
        entry: Any of them.

    Returns:
        Itself for one payer's; else the version that counts of each part, the
        first part first.
    """
    if entry.split_id is None:
        return [entry]
    parts = parts_by_split(session, [entry.split_id])[entry.split_id]
    return [part for part, _ in parts]


def parts_by_split(
    session: Session,
    split_ids: Collection[uuid.UUID],
    filters: ExpenseFilters = NO_FILTERS,
) -> dict[uuid.UUID, list[tuple[Entry, bool]]]:
    """The parts of many expenses, read together (Phase 5, B171).

    Args:
        session: The database session.
        split_ids: The expenses, by their first part.
        filters: What Expenses is filtered by.

    Returns:
        The version that counts of each one's parts, the first part first, then
        as they were sent, each with whether the filters keep it (B168).
    """
    parts: dict[uuid.UUID, list[tuple[Entry, bool]]] = defaultdict(list)
    if not split_ids:
        return parts
    rows = session.exec(
        select(Entry, func.coalesce(and_(true(), *kept_by(filters)), false())).where(
            col(Entry.split_id).in_(split_ids)
        )
    ).all()
    for part, kept in sorted(
        rows,
        key=lambda row: (
            first_version(row[0]) != row[0].split_id,
            first_version(row[0]),
        ),
    ):
        if part.split_id is not None and is_current(part):
            parts[part.split_id].append((part, kept))
    return parts


def lock_expense(
    session: Session, home_id: uuid.UUID, entry_id: uuid.UUID
) -> tuple[Entry, Sequence[Entry]]:
    """An entry with every part of its expense, locked until the commit (B164).

    The first part's row is locked before the others, whichever is asked for, so
    two changes of one expense take turns on it.

    Args:
        session: The database session.
        home_id: The home the request is for.
        entry_id: The entry.

    Returns:
        The entry; and the entries it is changed with, the first part first:
        itself alone for one payer's, for a version that doesn't count and for
        every other kind.

    Raises:
        HTTPException: 404 for another home's entry or an unknown id, or a part
            taken away.
    """
    split_id = session.exec(
        select(Entry.split_id).where(Entry.id == entry_id, Entry.home_id == home_id)
    ).first()
    first = get_entry(session, home_id, split_id or entry_id, lock=True)
    if first.split_id is None:
        if first.id != entry_id:
            raise HTTPException(404, ENTRY_NOT_FOUND)
        return first, [first]
    session.exec(
        select(Entry)
        .where(Entry.split_id == first.split_id)
        .order_by(col(Entry.id))
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    entry = get_entry(session, home_id, entry_id)
    return entry, parts_of(session, entry) if is_current(entry) else [entry]


def record_groceries(
    session: Session, recorder: Membership, data: GroceryIn, now: datetime
) -> tuple[SavedEntryOut, bool]:
    """Record groceries someone bought (B1, B2; Phase 5 B31, B32).

    A member's entry waits for the owner or a manager; a member records
    another member's from that member's pocket only. The owner's and a
    manager's, for themselves or anyone, are saved confirmed (FR-75). The
    same save sent again answers the saved entry (B9).

    Args:
        session: The database session.
        recorder: Who records them.
        data: The groceries; ``member_id`` names the buyer, none for me, or
            ``parts`` everyone who paid (B159).
        now: The current time.

    Returns:
        The saved entry, and True when it was saved now, False for a retry.

    Raises:
        HTTPException: 400 for a member who left, a member's groceries for
            someone else not from their pocket, a day after today or before
            the first month, a receipt not uploaded, for something else or
            already used, or a contact who left; 404 for another home's
            member, receipt or contact; 409 for an id saved with other
            details.
    """
    # Two sends of one save wait for each other on the buyers' rows, so the
    # second finds the first's entry (NFR-08).
    sent = payments_of(recorder, data, data.member_id or recorder.id)
    payers = lock_payers(session, recorder.home_id, [payer_id for payer_id, _ in sent])
    check_current(payers.values())
    saved = session.get(Entry, data.id)
    if saved is not None:
        if (
            not same_entry(
                saved,
                home_id=recorder.home_id,
                kind=EntryKind.GROCERY,
                occurred_on=data.occurred_on,
                note=data.items,
                receipt_id=data.receipt_id,
            )
            or not same_payments(session, saved, sent)
            or lines_of(session, saved.id) != sent_lines(data)
        ):
            raise HTTPException(409, ID_USED)
        out = entry_out(session, saved, recorder)
        return expense_out(session, saved, out, recorder), False
    check_may_name(recorder, sent)
    check_entry_date(session, recorder.home_id, data.occurred_on, now, "Groceries")
    ready_attachment(
        session, recorder.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
    )
    if is_receipt(session, data.receipt_id):
        raise HTTPException(400, RECEIPT_USED)
    paid = pay(session, payers, sent)
    entry = save_payments(
        session,
        data.id,
        paid,
        home_id=recorder.home_id,
        kind=EntryKind.GROCERY,
        occurred_on=data.occurred_on,
        note=data.items,
        receipt_id=data.receipt_id,
        status=EntryStatus.CONFIRMED if recorder.role in STAFF else EntryStatus.WAITING,
        created_by=recorder.id,
        paid_to_contact_id=payee_of(session, recorder, data, None, now),
    )
    replace_items(session, entry.id, sent_lines(data))
    session.commit()
    out = entry_out(session, entry, recorder)
    return expense_out(session, entry, out, recorder), True


def edit_groceries(
    session: Session,
    editor: Membership,
    entry_id: uuid.UUID,
    data: GroceryEditIn,
    now: datetime,
) -> SavedEntryOut:
    """Edit waiting groceries: they still wait (B41, FR-103).

    The buyer never changes. The row is changed in place and its items
    replaced; the history keeps the old and new values of what changed.

    Args:
        session: The database session.
        editor: Their sender, the owner or a manager.
        entry_id: The entry.
        data: The groceries as they are now, and why.
        now: The current time.

    Returns:
        The entry, with its history.

    Raises:
        HTTPException: 404 for another home's entry; 403 for a member
            editing another's; 409 for anything but waiting groceries; 400
            as when they were saved: the buyer left, the date, the receipt,
            not enough money.
    """
    _, parts = lock_expense(session, editor.home_id, entry_id)
    entry = parts[0]
    if entry.kind != EntryKind.GROCERY:
        raise HTTPException(409, GROCERIES_ONLY.format(what="edited"))
    again = check_editable(entry, editor, data.receipt_id)
    # The cap is checked again under the buyers' locks, as when saved (B22).
    sent = payments_of(editor, data, entry.member_id)
    payers = lock_payers(session, editor.home_id, [payer_id for payer_id, _ in sent])
    check_current(payers.values())
    for part in parts:
        check_paid_by_open_fund(session, part)
    # As when saved: a member's for someone else, from their pocket (B32).
    check_may_name(editor, sent)
    check_entry_date(session, editor.home_id, data.occurred_on, now, "Groceries")
    if data.receipt_id != entry.receipt_id:
        ready_attachment(
            session, editor.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
        )
        if is_receipt(session, data.receipt_id):
            raise HTTPException(400, RECEIPT_USED)
    # A rejected one never counted: no cash of its own to give back.
    paid = pay(session, payers, sent, own=() if again else parts)
    return save_edit(
        session,
        editor,
        parts,
        data,
        paid,
        now,
        occurred_on=data.occurred_on,
        note=data.items,
        receipt_id=data.receipt_id,
        paid_to_contact_id=payee_of(
            session, editor, data, entry.paid_to_contact_id, now
        ),
    )


def save_edit(
    session: Session,
    editor: Membership,
    parts: Sequence[Entry],
    data: GroceryEditIn | BillPaymentEditIn,
    paid: Sequence[Paid],
    now: datetime,
    **whole: Any,
) -> SavedEntryOut:
    """Save the edit of a whole expense, with its history (B41, B28, B165).

    Each part is changed in place, found by who paid and from where. The first
    one always stays, as it keeps the receipt and the items; one taken away
    leaves the table, and the history keeps who paid it. The history is the
    first part's, once for them all.

    Args:
        session: The database session.
        editor: Who edits it.
        parts: Its entries as they are, locked, the first part first.
        data: The expense as it is now, and why.
        paid: What each of its entries says of its money now.
        now: The current time.
        **whole: The columns that are the whole expense's.

    Returns:
        The first part, with its history.
    """
    first = parts[0]
    in_parts = len(parts) > 1 or len(paid) > 1
    old_funds = [part.fund_id for part in parts]
    old = expense_values(session, parts, lines_of(session, first.id), in_parts)
    if first.status == EntryStatus.REJECTED:
        for part in parts:
            reopen(part)
    by_key = {part_key(part): part for part in parts}
    rows = [by_key.pop(part_key(part), None) for part in paid]
    if all(row is not first for row in rows):
        # Its payer was taken away: it becomes the first one with no row.
        place = rows.index(None) if None in rows else 0
        displaced, rows[place] = rows[place], first
        by_key = {key: part for key, part in by_key.items() if part is not first}
        if displaced is not None:
            by_key[part_key(displaced)] = displaced
    for gone in by_key.values():
        session.delete(gone)
    split_id = first.id if len(paid) > 1 else None
    shared = {
        "home_id": first.home_id,
        "kind": first.kind,
        "status": first.status,
        "created_by": first.created_by,
        "bill_id": first.bill_id,
        "bill_category_id": first.bill_category_id,
        "split_id": split_id,
        **whole,
    }
    now_paid = []
    for part, row in zip(paid, rows, strict=True):
        saved = row or Entry(id=uuid.uuid7(), **shared, **part._asdict())
        for column, value in (shared | part._asdict()).items():
            setattr(saved, column, value)
        session.add(saved)
        now_paid.append(saved)
    now_paid.sort(key=lambda part: (part is not first, part.id))
    lines = sent_lines(data)
    new = expense_values(session, now_paid, lines, in_parts)
    changed = [field for field in new if new[field] != old[field]]
    if changed:
        replace_items(session, first.id, lines)
        # Its items aren't on its row: a new version for them too (B77).
        for part in now_paid:
            part.updated_at = now
        history.record_change(
            session,
            home_id=first.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.ENTRY,
            entity_id=first.id,
            action=ChangeAction.UPDATE,
            old_values={field: old[field] for field in changed},
            new_values={field: new[field] for field in changed},
            reason=data.reason,
        )
    session.commit()
    out = entry_page(session, first, editor)
    return saved_out(session, first, out, editor, old_funds)


def expense_values(
    session: Session, parts: Sequence[Entry], lines: list[LineOut], in_parts: bool
) -> dict[str, Any]:
    """What an edit of a whole expense can change, as its history keeps it.

    Args:
        session: The database session.
        parts: Its entries, the first part first.
        lines: Its priced items.
        in_parts: Several people paid it before the edit or after: who paid what
            is in place of one payer's Paid from (Phase 5, B165).

    Returns:
        Each field, by its ``EntryField`` name, as an edit of its kind keeps it.
    """
    values = version_values(session, parts[0], lines)
    if not in_parts:
        return values
    del values[EntryField.PAID_FROM], values[EntryField.SHARED_PART]
    total = sum((part.amount for part in parts), Decimal(0))
    return values | {
        EntryField.AMOUNT: f"{total:.2f}",
        EntryField.PARTS: [
            {
                "member_id": str(part.member_id),
                "paid_from": source,
                "fund_id": fund_id and str(fund_id),
                "amount": f"{amount:.2f}",
            }
            for part in parts
            for source, fund_id, amount in (
                (part.shared_from, part.fund_id, part.amount - part.pocket_part),
                (PaidFrom.POCKET, None, part.pocket_part),
            )
            if amount
        ],
    }


def edit_fund_in(
    session: Session,
    editor: Membership,
    entry_id: uuid.UUID,
    data: FundInEditIn,
    now: datetime,
) -> SavedEntryOut:
    """Edit waiting money put in: it still waits (B8, FR-103).

    Whose money it is and its fund never change. The row is changed in
    place; the history keeps the old and new values of what changed.

    Args:
        session: The database session.
        editor: Its sender, the owner or a manager.
        entry_id: The entry.
        data: The money as it is now, and why.
        now: The current time.

    Returns:
        The entry, with its history.

    Raises:
        HTTPException: 404 for another home's entry or holder; 403 for a
            member editing another's; 409 for anything but waiting money put
            in; 400 as when it was saved: its fund's rules, a holder who
            doesn't hold the fund, the date, the receipt.
    """
    entry = get_entry(session, editor.home_id, entry_id, lock=True)
    if entry.kind != EntryKind.FUND_IN:
        raise HTTPException(409, NOT_A_PAYMENT)
    again = check_editable(entry, editor, data.receipt_id)
    # As when it was saved: its fund's rules, a holder, the date, the receipt.
    fund = session.get_one(Fund, entry.fund_id)
    check_open(session, fund)
    check_payment(fund, data.paid_for, data.method)
    holder = get_member(session, editor.home_id, data.holder_id)
    check_holds(session, holder, fund)
    check_entry_date(session, editor.home_id, data.occurred_on, now, "Money put in")
    if data.receipt_id != entry.receipt_id:
        ready_attachment(
            session, editor.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
        )
        if is_receipt(session, data.receipt_id):
            raise HTTPException(400, RECEIPT_USED)
    old = payment_values(session, entry)
    if again:
        reopen(entry)
    entry.occurred_on, entry.amount = data.occurred_on, data.amount
    entry.pocket_part = data.amount
    entry.paid_for, entry.note = data.paid_for, data.note
    entry.method = data.method
    entry.transaction_ref = data.transaction_ref
    entry.holder_id, entry.receipt_id = holder.id, data.receipt_id
    new = payment_values(session, entry)
    changed = [field for field in new if new[field] != old[field]]
    if changed:
        # Changed by someone else, the member confirms the new values (B68).
        if editor.id != entry.member_id:
            entry.member_confirmed_at = None
        session.add(entry)
        history.record_change(
            session,
            home_id=entry.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.ENTRY,
            entity_id=entry.id,
            action=ChangeAction.UPDATE,
            old_values={field: old[field] for field in changed},
            new_values={field: new[field] for field in changed},
            reason=data.reason,
        )
    session.commit()
    out = entry_page(session, entry, editor)
    return saved_out(session, entry, out, editor)


def payment_values(session: Session, entry: Entry) -> dict[str, Any]:
    """What an edit of money put in can change, as its history keeps it (B8).

    Args:
        session: The database session.
        entry: The money put in.

    Returns:
        Each field an edit can change, by its ``EntryField`` name, as JSON;
        who got it by name, as the history shows it.
    """
    holder = session.get_one(Membership, entry.holder_id)
    return {
        # A rejected entry sent again changes it (B28).
        "status": entry.status,
        EntryField.OCCURRED_ON: entry.occurred_on.isoformat(),
        EntryField.AMOUNT: f"{entry.amount:.2f}",
        EntryField.PAID_FOR: entry.paid_for,
        EntryField.NOTE: entry.note,
        EntryField.METHOD: entry.method,
        EntryField.TRANSACTION_REF: entry.transaction_ref,
        EntryField.HOLDER: holder.name,
        EntryField.RECEIPT: str(entry.receipt_id),
    }


def edit_values(session: Session, entry: Entry, lines: list[LineOut]) -> dict[str, Any]:
    """What an edit of groceries can change, as their history keeps it (B41).

    Args:
        session: The database session.
        entry: The groceries.
        lines: Their priced items.

    Returns:
        Each field an edit can change, by its ``EntryField`` name, as JSON;
        money to the paisa, so ৳500 and ৳500.00 are no change.
    """
    return {
        # A rejected entry sent again changes it (B28).
        "status": entry.status,
        EntryField.OCCURRED_ON: entry.occurred_on.isoformat(),
        EntryField.AMOUNT: f"{entry.amount:.2f}",
        EntryField.ITEMS: entry.note,
        EntryField.LINES: line_values(lines),
        EntryField.PAID_TO: payee_name(session, entry.paid_to_contact_id),
        EntryField.RECEIPT: str(entry.receipt_id),
        EntryField.PAID_FROM: paid_from_of(entry),
        EntryField.SHARED_PART: f"{entry.amount - entry.pocket_part:.2f}",
    }


def payee_name(session: Session, contact_id: uuid.UUID | None) -> str | None:
    """Whom something is paid to, as the history shows it.

    Args:
        session: The database session.
        contact_id: The contact, if any.

    Returns:
        Their name, or None for no one.
    """
    return session.get_one(Contact, contact_id).name if contact_id else None


def line_values(lines: list[LineOut]) -> list[dict[str, str]]:
    """Priced items as the history keeps them (B41).

    Args:
        lines: The items, in order.

    Returns:
        Each one's name and price, to the paisa.
    """
    return [{"name": line.name, "price": f"{line.price:.2f}"} for line in lines]


def paid_from_of(entry: Entry) -> dict[str, Any]:
    """An expense's Paid from, as its history keeps it (B41; Phase 5, B152).

    The fund by its id: a renamed one shows its name of now.

    Args:
        entry: The groceries or the bill paid.

    Returns:
        ``PaidFromOut``'s fields, the fund by its id.
    """
    return {
        "paid_from": entry.shared_from or PaidFrom.POCKET,
        "fund_id": entry.fund_id and str(entry.fund_id),
        "with_pocket": entry.shared_from is not None and entry.pocket_part > 0,
    }


def paid_from_out(
    session: Session, entry: Entry, kept: str | dict[str, Any]
) -> PaidFromOut:
    """A Paid from kept in an expense's history, with its fund's name (B152).

    Until any fund could pay any expense it was kept in words: "pocket",
    "grocery_fund", "home_fund" or "given", with "+pocket" for a part of it.
    "given" was the home fund's money for a bill, the grocery fund's otherwise.

    Args:
        session: The database session.
        entry: The groceries or the bill paid.
        kept: What the history kept.

    Returns:
        The same, for the entry's page.
    """
    if isinstance(kept, dict):
        fund_id = kept["fund_id"]
        fund = session.get_one(Fund, uuid.UUID(fund_id)) if fund_id else None
        source, with_pocket = kept["paid_from"], kept["with_pocket"]
    else:
        words, _, pocket = kept.partition("+")
        with_pocket = bool(pocket)
        if words == "pocket":
            source, fund = PaidFrom.POCKET, None
        else:
            is_given = words == "given"
            source = PaidFrom.GIVEN if is_given else PaidFrom.HELD
            of_home = entry.kind == EntryKind.BILL if is_given else words == "home_fund"
            kind = FundKind.HOME if of_home else FundKind.GROCERY
            fund = fund_by_kind(session, entry.home_id, kind)
    return PaidFromOut(
        paid_from=source, fund=fund and fund_ref(fund), with_pocket=with_pocket
    )


def parts_out(session: Session, kept: list[dict[str, Any]]) -> list[PartPaidOut]:
    """Who paid what, kept in an expense's history, with the names of now (B165).

    Args:
        session: The database session.
        kept: What the history kept, as ``expense_values`` has it.

    Returns:
        The same, for the entry's page.
    """
    return [
        PartPaidOut(
            member=session.get_one(Membership, uuid.UUID(part["member_id"])).name,
            paid_from=part["paid_from"],
            fund=part["fund_id"]
            and fund_ref(session.get_one(Fund, uuid.UUID(part["fund_id"]))),
            amount=part["amount"],
        )
        for part in kept
    ]


def sent_lines(data: SpendFields) -> list[LineOut]:
    """The priced items a save sends, as an entry's answer has them (B38).

    Args:
        data: Groceries or a bill paid, new, edited or corrected.

    Returns:
        Its items in order, none for an amount written out.
    """
    return [LineOut(name=line.name, price=line.price) for line in data.lines or []]


def replace_items(session: Session, entry_id: uuid.UUID, lines: list[LineOut]) -> None:
    """Make ``lines`` an entry's priced items, in place of any it has (B41).

    Args:
        session: The database session.
        entry_id: The groceries or the bill paid.
        lines: Their items now, in order.
    """
    for item in session.exec(select(EntryItem).where(EntryItem.entry_id == entry_id)):
        session.delete(item)
    session.flush()
    for position, line in enumerate(lines):
        session.add(
            EntryItem(
                entry_id=entry_id, position=position, name=line.name, price=line.price
            )
        )


def spend(
    session: Session,
    home_id: uuid.UUID,
    payer: Membership,
    data: SpendFields,
    own: Entry | None,
    *,
    in_parts: bool = False,
) -> tuple[Decimal, uuid.UUID | None, SharedFrom | None]:
    """What of an expense the payer's fund cash pays, and from where (B19 to B33).

    Any expense, from any fund they hold cash of or were given money from
    (Phase 5, B144, B145). Called with the payer's row locked, so two spends
    at once take turns (B22).

    Args:
        session: The database session.
        home_id: The home.
        payer: Who paid.
        data: The expense, with Paid from.
        own: The expense being edited, whose cash the payer has back for it
            (B41); none for a new one.
        in_parts: Several people paid, so a refusal says who has too little
            (B161).

    Returns:
        The shared part, its fund and which cash paid it; 0 and none for one
        all from the pocket, a ৳0 shared part included (B21).

    Raises:
        HTTPException: 404 for another home's fund; 400 for a closed one, a
            payer who doesn't hold it, or more than the payer has.
    """
    # The pocket is no fund's.
    if data.fund_id is None:
        return Decimal(0), None, None
    fund = get_fund(session, home_id, data.fund_id)
    check_open(session, fund)
    source = SharedFrom(data.paid_from)
    cash = cash_for(session, fund.id, payer.id, source, own)
    # Whoever stopped keeping it may still have cash of it in this expense.
    if source == SharedFrom.HELD and not cash:
        check_holds(session, payer, fund)
    if in_parts and data.total > cash:
        short = HOLDS_ONLY if source == SharedFrom.HELD else GIVEN_ONLY
        words = {"name": payer.name, "fund": in_words(fund)}
        raise HTTPException(400, short.format(amount=taka_text(cash), **words))
    shared = shared_part(cash, data)
    if not shared:
        return Decimal(0), None, None
    return shared, fund.id, source


def cash_for(
    session: Session,
    fund_id: uuid.UUID,
    buyer_id: uuid.UUID,
    source: SharedFrom,
    own: Entry | None,
) -> Decimal:
    """What a buyer can spend of a fund's cash they hold or money given (B41).

    Args:
        session: The database session.
        fund_id: The fund.
        buyer_id: The buyer.
        source: The cash they hold, or the money given to them.
        own: Groceries being edited: the part they paid from this cash
            counts as not spent; none for new ones.

    Returns:
        The cash they can spend.
    """
    cash = (
        given_cash(session, fund_id, buyer_id)
        if source == SharedFrom.GIVEN
        else held_cash(session, fund_id, buyer_id)
    )
    if own is not None and own.fund_id == fund_id and own.shared_from == source:
        cash += own.amount - own.pocket_part
    return cash


def shared_part(cash: Decimal, data: SpendFields) -> Decimal:
    """How much of groceries the buyer's fund cash or money given pays (B20, B21, B27).

    From it alone, all of it; with the pocket, the part asked for, or all
    the buyer has, up to the total. Called with the buyer's row locked, so
    two spends at once take turns (B22).

    Args:
        cash: What the buyer holds of the fund, or has left of money given.
        data: The groceries.

    Returns:
        The shared part, 0 for none.

    Raises:
        HTTPException: 400 for more than the buyer has.
    """
    shared = data.total
    if data.with_pocket:
        shared = min(cash, data.total) if data.shared_part is None else data.shared_part
    if shared > cash:
        raise HTTPException(400, NOT_ENOUGH_MONEY)
    return shared


def check_entry_date(
    session: Session, home_id: uuid.UUID, day: date, now: datetime, what: str
) -> None:
    """Refuse a day an entry can't be dated: after today, before the first month.

    Args:
        session: The database session.
        home_id: The home.
        day: The entry's day.
        now: The current time.
        what: What is dated, for the message: "Groceries", "Money put in",
            "Money given", "A hand-back".

    Raises:
        HTTPException: 400 for either.
    """
    home = session.get_one(Home, home_id)
    if day > home_today(session, home_id, now):
        raise HTTPException(400, AFTER_TODAY.format(what=what))
    if day < home.first_month:
        first = month_text(home.first_month)
        raise HTTPException(400, BEFORE_FIRST_MONTH.format(what=what, first=first))


def check_payment(
    fund: Fund, paid_for: PaidFor | None, method: PaymentMethod | None
) -> None:
    """Refuse a payment in that says the wrong things for its fund (B3, B132).

    Money paid into the home fund says what it is for and how it was paid;
    into a new fund only how, as its name says what for. Money put into the
    grocery fund has no purpose.

    Args:
        fund: The fund the money goes into.
        paid_for: What it is for, if said.
        method: How it was paid, if said.

    Raises:
        HTTPException: 400 when a purpose or method is missing or out of place.
    """
    if fund.kind == FundKind.HOME and paid_for is None:
        raise HTTPException(400, PURPOSE_NEEDED)
    if fund.kind != FundKind.GROCERY and method is None:
        raise HTTPException(400, METHOD_NEEDED.format(fund=in_words(fund)))
    if fund.kind == FundKind.GROCERY and paid_for is not None:
        raise HTTPException(400, NO_PURPOSE)
    if fund.kind == FundKind.CUSTOM and paid_for is not None:
        raise HTTPException(400, NAME_SAYS_PURPOSE.format(name=fund.name))


def record_fund_in(
    session: Session, recorder: Membership, data: FundInIn, now: datetime
) -> tuple[SavedEntryOut, bool]:
    """Record money a member put into a fund, received by a holder (B16, B17).

    It waits for the holder named, and counts in their cash only once they
    confirm it. A new fund is saved with it (Phase 5, B127).

    Args:
        session: The database session.
        recorder: Who records it.
        data: The money; ``member_id`` names who gave it and ``holder_id``
            who got it, none for me.
        now: The current time.

    Returns:
        The saved entry, and True when it was saved now, False for a retry.
    """
    fund = fund_to_fill(session, recorder.home_id, data.fund_id, data.new_fund)
    check_payment(fund, data.paid_for, data.method)
    # Two sends of one save wait for each other on the giver's row (NFR-08).
    giver = get_member(
        session, recorder.home_id, data.member_id or recorder.id, lock=True
    )
    if giver.status != MembershipStatus.ACTIVE:
        raise HTTPException(400, NOT_CURRENT_MEMBER.format(name=giver.name))
    holder = get_member(session, recorder.home_id, data.holder_id or recorder.id)
    saved = session.get(Entry, data.id)
    if saved is not None:
        same = same_entry(
            saved,
            home_id=recorder.home_id,
            kind=EntryKind.FUND_IN,
            member_id=giver.id,
            holder_id=holder.id,
            occurred_on=data.occurred_on,
            amount=data.amount,
            receipt_id=data.receipt_id,
            paid_for=data.paid_for,
            note=data.note,
            method=data.method,
            transaction_ref=data.transaction_ref,
        )
        if not (
            same and same_fund(session, saved.fund_id, data.fund_id, data.new_fund)
        ):
            raise HTTPException(409, ID_USED)
        out = entry_out(session, saved, recorder)
        return saved_out(session, saved, out, recorder), False
    if data.new_fund is None:
        check_open(session, fund)
    check_holds(session, holder, fund)
    check_entry_date(session, recorder.home_id, data.occurred_on, now, "Money put in")
    ready_attachment(
        session, recorder.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
    )
    if is_receipt(session, data.receipt_id):
        raise HTTPException(400, RECEIPT_USED)
    if data.new_fund is not None:
        # Last of all, so a refused payment saves no new fund (B127).
        save_new_fund(session, recorder, fund)
    entry = Entry(
        id=data.id,
        home_id=recorder.home_id,
        kind=EntryKind.FUND_IN,
        occurred_on=data.occurred_on,
        amount=data.amount,
        pocket_part=data.amount,
        fund_id=fund.id,
        member_id=giver.id,
        holder_id=holder.id,
        receipt_id=data.receipt_id,
        paid_for=data.paid_for,
        note=data.note,
        method=data.method,
        transaction_ref=data.transaction_ref,
        # The holder who got it confirms it; recording it themselves is that.
        status=EntryStatus.CONFIRMED
        if holder.id == recorder.id
        else EntryStatus.WAITING,
        created_by=recorder.id,
    )
    session.add(entry)
    session.commit()
    out = entry_out(session, entry, recorder)
    return saved_out(session, entry, out, recorder), True


def holds_fund(session: Session, member: Membership, fund: Fund) -> bool:
    """Whether a member may hold a fund's cash (FR-65).

    The owner and the managers always do; a member does while keeping it.

    Args:
        session: The database session.
        member: The member.
        fund: The fund.

    Returns:
        True for a current member who is staff or one of its current keepers.
    """
    if member.status != MembershipStatus.ACTIVE:
        return False
    if member.role in STAFF:
        return True
    link = session.exec(
        select(FundKeeper).where(
            FundKeeper.fund_id == fund.id,
            FundKeeper.membership_id == member.id,
            col(FundKeeper.ended_on).is_(None),
        )
    ).first()
    return link is not None


def check_holds(session: Session, member: Membership, fund: Fund) -> None:
    """Refuse someone who may not hold a fund's cash (B13; Phase 5, B145).

    Args:
        session: The database session.
        member: Who gets it, or pays from it.
        fund: The fund.

    Raises:
        HTTPException: 400 for someone who doesn't hold it.
    """
    if not holds_fund(session, member, fund):
        raise HTTPException(
            400, NOT_A_HOLDER.format(name=member.name, fund=in_words(fund))
        )


def holds_any_fund(session: Session, member: Membership) -> bool:
    """Whether a member may hold a fund's cash, and so pay bills (B16, B153).

    Args:
        session: The database session.
        member: The member.

    Returns:
        True for the owner, a manager or a current keeper of any fund.
    """
    if member.role in STAFF:
        return True
    # A closed fund has no keepers left.
    link = session.exec(
        select(FundKeeper.id).where(
            FundKeeper.membership_id == member.id, col(FundKeeper.ended_on).is_(None)
        )
    ).first()
    return link is not None


def held_cash(session: Session, fund_id: uuid.UUID, member_id: uuid.UUID) -> Decimal:
    """The cash of a fund a member holds now and can spend (BR-23).

    Args:
        session: The database session.
        fund_id: The fund.
        member_id: The holder.

    Returns:
        The cash, 0 with none.
    """
    held, _ = cash_of(session, [fund_id], member_id)
    return held[fund_id, member_id]


def cash_of(
    session: Session,
    fund_ids: Sequence[uuid.UUID],
    member_id: uuid.UUID | None = None,
) -> tuple[Cash, Cash]:
    """The cash of funds each member holds, and the money given to them left.

    Summed from the entries (BR-23, B27), in one query (Phase 5, B119).

    Money put in, given or handed over is the receiver's once confirmed. What
    is spent, given, refunded or handed over leaves its sender while it waits
    too, so a waiting one can't be spent twice, and a rejected or withdrawn
    one gives it back. A confirmed return's shared part is back in the cash
    that paid it (Phase 5, B37).

    Args:
        session: The database session.
        fund_ids: The funds.
        member_id: Only this member, or everyone.

    Returns:
        The cash held and the money given left to spend, each by fund and
        member, 0 with none.
    """
    confirmed = col(Entry.status) == EntryStatus.CONFIRMED
    in_funds = col(Entry.fund_id).in_(fund_ids)
    spent = col(Entry.amount) - col(Entry.pocket_part)
    held_source = literal(SharedFrom.HELD, Text).label("source")
    given_source = literal(SharedFrom.GIVEN, Text).label("source")
    # A move between the funds lands in its other fund.
    lands_in = func.coalesce(Entry.to_fund_id, Entry.fund_id)
    moved = union_all(
        select(
            lands_in.label("fund_id"),
            col(Entry.holder_id).label("member_id"),
            held_source,
            col(Entry.amount).label("amount"),
        ).where(
            lands_in.in_(fund_ids),
            col(Entry.kind).in_([EntryKind.FUND_IN, EntryKind.HANDOVER]),
            confirmed,
        ),
        select(
            col(Entry.fund_id), col(Entry.holder_id), held_source, -col(Entry.amount)
        ).where(in_funds, col(Entry.kind).in_(FROM_HOLDER), COUNTED),
        select(
            col(Entry.fund_id), col(Entry.member_id), given_source, col(Entry.amount)
        ).where(in_funds, Entry.kind == EntryKind.GIVE, confirmed),
        select(
            col(Entry.fund_id), col(Entry.member_id), col(Entry.shared_from), -spent
        ).where(
            in_funds, col(Entry.kind).in_([*EXPENSES, EntryKind.HANDOVER]), COUNTED
        ),
        select(
            col(Entry.fund_id), col(Entry.member_id), col(Entry.shared_from), spent
        ).where(in_funds, Entry.kind == EntryKind.RETURN, confirmed),
    ).subquery()
    each = (moved.c.fund_id, moved.c.member_id, moved.c.source)
    query = select(*each, func.sum(moved.c.amount)).group_by(*each)
    if member_id is not None:
        query = query.where(moved.c.member_id == member_id)
    held, given = no_cash(), no_cash()
    for fund_id, holder_id, source, amount in session.exec(query):
        cash = held if source == SharedFrom.HELD else given
        cash[fund_id, holder_id] = amount
    return held, given


def no_cash() -> Cash:
    """Cash by fund and member, to add up: ৳0 for everyone.

    Returns:
        The empty sums.
    """
    return defaultdict(lambda: Decimal("0.00"))


def record_give(
    session: Session, giver: Membership, data: GiveIn, now: datetime
) -> tuple[SavedEntryOut, bool]:
    """Give a member money from the cash the giver holds (B25, B65; Phase 5 B143).

    Any fund's, for groceries, a bill or something else in the giver's own
    words; naming nothing is for groceries. What it is for is a note: the
    member may spend it on any expense (Phase 5, B144). Until the member
    confirms it, it stays in the giver's cash, locked. Free to spend in the
    home fund is every holder's cash until Phase 7, so the
    giver's own cash is the lower cap. Who may save a new bill to our bills
    with it (B69) is checked in the router.

    Args:
        session: The database session.
        giver: The holder giving it.
        data: The money, its fund, the member and what it is for.
        now: The current time.

    Returns:
        The saved entry, and True when it was saved now, False for a retry.

    Raises:
        HTTPException: 409 for an id saved with other details, or a new bill
            named like one of ours; 404 for another home's fund, member or
            bill; 403 for someone who doesn't hold the fund; 400 for a closed
            fund, a bill with nothing to pay, yourself, a member who left,
            the date or more than the giver holds.
    """
    fund = get_fund(session, giver.home_id, data.fund_id)
    # Two gives at once, or two sends of one, wait for each other on the
    # giver's row (NFR-08).
    get_member(session, giver.home_id, giver.id, lock=True)
    shopper = get_member(session, giver.home_id, data.member_id)
    saved = session.get(Entry, data.id)
    if saved is not None:
        if not same_entry(
            saved,
            home_id=giver.home_id,
            kind=EntryKind.GIVE,
            fund_id=fund.id,
            member_id=shopper.id,
            holder_id=giver.id,
            occurred_on=data.occurred_on,
            amount=data.amount,
            bill_id=data.bill_id,
            note=data.words,
        ):
            raise HTTPException(409, ID_USED)
        out = entry_out(session, saved, giver)
        return saved_out(session, saved, out, giver), False
    check_open(session, fund)
    if not holds_fund(session, giver, fund):
        raise HTTPException(403, NOT_A_GIVER.format(fund=in_words(fund)))
    if data.bill_id is not None:
        check_given_for(session, giver.home_id, data.bill_id)
    if shopper.id == giver.id:
        raise HTTPException(400, GIVE_TO_YOURSELF)
    if shopper.status != MembershipStatus.ACTIVE:
        raise HTTPException(400, NOT_CURRENT_MEMBER.format(name=shopper.name))
    check_entry_date(session, giver.home_id, data.occurred_on, now, "Money given")
    if data.amount > held_cash(session, fund.id, giver.id):
        raise HTTPException(400, GIVE_MORE_THAN_HELD)
    if data.new_bill is not None:
        # Last of all, so a refused give saves no new bill (B69).
        bills_service.save_new_bill(session, giver, data.new_bill)
    entry = Entry(
        id=data.id,
        home_id=giver.home_id,
        kind=EntryKind.GIVE,
        occurred_on=data.occurred_on,
        amount=data.amount,
        pocket_part=Decimal(0),
        # The giver's held cash pays it.
        shared_from=SharedFrom.HELD,
        fund_id=fund.id,
        member_id=shopper.id,
        holder_id=giver.id,
        status=EntryStatus.WAITING,
        created_by=giver.id,
        bill_id=data.bill_id,
        note=data.words,
    )
    session.add(entry)
    session.commit()
    out = entry_out(session, entry, giver)
    return saved_out(session, entry, out, giver), True


def check_given_for(session: Session, home_id: uuid.UUID, bill_id: uuid.UUID) -> None:
    """Refuse money given for a bill with nothing to pay (Phase 5, B23).

    It isn't capped at what is left: the member may pay another bill with it
    (Gate 0).

    Args:
        session: The database session.
        home_id: The home.
        bill_id: The bill.

    Raises:
        HTTPException: 404 for another home's bill; 400 for a removed one or
            one with nothing left.
    """
    bill = get_bill(session, home_id, bill_id)
    if bill.removed_at is not None:
        raise HTTPException(400, BILL_REMOVED)
    paid, waiting = paid_on_bills(session, [bill.id])
    if bill.amount - paid[bill.id] - waiting[bill.id] <= 0:
        raise HTTPException(400, NOTHING_LEFT_OF_BILL)


def record_refund(
    session: Session, payer: Membership, data: RefundIn, now: datetime
) -> tuple[SavedEntryOut, bool]:
    """Pay a member back from a fund's cash the payer holds (B47, B125, FR-17).

    Until the member confirms they got it, it stays in the payer's cash of
    that fund, locked. Free to spend in the home fund is every holder's cash
    until Phase 7, so the payer's own cash is the lower cap.

    Args:
        session: The database session.
        payer: The owner or the manager paying it.
        data: The money, its fund, the member, how it was paid and its receipt.
        now: The current time.

    Returns:
        The saved entry, and True when it was saved now, False for a retry.

    Raises:
        HTTPException: 403 for anyone else; 404 for another home's fund,
            member or receipt; 409 for an id saved with other details; 400
            for yourself, a member who left, the date, more than the payer
            holds of the fund or a used receipt.
    """
    if payer.role not in STAFF:
        raise HTTPException(403, REFUND_FOR_STAFF)
    fund = get_fund(session, payer.home_id, data.fund_id)
    # Two refunds at once, or two sends of one, wait for each other on the
    # payer's row (NFR-08).
    get_member(session, payer.home_id, payer.id, lock=True)
    member = get_member(session, payer.home_id, data.member_id)
    saved = session.get(Entry, data.id)
    if saved is not None:
        if not same_entry(
            saved,
            home_id=payer.home_id,
            kind=EntryKind.REFUND,
            fund_id=fund.id,
            member_id=member.id,
            holder_id=payer.id,
            occurred_on=data.occurred_on,
            amount=data.amount,
            method=data.method,
            transaction_ref=data.transaction_ref,
            receipt_id=data.receipt_id,
        ):
            raise HTTPException(409, ID_USED)
        out = entry_out(session, saved, payer)
        return saved_out(session, saved, out, payer), False
    if member.id == payer.id:
        raise HTTPException(400, REFUND_TO_YOURSELF)
    if member.status != MembershipStatus.ACTIVE:
        raise HTTPException(400, NOT_CURRENT_MEMBER.format(name=member.name))
    check_entry_date(session, payer.home_id, data.occurred_on, now, "A refund")
    if data.amount > held_cash(session, fund.id, payer.id):
        raise HTTPException(400, REFUND_MORE_THAN_HELD.format(fund=in_words(fund)))
    ready_attachment(session, payer.home_id, data.receipt_id, AttachmentPurpose.RECEIPT)
    if is_receipt(session, data.receipt_id):
        raise HTTPException(400, RECEIPT_USED)
    entry = Entry(
        id=data.id,
        home_id=payer.home_id,
        kind=EntryKind.REFUND,
        occurred_on=data.occurred_on,
        amount=data.amount,
        pocket_part=Decimal(0),
        # The payer's held cash pays it.
        shared_from=SharedFrom.HELD,
        fund_id=fund.id,
        member_id=member.id,
        holder_id=payer.id,
        receipt_id=data.receipt_id,
        method=data.method,
        transaction_ref=data.transaction_ref,
        status=EntryStatus.WAITING,
        created_by=payer.id,
    )
    session.add(entry)
    session.commit()
    out = entry_out(session, entry, payer)
    return saved_out(session, entry, out, payer), True


def record_handover(
    session: Session, sender: Membership, data: HandoverIn, now: datetime
) -> tuple[SavedEntryOut, bool]:
    """Hand cash to a holder of the fund, who confirms it (B28, B30).

    The cash is the fund cash the sender holds, or money given them for
    groceries handed back. Until the receiver confirms it, it stays with the
    sender, locked: they can't spend it, and the receiver doesn't hold it
    yet.

    Args:
        session: The database session.
        sender: Who hands it over.
        data: The money and the holder it goes to.
        now: The current time.

    Returns:
        The saved entry, and True when it was saved now, False for a retry.
    """
    fund = get_fund(session, sender.home_id, data.fund_id)
    moves = data.to_fund_id is not None or data.new_fund is not None
    # The cash ends up in the other fund for a move between the funds.
    receiving = (
        fund_to_fill(session, sender.home_id, data.to_fund_id, data.new_fund)
        if moves
        else fund
    )
    source = SharedFrom(data.source.value)
    # Two handovers at once, or two sends of one, wait for each other on the
    # sender's row (NFR-08).
    get_member(session, sender.home_id, sender.id, lock=True)
    receiver = get_member(session, sender.home_id, data.holder_id)
    saved = session.get(Entry, data.id)
    if saved is not None:
        same = same_entry(
            saved,
            home_id=sender.home_id,
            kind=EntryKind.HANDOVER,
            fund_id=fund.id,
            member_id=sender.id,
            holder_id=receiver.id,
            shared_from=source,
            occurred_on=data.occurred_on,
            amount=data.amount,
        )
        to_same = same_fund(session, saved.to_fund_id, data.to_fund_id, data.new_fund)
        if not (same and to_same):
            raise HTTPException(409, ID_USED)
        out = entry_out(session, saved, sender)
        return saved_out(session, saved, out, sender), False
    to_yourself = receiver.id == sender.id
    if to_yourself and not moves:
        raise HTTPException(400, HAND_TO_YOURSELF)
    if data.new_fund is None:
        check_open(session, receiving)
    check_holds(session, receiver, receiving)
    what = "A handover" if source == SharedFrom.HELD else "A hand-back"
    check_entry_date(session, sender.home_id, data.occurred_on, now, what)
    cash = (
        held_cash(session, fund.id, sender.id)
        if source == SharedFrom.HELD
        else given_cash(session, fund.id, sender.id)
    )
    if data.amount > cash:
        raise HTTPException(400, SEND_MORE_THAN_HELD)
    if data.receipt_id is not None:
        ready_attachment(
            session, sender.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
        )
        if is_receipt(session, data.receipt_id):
            raise HTTPException(400, RECEIPT_USED)
    if data.new_fund is not None:
        # Last of all, so a refused handover saves no new fund (B127).
        save_new_fund(session, sender, receiving)
    entry = Entry(
        id=data.id,
        home_id=sender.home_id,
        kind=EntryKind.HANDOVER,
        occurred_on=data.occurred_on,
        amount=data.amount,
        pocket_part=Decimal(0),
        shared_from=source,
        fund_id=fund.id,
        to_fund_id=receiving.id if moves else None,
        member_id=sender.id,
        holder_id=receiver.id,
        receipt_id=data.receipt_id,
        # Cash moved to yourself between the funds has nobody else to confirm it.
        status=EntryStatus.CONFIRMED if to_yourself else EntryStatus.WAITING,
        created_by=sender.id,
    )
    session.add(entry)
    session.commit()
    out = entry_out(session, entry, sender)
    return saved_out(session, entry, out, sender), True


def still_holds(session: Session, member: Membership) -> Decimal:
    """The money a member still has of the home's funds (B32, B70).

    The cash they hold of any fund and the money given them for groceries
    still left, locked in a give, a handover or a hand-back too; and what
    waits for them to confirm, as the holder, the shopper or the member
    whose money it is. Until it is ৳0 they can't be removed as a holder or
    deactivated (FR-104).

    Args:
        session: The database session.
        member: The member.

    Returns:
        The money, 0 with none.
    """
    fund_ids = session.exec(select(Fund.id).where(Fund.home_id == member.home_id)).all()
    waiting = session.exec(
        select(Entry).where(
            Entry.home_id == member.home_id,
            Entry.kind != EntryKind.GROCERY,
            Entry.status == EntryStatus.WAITING,
            COUNTED,
        )
    )
    held, given = cash_of(session, fund_ids, member.id)
    return sum(
        [
            *held.values(),
            *given.values(),
            *(entry.amount for entry in waiting if keeps_here(entry, member.id)),
        ],
        Decimal("0.00"),
    )


def keeps_here(entry: Entry, member_id: uuid.UUID) -> bool:
    """Whether a waiting entry keeps a member in the home until it is decided.

    Args:
        entry: Money put in, given or handed over, waiting.
        member_id: The member.

    Returns:
        True for whose turn it is, for the holder money put in waits for
        next, and for whose cash a give, refund or handover locks.
    """
    if entry.kind == EntryKind.HANDOVER and entry.member_id == member_id:
        return True
    # A give's or a refund's holder is who pays it.
    return member_id in (waits_for(entry), entry.holder_id)


def check_holds_nothing(session: Session, member: Membership) -> None:
    """Refuse to remove a holder who still has money of the funds (B32, FR-104).

    Args:
        session: The database session.
        member: The holder being removed: as a keeper, a manager, or a member.

    Raises:
        HTTPException: 400 with how much they still hold.
    """
    held = still_holds(session, member)
    if held:
        raise HTTPException(
            400, STILL_HOLDS.format(name=member.name, amount=taka_text(held))
        )


def taka_text(amount: Decimal) -> str:
    """Money in a sentence: "1,000", or "1,000.50" with paisa.

    Args:
        amount: An amount in ৳.

    Returns:
        The amount with thousands separated, and paisa only when there are any.
    """
    text = f"{amount:,.2f}"
    return text.removesuffix(".00")


def same_entry(saved: Entry | Bill, **sent: object) -> bool:
    """Whether a save sent again is the one already saved (NFR-08).

    Args:
        saved: The entry or bill saved with the sent id.
        **sent: Its columns as sent now: who, what, when and how much.

    Returns:
        True when every one of them matches the saved entry.
    """
    return all(getattr(saved, column) == value for column, value in sent.items())


def given_cash(session: Session, fund_id: uuid.UUID, member_id: uuid.UUID) -> Decimal:
    """The money given to a shopper they can still spend (B27).

    Args:
        session: The database session.
        fund_id: The fund it was given from.
        member_id: The shopper.

    Returns:
        The money, 0 with none.
    """
    _, given = cash_of(session, [fund_id], member_id)
    return given[fund_id, member_id]


def items_id(entry: Entry) -> uuid.UUID:
    """Whose priced items are an entry's: its expense's first part's (B163).

    Args:
        entry: The entry.

    Returns:
        The first part's id, or its own.
    """
    return entry.split_id or entry.id


def lines_of(session: Session, entry_id: uuid.UUID) -> list[LineOut]:
    """An entry's priced items, in order (B38).

    Args:
        session: The database session.
        entry_id: The entry.

    Returns:
        Its items, none for items written out.
    """
    return lines_by_entry(session, [entry_id])[entry_id]


def lines_by_entry(
    session: Session, entry_ids: Sequence[uuid.UUID]
) -> Mapping[uuid.UUID, list[LineOut]]:
    """The priced items of many entries, read together (B62).

    Args:
        session: The database session.
        entry_ids: The entries.

    Returns:
        Each entry's items in order, none for items written out.
    """
    lines: dict[uuid.UUID, list[LineOut]] = defaultdict(list)
    if not entry_ids:
        return lines
    items = session.exec(
        select(EntryItem)
        .where(col(EntryItem.entry_id).in_(entry_ids))
        .order_by(col(EntryItem.position))
    )
    for item in items:
        lines[item.entry_id].append(LineOut(name=item.name, price=item.price))
    return lines


def entry_out(session: Session, entry: Entry, viewer: Membership) -> EntryOut:
    """An entry as ``viewer`` sees it.

    Args:
        session: The database session.
        entry: The entry.
        viewer: Who is asking.

    Returns:
        The entry with its names.
    """
    [answer] = entries_out(session, [entry], viewer)
    return answer


def entries_out(
    session: Session,
    entries: Sequence[Entry],
    viewer: Membership,
    members: Mapping[uuid.UUID, Membership] | None = None,
    filters: ExpenseFilters = NO_FILTERS,
) -> list[EntryOut]:
    """Entries as ``viewer`` sees them.

    The names, funds and items are read for all of them together, and only
    what one of them has, so the number of queries doesn't grow with the
    entries (B62; Phase 5, B119).

    Args:
        session: The database session.
        entries: The entries, all of the viewer's home.
        viewer: Who is asking.
        members: The home's members, when the caller has read them.
        filters: What the list is filtered by, for how much of an expense in
            parts they keep (Phase 5, B168).

    Returns:
        The entries with their names, in the same order.
    """
    if not entries:
        return []
    members = members or members_of(session, viewer.home_id)
    funds = session.exec(select(Fund).where(Fund.home_id == viewer.home_id)).all()
    refs = {fund.id: fund_ref(fund) for fund in funds}
    # A closed fund's entries stay as they are (Phase 5, B134).
    closed = {fund.id for fund in funds if fund.closed_at is not None}
    # Money moved has no items, and only expenses are returned.
    lines = lines_by_entry(
        session, [items_id(e) for e in entries if e.kind not in MOVES]
    )
    categories, bills, payees = bill_refs(session, entries)
    splits = parts_by_split(
        session, {e.split_id for e in entries if e.split_id}, filters
    )
    every = [*entries, *(part for parts in splits.values() for part, _ in parts)]
    returned = returned_entries(session, [e.id for e in every if e.kind in EXPENSES])
    # A correction is of its original's kind; a return isn't.
    returns = [entry for entry in entries if entry.kind == EntryKind.RETURN]
    originals = kinds_of(session, [e.original_id for e in returns if e.original_id])
    pending = pending_corrections(session, every)
    previous = previous_amounts(session, entries)
    current = current_versions(session, entries)

    def ref(member_id: uuid.UUID) -> MemberRef:
        return MemberRef(id=member_id, name=members[member_id].name)

    def turn_of(entry: Entry) -> MemberRef | None:
        turn = waits_for(entry) if entry.status == EntryStatus.WAITING else None
        return turn and ref(turn)

    def money_back(entry: Entry) -> Decimal | None:
        if entry.kind not in EXPENSES:
            return None
        return returned.get(entry.id, Decimal("0.00"))

    def bill_name(entry: Entry) -> str | None:
        if entry.bill_id is not None:
            return bills[entry.bill_id].name
        if entry.kind == EntryKind.GIVE:
            return entry.note
        if entry.bill_category_id is None:
            return None
        category = categories[entry.bill_category_id]
        return shown_name(category, entry.note, lines[items_id(entry)])

    def split_of(entry: Entry) -> SplitOut | None:
        if entry.split_id is None:
            return None
        parts = splits[entry.split_id]
        return SplitOut(
            amount=sum((part.amount for part, _ in parts), Decimal("0.00")),
            kept=sum((part.amount for part, kept in parts if kept), Decimal("0.00")),
            parts=[
                PartOut(
                    id=part.id,
                    member=ref(part.member_id),
                    amount=part.amount,
                    pocket_part=part.pocket_part,
                    shared_from=part.shared_from,
                    fund=part.fund_id and refs[part.fund_id],
                    money_back=returned.get(part.id, Decimal("0.00")),
                    pending_correction=pending.get(first_version(part)),
                )
                for part, _ in parts
            ],
        )

    def together(entry: Entry) -> list[Entry]:
        """What is changed with it: every part, or itself."""
        if entry.split_id is None or not is_current(entry):
            return [entry]
        return [part for part, _ in splits[entry.split_id]]

    def open_funds_paid(parts: Sequence[Entry]) -> bool:
        return all(part.fund_id not in closed for part in parts)

    return [
        EntryOut(
            id=entry.id,
            kind=entry.kind,
            occurred_on=entry.occurred_on,
            amount=entry.amount,
            pocket_part=entry.pocket_part,
            shared_part=entry.amount - entry.pocket_part,
            shared_from=entry.shared_from,
            fund=entry.fund_id and refs[entry.fund_id],
            to_fund=entry.to_fund_id and refs[entry.to_fund_id],
            member=ref(entry.member_id),
            holder=entry.holder_id and ref(entry.holder_id),
            note=entry.note,
            lines=lines[items_id(entry)],
            receipt_id=entry.receipt_id,
            status=entry.status,
            created_by=members[entry.created_by].name,
            created_by_role=members[entry.created_by].role,
            created_at=entry.created_at,  # pyright: ignore[reportArgumentType]
            updated_at=latest_change(together(entry)),
            decided_by=entry.decided_by and members[entry.decided_by].name,
            decided_at=entry.decided_at,
            reject_reason=entry.reject_reason,
            reject_note=entry.reject_note,
            delete_reason=entry.delete_reason,
            delete_note=entry.delete_note,
            paid_for=entry.paid_for,
            method=entry.method,
            transaction_ref=entry.transaction_ref,
            bill_category=entry.bill_category_id and categories[entry.bill_category_id],
            bill_name=bill_name(entry),
            bill=entry.bill_id and bills[entry.bill_id],
            paid_to=entry.paid_to_contact_id and payees[entry.paid_to_contact_id],
            original_id=entry.original_id,
            original_kind=entry.original_id
            and originals.get(entry.original_id, entry.kind),
            returned=entry.returned,
            taken=entry.taken,
            taken_receipt_id=entry.taken_receipt_id,
            return_reason=entry.return_reason,
            money_back=money_back(entry),
            waiting_for=turn_of(entry),
            can_confirm=entry.status == EntryStatus.WAITING
            and is_confirmer(entry, viewer),
            can_withdraw=withdrawable(entry) and entry.created_by == viewer.id,
            can_edit=may_edit(entry, viewer) and open_funds_paid(together(entry)),
            # A return keeps its groceries (B36), and a part all of it (B164).
            can_delete=may_delete(entry, viewer)
            and open_funds_paid(together(entry))
            and not any(
                part.id in returned or first_version(part) in pending
                for part in together(entry)
            ),
            can_correct=correctable(entry)
            and may_correct(entry, viewer)
            and entry.fund_id not in closed
            and entry.id not in returned
            and first_version(entry) not in pending,
            replaced_by=(
                current.get(first_version(entry))
                if entry.status == EntryStatus.REPLACED
                else None
            ),
            pending_correction=(
                pending.get(first_version(entry))
                if entry.status == EntryStatus.CONFIRMED
                else None
            ),
            previous_amount=previous.get(entry.id),
            split=split_of(entry),
        )
        for entry in entries
    ]


def current_versions(
    session: Session, entries: Sequence[Entry]
) -> dict[uuid.UUID, uuid.UUID]:
    """The version that took each replaced one's place (Phase 5, B46).

    In one query, whatever the number of entries. The last one counts, or
    did until it was deleted.

    Args:
        session: The database session.
        entries: The entries.

    Returns:
        The current version by the first entry of its chain.
    """
    firsts = [first_version(e) for e in entries if e.status == EntryStatus.REPLACED]
    if not firsts:
        return {}
    versions = session.exec(
        select(Entry).where(
            col(Entry.original_id).in_(firsts),
            Entry.kind != EntryKind.RETURN,
            col(Entry.status).in_([EntryStatus.CONFIRMED, EntryStatus.DELETED]),
        )
    )
    return {first_version(version): version.id for version in versions}


def previous_amounts(
    session: Session, entries: Sequence[Entry]
) -> dict[uuid.UUID, Decimal]:
    """The amount each correction replaces, in one query (Phase 5, B39).

    The version it replaces is the latest one of its chain that counted
    before it was sent.

    Args:
        session: The database session.
        entries: The entries.

    Returns:
        The amount by correction; other entries aren't in it.
    """
    corrections = [e for e in entries if e.original_id and e.kind != EntryKind.RETURN]
    if not corrections:
        return {}
    firsts = [first_version(e) for e in corrections]
    versions = session.exec(
        select(Entry)
        .where(
            or_(col(Entry.id).in_(firsts), col(Entry.original_id).in_(firsts)),
            Entry.kind != EntryKind.RETURN,
            col(Entry.status).in_([EntryStatus.CONFIRMED, EntryStatus.REPLACED]),
        )
        .order_by(col(Entry.created_at), col(Entry.id))
    ).all()
    amounts: dict[uuid.UUID, Decimal] = {}
    for correction in corrections:
        before = [
            v.amount
            for v in versions
            if first_version(v) == first_version(correction)
            and (v.created_at, v.id) < (correction.created_at, correction.id)
        ]
        if before:
            amounts[correction.id] = before[-1]
    return amounts


def first_version(entry: Entry) -> uuid.UUID:
    """The first entry of a version's chain, which every correction names.

    Args:
        entry: Groceries, money put in or a bill paid, in any version.

    Returns:
        The first entry's id.
    """
    return entry.original_id or entry.id


def pending_corrections(
    session: Session, entries: Sequence[Entry]
) -> dict[uuid.UUID, PendingCorrectionOut]:
    """The waiting correction of each entry, in one query (Phase 5, B39).

    Args:
        session: The database session.
        entries: The entries.

    Returns:
        The correction by the first entry of its chain; chains with none
        waiting aren't in it.
    """
    firsts = [first_version(entry) for entry in entries if entry.kind in CORRECTED]
    if not firsts:
        return {}
    rows = session.exec(
        select(col(Entry.original_id), col(Entry.id), col(Entry.amount)).where(
            col(Entry.original_id).in_(firsts),
            Entry.kind != EntryKind.RETURN,
            Entry.status == EntryStatus.WAITING,
        )
    )
    return {
        first: PendingCorrectionOut(id=correction_id, amount=amount)
        for first, correction_id, amount in rows
        if first is not None
    }


def kinds_of(
    session: Session, entry_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, EntryKind]:
    """The kind of each entry, in one query, none when there are none.

    Args:
        session: The database session.
        entry_ids: The entries.

    Returns:
        The kind by entry.
    """
    if not entry_ids:
        return {}
    rows = session.exec(
        select(Entry.id, Entry.kind).where(col(Entry.id).in_(entry_ids))
    )
    return {entry_id: EntryKind(kind) for entry_id, kind in rows}


def returned_entries(
    session: Session, entry_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Decimal]:
    """The entries with a waiting or confirmed return (Phase 5, B36).

    With the money back of their confirmed ones.

    One query, whatever the number of entries (B62).

    Args:
        session: The database session.
        entry_ids: The entries.

    Returns:
        The money back by entry, 0 while its returns wait; entries with none
        aren't in it.
    """
    if not entry_ids:
        return {}
    confirmed = case(
        (col(Entry.status) == EntryStatus.CONFIRMED, Entry.amount), else_=Decimal(0)
    )
    rows = session.exec(
        select(Entry.original_id, func.sum(confirmed))
        .where(
            col(Entry.original_id).in_(entry_ids),
            Entry.kind == EntryKind.RETURN,
            COUNTED,
        )
        .group_by(col(Entry.original_id))
    )
    return {original_id: back for original_id, back in rows if original_id}


def category_ref(category: BillCategory) -> BillCategoryRef:
    """A bill category as bills and bills paid name it (B12).

    Args:
        category: The bill category.

    Returns:
        Its name, class, and which starting bill it is.
    """
    return BillCategoryRef(
        id=category.id,
        name=category.name,
        bill_class=category.bill_class,
        starting=category.starting,
    )


def shown_name(
    category: BillCategoryRef, note: str | None, lines: Sequence[LineOut] = ()
) -> str:
    """The name a bill shows by (Phase 5, B57).

    A one-off bill is saved under Household, so its own name says more.

    Args:
        category: Its bill category.
        note: What it was, if said.
        lines: Its priced items.

    Returns:
        For Household, its note or its items' names; else its category's name.
    """
    if category.starting != StartingBill.HOUSEHOLD:
        return category.name
    return note or ", ".join(line.name for line in lines) or category.name


def bill_refs(
    session: Session, entries: Sequence[Entry]
) -> tuple[
    dict[uuid.UUID, BillCategoryRef],
    dict[uuid.UUID, BillRef],
    dict[uuid.UUID, PaidToRef],
]:
    """The bill categories, bills and Paid to contacts bills paid name (B12).

    One query for each the entries name, whatever their number (B62).

    Args:
        session: The database session.
        entries: The entries.

    Returns:
        Each by id: the categories, the bills and the contacts.
    """
    category_ids = {entry.bill_category_id for entry in entries} - {None}
    bill_ids = {entry.bill_id for entry in entries} - {None}
    contact_ids = {entry.paid_to_contact_id for entry in entries} - {None}
    categories: dict[uuid.UUID, BillCategoryRef] = {}
    bills: dict[uuid.UUID, BillRef] = {}
    payees: dict[uuid.UUID, PaidToRef] = {}
    if category_ids:
        rows = session.exec(
            select(BillCategory).where(col(BillCategory.id).in_(category_ids))
        )
        categories = {row.id: category_ref(row) for row in rows}
    if bill_ids:
        named = session.exec(
            select(Bill, BillCategory)
            .join(BillCategory, col(Bill.bill_category_id) == BillCategory.id)
            .where(col(Bill.id).in_(bill_ids))
        )
        bills = {bill.id: bill_ref(bill, category) for bill, category in named}
    if contact_ids:
        contacts = session.exec(select(Contact).where(col(Contact.id).in_(contact_ids)))
        payees = {row.id: PaidToRef(id=row.id, name=row.name) for row in contacts}
    return categories, bills, payees


def bill_ref(bill: Bill, category: BillCategory) -> BillRef:
    """A bill the home owes, as what is paid or given for it names it.

    Args:
        bill: The bill.
        category: Its bill category.

    Returns:
        The bill, by the name it shows by.
    """
    return BillRef(
        id=bill.id,
        name=shown_name(category_ref(category), bill.note),
        month=bill.month,
        due_on=bill.due_on,
        note=bill.note,
    )


def may_edit(entry: Entry, viewer: Membership) -> bool:
    """Whether ``viewer`` may edit ``entry`` (B41, FR-103; Phase 5 B8, B28).

    Waiting groceries, a waiting payment in or a waiting bill paid, by
    their sender, the owner or a manager; rejected, by their sender, who
    fixes it and sends it again.

    Args:
        entry: The entry.
        viewer: Who is asking.

    Returns:
        True when they may.
    """
    if entry.kind not in (EntryKind.GROCERY, EntryKind.FUND_IN, EntryKind.BILL):
        return False
    # A correction is withdrawn and sent anew instead (Phase 5, B45).
    if is_correction(entry):
        return False
    if entry.status == EntryStatus.REJECTED:
        return entry.created_by == viewer.id
    return entry.status == EntryStatus.WAITING and (
        entry.created_by == viewer.id or viewer.role in STAFF
    )


def may_delete(entry: Entry, viewer: Membership) -> bool:
    """Whether ``viewer`` may delete ``entry`` (B42, FR-96).

    Groceries: the sender while they wait; the owner or a manager whatever
    their status, once.

    Args:
        entry: The entry.
        viewer: Who is asking.

    Returns:
        True when they may.
    """
    if entry.kind != EntryKind.GROCERY or entry.status == EntryStatus.DELETED:
        return False
    if not is_current(entry):
        return False
    if viewer.role in STAFF:
        return True
    return entry.created_by == viewer.id and entry.status == EntryStatus.WAITING


def is_current(entry: Entry) -> bool:
    """Whether an entry isn't an older or unconfirmed version (Phase 5, B46).

    Args:
        entry: The entry.

    Returns:
        False for a replaced version, and for a correction that never counted.
    """
    if is_correction(entry):
        return entry.status in (EntryStatus.CONFIRMED, EntryStatus.DELETED)
    return entry.status != EntryStatus.REPLACED


def delete_entry(
    session: Session,
    deleter: Membership,
    entry_id: uuid.UUID,
    data: DeleteIn,
    now: datetime,
) -> SavedEntryOut:
    """Delete groceries with a reason: they leave every total (B42, FR-96).

    Soft: the row stays, deleted, with its page and history. Who confirmed
    it before stays in the history.

    Args:
        session: The database session.
        deleter: Its sender while it waits; the owner or a manager.
        entry_id: The entry.
        data: Why, and an optional note.
        now: The current time.

    Returns:
        The deleted entry, with its history and what its month spent now (B37).

    Raises:
        HTTPException: 404 for another home's entry; 403 for a member
            deleting another's or a decided entry; 409 for one already
            deleted, or anything but groceries.
    """
    entry, parts = lock_expense(session, deleter.home_id, entry_id)
    senders = entry.created_by == deleter.id and entry.status == EntryStatus.WAITING
    if deleter.role not in STAFF and not senders:
        raise HTTPException(403, NOT_YOUR_DELETE)
    if entry.status == EntryStatus.DELETED:
        raise HTTPException(409, NOT_WAITING.format(status=entry.status))
    if entry.kind != EntryKind.GROCERY:
        raise HTTPException(409, GROCERIES_ONLY.format(what="deleted"))
    if not is_current(entry):
        raise HTTPException(409, ONLY_CURRENT_DELETED)
    if pending_corrections(session, parts):
        raise HTTPException(409, CORRECTION_PENDING)
    if returned_entries(session, [part.id for part in parts]):
        raise HTTPException(409, HAS_RETURNS)
    for part in parts:
        check_paid_by_open_fund(session, part)
    # Read back from the database, the status is a plain string. A
    # rejection's reason and note move to the history (CHECK `rejected`).
    old_values = {
        "status": str(entry.status),
        "reject_reason": entry.reject_reason and str(entry.reject_reason),
        "reject_note": entry.reject_note,
    }
    for part in parts:
        part.status = EntryStatus.DELETED
        part.decided_by, part.decided_at = deleter.id, now
        part.reject_reason, part.reject_note = None, None
        part.delete_reason, part.delete_note = data.reason, data.note
        session.add(part)
    new_values = {
        "status": EntryStatus.DELETED.value,
        "delete_reason": data.reason.value,
    }
    if data.note:
        new_values |= {"delete_note": data.note}
    history.record_change(
        session,
        home_id=entry.home_id,
        changed_by=deleter.id,
        entity=ChangeEntity.ENTRY,
        # Once for the whole expense, on its first part (Phase 5, B164).
        entity_id=entry.split_id or entry.id,
        action=ChangeAction.DELETE,
        old_values={key: value for key, value in old_values.items() if value},
        new_values=new_values,
    )
    session.commit()
    out = entry_page(session, entry, deleter)
    return saved_out(session, entry, out, deleter)


def read_entry(session: Session, viewer: Membership, entry_id: uuid.UUID) -> EntryOut:
    """One entry with its history, for its page (B40); deleted ones too.

    Args:
        session: The database session.
        viewer: Who is asking: any member of the home.
        entry_id: The entry.

    Returns:
        The entry, with its history latest first.

    Raises:
        HTTPException: 404 for another home's entry or an unknown id.
    """
    entry = get_entry(session, viewer.home_id, entry_id)
    return entry_page(session, entry, viewer)


def entry_page(session: Session, entry: Entry, viewer: Membership) -> EntryOut:
    """An entry as ``viewer`` sees it on its page (B40, B41).

    Args:
        session: The database session.
        entry: The entry.
        viewer: Who is asking.

    Returns:
        The entry, with its history latest first: its decisions and edits
        from the change log, then its creation; its receipt's link and type
        (B47); for one who may edit it, what its buyer can spend on it; and
        why nothing can change when the fund that paid it is closed (B151).
    """
    versions = versions_of(session, entry)
    if entry.split_id is not None and is_current(entry):
        # What happened to the whole expense is kept once, on its first part;
        # a part's corrections on the part (Phase 5, B165).
        whole = session.get_one(Entry, entry.split_id)
        versions = [whole, *(each for each in versions if is_correction(each))]
    rows = [row for version in versions for row in version_history(session, version)]
    if entry.split_id is not None:
        # The whole expense may be deleted after a part's correction.
        rows.sort(key=lambda row: row.at)
    out = entry_out(session, entry, viewer)
    spendable = (
        spendable_on(session, entry) if out.can_edit or out.can_correct else None
    )
    fund = session.get_one(Fund, entry.fund_id) if entry.fund_id else None
    by_closed = fund if fund and fund.closed_at and entry.kind in EXPENSES else None
    receipt = entry.receipt_id and session.get_one(Attachment, entry.receipt_id)
    has_returns = entry.kind in (EntryKind.GROCERY, EntryKind.BILL)
    left = left_to_return(session, entry) if has_returns else None
    return out.model_copy(
        update={
            "history": rows[::-1],
            "spendable": spendable,
            "receipt_url": file_url(entry.home_id, entry.receipt_id),
            "receipt_type": receipt and receipt.content_type,
            "returns": returns_of(session, entry, viewer) if has_returns else None,
            "left_to_return": left,
            "pocket_left": pocket_left(session, entry) if has_returns else None,
            "can_return": returnable(entry)
            and may_return(entry, viewer)
            and out.pending_correction is None
            and by_closed is None
            and bool(left),
            "cant_change": by_closed
            and PAID_BY_CLOSED_FUND.format(name=by_closed.name),
        }
    )


def versions_of(session: Session, entry: Entry) -> Sequence[Entry]:
    """The versions an entry's history tells, oldest first (Phase 5, B40).

    Those that counted, and the entry itself: a correction that waits or was
    turned down tells only its own.

    Args:
        session: The database session.
        entry: The entry.

    Returns:
        Its chain's versions that counted, and itself.
    """
    if entry.kind == EntryKind.RETURN:
        return [entry]
    first = first_version(entry)
    return session.exec(
        select(Entry)
        .where(
            or_(Entry.id == first, Entry.original_id == first),
            Entry.kind != EntryKind.RETURN,
            or_(
                col(Entry.status).in_([EntryStatus.CONFIRMED, EntryStatus.REPLACED]),
                Entry.id == entry.id,
            ),
        )
        .order_by(col(Entry.created_at), col(Entry.id))
    ).all()


def version_history(session: Session, version: Entry) -> list[HistoryOut]:
    """One version's history rows, oldest first (B40; Phase 5, B40).

    A first version's creation, or a correction's changes; then its
    decisions and edits. Its replacement isn't a row: the correction is.

    Args:
        session: The database session.
        version: The version.

    Returns:
        Its rows.
    """
    changes = history.changes_of(
        session, version.home_id, ChangeEntity.ENTRY, version.id
    )
    created = HistoryOut.model_validate(
        {
            "at": version.created_at,
            "by": session.get_one(Membership, version.created_by).name,
            "action": HistoryAction.CREATED,
        }
    )
    return [
        *([] if is_correction(version) else [created]),
        *(
            history_row(session, version, change)
            for change in changes
            if (change.new_values or {}).get("status") != EntryStatus.REPLACED
        ),
    ]


def returns_of(session: Session, entry: Entry, viewer: Membership) -> list[EntryOut]:
    """An entry's returns, whatever their status, the latest first (B35).

    Args:
        session: The database session.
        entry: The groceries or bill paid.
        viewer: Who is asking.

    Returns:
        Its returns.
    """
    returns = session.exec(
        select(Entry)
        .where(Entry.original_id == entry.id, Entry.kind == EntryKind.RETURN)
        .order_by(col(Entry.created_at).desc(), col(Entry.id).desc())
    ).all()
    return entries_out(session, returns, viewer)


def cash_rows(
    funds: Sequence[Fund], member_id: uuid.UUID, held: Cash, given: Cash
) -> list[FundCashOut]:
    """What a member can spend, a row for each fund they have money of (B147).

    Args:
        funds: The open funds, in order.
        member_id: The member.
        held: The cash held, as ``cash_of`` sums it.
        given: The money given left to spend.

    Returns:
        The rows, none for someone with nothing.
    """
    return [
        FundCashOut(
            fund_id=fund.id,
            held=held[fund.id, member_id],
            given=given[fund.id, member_id],
        )
        for fund in funds
        if held[fund.id, member_id] or given[fund.id, member_id]
    ]


def spendable_on(session: Session, entry: Entry) -> SpendableOut:
    """What an expense's payer can spend on it (B41, B28; Phase 5, B147).

    Args:
        session: The database session.
        entry: The expense, whose own shared part counts as not spent while
            it waits or counts; a rejected one has none to give back (B28).

    Returns:
        The open funds, and the payer's money of each.
    """
    funds = open_funds(session, entry.home_id)
    payer = entry.member_id
    held, given = cash_of(session, [fund.id for fund in funds], payer)
    if entry.status != EntryStatus.REJECTED:
        own = given if entry.shared_from == SharedFrom.GIVEN else held
        own[entry.fund_id, payer] += entry.amount - entry.pocket_part
    return SpendableOut(
        funds=[fund_ref(fund) for fund in funds],
        cash=cash_rows(funds, payer, held, given),
    )


def spendable_by(session: Session, home_id: uuid.UUID) -> WhoCanPayOut:
    """Who can pay, and what each can spend of each fund (B60, B89, B147).

    Three queries, whatever the number of members and funds.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The open funds, and the home's current members, A to Z, those with
        nothing to spend included.
    """
    funds = open_funds(session, home_id)
    held, given = cash_of(session, [fund.id for fund in funds])
    return WhoCanPayOut(
        funds=[fund_ref(fund) for fund in funds],
        members=[
            MemberSpendableOut(
                id=member.id,
                name=member.name,
                cash=cash_rows(funds, member.id, held, given),
            )
            for member in members_of(session, home_id).values()
            if member.status == MembershipStatus.ACTIVE
        ],
    )


def history_row(session: Session, entry: Entry, change: ChangeLog) -> HistoryOut:
    """One change of an entry as its history shows it (B40, B41).

    A decision names its new status; an edit, the fields it changed.

    Args:
        session: The database session.
        entry: The version of the entry it changed.
        change: The change log row.

    Returns:
        The history row.
    """
    new = change.new_values or {}
    row = {
        "at": change.created_at,
        "by": session.get_one(Membership, change.changed_by).name,
    }
    old = change.old_values or {}
    # In the form's order: JSONB doesn't keep the order the keys were saved in.
    changes: list[dict[str, Any]] = [
        {"field": field, "old": old.get(field), "new": new[field]}
        for field in EntryField
        if field in new
    ]
    for each in changes:
        if each["field"] == EntryField.PAID_FROM:
            each["old"] = paid_from_out(session, entry, each["old"])
            each["new"] = paid_from_out(session, entry, each["new"])
        elif each["field"] == EntryField.PARTS:
            each["old"] = parts_out(session, each["old"])
            each["new"] = parts_out(session, each["new"])
    if change.action == ChangeAction.CREATE:
        return HistoryOut.model_validate(
            row
            | {
                "action": HistoryAction.CORRECTED,
                "changes": changes,
                "note": change.reason,
            }
        )
    if new.get("status", EntryStatus.WAITING) != EntryStatus.WAITING:
        return HistoryOut.model_validate(
            row
            | {
                "action": new["status"],
                "reason": new.get("reject_reason") or new.get("delete_reason"),
                "note": new.get("reject_note") or new.get("delete_note"),
            }
        )
    if "member_confirmed_at" in new:
        return HistoryOut.model_validate(row | {"action": HistoryAction.CONFIRMED})
    # A rejected entry sent again waits again (B28).
    action = HistoryAction.SENT_AGAIN if "status" in new else HistoryAction.EDITED
    return HistoryOut.model_validate(
        row | {"action": action, "changes": changes, "note": change.reason}
    )


def confirm_entry(
    session: Session,
    decider: Membership,
    entry_id: uuid.UUID,
    seen: ConfirmEntryIn,
    now: datetime,
) -> SavedEntryOut:
    """Confirm a waiting entry: from now on it counts (B3).

    Money put in that someone else recorded counts only after its holder's
    confirmation too: the member's comes first and it goes on waiting (B68).
    Nobody confirms what they didn't see: an edit since is refused (B77).

    Args:
        session: The database session.
        decider: Whose turn it is.
        entry_id: The entry.
        seen: The version of it they saw.
        now: The current time.

    Returns:
        The confirmed entry; groceries and bills with what their month spent
        now (B37; Phase 5, B53).

    Raises:
        HTTPException: 404 for another home's entry; 403 for anyone but its
            confirmer; 409 for an entry no longer waiting or edited since.
    """
    entry, parts = lock_expense(session, decider.home_id, entry_id)
    check_confirmer(session, entry, decider)
    check_waiting(entry)
    if latest_change(parts) != seen.updated_at:
        raise HTTPException(409, ENTRY_EDITED)
    if member_confirms_first(entry):
        out = member_confirms(session, entry, decider, now)
    else:
        if is_correction(entry):
            current = counting_version(session, entry)
            check_correction(session, current, entry.amount, entry.holder_id)
            replace_version(session, entry, decider)
        out = decide(session, entry, parts, decider, EntryStatus.CONFIRMED, now)
    return saved_out(session, entry, out, decider)


def check_holder(session: Session, entry: Entry, holder_id: uuid.UUID) -> None:
    """Refuse a holder of money put in who doesn't hold its fund (B8; B42).

    Args:
        session: The database session.
        entry: The money put in.
        holder_id: Who got it, as corrected.

    Raises:
        HTTPException: 404 for another home's member; 400 for one who
            doesn't hold the fund.
    """
    fund = session.get_one(Fund, entry.fund_id)
    holder = get_member(session, entry.home_id, holder_id)
    check_holds(session, holder, fund)


def check_bill_correction(
    session: Session, entry: Entry, data: BillCorrectionIn
) -> None:
    """Refuse a corrected bill paid that couldn't be saved so (B19, B42).

    Args:
        session: The database session.
        entry: The version it corrects.
        data: The correction.

    Raises:
        HTTPException: 400 for household things that don't say what they were,
            another category or priced items on a payment toward a bill, or
            a removed category; 404 for another home's.
    """
    if data.bill_category_id in (None, entry.bill_category_id):
        category = session.get_one(BillCategory, entry.bill_category_id)
    elif entry.bill_id is not None:
        raise HTTPException(400, BILL_KEEPS_CATEGORY)
    else:
        category = category_of(session, entry.home_id, data.bill_category_id)
    if entry.bill_id is None:
        check_says_what(category, data)
    elif data.lines is not None:
        raise HTTPException(400, OWED_BILL_NO_ITEMS)


def check_says_what(category: BillCategory, data: BillPaymentFields) -> None:
    """Refuse household things that don't say what they were (Phase 5, B55).

    Any other bill says enough by its name.

    Args:
        category: The bill category they were paid under, on the spot.
        data: The bill paid, new, edited or corrected.

    Raises:
        HTTPException: 400 for household things with no note and no items.
    """
    if category.starting != StartingBill.HOUSEHOLD:
        return
    if data.note is None and data.lines is None:
        raise HTTPException(400, SAY_WHAT_WAS_PAID)


def keeps_source(entry: Entry, data: CorrectionIn) -> bool:
    """Whether a correction keeps where its entry was paid from (B41).

    Its source, the fund and the shared part, or the holder of money put in.

    Args:
        entry: The version it corrects.
        data: The correction.

    Returns:
        True when they are the entry's.
    """
    if isinstance(data, FundInCorrectionIn):
        return data.holder_id == entry.holder_id
    source = (entry.shared_from or PaidFrom.POCKET, entry.fund_id)
    if data.with_pocket:
        shared = data.shared_part
    else:
        shared = Decimal(0) if data.paid_from == PaidFrom.POCKET else data.total
    same_source = (data.paid_from, data.fund_id) == source
    return same_source and shared == entry.amount - entry.pocket_part


def version_values(
    session: Session, entry: Entry, lines: list[LineOut]
) -> dict[str, Any]:
    """What a correction can change, as the history keeps it (Phase 5, B40).

    Args:
        session: The database session.
        entry: Groceries, money put in or a bill paid, in any version.
        lines: Its priced items.

    Returns:
        Each field, by its ``EntryField`` name, as an edit of its kind keeps it.
    """
    match entry.kind:
        case EntryKind.GROCERY:
            return edit_values(session, entry, lines)
        case EntryKind.FUND_IN:
            return payment_values(session, entry)
        case _:
            return bill_payment_values(session, entry, lines)


def is_correction(entry: Entry) -> bool:
    """Whether an entry is a correction of another (Phase 5, B39).

    Args:
        entry: The entry.

    Returns:
        True for a later version of groceries, money put in or a bill paid.
    """
    return entry.original_id is not None and entry.kind != EntryKind.RETURN


def counting_version(session: Session, correction: Entry) -> Entry:
    """The version of a correction's entry that counts now (Phase 5, B40).

    Args:
        session: The database session.
        correction: A correction.

    Returns:
        Its chain's confirmed version.
    """
    first = first_version(correction)
    return session.exec(
        select(Entry).where(
            or_(Entry.id == first, Entry.original_id == first),
            Entry.kind != EntryKind.RETURN,
            Entry.status == EntryStatus.CONFIRMED,
        )
    ).one()


def check_correction(
    session: Session, current: Entry, amount: Decimal, holder_id: uuid.UUID | None
) -> None:
    """Refuse a correction the cash or the bill has no room for (B44, B20).

    Checked when it is sent and again when it is confirmed, under the
    holder's or the bill's lock, as spends take turns (B22).

    Args:
        session: The database session.
        current: The version that counts now.
        amount: The correction's amount.
        holder_id: Who got it, as corrected.

    Raises:
        HTTPException: 400 when money put in would leave its holder less
            than ৳0, or a payment is more than is left of its bill.
    """
    if current.bill_id is not None and current.kind == EntryKind.BILL:
        bill = get_bill(session, current.home_id, current.bill_id, lock=True)
        paid, waiting = paid_on_bills(session, [bill.id])
        # The version it replaces gives its part of the bill back.
        left = bill.amount - paid[bill.id] - waiting[bill.id] + current.amount
        if amount > left:
            raise HTTPException(400, MORE_THAN_BILL_LEFT)
    if current.kind != EntryKind.FUND_IN or current.holder_id is None:
        return
    holder = get_member(session, current.home_id, current.holder_id, lock=True)
    assert current.fund_id is not None
    left = held_cash(session, current.fund_id, holder.id) - current.amount
    if holder_id == holder.id:
        left += amount
    if left < 0:
        raise HTTPException(400, BELOW_ZERO.format(name=holder.name))


def replace_version(session: Session, correction: Entry, decider: Membership) -> None:
    """Take the version that counts out, for a correction that now does (B40).

    Kept in its history; written at once, committed with the correction.

    Args:
        session: The database session.
        correction: The correction being confirmed.
        decider: Who confirms it.
    """
    current = counting_version(session, correction)
    current.status = EntryStatus.REPLACED
    session.add(current)
    history.record_change(
        session,
        home_id=current.home_id,
        changed_by=decider.id,
        entity=ChangeEntity.ENTRY,
        entity_id=current.id,
        action=ChangeAction.UPDATE,
        old_values={"status": EntryStatus.CONFIRMED.value},
        new_values={"status": EntryStatus.REPLACED.value},
    )
    # Out before the correction counts, whatever order the rows are
    # written in: one version counts (B43).
    session.flush()


def expense_out(
    session: Session, entry: Entry, out: EntryOut, viewer: Membership
) -> SavedEntryOut:
    """An entry just saved, with what its month spent and still has to pay.

    A new expense answers with no more: Expenses shows no funds (Phase 5, B93).

    Args:
        session: The database session.
        entry: The entry.
        out: The same entry, as ``viewer`` sees it.
        viewer: Who saved it.

    Returns:
        The entry; what its month spent, for groceries and bills paid; and
        what it still has to pay, for a bill paid.
    """
    month = month_start(entry.occurred_on)
    spent = to_pay = None
    if entry.kind in (EntryKind.GROCERY, EntryKind.BILL):
        spent = spent_in(session, entry.home_id, month)
    if entry.kind == EntryKind.BILL:
        to_pay = to_pay_summary(*still_owed(session, viewer, month))
    return SavedEntryOut(
        **dict(out), funds=None, totals=None, spent=spent, to_pay=to_pay
    )


def saved_out(
    session: Session,
    entry: Entry,
    out: EntryOut,
    viewer: Membership,
    old_funds: Sequence[uuid.UUID | None] = (),
) -> SavedEntryOut:
    """An entry just saved or decided, with the funds it changed too (B61).

    Args:
        session: The database session.
        entry: The entry.
        out: The same entry, as ``viewer`` sees it.
        viewer: Who changed it.
        old_funds: The funds that paid it before an edit.

    Returns:
        What ``expense_out`` answers; its funds as ``home_funds`` answers them,
        and what its month came to in them (Phase 5, B120); none when no fund
        changed.
    """
    saved = expense_out(session, entry, out, viewer)
    parts = out.split.parts if out.split else []
    changed = {
        entry.fund_id,
        entry.to_fund_id,
        *old_funds,
        *(part.fund.id for part in parts if part.fund),
    }
    funds = session.exec(
        select(Fund).where(col(Fund.id).in_(changed)).order_by(*FUND_ORDER)
    ).all()
    if funds:
        month = month_start(entry.occurred_on)
        saved.funds = funds_out(session, funds, viewer)
        saved.totals = month_totals(session, [fund.id for fund in funds], month)
    return saved


def confirmed_groceries(session: Session, home_id: uuid.UUID, month: date) -> Decimal:
    """A month's confirmed groceries, the cost per meal's (B5).

    Args:
        session: The database session.
        home_id: The home.
        month: The 1st of the month.

    Returns:
        The total, 0 with none.
    """
    return spent_in(session, home_id, month).groceries


def spent_in(
    session: Session,
    home_id: uuid.UUID,
    month: date,
    filters: ExpenseFilters = NO_FILTERS,
) -> SpentOut:
    """What the home spent in a month, on the expenses the filters keep.

    Whole confirmed amounts, every source, less the money back of their
    confirmed returns: a return counts in its entry's month, whenever it was
    given back (Phase 5, B36, B53, B84). Or, when the status chosen is one
    that doesn't count, what its expenses come to (B81).

    Args:
        session: The database session.
        home_id: The home.
        month: The 1st of the month.
        filters: Who paid, paid from and status.

    Returns:
        Its groceries, its bills paid, and both together.
    """
    back = aliased(Entry)
    money_back = (
        select(func.coalesce(func.sum(back.amount), 0))
        .where(
            back.original_id == Entry.id,
            back.kind == EntryKind.RETURN,
            back.status == EntryStatus.CONFIRMED,
        )
        .correlate(Entry)
        .scalar_subquery()
    )
    rows = session.exec(
        select(Entry.kind, func.sum(Entry.amount - money_back))
        .where(
            *listed_in(home_id, month, EXPENSES),
            *kept_by(filters),
            Entry.status == (filters.status or EntryStatus.CONFIRMED),
        )
        .group_by(col(Entry.kind))
    )
    by_kind = {kind: total for kind, total in rows}
    groceries = by_kind.get(EntryKind.GROCERY, Decimal("0.00"))
    bills = by_kind.get(EntryKind.BILL, Decimal("0.00"))
    return SpentOut(total=groceries + bills, groceries=groceries, bills=bills)


def reject_entry(
    session: Session,
    decider: Membership,
    entry_id: uuid.UUID,
    data: RejectIn,
    now: datetime,
) -> SavedEntryOut:
    """Reject a waiting entry with a reason: it never counts (B3).

    Args:
        session: The database session.
        decider: The owner or a manager.
        entry_id: The entry.
        data: The reason and an optional note for the sender.
        now: The current time.

    Returns:
        The rejected entry.

    Raises:
        HTTPException: 404 for another home's entry; 403 for anyone but its
            confirmer; 409 for an entry no longer waiting.
    """
    entry, parts = lock_expense(session, decider.home_id, entry_id)
    check_confirmer(session, entry, decider)
    out = decide(session, entry, parts, decider, EntryStatus.REJECTED, now, reason=data)
    return saved_out(session, entry, out, decider)


def get_entry(
    session: Session, home_id: uuid.UUID, entry_id: uuid.UUID, *, lock: bool = False
) -> Entry:
    """One of the home's entries.

    Args:
        session: The database session.
        home_id: The home the request is for.
        entry_id: The entry.
        lock: Lock it until the commit, so two decisions at the same moment
            wait for each other and only one finds it waiting.

    Returns:
        The entry.

    Raises:
        HTTPException: 404 for another home's entry or an unknown id, so
            nobody learns another home's entries exist.
    """
    query = select(Entry).where(Entry.id == entry_id, Entry.home_id == home_id)
    if lock:
        query = query.with_for_update()
    entry = session.exec(query).first()
    if entry is None:
        raise HTTPException(404, ENTRY_NOT_FOUND)
    return entry


def check_confirmer(session: Session, entry: Entry, decider: Membership) -> None:
    """Refuse anyone FR-75 doesn't let confirm or reject ``entry``.

    Args:
        session: The database session.
        entry: The entry.
        decider: Who wants to confirm or reject it.

    Raises:
        HTTPException: 403 for anyone but the one it waits for; for
            groceries and bills paid, for a member and for its sender.
    """
    if entry.kind not in STAFF_CONFIRMS:
        if decider.id != waits_for(entry):
            turn = session.get_one(Membership, waits_for(entry))
            refusal = NOT_THEIRS if member_confirms_first(entry) else NOT_RECEIVER
            raise HTTPException(403, refusal.format(name=turn.name))
        return
    if decider.role not in STAFF:
        raise HTTPException(403, NOT_CONFIRMER)
    if entry.created_by == decider.id:
        raise HTTPException(403, OWN_ENTRY)


def member_confirms(
    session: Session, entry: Entry, member: Membership, now: datetime
) -> EntryOut:
    """The member confirms money someone else put in for them (B68).

    It goes on waiting, now for its holder.

    Args:
        session: The database session.
        entry: The money put in.
        member: Whose money it is.
        now: The current time.

    Returns:
        The entry, with its history.

    Raises:
        HTTPException: 409 for an entry no longer waiting.
    """
    check_waiting(entry)
    entry.member_confirmed_at = now
    session.add(entry)
    history.record_change(
        session,
        home_id=entry.home_id,
        changed_by=member.id,
        entity=ChangeEntity.ENTRY,
        entity_id=entry.id,
        action=ChangeAction.UPDATE,
        old_values={"member_confirmed_at": None},
        new_values={"member_confirmed_at": now.isoformat()},
    )
    session.commit()
    return entry_page(session, entry, member)


def check_waiting(entry: Entry) -> None:
    """Refuse to decide an entry that is already decided.

    Args:
        entry: The entry.

    Raises:
        HTTPException: 409 for an entry no longer waiting.
    """
    if entry.status != EntryStatus.WAITING:
        raise HTTPException(409, NOT_WAITING.format(status=entry.status))


def check_editable(entry: Entry, editor: Membership, receipt_id: uuid.UUID) -> bool:
    """Refuse an edit ``editor`` can't make; say whether it sends it again.

    A waiting entry is edited by its sender, the owner or a manager (B41,
    B8); a rejected one is fixed and sent again by its sender only, with a
    new receipt (B28, B29).

    Args:
        entry: The entry.
        editor: Who edits it.
        receipt_id: The receipt it is edited with.

    Returns:
        True for a rejected entry sent again, False for a waiting one.

    Raises:
        HTTPException: 403 for anyone else; 400 for a rejected entry with its
            old receipt; 409 for a correction, or an entry neither waiting
            nor rejected.
    """
    if is_correction(entry):
        raise HTTPException(409, CORRECTION_NOT_EDITED)
    if entry.status == EntryStatus.REJECTED:
        if entry.created_by != editor.id:
            raise HTTPException(403, NOT_SENDER_AGAIN)
        if receipt_id == entry.receipt_id:
            raise HTTPException(400, NEW_RECEIPT)
        return True
    if entry.created_by != editor.id and editor.role not in STAFF:
        raise HTTPException(403, NOT_YOUR_EDIT)
    check_waiting(entry)
    return False


def reopen(entry: Entry) -> None:
    """Make a rejected entry wait again, its decision cleared (B28).

    The rejection stays in its history.

    Args:
        entry: The rejected entry.
    """
    entry.status = EntryStatus.WAITING
    entry.decided_by, entry.decided_at = None, None
    entry.reject_reason, entry.reject_note = None, None


def latest_change(parts: Sequence[Entry]) -> datetime:
    """When an entry, or any part of its expense, last changed (B77, B164).

    Args:
        parts: The entry, or every part.

    Returns:
        The latest time.
    """
    return max(part.updated_at for part in parts if part.updated_at is not None)


def decide(
    session: Session,
    entry: Entry,
    parts: Sequence[Entry],
    decider: Membership,
    status: EntryStatus,
    now: datetime,
    reason: RejectIn | None = None,
) -> EntryOut:
    """Save a decision on a waiting entry: who made it, when, and why.

    The decision is kept in the history (FR-27, B11).

    Args:
        session: The database session.
        entry: The entry.
        parts: Everything decided with it: itself, or every part of its expense,
            the first part first (Phase 5, B164).
        decider: Who confirms, rejects or withdraws it.
        status: The decision.
        now: The current time.
        reason: Why it is rejected, for a rejection.

    Returns:
        The decided entry, with its history.

    Raises:
        HTTPException: 409 for an entry no longer waiting.
    """
    check_waiting(entry)
    new_values = {"status": status.value}
    if reason is not None:
        new_values |= {"reject_reason": reason.reason.value}
        if reason.note:
            new_values |= {"reject_note": reason.note}
    for part in parts:
        part.status = status
        part.decided_by, part.decided_at = decider.id, now
        if reason is not None:
            part.reject_reason, part.reject_note = reason.reason, reason.note
        session.add(part)
    history.record_change(
        session,
        home_id=entry.home_id,
        changed_by=decider.id,
        entity=ChangeEntity.ENTRY,
        entity_id=parts[0].id,
        action=ChangeAction.UPDATE,
        old_values={"status": EntryStatus.WAITING.value},
        new_values=new_values,
    )
    session.commit()
    return entry_page(session, entry, decider)


def is_listed(entry: Entry) -> bool:
    """Whether an entry has a line of its own (Phase 5, B164, B167).

    Args:
        entry: The entry.

    Returns:
        False for an expense's other parts: its first part's line is for them
        all. A waiting correction is decided on its own.
    """
    return not is_current(entry) or entry.split_id in (None, first_version(entry))


def waiting_for(session: Session, viewer: Membership) -> list[EntryOut]:
    """The entries waiting for ``viewer`` to confirm, oldest first (B3).

    Home's Needs you lists them.

    Args:
        session: The database session.
        viewer: Who is asking.

    Returns:
        The waiting entries they may confirm; none for a member.
    """
    waiting = session.exec(
        select(Entry)
        .where(Entry.home_id == viewer.home_id, Entry.status == EntryStatus.WAITING)
        .order_by(col(Entry.created_at), col(Entry.id))
    )
    mine = [
        entry for entry in waiting if is_confirmer(entry, viewer) and is_listed(entry)
    ]
    return entries_out(session, mine, viewer)


def entry_updates(
    session: Session, viewer: Membership, now: datetime
) -> list[EntryOut]:
    """What someone else did with my entries, latest first (B44, B50).

    Home's Your entries lists them until the Inbox (Phase 8).

    Args:
        session: The database session.
        viewer: Who is asking.
        now: The current time.

    Returns:
        In the last ``ENTRY_UPDATES_DAYS``: the groceries someone else
        recorded for them and the money put in its holder recorded for them,
        the corrections of theirs the owner or a manager made,
        and any of those, or the entries they sent, that someone else
        rejected or deleted since; groceries they recorded for someone else,
        once someone else confirmed them; the latest first.
    """
    since = now - timedelta(days=ENTRY_UPDATES_DAYS)
    decided = session.exec(
        select(Entry).where(
            Entry.home_id == viewer.home_id,
            or_(
                Entry.created_by == viewer.id,
                and_(
                    Entry.member_id == viewer.id,
                    or_(col(Entry.kind).in_(RECORDED_FOR_YOU), IN_PARTS),
                ),
            ),
            or_(
                col(Entry.status).in_(GONE),
                # What they recorded for someone else, once confirmed (B33).
                and_(
                    or_(Entry.kind == EntryKind.GROCERY, IN_PARTS),
                    Entry.status == EntryStatus.CONFIRMED,
                    Entry.created_by == viewer.id,
                    Entry.member_id != viewer.id,
                ),
            ),
            Entry.decided_by != viewer.id,
            col(Entry.decided_at) >= since,
        )
    ).all()
    recorded = session.exec(
        select(Entry).where(
            Entry.home_id == viewer.home_id,
            Entry.member_id == viewer.id,
            Entry.created_by != viewer.id,
            or_(
                Entry.kind == EntryKind.GROCERY,
                IN_PARTS,
                # Anyone else's money put in asks them instead (B68).
                and_(
                    Entry.kind == EntryKind.FUND_IN,
                    Entry.created_by == Entry.holder_id,
                ),
                # A correction by the owner or a manager (Phase 5, B42).
                and_(
                    col(Entry.original_id).is_not(None),
                    Entry.kind != EntryKind.RETURN,
                ),
            ),
            COUNTED,
            col(Entry.created_at) >= since,
        )
    ).all()
    # Ids are made in time order: the later of two at the same time first.
    latest_first = sorted(
        [*decided, *recorded],
        key=lambda entry: (updated_at(entry), entry.id),
        reverse=True,
    )
    return entries_out(session, one_line_each(latest_first), viewer)


def one_line_each(entries: Sequence[Entry]) -> list[Entry]:
    """An expense's parts on someone's updates as one line (Phase 5, B166).

    Args:
        entries: Their updates, in order.

    Returns:
        The same, with an expense where its first line was; a part's correction
        has its own.
    """
    listed = []
    told: set[uuid.UUID] = set()
    for entry in entries:
        if entry.split_id is not None and not is_correction(entry):
            if entry.split_id in told:
                continue
            told.add(entry.split_id)
        listed.append(entry)
    return listed


def updated_at(entry: Entry) -> datetime:
    """When an update happened: its decision, else its recording (B33).

    Args:
        entry: An entry on someone's updates.

    Returns:
        The time to sort it by.
    """
    # Confirmed when saved, by the owner or a manager, it has no decision.
    when = entry.decided_at or entry.created_at
    assert when is not None
    return when


def waits_for(entry: Entry) -> uuid.UUID | None:
    """Whose turn it is to confirm or reject an entry (FR-75, B67).

    Args:
        entry: The entry.

    Returns:
        The member given money (B65) or refunded (Phase 5, B48); the member
        whose money someone else put in, until they confirm it (B68); else
        the holder who gets the money; none for groceries and bills paid,
        which any owner or manager confirms.
    """
    if entry.kind in FROM_HOLDER or member_confirms_first(entry):
        return entry.member_id
    return entry.holder_id


def member_confirms_first(entry: Entry) -> bool:
    """Whether money put in still waits for the member whose money it is (B68).

    Only money that neither they nor the holder recorded; a member who is
    also the holder confirms once, as the holder (B69).

    Args:
        entry: The entry.

    Returns:
        True until they confirm it.
    """
    return (
        entry.kind == EntryKind.FUND_IN
        and entry.member_confirmed_at is None
        and entry.member_id != entry.holder_id
        and entry.created_by not in (entry.member_id, entry.holder_id)
    )


def is_confirmer(entry: Entry, viewer: Membership) -> bool:
    """Whether FR-75 lets ``viewer`` confirm or reject ``entry``.

    Money given, put in or handed over: the one it waits for. Groceries and
    bills paid: the owner or a manager, never the one who sent them.

    Args:
        entry: The entry.
        viewer: Who is asking.

    Returns:
        True when they may.
    """
    if entry.kind not in STAFF_CONFIRMS:
        return viewer.id == waits_for(entry)
    return viewer.role in STAFF and entry.created_by != viewer.id


def withdrawable(entry: Entry) -> bool:
    """Whether its sender may take an entry back (B4; Phase 5 B28, B48).

    Args:
        entry: The entry.

    Returns:
        True while it waits, or once rejected, instead of sending it again; a
        refund not received is never sent again, so it stays rejected.
    """
    if entry.status == EntryStatus.REJECTED:
        return entry.kind != EntryKind.REFUND
    return entry.status == EntryStatus.WAITING


def withdraw_entry(
    session: Session, sender: Membership, entry_id: uuid.UUID, now: datetime
) -> SavedEntryOut:
    """Take back one's own waiting or rejected entry (B4; Phase 5 B28).

    It leaves every total.

    Args:
        session: The database session.
        sender: Who sent it.
        entry_id: The entry.
        now: The current time.

    Returns:
        The withdrawn entry.

    Raises:
        HTTPException: 404 for another home's entry; 403 for anyone but its
            sender; 409 for an entry neither waiting nor rejected, or a
            refund not received.
    """
    entry, parts = lock_expense(session, sender.home_id, entry_id)
    if entry.created_by != sender.id:
        raise HTTPException(403, NOT_SENDER)
    if entry.status == EntryStatus.REJECTED and withdrawable(entry):
        # Withdrawn instead of sent again; the rejection stays in its history.
        for part in parts:
            reopen(part)
    out = decide(session, entry, parts, sender, EntryStatus.WITHDRAWN, now)
    return saved_out(session, entry, out, sender)


def check_offered(
    session: Session, viewer: Membership, month: date, now: datetime
) -> None:
    """Refuse a month the pages don't offer.

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.
        now: The current time.

    Raises:
        HTTPException: 400 for a month outside the home's.
    """
    home = session.get_one(Home, viewer.home_id)
    check_month(home.first_month, home_today(session, home.id, now), month)


def listed_in(
    home_id: uuid.UUID, month: date, kinds: Sequence[EntryKind]
) -> list[ColumnElement[bool]]:
    """What makes an entry one of a month's lists (B6).

    Every member sees every entry of the home (the mission's openness).

    Args:
        home_id: The home.
        month: The 1st of the month.
        kinds: The kinds to list, returns not among them.

    Returns:
        The conditions.
    """
    return [
        col(Entry.home_id) == home_id,
        col(Entry.occurred_on) >= month,
        col(Entry.occurred_on) < next_month_start(month),
        col(Entry.kind).in_(kinds),
        # A deleted entry is only on its own page (B42), and a replaced
        # version too: the current one is listed (B46).
        col(Entry.status).not_in([EntryStatus.DELETED, EntryStatus.REPLACED]),
        # A correction once it is confirmed; until then its entry says it
        # waits (Phase 5, B39).
        or_(
            col(Entry.original_id).is_(None),
            col(Entry.status) == EntryStatus.CONFIRMED,
        ),
    ]


def kept_by(filters: ExpenseFilters) -> list[ColumnElement[bool]]:
    """What makes the filters keep an expense (Phase 5, B83, B148).

    One the pocket paid a part of is its fund's, as its row says.

    Args:
        filters: Who paid, paid from (whose money, or a fund's cash held) and
            status, each one if chosen.

    Returns:
        The conditions, none with no filter.

    Raises:
        HTTPException: 422 for both whose money and a fund.
    """
    if filters.source is not None and filters.fund is not None:
        raise HTTPException(422, SOURCE_OR_FUND)
    conditions: list[ColumnElement[bool]] = []
    if filters.member_id is not None:
        conditions.append(col(Entry.member_id) == filters.member_id)
    if filters.source is not None:
        conditions.append(
            col(Entry.shared_from).is_(None)
            if filters.source == PaidFrom.POCKET
            else col(Entry.shared_from) == filters.source
        )
    if filters.fund is not None:
        conditions += [
            col(Entry.shared_from) == SharedFrom.HELD,
            col(Entry.fund_id) == filters.fund,
        ]
    if filters.status is not None:
        conditions.append(col(Entry.status) == filters.status)
    return conditions


def moves_kept_by(filters: MoveFilters) -> list[ColumnElement[bool]]:
    """What makes the filters keep one of a home's money moves (Phase 5, B105).

    Args:
        filters: The fund it left or went to, and who paid or got it, each
            one if chosen.

    Returns:
        The conditions, none with no filter.
    """
    conditions: list[ColumnElement[bool]] = []
    if filters.fund is not None:
        conditions.append(
            or_(Entry.fund_id == filters.fund, Entry.to_fund_id == filters.fund)
        )
    if filters.member_id is not None:
        conditions.append(
            or_(
                col(Entry.member_id) == filters.member_id,
                col(Entry.holder_id) == filters.member_id,
            )
        )
    return conditions


def cursor_of(entry: Entry) -> str:
    """Where a page ends, for the page after it (Phase 5, B82).

    Args:
        entry: The page's last entry.

    Returns:
        Its place in the list, which ``after`` reads.
    """
    place = f"{entry.occurred_on}|{entry.created_at}|{entry.id}"
    return urlsafe_b64encode(place.encode()).decode()


def after(cursor: str) -> ColumnElement[bool]:
    """The entries listed after the one a cursor names (Phase 5, B82).

    Args:
        cursor: What ``cursor_of`` made.

    Returns:
        The condition.

    Raises:
        HTTPException: 400 for anything else.
    """
    try:
        day, made_at, entry_id = urlsafe_b64decode(cursor).decode().split("|")
        place = (
            date.fromisoformat(day),
            datetime.fromisoformat(made_at),
            uuid.UUID(entry_id),
        )
    except ValueError as error:
        raise HTTPException(400, NOT_A_CURSOR) from error
    return tuple_(col(Entry.occurred_on), col(Entry.created_at), col(Entry.id)) < place


def page_of(
    session: Session, wanted: Sequence[ColumnElement[bool]], cursor: str | None
) -> tuple[Sequence[Entry], str | None]:
    """A page of a month's list, latest first (Phase 5, B82).

    Args:
        session: The database session.
        wanted: What makes an entry one of the list.
        cursor: The page before's, for the one after it.

    Returns:
        The entries, and the next page's cursor, none on the last.

    Raises:
        HTTPException: 400 for a cursor that isn't ours.
    """
    following = [] if cursor is None else [after(cursor)]
    # One more than a page, to know whether another follows.
    rows = session.exec(
        select(Entry)
        .where(*wanted, *following)
        .order_by(*LATEST_FIRST)
        .limit(PAGE_ROWS + 1)
    ).all()
    page = rows[:PAGE_ROWS]
    return page, cursor_of(page[-1]) if len(rows) > PAGE_ROWS else None


def month_entries(
    session: Session,
    viewer: Membership,
    month: date,
    now: datetime,
    filters: ExpenseFilters = NO_FILTERS,
    kind: ExpenseKind | None = None,
    cursor: str | None = None,
) -> EntriesOut:
    """A page of a month's groceries and bills paid, latest first (B6).

    For Expenses (Phase 5, B76, B82).

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.
        now: The current time.
        filters: Who paid, paid from and status (Phase 5, B83).
        kind: Only groceries, or only bills paid.
        cursor: The page before's, for the one after it.

    Returns:
        The entries, the next page's cursor, and on a filter's first page
        what its expenses come to, whatever the kind.

    Raises:
        HTTPException: 400 for a month the page doesn't offer, or a cursor
            that isn't ours.
    """
    check_offered(session, viewer, month, now)
    kinds = [kind] if kind else EXPENSES
    listed = listed_in(viewer.home_id, month, kinds)
    # One row for an expense in parts: its first part's (B167).
    wanted = [
        *listed,
        or_(
            col(Entry.split_id).is_(None),
            Entry.split_id == func.coalesce(Entry.original_id, Entry.id),
        ),
    ]
    if filters != NO_FILTERS:
        # Kept when any part fits (B168).
        fits = (
            select(Entry.split_id)
            .where(*listed, *kept_by(filters), col(Entry.split_id).is_not(None))
            .correlate(None)
        )
        wanted.append(or_(and_(*kept_by(filters)), col(Entry.split_id).in_(fits)))
    page, next_cursor = page_of(session, wanted, cursor)
    # The rows after the first page leave it as it is (Phase 5, B113).
    says_spent = filters != NO_FILTERS and cursor is None
    return EntriesOut(
        month=month,
        entries=[*entries_out(session, page, viewer, filters=filters)],
        next_cursor=next_cursor,
        spent=spent_in(session, viewer.home_id, month, filters) if says_spent else None,
    )


def month_summary(
    session: Session, viewer: Membership, month: date, now: datetime
) -> SummaryOut:
    """Expenses' cards for the whole month (Phase 5, B84, B113).

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.
        now: The current time.

    Returns:
        What it spent, what it still has to pay, who paid its expenses and
        the funds whose cash they held paid them (B148).

    Raises:
        HTTPException: 400 for a month the page doesn't offer.
    """
    check_offered(session, viewer, month, now)
    # Who paid, and with which fund's cash if they held it, together.
    paid = session.exec(
        select(Entry.member_id, Fund)
        .outerjoin(
            Fund,
            and_(
                col(Fund.id) == Entry.fund_id,
                col(Entry.shared_from) == SharedFrom.HELD,
            ),
        )
        .where(*listed_in(viewer.home_id, month, EXPENSES))
        .group_by(col(Entry.member_id), col(Fund.id))
        .order_by(*FUND_ORDER)
    ).all()
    payers = {member_id for member_id, _ in paid}
    funds = {fund.id: fund_ref(fund) for _, fund in paid if fund is not None}
    members = members_of(session, viewer.home_id).values()
    return SummaryOut(
        month=month,
        spent=spent_in(session, viewer.home_id, month),
        to_pay=to_pay_summary(*still_owed(session, viewer, month)),
        payers=[MemberRef(id=m.id, name=m.name) for m in members if m.id in payers],
        funds=[*funds.values()],
    )


def expense_choices(session: Session, viewer: Membership) -> ChoicesOut:
    """Whom an expense can be paid to, and our bills: Add expense (B107).

    Two queries, whatever the number of contacts and bills.

    Args:
        session: The database session.
        viewer: Who is asking.

    Returns:
        The current contacts and our bills, each A to Z.
    """
    contacts = session.exec(
        select(Contact)
        .where(Contact.home_id == viewer.home_id, col(Contact.ended_on).is_(None))
        .order_by(func.lower(Contact.name))
    ).all()
    payees = {
        each.id: PayeeOut(id=each.id, name=each.name, kind=each.kind)
        for each in contacts
    }
    bills = session.exec(
        select(BillCategory)
        .where(
            BillCategory.home_id == viewer.home_id,
            col(BillCategory.archived_at).is_(None),
        )
        .order_by(func.lower(BillCategory.name))
    ).all()
    return ChoicesOut(
        # A member doesn't get the landlord, as on Contacts (B108).
        payees=[
            each
            for each in payees.values()
            if viewer.role in STAFF or each.kind != HomeContactKind.LANDLORD
        ],
        bills=[
            BillChoiceOut(
                id=each.id,
                name=each.name,
                starting=each.starting,
                paid_to=each.paid_to_contact_id and payees.get(each.paid_to_contact_id),
            )
            for each in bills
        ],
    )


def month_moves(
    session: Session,
    viewer: Membership,
    month: date,
    now: datetime,
    filters: MoveFilters = EVERY_MOVE,
    cursor: str | None = None,
) -> MovesOut:
    """A page of a month's money put in, given, handed over and refunded.

    For Funds: money still in someone's hands at home (Phase 5, B63, B76,
    B104).

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.
        now: The current time.
        filters: The fund, and who paid or got it (Phase 5, B105).
        cursor: The page before's, for the one after it.

    Returns:
        The moves, latest first, the next page's cursor, and, whatever the
        filters, everyone who paid or got money that month and, on the first
        page, what the month came to in each fund (Phase 5, B120).

    Raises:
        HTTPException: 400 for a month the page doesn't offer, or a cursor
            that isn't ours.
    """
    check_offered(session, viewer, month, now)
    listed = listed_in(viewer.home_id, month, MOVES)
    kept = moves_kept_by(filters)
    page, next_cursor = page_of(session, [*listed, *kept], cursor)
    between = select(Entry.member_id, Entry.holder_id).where(*listed).distinct()
    named = {person for pair in session.exec(between) for person in pair}
    members = members_of(session, viewer.home_id)
    totals = None
    if cursor is None:
        of_home = select(Fund.id).where(
            Fund.home_id == viewer.home_id, col(Fund.closed_at).is_(None)
        )
        fund_ids = session.exec(of_home.order_by(*FUND_ORDER)).all()
        totals = month_totals(session, fund_ids, month)
    return MovesOut(
        month=month,
        entries=[*entries_out(session, page, viewer, members)],
        next_cursor=next_cursor,
        people=[
            MemberRef(id=m.id, name=m.name) for m in members.values() if m.id in named
        ],
        totals=totals,
    )


def add_bill(
    session: Session, editor: Membership, data: BillIn, now: datetime
) -> tuple[BillOut, bool]:
    """Add a bill the home owes, not paid yet (B10); kept in its history.

    Args:
        session: The database session.
        editor: The owner or a manager.
        data: The bill.
        now: The current time.

    Returns:
        The bill, and True when it was saved now, False for a retry.

    Raises:
        HTTPException: 409 for an id saved with other details, or a new bill
            named like one of ours; 404 for another home's category or contact;
            400 for a removed category, a month out of range or a contact who
            left.
    """
    saved = session.get(Bill, data.id)
    if saved is not None:
        if not same_entry(
            saved,
            home_id=editor.home_id,
            bill_category_id=data.bill_category_id or saved.bill_category_id,
            month=data.month,
            amount=data.amount,
            due_on=data.due_on,
            note=data.note,
        ) or not same_new_bill(session, saved.bill_category_id, data.new_bill):
            raise HTTPException(409, ID_USED)
        return bill_out(session, saved, editor), False
    check_bill_month(session, editor.home_id, data.month, now)
    if data.new_bill is not None:
        payee = payee_of(session, editor, data, None, now)
        category = bills_service.save_new_bill(session, editor, data.new_bill, payee)
    else:
        assert data.bill_category_id is not None
        category = category_of(session, editor.home_id, data.bill_category_id)
        usual = bills_service.usual_payee(session, category.paid_to_contact_id)
        payee = payee_of(session, editor, data, usual, now)
    bill = Bill(
        id=data.id,
        home_id=editor.home_id,
        bill_category_id=category.id,
        month=data.month,
        amount=data.amount,
        due_on=data.due_on,
        note=data.note,
        paid_to_contact_id=payee,
        created_by=editor.id,
    )
    session.add(bill)
    session.flush()
    history.record_change(
        session,
        home_id=bill.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.BILL,
        entity_id=bill.id,
        action=ChangeAction.CREATE,
        new_values=data.model_dump(
            mode="json", exclude={"id", "new_bill", "new_paid_to"}
        )
        | {
            "bill_category_id": str(category.id),
            "paid_to_contact_id": payee and str(payee),
        },
    )
    session.commit()
    return bill_out(session, bill, editor), True


def category_of(
    session: Session, home_id: uuid.UUID, category_id: uuid.UUID
) -> BillCategory:
    """A bill category of the home that bills can be added to now (B10, B11).

    Args:
        session: The database session.
        home_id: The home.
        category_id: The bill category.

    Returns:
        The category.

    Raises:
        HTTPException: 404 for another home's; 400 for a removed one.
    """
    category = session.get(BillCategory, category_id)
    if category is None or category.home_id != home_id:
        raise HTTPException(404, BILL_NOT_FOUND)
    if category.archived_at is not None:
        raise HTTPException(400, CATEGORY_REMOVED.format(name=category.name))
    return category


def check_bill_month(
    session: Session, home_id: uuid.UUID, month: date, now: datetime
) -> None:
    """Refuse a bill's month before the home's first month or after next month (B10).

    Args:
        session: The database session.
        home_id: The home.
        month: The bill's month, its 1st.
        now: The current time.

    Raises:
        HTTPException: 400 for either.
    """
    home = session.get_one(Home, home_id)
    if month < home.first_month:
        first = month_text(home.first_month)
        raise HTTPException(400, BILL_BEFORE_FIRST_MONTH.format(first=first))
    last = next_month_start(home_today(session, home_id, now))
    if month > last:
        raise HTTPException(400, BILL_AFTER_NEXT_MONTH.format(last=month_text(last)))


def get_bill(
    session: Session, home_id: uuid.UUID, bill_id: uuid.UUID, *, lock: bool = False
) -> Bill:
    """One of the home's bills it owes; another home's is not found.

    Args:
        session: The database session.
        home_id: The home asking.
        bill_id: The bill.
        lock: Lock its row until the transaction ends (B20).

    Returns:
        The bill, removed or not.

    Raises:
        HTTPException: 404, never saying whether another home has it.
    """
    query = select(Bill).where(Bill.id == bill_id, Bill.home_id == home_id)
    if lock:
        query = query.with_for_update()
    bill = session.exec(query).first()
    if bill is None:
        raise HTTPException(404, BILL_NOT_FOUND)
    return bill


def bill_out(session: Session, bill: Bill, viewer: Membership) -> BillOut:
    """A bill the home owes as ``viewer`` sees it (B12).

    Args:
        session: The database session.
        bill: The bill.
        viewer: Who is asking.

    Returns:
        The bill with what is paid, waiting and left.
    """
    [answer] = bills_out(session, [bill], viewer)
    return answer


def bills_out(
    session: Session, bills: Sequence[Bill], viewer: Membership
) -> list[BillOut]:
    """Bills the home owes as ``viewer`` sees them, in the same order (B12).

    What is paid and waiting on them is summed in one query (B62).

    Args:
        session: The database session.
        bills: The bills, all of the viewer's home.
        viewer: Who is asking.

    Returns:
        Each bill with what is paid, waiting and left, and its status.
    """
    members = members_of(session, viewer.home_id)
    categories = {
        category.id: category
        for category in session.exec(
            select(BillCategory).where(BillCategory.home_id == viewer.home_id)
        )
    }
    paid, waiting = paid_on_bills(session, [bill.id for bill in bills])
    payees = bills_service.payees_out(session, [b.paid_to_contact_id for b in bills])
    answer = []
    for bill in bills:
        category = categories[bill.bill_category_id]
        left = bill.amount - paid[bill.id] - waiting[bill.id]
        answer.append(
            BillOut(
                id=bill.id,
                name=shown_name(category_ref(category), bill.note),
                bill_category=category_ref(category),
                month=bill.month,
                amount=bill.amount,
                due_on=bill.due_on,
                note=bill.note,
                paid_to=bills_service.visible_paid_to(
                    bill.paid_to_contact_id and payees[bill.paid_to_contact_id],
                    viewer,
                ),
                paid=paid[bill.id],
                waiting=waiting[bill.id],
                left=left,
                status=bill_status(bill.amount, paid[bill.id]),
                created_by=members[bill.created_by].name,
                removed_at=bill.removed_at,
                can_edit=viewer.role in STAFF and bill.removed_at is None,
            )
        )
    return answer


def paid_on_bills(
    session: Session, bill_ids: Sequence[uuid.UUID]
) -> tuple[dict[uuid.UUID, Decimal], dict[uuid.UUID, Decimal]]:
    """What is paid and what waits on each bill (B12, B16).

    Only bills paid count: money given for a bill pays nothing yet (B23).

    Args:
        session: The database session.
        bill_ids: The bills.

    Returns:
        The confirmed payments' sum and the waiting payments' sum, by bill,
        0 with none.
    """
    rows = session.exec(
        select(Entry.bill_id, Entry.status, func.sum(Entry.amount))
        .where(
            col(Entry.bill_id).in_(bill_ids),
            Entry.kind == EntryKind.BILL,
            COUNTED,
        )
        .group_by(col(Entry.bill_id), col(Entry.status))
    )
    paid: dict[uuid.UUID, Decimal] = defaultdict(lambda: Decimal("0.00"))
    waiting: dict[uuid.UUID, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for bill_id, status, amount in rows:
        assert bill_id is not None
        (paid if status == EntryStatus.CONFIRMED else waiting)[bill_id] += amount
    return paid, waiting


def bill_status(amount: Decimal, paid: Decimal) -> BillStatus:
    """A bill's status from what is confirmed paid of it (B12).

    Args:
        amount: What the home owes.
        paid: The confirmed payments toward it.

    Returns:
        Paid when nothing is left, Part paid when some is, else Not paid.
    """
    if paid >= amount:
        return BillStatus.PAID
    return BillStatus.PART_PAID if paid else BillStatus.NOT_PAID


def same_new_bill(
    session: Session, category_id: uuid.UUID | None, new_bill: NewBillIn | None
) -> bool:
    """Whether a retried save names the new bill it was saved with (B58).

    Args:
        session: The database session.
        category_id: The saved bill's, or bill paid's, category.
        new_bill: The new bill sent again, if any.

    Returns:
        True when it is, or when none is sent.
    """
    if new_bill is None:
        return True
    return session.get_one(BillCategory, category_id).name == new_bill.name


def record_bill_payment(
    session: Session, recorder: Membership, data: BillPaymentIn, now: datetime
) -> tuple[SavedEntryOut, bool]:
    """Record a bill paid: on the spot, or toward a bill the home owes (B11, B16).

    Paid from the payer's pocket, the home fund cash they hold or the home
    fund money given to them, alone or with the pocket (B24). The owner's
    and a manager's are saved confirmed; anyone else's waits for them
    (FR-75). Who may name another payer, or save a new bill to our bills
    with it (B58), is checked in the router.

    Args:
        session: The database session.
        recorder: Who records it.
        data: The bill paid; ``member_id`` names who paid it, none for me, or
            ``parts`` everyone who did (B159).
        now: The current time.

    Returns:
        The saved entry, and True when it was saved now, False for a retry.

    Raises:
        HTTPException: 409 for an id saved with other details, or a new bill
            named like one of ours; 404 for another home's member, bill,
            category, contact or receipt; 400
            for a payer who left or doesn't hold the fund, a removed
            bill or category, more than is left of the bill or than the payer
            has, a contact who left, the date or the receipt.
    """
    # Two sends of one save wait for each other on the payers' rows, so the
    # second finds the first's entry (NFR-08).
    sent = payments_of(recorder, data, data.member_id or recorder.id)
    payers = lock_payers(session, recorder.home_id, [payer_id for payer_id, _ in sent])
    saved = session.get(Entry, data.id)
    if saved is not None:
        if (
            not same_entry(
                saved,
                home_id=recorder.home_id,
                kind=EntryKind.BILL,
                occurred_on=data.occurred_on,
                bill_id=data.bill_id,
                note=data.note,
                receipt_id=data.receipt_id,
            )
            or not same_payments(session, saved, sent)
            or lines_of(session, saved.id) != sent_lines(data)
            or not same_new_bill(session, saved.bill_category_id, data.new_bill)
        ):
            raise HTTPException(409, ID_USED)
        return expense_out(
            session, saved, entry_out(session, saved, recorder), recorder
        ), False
    check_current(payers.values())
    check_may_name(recorder, sent)
    category = None
    usual = None
    if data.bill_id is not None:
        # Two payments of one bill take turns on its row (B20).
        bill = get_bill(session, recorder.home_id, data.bill_id, lock=True)
        if bill.removed_at is not None:
            raise HTTPException(400, BILL_REMOVED)
        paid, waiting = paid_on_bills(session, [bill.id])
        if data.total > bill.amount - paid[bill.id] - waiting[bill.id]:
            raise HTTPException(400, MORE_THAN_BILL_LEFT)
        category = session.get_one(BillCategory, bill.bill_category_id)
        usual = bills_service.usual_payee(session, bill.paid_to_contact_id)
    elif data.bill_category_id is not None:
        category = category_of(session, recorder.home_id, data.bill_category_id)
        usual = bills_service.usual_payee(session, category.paid_to_contact_id)
        check_says_what(category, data)
    check_entry_date(session, recorder.home_id, data.occurred_on, now, "A bill paid")
    ready_attachment(
        session, recorder.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
    )
    if is_receipt(session, data.receipt_id):
        raise HTTPException(400, RECEIPT_USED)
    paid_parts = pay(session, payers, sent)
    payee = payee_of(session, recorder, data, usual, now)
    if category is None:
        # Last of all, so a refused payment saves no new bill (B58).
        assert data.new_bill is not None
        category = bills_service.save_new_bill(session, recorder, data.new_bill, payee)
    entry = save_payments(
        session,
        data.id,
        paid_parts,
        home_id=recorder.home_id,
        kind=EntryKind.BILL,
        occurred_on=data.occurred_on,
        note=data.note,
        receipt_id=data.receipt_id,
        status=EntryStatus.CONFIRMED if recorder.role in STAFF else EntryStatus.WAITING,
        created_by=recorder.id,
        bill_category_id=category.id,
        bill_id=data.bill_id,
        paid_to_contact_id=payee,
    )
    replace_items(session, entry.id, sent_lines(data))
    session.commit()
    out = entry_out(session, entry, recorder)
    return expense_out(session, entry, out, recorder), True


def edit_bill_payment(
    session: Session,
    editor: Membership,
    entry_id: uuid.UUID,
    data: BillPaymentEditIn,
    now: datetime,
) -> SavedEntryOut:
    """Edit a waiting bill paid: it still waits (B28, FR-103).

    Its payer and its bill never change. The row is changed in place; the
    history keeps the old and new values of what changed.

    Args:
        session: The database session.
        editor: Its sender, the owner or a manager.
        entry_id: The entry.
        data: The bill paid as it is now, and why.
        now: The current time.

    Returns:
        The entry, with its history.

    Raises:
        HTTPException: 404 for another home's entry; 403 for a member
            editing another's, or into one they paid nothing of; 409 for
            anything but a waiting bill paid; 400
            as when it was saved: the date, the fund, priced items of
            a bill the home owes, a removed bill, more than is left of the
            bill or than the payer has, the receipt, whom it was paid to.
    """
    _, parts = lock_expense(session, editor.home_id, entry_id)
    entry = parts[0]
    if entry.kind != EntryKind.BILL:
        raise HTTPException(409, NOT_A_BILL_PAID)
    again = check_editable(entry, editor, data.receipt_id)
    check_entry_date(session, editor.home_id, data.occurred_on, now, "A bill paid")
    # The cap is checked again under the payers' locks, as when saved (B22).
    sent = payments_of(editor, data, entry.member_id)
    payers = lock_payers(session, editor.home_id, [payer_id for payer_id, _ in sent])
    # With no parts it is all the first one's, who may be someone else (B160).
    if editor.role not in STAFF and editor.id not in payers:
        raise HTTPException(403, NOT_YOUR_BILL)
    if data.parts is not None:
        check_current(payers.values())
        check_may_name(editor, sent)
    for part in parts:
        check_paid_by_open_fund(session, part)
    if entry.bill_id is not None:
        if data.lines is not None:
            raise HTTPException(400, OWED_BILL_NO_ITEMS)
        bill = get_bill(session, editor.home_id, entry.bill_id, lock=True)
        # Only a rejected one's bill can be: a waiting one keeps it (B18).
        if bill.removed_at is not None:
            raise HTTPException(400, BILL_REMOVED)
        paid, waiting = paid_on_bills(session, [bill.id])
        # A waiting one's own amount waits on the bill: left for this edit.
        own = 0 if again else sum(part.amount for part in parts)
        left = bill.amount - paid[bill.id] - waiting[bill.id] + own
        if data.total > left:
            raise HTTPException(400, MORE_THAN_BILL_LEFT)
    else:
        check_says_what(session.get_one(BillCategory, entry.bill_category_id), data)
    if data.receipt_id != entry.receipt_id:
        ready_attachment(
            session, editor.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
        )
        if is_receipt(session, data.receipt_id):
            raise HTTPException(400, RECEIPT_USED)
    return save_edit(
        session,
        editor,
        parts,
        data,
        pay(session, payers, sent, own=() if again else parts),
        now,
        occurred_on=data.occurred_on,
        note=data.note,
        receipt_id=data.receipt_id,
        paid_to_contact_id=payee_of(
            session, editor, data, entry.paid_to_contact_id, now
        ),
    )


def bill_payment_values(
    session: Session, entry: Entry, lines: list[LineOut]
) -> dict[str, Any]:
    """What an edit of a bill paid can change, as its history keeps it (B28).

    Args:
        session: The database session.
        entry: The bill paid.
        lines: Its priced items.

    Returns:
        Each field an edit can change, by its ``EntryField`` name, as JSON;
        whom it was paid to by name, as the history shows it.
    """
    category = session.get_one(BillCategory, entry.bill_category_id)
    return {
        # A rejected entry sent again changes it (B28).
        "status": entry.status,
        EntryField.OCCURRED_ON: entry.occurred_on.isoformat(),
        EntryField.AMOUNT: f"{entry.amount:.2f}",
        EntryField.NOTE: entry.note,
        EntryField.LINES: line_values(lines),
        EntryField.PAID_TO: payee_name(session, entry.paid_to_contact_id),
        # Only a correction changes it (Phase 5, B42).
        EntryField.BILL_CATEGORY: category.name,
        EntryField.RECEIPT: str(entry.receipt_id),
        EntryField.PAID_FROM: paid_from_of(entry),
        EntryField.SHARED_PART: f"{entry.amount - entry.pocket_part:.2f}",
    }


def edit_bill(
    session: Session,
    editor: Membership,
    bill_id: uuid.UUID,
    data: BillEditIn,
    now: datetime,
) -> BillOut:
    """Change a bill the home owes in place, kept in its history (B18).

    Args:
        session: The database session.
        editor: The owner or a manager.
        bill_id: The bill.
        data: Its amount, due date, note and whom it is owed to now, and why.
        now: The current time.

    Returns:
        The bill as it is now.

    Raises:
        HTTPException: 404 for another home's, or its contact; 409 for a
            removed one; 400 for an amount below what is paid or waiting on it,
            or a contact who left.
    """
    bill = get_bill(session, editor.home_id, bill_id, lock=True)
    if bill.removed_at is not None:
        raise HTTPException(409, BILL_ALREADY_REMOVED)
    paid, waiting = paid_on_bills(session, [bill.id])
    covered = paid[bill.id] + waiting[bill.id]
    if data.amount < covered:
        raise HTTPException(400, BILL_BELOW_PAID.format(amount=taka_text(covered)))
    payee = payee_of(session, editor, data, bill.paid_to_contact_id, now)
    old = bill_values(session, bill)
    bill.amount, bill.due_on, bill.note = data.amount, data.due_on, data.note
    bill.paid_to_contact_id = payee
    new = bill_values(session, bill)
    changed = [field for field in new if new[field] != old[field]]
    if changed:
        bill.updated_at = now
        session.add(bill)
        history.record_change(
            session,
            home_id=bill.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.BILL,
            entity_id=bill.id,
            action=ChangeAction.UPDATE,
            old_values={field: old[field] for field in changed},
            new_values={field: new[field] for field in changed},
            reason=data.reason,
        )
    session.commit()
    return bill_out(session, bill, editor)


def bill_values(session: Session, bill: Bill) -> dict[str, str | None]:
    """What an edit of a bill can change, as its history keeps it (B18, B102).

    Args:
        session: The database session.
        bill: The bill.

    Returns:
        Its amount to the paisa, due date and note, as JSON, and whom it is
        owed to by name.
    """
    return {
        "amount": f"{bill.amount:.2f}",
        "due_on": bill.due_on and bill.due_on.isoformat(),
        "note": bill.note,
        EntryField.PAID_TO: payee_name(session, bill.paid_to_contact_id),
    }


def remove_bill(
    session: Session,
    editor: Membership,
    bill_id: uuid.UUID,
    data: BillRemoveIn,
    now: datetime,
) -> BillOut:
    """Remove a bill added by mistake, kept with its history (B18).

    Args:
        session: The database session.
        editor: The owner or a manager.
        bill_id: The bill.
        data: Why.
        now: The current time.

    Returns:
        The removed bill.

    Raises:
        HTTPException: 404 for another home's; 409 for one already removed;
            400 while something is paid or waiting on it.
    """
    bill = get_bill(session, editor.home_id, bill_id, lock=True)
    if bill.removed_at is not None:
        raise HTTPException(409, BILL_ALREADY_REMOVED)
    paid, waiting = paid_on_bills(session, [bill.id])
    if paid[bill.id] or waiting[bill.id]:
        raise HTTPException(400, BILL_HAS_PAYMENTS)
    bill.removed_at = now
    session.add(bill)
    history.record_change(
        session,
        home_id=bill.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.BILL,
        entity_id=bill.id,
        action=ChangeAction.DELETE,
        reason=data.reason,
    )
    session.commit()
    return bill_out(session, bill, editor)


def read_bill(session: Session, viewer: Membership, bill_id: uuid.UUID) -> BillPageOut:
    """A bill the home owes, with its payments and history (B18).

    Args:
        session: The database session.
        viewer: Who is asking.
        bill_id: The bill.

    Returns:
        The bill, every payment toward it and its history, latest first.

    Raises:
        HTTPException: 404 for another home's.
    """
    bill = get_bill(session, viewer.home_id, bill_id)
    payments = session.exec(
        select(Entry)
        .where(Entry.bill_id == bill.id, Entry.kind == EntryKind.BILL)
        .order_by(col(Entry.occurred_on).desc(), col(Entry.created_at).desc())
    ).all()
    changes = history.changes_of(session, bill.home_id, ChangeEntity.BILL, bill.id)
    return BillPageOut(
        **dict(bill_out(session, bill, viewer)),
        payments=entries_out(session, payments, viewer),
        history=[bill_history_row(session, change) for change in changes][::-1],
    )


def bill_history_row(session: Session, change: ChangeLog) -> HistoryOut:
    """One change of a bill the home owes as its page shows it (B18).

    Args:
        session: The database session.
        change: The change log row.

    Returns:
        Added, removed with why, or changed with its old and new values.
    """
    row: dict[str, Any] = {
        "at": change.created_at,
        "by": session.get_one(Membership, change.changed_by).name,
        "note": change.reason,
    }
    if change.action == ChangeAction.CREATE:
        return HistoryOut.model_validate(row | {"action": HistoryAction.CREATED})
    if change.action == ChangeAction.DELETE:
        return HistoryOut.model_validate(row | {"action": HistoryAction.REMOVED})
    old, new = change.old_values or {}, change.new_values or {}
    changes = [
        {"field": field, "old": old.get(field), "new": new[field]}
        for field in EntryField
        if field in new
    ]
    return HistoryOut.model_validate(
        row | {"action": HistoryAction.EDITED, "changes": changes}
    )


def left_to_pay(
    session: Session, viewer: Membership, bills: Sequence[Bill]
) -> list[ToPayLine]:
    """Bills to pay's lines for the bills with something left (B13).

    Args:
        session: The database session.
        viewer: Who is asking.
        bills: The bills, in the order shown.

    Returns:
        A line for each bill with something left, with what is left.
    """
    return [
        ToPayLine(
            bill_id=bill.id,
            name=bill.name,
            bill_category=bill.bill_category,
            month=bill.month,
            due_on=bill.due_on,
            note=bill.note,
            paid_to=bill.paid_to,
            amount=bill.left,
            estimated=False,
        )
        for bill in bills_out(session, bills, viewer)
        if bill.left > 0
    ]


def worked_out(
    session: Session, viewer: Membership, month: date, bills: Sequence[Bill]
) -> list[ToPayLine]:
    """Bills to pay's Estimated lines: what the month owes with nothing entered (B14).

    Landlord rent at the home's rent, and each other bill at its default
    estimate, while the month has no bill of it nor a bill of it paid.
    Archived bills and "Actual only" ones have none. Not stored.

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.
        bills: The month's bills the home owes.

    Returns:
        The worked-out lines, tagged estimated.
    """
    home_id = viewer.home_id
    paid_on_the_spot = set(
        session.exec(
            select(Entry.bill_category_id).where(
                Entry.home_id == home_id,
                Entry.kind == EntryKind.BILL,
                col(Entry.bill_id).is_(None),
                COUNTED,
                Entry.occurred_on >= month,
                Entry.occurred_on < next_month_start(month),
            )
        ).all()
    )
    entered = paid_on_the_spot | {bill.bill_category_id for bill in bills}
    rent = homes_service.home_rent_for(session, home_id, month)
    categories = session.exec(
        select(BillCategory)
        .where(
            BillCategory.home_id == home_id,
            col(BillCategory.archived_at).is_(None),
            col(BillCategory.id).not_in(entered),
        )
        .order_by(col(BillCategory.name))
    ).all()
    payees = bills_service.payees_out(
        session, [each.paid_to_contact_id for each in categories]
    )
    lines = []
    for category in categories:
        if category.starting == StartingBill.LANDLORD_RENT:
            amount = rent.amount if rent else None
        else:
            amount = category.default_estimate
        if not amount:
            continue
        lines.append(
            ToPayLine(
                bill_id=None,
                name=category.name,
                bill_category=category_ref(category),
                month=month,
                due_on=None,
                note=None,
                paid_to=bills_service.visible_paid_to(
                    category.paid_to_contact_id and payees[category.paid_to_contact_id],
                    viewer,
                ),
                amount=amount,
                estimated=True,
            )
        )
    return lines


def still_owed(
    session: Session, viewer: Membership, month: date
) -> tuple[list[ToPayLine], list[EarlierMonthOut]]:
    """The bills with something left in a month, and from earlier ones (B13, B14).

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.

    Returns:
        The month's lines, worked-out ones last, and the earlier months',
        oldest month first.
    """
    # Earlier bills are kept for good: those with nothing left aren't read. The
    # month's are, as a paid one has no Estimated line.
    paid = (
        select(func.coalesce(func.sum(Entry.amount), 0))
        .where(Entry.bill_id == Bill.id, Entry.kind == EntryKind.BILL, COUNTED)
        .correlate(Bill)
        .scalar_subquery()
    )
    bills = session.exec(
        select(Bill)
        .where(
            Bill.home_id == viewer.home_id,
            Bill.month <= month,
            col(Bill.removed_at).is_(None),
            or_(col(Bill.month) == month, Bill.amount > paid),
        )
        .order_by(col(Bill.month), col(Bill.created_at), col(Bill.id))
    ).all()
    by_month: dict[date, list[ToPayLine]] = defaultdict(list)
    for line in left_to_pay(session, viewer, bills):
        by_month[line.month].append(line)
    entered = [bill for bill in bills if bill.month == month]
    lines = [
        *by_month.pop(month, []),
        *worked_out(session, viewer, month, entered),
    ]
    earlier = [
        EarlierMonthOut(month=each, lines=month_lines)
        for each, month_lines in by_month.items()
    ]
    return lines, earlier


def to_pay_summary(
    lines: list[ToPayLine], earlier: list[EarlierMonthOut]
) -> ToPaySummaryOut:
    """What is left of all the bills ``still_owed`` answers, and how many.

    Args:
        lines: The month's lines.
        earlier: The earlier months' lines.

    Returns:
        Their total and number (Phase 5, B74).
    """
    every_line = [*lines, *(line for each in earlier for line in each.lines)]
    return ToPaySummaryOut(
        total=sum((line.amount for line in every_line), Decimal("0.00")),
        count=len(every_line),
    )


def bills_to_pay(
    session: Session, viewer: Membership, month: date, now: datetime
) -> BillsToPayOut:
    """What the home still owes in a month, and what it can pay it with (B13).

    Args:
        session: The database session.
        viewer: Who is asking.
        month: The 1st of the month.
        now: The current time.

    Returns:
        What is left of the month's bills and the earlier ones, and in all.

    Raises:
        HTTPException: 400 for a month the page doesn't offer.
    """
    home = session.get_one(Home, viewer.home_id)
    months = check_month(home.first_month, home_today(session, home.id, now), month)
    lines, earlier = still_owed(session, viewer, month)
    total = to_pay_summary(lines, earlier).total
    # Every holder's home fund cash, until Phase 7 sets some aside (B15).
    home_fund = fund_by_kind(session, home.id, FundKind.HOME)
    held, _ = cash_of(session, [home_fund.id])
    free = sum(held.values(), Decimal("0.00"))
    return BillsToPayOut(
        month=month,
        months=months,
        lines=lines,
        earlier=earlier,
        total=total,
        free_to_spend=free,
        short_by=total - free if total > free else None,
        can_pay=holds_any_fund(session, viewer),
    )


def record_return(
    session: Session,
    recorder: Membership,
    entry_id: uuid.UUID,
    data: ReturnIn,
    now: datetime,
) -> tuple[SavedEntryOut, bool]:
    """Record something bought given back to the shop (Phase 5, B34–B38; FR-102).

    Its amount is the money back (returned - taken). The payer's pocket part
    gets it first; the rest goes back to the cash that paid the shared part,
    once confirmed. A member's waits for the owner or a manager; theirs is
    saved confirmed (FR-75). Capped at what is left of the entry, under a
    lock on its row, so two at once can't both pass (B35).

    Args:
        session: The database session.
        recorder: Who records it: who paid, the owner or a manager.
        entry_id: The entry it gives back part of.
        data: The return.
        now: The current time.

    Returns:
        The saved return, and True when it was saved now, False for a retry.

    Raises:
        HTTPException: 404 for another home's entry or receipt; 403 for
            anyone else; 409 for an id saved with other details; 400 for an
            entry that isn't confirmed groceries or a bill paid on the spot,
            a day before the entry or after today, a receipt not ready or
            already used, more than is left, or more taken than returned.
    """
    # Two sends of one return wait for each other on its entry's row, so the
    # second finds the first's return (NFR-08).
    original = get_entry(session, recorder.home_id, entry_id, lock=True)
    if not may_return(original, recorder):
        raise HTTPException(403, NOT_PAYER_RETURN)
    saved = session.get(Entry, data.id)
    if saved is not None:
        if not same_entry(
            saved,
            home_id=recorder.home_id,
            kind=EntryKind.RETURN,
            original_id=original.id,
            occurred_on=data.occurred_on,
            returned=data.returned,
            taken=data.taken,
            receipt_id=data.receipt_id,
        ):
            raise HTTPException(409, ID_USED)
        return saved_out(
            session, saved, entry_out(session, saved, recorder), recorder
        ), False
    if not returnable(original):
        raise HTTPException(400, NOT_RETURNABLE)
    check_paid_by_open_fund(session, original)
    if pending_corrections(session, [original]):
        raise HTTPException(400, CORRECTION_PENDING)
    check_entry_date(session, recorder.home_id, data.occurred_on, now, "A return")
    if data.occurred_on < original.occurred_on:
        raise HTTPException(400, RETURN_BEFORE_ENTRY)
    receipts = [
        data.receipt_id,
        *([data.taken_receipt_id] if data.taken_receipt_id else []),
    ]
    for receipt_id in receipts:
        ready_attachment(
            session, recorder.home_id, receipt_id, AttachmentPurpose.RECEIPT
        )
        if is_receipt(session, receipt_id):
            raise HTTPException(400, RECEIPT_USED)
    if data.receipt_id == data.taken_receipt_id:
        raise HTTPException(400, RECEIPT_USED)
    if data.returned > left_to_return(session, original):
        raise HTTPException(400, MORE_THAN_LEFT_TO_RETURN)
    if data.taken > data.returned:
        raise HTTPException(400, TAKEN_ABOVE_RETURNED)
    money_back = data.returned - data.taken
    # The pocket gets its money back first; the rest goes back to the cash
    # that paid the shared part (FR-102).
    pocket_back = min(money_back, pocket_left(session, original))
    shared = money_back > pocket_back
    entry = Entry(
        id=data.id,
        home_id=recorder.home_id,
        kind=EntryKind.RETURN,
        original_id=original.id,
        occurred_on=data.occurred_on,
        amount=money_back,
        pocket_part=pocket_back,
        shared_from=original.shared_from if shared else None,
        fund_id=original.fund_id if shared else None,
        member_id=original.member_id,
        note=data.note,
        receipt_id=data.receipt_id,
        # Confirmed by whoever confirms its entry's kind (FR-75).
        status=EntryStatus.CONFIRMED if recorder.role in STAFF else EntryStatus.WAITING,
        created_by=recorder.id,
        returned=data.returned,
        taken=data.taken,
        taken_receipt_id=data.taken_receipt_id,
        return_reason=data.reason,
    )
    session.add(entry)
    session.commit()
    out = entry_out(session, entry, recorder)
    return saved_out(session, entry, out, recorder), True


def returnable(entry: Entry) -> bool:
    """Whether something of an entry can go back to the shop (B38, FR-102).

    Confirmed groceries and bills paid on the spot; a bill the home owes
    isn't returned to a shop.

    Args:
        entry: The entry.

    Returns:
        True when it can.
    """
    bought = entry.kind == EntryKind.GROCERY or (
        entry.kind == EntryKind.BILL and entry.bill_id is None
    )
    return bought and entry.status == EntryStatus.CONFIRMED


def may_return(entry: Entry, viewer: Membership) -> bool:
    """Whether ``viewer`` may record a return of ``entry`` (B34, FR-102).

    Who paid for it, the owner or a manager.

    Args:
        entry: The entry.
        viewer: Who is asking.

    Returns:
        True when they may.
    """
    return entry.member_id == viewer.id or viewer.role in STAFF


def left_to_return(session: Session, entry: Entry) -> Decimal:
    """What of an entry can still go back to the shop (Phase 5, B35).

    Args:
        session: The database session.
        entry: The groceries or bill paid.

    Returns:
        The value left, ৳0 when all of it went back.
    """
    returned, _ = returns_so_far(session, entry)
    return entry.amount - returned


def pocket_left(session: Session, entry: Entry) -> Decimal:
    """What of an entry's pocket part its returns haven't given back (B37).

    Args:
        session: The database session.
        entry: The groceries or bill paid.

    Returns:
        The pocket part left, ৳0 when its returns used it up.
    """
    _, pocket_back = returns_so_far(session, entry)
    return entry.pocket_part - pocket_back


def returns_so_far(session: Session, entry: Entry) -> tuple[Decimal, Decimal]:
    """What an entry's waiting and confirmed returns gave back (B35, B37).

    A rejected or withdrawn return gave back nothing.

    Args:
        session: The database session.
        entry: The groceries or bill paid.

    Returns:
        The value given back to the shop, and the pocket part given back.
    """
    returned, pocket_back = session.exec(
        select(func.sum(Entry.returned), func.sum(Entry.pocket_part)).where(
            Entry.original_id == entry.id,
            Entry.kind == EntryKind.RETURN,
            COUNTED,
        )
    ).one()
    return returned or Decimal(0), pocket_back or Decimal(0)


def correctable(entry: Entry) -> bool:
    """Whether an entry is of a kind and status corrections are for (B45).

    Args:
        entry: The entry.

    Returns:
        True for the version that counts of groceries, a bill paid or money
        put in.
    """
    return entry.kind in CORRECTED and entry.status == EntryStatus.CONFIRMED


def may_correct(entry: Entry, viewer: Membership) -> bool:
    """Whether ``viewer`` may correct ``entry`` (B39, B42, B45).

    Whose entry it is, whoever recorded it; the owner or a manager.

    Args:
        entry: The entry.
        viewer: Who is asking.

    Returns:
        True when they may.
    """
    return entry.member_id == viewer.id or viewer.role in STAFF


def record_correction(
    session: Session,
    sender: Membership,
    entry_id: uuid.UUID,
    data: CorrectionIn,
    now: datetime,
) -> tuple[SavedEntryOut, bool]:
    """Correct a confirmed entry with a new version of it (Phase 5, B39; FR-103).

    A member's waits for whoever confirms its kind; until then the entry it
    corrects counts as it was. The owner's or a manager's counts at once
    (B42).

    Args:
        session: The database session.
        sender: Who corrects it.
        entry_id: The entry, as it counts now.
        data: The entry's new values, and why.
        now: The current time.

    Returns:
        The new version, and True when it was saved now, False for a retry.

    Raises:
        HTTPException: 404 for another home's entry or receipt; 403 for a
            member correcting someone else's; 409 for an id saved with other
            details, an entry that can't be corrected, or one whose correction
            waits; 400 as when it was saved, for a new amount with the old
            receipt, or for a member changing where it was paid from.
    """
    # Two sends of one correction wait for each other on its entry's row, so
    # the second finds the first's (NFR-08).
    entry, parts = lock_expense(session, sender.home_id, entry_id)
    if not may_correct(entry, sender):
        raise HTTPException(403, NOT_YOUR_CORRECTION)
    amount = data.amount if isinstance(data, FundInCorrectionIn) else data.total
    # The date is the whole expense's: a part keeps it (B169).
    is_part = isinstance(data, PartCorrectionIn)
    occurred_on = entry.occurred_on if is_part else data.occurred_on
    saved = session.get(Entry, data.id)
    if saved is not None:
        if not same_entry(
            saved,
            home_id=sender.home_id,
            original_id=entry.original_id or entry.id,
            occurred_on=occurred_on,
            amount=amount,
            receipt_id=data.receipt_id,
        ):
            raise HTTPException(409, ID_USED)
        return saved_out(
            session, saved, entry_out(session, saved, sender), sender
        ), False
    if not correctable(entry):
        raise HTTPException(409, NOT_CORRECTABLE)
    if is_part and entry.split_id is None:
        raise HTTPException(400, NOT_IN_PARTS)
    if not is_part and entry.split_id is not None:
        raise HTTPException(400, PART_KEEPS_THE_REST)
    if not is_part and data.kind != entry.kind:
        raise HTTPException(409, OTHER_KIND)
    if entry.id in returned_entries(session, [entry.id]):
        raise HTTPException(409, RETURNED_NOT_CORRECTED)
    if pending_corrections(session, [entry]):
        raise HTTPException(409, CORRECTION_WAITING)
    check_entry_date(session, sender.home_id, occurred_on, now, "A correction")
    if isinstance(data, FundInCorrectionIn):
        fund = session.get_one(Fund, entry.fund_id)
        # Its holder's row before the fund's, as money put in (B134).
        assert entry.holder_id is not None
        get_member(session, sender.home_id, entry.holder_id, lock=True)
        check_open(session, fund)
        check_payment(fund, data.paid_for, data.method)
    else:
        # The payer's row before the fund's too, and as when saved (B22).
        get_member(session, sender.home_id, entry.member_id, lock=True)
        check_paid_by_open_fund(session, entry)
    if isinstance(data, BillCorrectionIn):
        check_bill_correction(session, entry, data)
    if data.receipt_id != entry.receipt_id:
        ready_attachment(
            session, sender.home_id, data.receipt_id, AttachmentPurpose.RECEIPT
        )
        if is_receipt(session, data.receipt_id):
            raise HTTPException(400, RECEIPT_USED)
    elif amount != entry.amount and sender.role not in STAFF:
        # Only a member's new amount needs a new receipt (B42).
        raise HTTPException(400, NEW_RECEIPT_NEEDED)
    # The owner's or a manager's counts at once (B42), and may change where
    # it was paid from, the cap checked without the version it replaces.
    staff = sender.role in STAFF
    shared, fund_id, source = (
        entry.amount - entry.pocket_part,
        entry.fund_id,
        entry.shared_from,
    )
    if not staff:
        if not keeps_source(entry, data):
            raise HTTPException(400, KEEPS_SOURCE)
    elif isinstance(data, FundInCorrectionIn):
        check_holder(session, entry, data.holder_id)
    else:
        payer = session.get_one(Membership, entry.member_id)
        shared, fund_id, source = spend(session, sender.home_id, payer, data, entry)
        corrected = Paid(payer.id, amount, amount - shared, source, fund_id)
        others = [part for part in parts if part is not entry]
        if part_key(corrected) in [part_key(part) for part in others]:
            raise HTTPException(400, twice_text(session, payer, corrected))
    holder_id = data.holder_id if isinstance(data, FundInCorrectionIn) else None
    check_correction(session, entry, amount, holder_id)
    correction = Entry(
        id=data.id,
        home_id=sender.home_id,
        kind=entry.kind,
        # Every version names the first one (data model, 22 Dec).
        original_id=entry.original_id or entry.id,
        split_id=entry.split_id,
        occurred_on=occurred_on,
        amount=amount,
        pocket_part=amount - shared,
        shared_from=source,
        fund_id=fund_id,
        member_id=entry.member_id,
        holder_id=entry.holder_id,
        bill_id=entry.bill_id,
        bill_category_id=entry.bill_category_id,
        paid_to_contact_id=entry.paid_to_contact_id,
        receipt_id=data.receipt_id,
        status=EntryStatus.CONFIRMED if staff else EntryStatus.WAITING,
        created_by=sender.id,
    )
    lines = [] if isinstance(data, FundInCorrectionIn) else sent_lines(data)
    if isinstance(data, PartCorrectionIn):
        # The items stay on the first part, for them all (B163).
        correction.note = entry.note
    elif isinstance(data, GroceryCorrectionIn):
        correction.note = data.items
    elif isinstance(data, BillCorrectionIn):
        correction.note = data.note
        correction.bill_category_id = data.bill_category_id or entry.bill_category_id
    else:
        correction.paid_for, correction.note = data.paid_for, data.note
        correction.method = data.method
        correction.transaction_ref = data.transaction_ref
        correction.holder_id = data.holder_id
    if isinstance(data, PaidToFields):
        correction.paid_to_contact_id = payee_of(
            session, sender, data, entry.paid_to_contact_id, now
        )
    if staff:
        replace_version(session, correction, sender)
    session.add(correction)
    replace_items(session, correction.id, lines)
    old_lines = lines_of(session, items_id(entry))
    old = version_values(session, entry, old_lines)
    new = version_values(session, correction, old_lines if is_part else lines)
    changed = [
        field for field in EntryField if field in new and new[field] != old[field]
    ]
    history.record_change(
        session,
        home_id=correction.home_id,
        changed_by=sender.id,
        entity=ChangeEntity.ENTRY,
        entity_id=correction.id,
        action=ChangeAction.CREATE,
        old_values={field: old[field] for field in changed},
        new_values={field: new[field] for field in changed},
        reason=data.reason,
    )
    session.commit()
    out = entry_out(session, correction, sender)
    return saved_out(session, correction, out, sender, [entry.fund_id]), True
