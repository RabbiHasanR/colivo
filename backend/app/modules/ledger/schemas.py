"""What the ledger's endpoints take and answer (Phase 4)."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.schemas import ShortText
from app.modules.accounts.contact import phone_alone
from app.modules.accounts.models import Role
from app.modules.bills.models import BillClass, StartingBill
from app.modules.bills.schemas import BillPaidToOut, NewBillIn
from app.modules.contacts.models import HomeContactKind
from app.modules.ledger.constants import (
    FUND_NAME_MAX,
    ITEM_NAME_MAX,
    ITEMS_MAX,
    NOTE_MAX,
    OWED_BILL_NO_ITEMS,
    PARTS_ADD_UP,
    PARTS_MAX,
    TRANSACTION_REF_MAX,
    TRANSACTION_WITHOUT_METHOD,
    WORDS_NOT_GENERAL,
)
from app.modules.ledger.models import (
    DeleteReason,
    EntryKind,
    EntryStatus,
    FundKind,
    PaidFor,
    PaymentMethod,
    RejectReason,
    ReturnReason,
    SharedFrom,
)

FUND_WITH_ITS_MONEY = "Send the fund with its money, and none with the pocket."

# An amount of money moved: above ৳0, to the paisa, fits numeric(12,2).
Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
# A part of an amount: ৳0 or more, to the paisa.
Part = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
# Groceries' items, a note or a reject note: 1 to 200 characters, trimmed.
Note = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NOTE_MAX)
]
# A payment's transaction ID: 1 to 40 characters, trimmed (B3).
TransactionRef = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=TRANSACTION_REF_MAX
    ),
]
# A grocery item's name: 1 to 100 characters, trimmed.
ItemName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=ITEM_NAME_MAX),
]
# A new fund's name: 1 to 40 characters, trimmed (Phase 5, B130).
FundName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=FUND_NAME_MAX),
]


# What Expenses' tabs and Status filter choose from (Phase 5, B83).
ExpenseKind = Literal[EntryKind.GROCERY, EntryKind.BILL]
ListedStatus = Literal[
    EntryStatus.WAITING,
    EntryStatus.CONFIRMED,
    EntryStatus.REJECTED,
    EntryStatus.WITHDRAWN,
]


class LineIn(BaseModel):
    """One grocery item and its price (B38)."""

    name: ItemName
    price: Amount


class PaidFrom(StrEnum):
    """Whose money paid an expense: the last two are a fund's (Phase 5, B145)."""

    POCKET = "pocket"
    # The cash of the fund that the payer holds (BR-23).
    HELD = "held"
    # Money of the fund that a holder gave the payer (FR-69).
    GIVEN = "given"


@dataclass(frozen=True)
class ExpenseFilters:
    """Expenses' filters, any of them none: who paid, paid from, status (B83).

    Paid from is whose money it was, or the fund whose cash a holder spent
    (Phase 5, B148).
    """

    member_id: uuid.UUID | None = None
    source: Literal[PaidFrom.POCKET, PaidFrom.GIVEN] | None = None
    fund: uuid.UUID | None = None
    status: ListedStatus | None = None


@dataclass(frozen=True)
class MoveFilters:
    """Funds' filters, any of them none: the fund, who paid or got it (B105)."""

    fund: uuid.UUID | None = None
    member_id: uuid.UUID | None = None


class NewPaidToIn(BaseModel):
    """Someone new to pay, saved to Contacts as Other (Phase 5, B101)."""

    name: ShortText
    phone: Annotated[str, AfterValidator(phone_alone)] | None = None


class PaidToFields(BaseModel):
    """Whom something is paid, or owed, to (FR-111; Phase 5, B99 to B102).

    Left out, it is the bill's usual contact, or stays as it was in an edit or a
    correction; sent as none, it is no one.
    """

    paid_to_contact_id: uuid.UUID | None = None
    # Instead of a contact, from the owner or a manager.
    new_paid_to: NewPaidToIn | None = None

    @model_validator(mode="after")
    def one_payee(self) -> Self:
        """Check that a contact and someone new aren't both sent (B101).

        Returns:
            The same fields.

        Raises:
            ValueError: When both are.
        """
        if self.paid_to_contact_id is not None and self.new_paid_to is not None:
            raise ValueError("Send a contact or someone new, not both.")
        return self


class SpendFields(PaidToFields):
    """How much was spent and from where, with a split with the pocket (FR-69, FR-98).

    Groceries and bills paid share these rules.
    """

    # The whole amount, or priced items instead, whose sum it is (B38).
    amount: Amount | None = None
    lines: Annotated[list[LineIn], Field(min_length=1, max_length=ITEMS_MAX)] | None = (
        None
    )
    paid_from: PaidFrom
    # The fund whose cash, held or given, paid; none for the pocket (B145).
    fund_id: uuid.UUID | None = None
    # A shared source and the payer's pocket together, in one entry (FR-69).
    with_pocket: bool = False
    # How much of it the shared source pays; none means all the payer holds.
    shared_part: Part | None = None

    @property
    def total(self) -> Decimal:
        """The whole amount: the one typed, or the sum of the items' prices (B38)."""
        if self.lines is None:
            return self.amount or Decimal(0)
        return sum((line.price for line in self.lines), Decimal(0))

    @model_validator(mode="after")
    def fund_unless_the_pocket(self) -> Self:
        """Check that a fund's money names its fund, and the pocket none (B145).

        Returns:
            The same fields.

        Raises:
            ValueError: For either.
        """
        if (self.paid_from == PaidFrom.POCKET) != (self.fund_id is None):
            raise ValueError(FUND_WITH_ITS_MONEY)
        return self

    @model_validator(mode="after")
    def split_with_the_pocket(self) -> Self:
        """Check that a split stays within the total (B21).

        Returns:
            The same fields.

        Raises:
            ValueError: For the pocket with itself, a shared part without the
                pocket, or a shared part above the total.
        """
        if self.with_pocket and self.paid_from == PaidFrom.POCKET:
            raise ValueError("The pocket is split with a shared source.")
        if self.shared_part is not None:
            if not self.with_pocket:
                raise ValueError("A shared part is sent with the pocket.")
            if self.shared_part > self.total:
                raise ValueError("The shared part can't be more than the total.")
        return self


class PartIn(BaseModel):
    """What one person paid of an expense, from one place (Phase 5, B157)."""

    # None means me.
    member_id: uuid.UUID | None = None
    paid_from: PaidFrom
    fund_id: uuid.UUID | None = None
    amount: Amount

    @model_validator(mode="after")
    def fund_unless_the_pocket(self) -> Self:
        """Check that a fund's money names its fund, and the pocket none (B145).

        Returns:
            The same part.

        Raises:
            ValueError: For either.
        """
        if (self.paid_from == PaidFrom.POCKET) != (self.fund_id is None):
            raise ValueError(FUND_WITH_ITS_MONEY)
        return self


# What one payer's expense says, which its parts say instead (B158).
ONE_PAYER = {"member_id", "paid_from", "fund_id", "with_pocket", "shared_part"}


class PartsFields(SpendFields):
    """An expense saved new or edited: one payer's, or its parts (Phase 5, B157).

    Listed before the other base of a body, as ``paid_from`` may be left out.
    """

    paid_from: PaidFrom = PaidFrom.POCKET
    # An edit may leave one, to say who it is.
    parts: Annotated[list[PartIn], Field(min_length=1, max_length=PARTS_MAX)] | None = (
        None
    )

    @model_validator(mode="after")
    def one_payer_or_parts(self) -> Self:
        """Check it says who paid one way, and that its parts add up (B158).

        Returns:
            The same expense.

        Raises:
            ValueError: For both ways or neither, or another sum.
        """
        one_payer = ONE_PAYER & self.model_fields_set
        if self.parts is None:
            if "paid_from" not in one_payer:
                raise ValueError("Send where it was paid from, or its parts.")
        elif one_payer:
            raise ValueError("Send one payer or the parts, not both.")
        elif sum(part.amount for part in self.parts) != self.total:
            raise ValueError(PARTS_ADD_UP)
        return self


class GroceryFields(SpendFields):
    """What groceries are: saved new, or edited while they wait (B1, B41)."""

    occurred_on: date
    # The items written out, with the amount.
    items: Note | None = None
    receipt_id: uuid.UUID

    @model_validator(mode="after")
    def written_out_or_priced(self) -> Self:
        """Check the groceries' form: an amount and items, or priced items (B38).

        Returns:
            The same groceries.

        Raises:
            ValueError: For both an amount and items, or neither.
        """
        written_out = self.amount is not None and self.items is not None
        if written_out == (self.lines is not None) or (
            self.lines is not None and (self.amount, self.items) != (None, None)
        ):
            raise ValueError("Send the amount and items, or priced items.")
        return self


class GroceryIn(PartsFields, GroceryFields):
    """Groceries someone bought (FR-74, FR-75)."""

    # Made by the client, so a retried save never counts twice (NFR-08).
    id: uuid.UUID
    # Who bought them; none means me. Only the owner and managers name another.
    member_id: uuid.UUID | None = None
    parts: Annotated[list[PartIn], Field(min_length=2, max_length=PARTS_MAX)] | None = (
        None
    )


class GroceryEditIn(PartsFields, GroceryFields):
    """Waiting groceries as edited (B41, FR-103).

    With no parts the buyer stays; with them, whoever they name (Phase 5, B165).
    """

    kind: Literal["grocery"]
    # Why they were edited, for the history.
    reason: Note | None = None


class FundInFields(BaseModel):
    """What money put in is: saved new, or edited while it waits (B1, B8)."""

    occurred_on: date
    amount: Amount
    receipt_id: uuid.UUID
    # What money paid into the home fund is for; none for the grocery fund.
    paid_for: PaidFor | None = None
    # What a general payment is for, in the member's own words (Phase 5, B66).
    note: Note | None = None
    # How it was paid, and a bKash, Nagad or bank transaction ID (FR-16).
    method: PaymentMethod | None = None
    transaction_ref: TransactionRef | None = None

    @model_validator(mode="after")
    def check_transaction_method(self) -> Self:
        """Refuse a transaction ID that names no method (B3)."""
        if self.transaction_ref is not None and self.method is None:
            raise ValueError(TRANSACTION_WITHOUT_METHOD)
        return self

    @model_validator(mode="after")
    def check_own_words(self) -> Self:
        """Refuse words with any purpose but a general one (Phase 5, B66)."""
        if self.note is not None and self.paid_for != PaidFor.GENERAL:
            raise ValueError(WORDS_NOT_GENERAL)
        return self


class FundNameIn(BaseModel):
    """A new fund's name: "New sofa" (Phase 5, B127, B133)."""

    name: FundName


class FundInIn(FundInFields):
    """Money a member put into a fund, received by a holder (FR-68).

    Into one of the home's funds, or a new one saved with it (Phase 5, B127).
    """

    # Made by the client, so a retried save never counts twice (NFR-08).
    id: uuid.UUID
    fund_id: uuid.UUID | None = None
    new_fund: FundNameIn | None = None
    # Who gave it, credited with it; none means me.
    member_id: uuid.UUID | None = None
    # Who got it and holds it from now on; none means me.
    holder_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def into_one_fund(self) -> Self:
        """Refuse money put in no fund, or in two (Phase 5, B127)."""
        if (self.fund_id is None) == (self.new_fund is None):
            raise ValueError("Send the fund, or a new fund.")
        return self


class FundInEditIn(FundInFields):
    """Waiting money put in as edited: whose money it is never changes (B8)."""

    kind: Literal["fund_in"]
    # Who got it: one of the fund's holders.
    holder_id: uuid.UUID
    # Why it was edited, for the history.
    reason: Note | None = None


class GiveIn(BaseModel):
    """Money a holder gives a member from the cash they hold (FR-69, FR-71).

    Any fund's, for a bill the home owes, for something else in the giver's own
    words, or naming nothing, for groceries (Phase 5, B143).
    """

    # Made by the client, so a retried save never counts twice (NFR-08).
    id: uuid.UUID
    fund_id: uuid.UUID
    # The shopper, or who will pay the bill.
    member_id: uuid.UUID
    occurred_on: date
    amount: Amount
    # What it is for: a bill the home owes, its own words ("Plumber"), or a
    # new bill saved to our bills with it (B69). At most one of them; none is
    # for groceries.
    bill_id: uuid.UUID | None = None
    note: Note | None = None
    new_bill: NewBillIn | None = None

    @property
    def words(self) -> str | None:
        """What it is for when that isn't a bill the home owes: a new bill's name."""
        return self.new_bill.name if self.new_bill is not None else self.note

    @model_validator(mode="after")
    def for_one_thing(self) -> Self:
        """Refuse money given for two things at once (Phase 5, B67)."""
        if [self.bill_id, self.note, self.new_bill].count(None) < 2:
            raise ValueError("Send the bill, what the money is for or a new bill.")
        return self


class RefundIn(BaseModel):
    """Money the home pays a member back, from the payer's cash of a fund (FR-17)."""

    # Made by the client, so a retried save never counts twice (NFR-08).
    id: uuid.UUID
    # Any fund the payer holds cash of (Phase 5, B124).
    fund_id: uuid.UUID
    member_id: uuid.UUID
    occurred_on: date
    amount: Amount
    method: PaymentMethod
    transaction_ref: TransactionRef | None = None
    receipt_id: uuid.UUID


class HandoverFrom(StrEnum):
    """Which cash of the sender is handed over."""

    # The fund cash they hold, handed to another holder (FR-105).
    HELD = "held"
    # Money given for groceries, handed back (FR-69).
    GIVEN = "given"


class HandoverIn(BaseModel):
    """Cash handed to a holder of the fund, who confirms it (FR-105)."""

    # Made by the client, so a retried save never counts twice (NFR-08).
    id: uuid.UUID
    fund_id: uuid.UUID
    # The other fund, when the owner or a manager moves cash into it, or a new
    # one saved with it (Phase 5, B127); neither for the same fund.
    to_fund_id: uuid.UUID | None = None
    new_fund: FundNameIn | None = None
    # Who gets it.
    holder_id: uuid.UUID
    # `from` is a Python keyword.
    source: HandoverFrom = Field(alias="from")
    occurred_on: date
    amount: Amount
    # An optional photo or screenshot of the handover.
    receipt_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def move_held_cash_to_the_other_fund(self) -> Self:
        """Check a move between funds is cash held, into the other fund (B31).

        Returns:
            The same handover.

        Raises:
            ValueError: For money given moved, a move into the same fund, or
                one into two funds.
        """
        if self.to_fund_id is None and self.new_fund is None:
            return self
        if self.to_fund_id is not None and self.new_fund is not None:
            raise ValueError("Cash moves into one fund.")
        if self.source != HandoverFrom.HELD:
            raise ValueError("Only cash held moves between the funds.")
        if self.to_fund_id == self.fund_id:
            raise ValueError("Cash moves into the other fund.")
        return self


class ConfirmEntryIn(BaseModel):
    """Which version of the entry its confirmer saw (B77)."""

    updated_at: AwareDatetime


class RejectIn(BaseModel):
    """Why an entry is rejected, and an optional note for the sender (FR-91)."""

    reason: RejectReason
    note: Note | None = None


class DeleteIn(BaseModel):
    """Why groceries are deleted, and an optional note (B42, FR-96)."""

    reason: DeleteReason
    note: Note | None = None


class MemberRef(BaseModel):
    """A member an entry names."""

    id: uuid.UUID
    name: str


class FundRef(BaseModel):
    """A fund as an answer names it (Phase 5, B131)."""

    id: uuid.UUID
    kind: FundKind
    # "Grocery fund", "Home fund" or the new fund's: clients make no names.
    name: str


class LineOut(BaseModel):
    """One grocery item and its price, as saved (B38)."""

    name: str
    price: Decimal


class HistoryAction(StrEnum):
    """What happened to an entry, in its history (B40)."""

    CREATED = "created"
    EDITED = "edited"
    # A rejected entry fixed and sent again by its sender (B28).
    SENT_AGAIN = "sent_again"
    # A new version of a confirmed entry, its changes and why (Phase 5, B40).
    CORRECTED = "corrected"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    DELETED = "deleted"
    # A bill the home owes taken away (B18).
    REMOVED = "removed"


class EntryField(StrEnum):
    """A field an edit changes: of groceries, money put in or a bill (B41, B8, B18)."""

    OCCURRED_ON = "occurred_on"
    AMOUNT = "amount"
    # The items written out.
    ITEMS = "items"
    # The priced items.
    LINES = "lines"
    RECEIPT = "receipt"
    # The form's Paid from, as `PaidFromOut`.
    PAID_FROM = "paid_from"
    SHARED_PART = "shared_part"
    # Who paid, from where and how much, as `PartPaidOut` (Phase 5, B165).
    PARTS = "parts"
    # Money put in: what for, how, its transaction ID, and who got it, by name.
    PAID_FOR = "paid_for"
    METHOD = "method"
    TRANSACTION_REF = "transaction_ref"
    HOLDER = "holder"
    # Groceries or a bill paid: whom they were paid to, by name.
    PAID_TO = "paid_to"
    # A bill paid on the spot, corrected: its bill category, by name.
    BILL_CATEGORY = "bill_category"
    # A bill the home owes: its due date and note.
    DUE_ON = "due_on"
    NOTE = "note"


class PaidFromOut(BaseModel):
    """What an expense was paid from, before or after a change (Phase 5, B152)."""

    paid_from: PaidFrom
    # The fund whose cash, held or given, paid; none for the pocket.
    fund: FundRef | None
    # The payer's pocket paid a part too.
    with_pocket: bool


class PartPaidOut(BaseModel):
    """One part of an expense, before or after a change (Phase 5, B165)."""

    member: str
    paid_from: PaidFrom
    fund: FundRef | None
    amount: Decimal


class ChangeOut(BaseModel):
    """One field an edit changed: its old and new value (B41)."""

    field: EntryField
    old: str | list[LineOut] | list[PartPaidOut] | PaidFromOut | None
    new: str | list[LineOut] | list[PartPaidOut] | PaidFromOut | None


class HistoryOut(BaseModel):
    """One row of an entry's history, latest first (B40, FR-27)."""

    at: datetime
    # Who did it.
    by: str
    action: HistoryAction
    # What an edit changed; none for the others.
    changes: list[ChangeOut] = []
    # Why it was rejected or deleted.
    reason: RejectReason | DeleteReason | None = None
    # The note of a rejection or a delete, or why an edit was made.
    note: str | None = None


class FundCashOut(BaseModel):
    """What a payer can spend of one fund: held, and given to them (B144, B145)."""

    fund_id: uuid.UUID
    # Not counting what a give, a handover or a refund locks.
    held: Decimal
    given: Decimal


class SpendableOut(BaseModel):
    """What a payer can spend on an expense they change (B41; Phase 5, B147).

    The expense's own shared part counts as not spent.
    """

    # The open funds, as Paid from lists them.
    funds: list[FundRef]
    # Those they have money of.
    cash: list[FundCashOut]


class MemberSpendableOut(BaseModel):
    """Someone who can pay, and what they can spend (B60; Phase 5, B147)."""

    id: uuid.UUID
    name: str
    # The funds they have money of; none for someone with nothing.
    cash: list[FundCashOut]


class WhoCanPayOut(BaseModel):
    """Who can pay an expense, and from what (Phase 5, B147)."""

    # The open funds, named once: the grocery fund, the home fund, then A to Z.
    funds: list[FundRef]
    # Every current member, A to Z.
    members: list[MemberSpendableOut]


class BillCategoryRef(BaseModel):
    """The bill category a bill or a bill paid is for."""

    id: uuid.UUID
    name: str
    bill_class: BillClass
    # Household or Landlord rent, whatever the home calls them.
    starting: StartingBill | None


class BillRef(BaseModel):
    """The bill a bill paid pays, or money given is for (B16, B23)."""

    id: uuid.UUID
    # What it shows by: a one-off bill's own name (Phase 5, B57).
    name: str
    month: date
    due_on: date | None
    note: str | None


class PaidToRef(BaseModel):
    """Whom a bill was paid to (FR-111)."""

    id: uuid.UUID
    name: str


class PayeeOut(BaseModel):
    """Whom an expense can be paid to: only what a drop-down shows (B107)."""

    id: uuid.UUID
    name: str
    kind: HomeContactKind


class BillChoiceOut(BaseModel):
    """One of our bills, as Add expense's Bill list needs it (Phase 5, B107)."""

    id: uuid.UUID
    name: str
    # What it is, for the bills every home starts with.
    starting: StartingBill | None
    # Whom it is usually paid to; none when no one is, or they left.
    paid_to: PayeeOut | None


class ChoicesOut(BaseModel):
    """What Add expense and the edit forms choose from, each A to Z (B107)."""

    payees: list[PayeeOut]
    bills: list[BillChoiceOut]


class PendingCorrectionOut(BaseModel):
    """A correction of an entry that waits, for "Correction pending · ৳430"."""

    id: uuid.UUID
    amount: Decimal


class PartOut(BaseModel):
    """One part of an expense paid by several people (Phase 5, B167)."""

    id: uuid.UUID
    member: MemberRef
    amount: Decimal
    pocket_part: Decimal
    shared_from: SharedFrom | None
    fund: FundRef | None
    # From its confirmed returns.
    money_back: Decimal
    pending_correction: PendingCorrectionOut | None


class SplitOut(BaseModel):
    """An expense paid by several people, all of it (Phase 5, B167, B168)."""

    # The parts' sum, and what of it the filters keep: all of it with none.
    amount: Decimal
    kept: Decimal
    parts: list[PartOut]


class EntryRowOut(BaseModel):
    """An entry in a month's list: what its row shows and acts on (Phase 5, B75)."""

    id: uuid.UUID
    kind: EntryKind
    occurred_on: date
    amount: Decimal
    # The buyer's own money, credited to them (BR-6).
    pocket_part: Decimal
    # Which cash paid the rest; none when all pocket.
    shared_from: SharedFrom | None
    # Which fund's cash moved; none for groceries all from the pocket.
    fund: FundRef | None
    # A handover's other fund, which the cash moves into.
    to_fund: FundRef | None
    member: MemberRef
    # Who received money put in.
    holder: MemberRef | None
    # Groceries' items written out, or what a payment is for in its own words.
    note: str | None
    # Or their priced items, in order (B38).
    lines: list[LineOut] = []
    status: EntryStatus
    # Who entered it.
    created_by: str
    # The version on screen, which confirming names (B77).
    updated_at: datetime
    reject_reason: RejectReason | None
    reject_note: str | None
    # What a payment into a fund is for (B1).
    paid_for: PaidFor | None
    # A bill paid: its bill category.
    bill_category: BillCategoryRef | None
    # What the bill paid, or that money was given for, shows by: a one-off
    # bill's own name (Phase 5, B57).
    bill_name: str | None
    # The bill it pays; none on the spot.
    bill: BillRef | None
    # A return: the entry it gives back part of (FR-102). A correction: the
    # first version (B39).
    original_id: uuid.UUID | None
    # Groceries' or a bill paid's money back from their confirmed returns,
    # for "Returned ৳450" (Phase 5, B36); none for other kinds.
    money_back: Decimal | None
    # Whose turn it is to confirm money given, put in or handed over (B67);
    # none for groceries and once decided.
    waiting_for: MemberRef | None
    # What the one asking may do with it.
    can_confirm: bool
    can_withdraw: bool
    # The correction of it that waits, on the version that counts now
    # (Phase 5, B39); none when none waits.
    pending_correction: PendingCorrectionOut | None = None
    # The whole expense this is one part of (Phase 5, B167); none when one
    # person paid it.
    split: SplitOut | None = None


class WaitingRowOut(EntryRowOut):
    """A row that waits, among a fund's (Phase 5, B118)."""

    # A correction: the amount of the version it replaces, for "৳340 →
    # ৳430" (B39); none for every other entry.
    previous_amount: Decimal | None = None


class EntryOut(WaitingRowOut):
    """One entry in full, as everyone in the home sees it on its page."""

    # The amount's part that isn't the pocket's; 0 when all pocket.
    shared_part: Decimal
    receipt_id: uuid.UUID | None
    # The role who entered it has now, and when they did.
    created_by_role: Role
    created_at: datetime
    # Who confirmed, rejected or withdrew it, and when.
    decided_by: str | None
    decided_at: datetime | None
    # Why it was deleted, and a note (B42).
    delete_reason: DeleteReason | None
    delete_note: str | None
    # How a payment into a fund was made, and its transaction ID (B1).
    method: PaymentMethod | None
    transaction_ref: str | None
    # Whom a bill was paid to.
    paid_to: PaidToRef | None
    # A return: the kind of its entry, for "returned ৳800 of a bill", the
    # value given back, the value taken instead with its receipt, and why
    # (FR-102).
    original_kind: EntryKind | None
    returned: Decimal | None
    taken: Decimal | None
    taken_receipt_id: uuid.UUID | None
    return_reason: ReturnReason | None
    # Whether the one asking may edit it while it waits, or delete it (B41,
    # B42).
    can_edit: bool
    can_delete: bool
    # Its history, latest first, in an answer about this one entry (B40);
    # none in lists.
    history: list[HistoryOut] | None = None
    # What the buyer can spend on it, for the one who may edit it (B41).
    spendable: SpendableOut | None = None
    # A 5-minute link to its receipt and the file's type, in an answer about
    # this one entry (B47); none in lists.
    receipt_url: str | None = None
    receipt_type: str | None = None
    # Groceries' or a bill paid's returns, the latest first, and what is
    # left to give back, in an answer about this one entry (Phase 5, B35);
    # none in lists and for other kinds.
    returns: list[EntryOut] | None = None
    left_to_return: Decimal | None = None
    # What of its pocket part its returns haven't given back, so the return
    # page says where money back goes (B37).
    pocket_left: Decimal | None = None
    # Whether the one asking may record a return of it (B38).
    can_return: bool = False
    # Whether the one asking may correct it (Phase 5, B39, B42, B45).
    can_correct: bool = False
    # Why nothing about an expense can change: the fund that paid it is closed
    # (Phase 5, B151).
    cant_change: str | None = None
    # A replaced version: the one that took its place (B46).
    replaced_by: uuid.UUID | None = None


class SpentOut(BaseModel):
    """What the home spent in a month: confirmed, less returns (Phase 5, B53)."""

    total: Decimal
    groceries: Decimal
    # Bills paid and household things, in the month they were paid.
    bills: Decimal


class ToPaySummaryOut(BaseModel):
    """How much a month still has to pay, and how many bills (Phase 5, B74)."""

    total: Decimal
    # The lines To pay lists, earlier months' and Estimated ones included.
    count: int


class EntriesOut(BaseModel):
    """A page of a month's groceries and bills paid, latest first (B6, B82)."""

    month: date
    entries: list[EntryRowOut]
    # Sent back for the next ones; none on the last page (Phase 5, B82).
    next_cursor: str | None
    # What the filters' expenses come to, whatever the kind; only on their
    # first page (Phase 5, B113).
    spent: SpentOut | None


class SummaryOut(BaseModel):
    """Expenses' cards, and who its Who paid filter lists (Phase 5, B84)."""

    month: date
    # The whole month's: a filter's come with its rows (B113).
    spent: SpentOut
    # What the month still has to pay, whatever the filters: To pay's total
    # and number of lines (B74).
    to_pay: ToPaySummaryOut
    # Everyone who paid one of the month's expenses, A to Z.
    payers: list[MemberRef]
    # The funds whose cash a holder paid one with, closed ones too (B148).
    funds: list[FundRef]


class FundTotalsOut(BaseModel):
    """What a fund took in, spent and refunded in a month (Phase 5, B120)."""

    fund_id: uuid.UUID
    # Money put in, once its holder confirmed it.
    put_in: Decimal
    # Its share of groceries and bills paid, from cash held and money given,
    # less what confirmed returns brought back (B62). A waiting one counts: its
    # cash has already left.
    spent: Decimal
    # Paid back to members, confirmed: never in what was spent (B71).
    refunded: Decimal
    # Moved in from other funds less what was moved out to them, confirmed;
    # below ৳0 when more went out (B137).
    moved: Decimal


class MovesOut(BaseModel):
    """A page of a month's money put in, given, handed over and refunded.

    Latest first (Phase 5, B76, B104).
    """

    month: date
    entries: list[EntryRowOut]
    # Sent back for the next ones; none on the last page.
    next_cursor: str | None
    # Everyone who paid or got money that month, A to Z: Funds' Person filter.
    people: list[MemberRef]
    # What the month came to in each fund, the grocery fund first, whatever the
    # filters; only on the first page (Phase 5, B120).
    totals: list[FundTotalsOut] | None


class InOutKind(StrEnum):
    """What a row of a fund's in and out is (Phase 5, B121)."""

    PUT_IN = "put_in"
    SPENT = "spent"
    GIVEN = "given"


class InOutRowOut(BaseModel):
    """A row of Home's "Grocery fund in and out" (B24; Phase 5, B121)."""

    # The entry's; for money given, the member's.
    id: uuid.UUID
    # For money given, the day of the month's latest.
    occurred_on: date
    kind: InOutKind
    # What was bought: the items, or the bill's name. For money given, what it
    # was for, none when it was all for groceries. None for money put in.
    what: str | None
    # Who put it in, spent it or was given it.
    who: str
    # Put in, or spent from the cash held; of money given, what the member
    # spent in the month.
    amount: Decimal
    # What the member has left of money given; none for other kinds.
    left: Decimal | None


class HolderRole(StrEnum):
    """Why someone holds a fund's cash (FR-65)."""

    OWNER = "owner"
    MANAGER = "manager"
    KEEPER = "keeper"


class HolderOut(BaseModel):
    """Someone who holds a fund's cash, and how much they hold now (B23, B30)."""

    id: uuid.UUID
    name: str
    role: HolderRole
    # All they hold now, a give, refund or handover still waiting included.
    cash: Decimal
    # Given or handed over, waiting for its receiver to confirm it: locked.
    locked: Decimal
    # What they can still spend, give or hand over: the cash, less what is locked.
    can_spend: Decimal
    # Who their waiting gives, refunds and handovers go to, A to Z.
    handing_to: list[MemberRef]


class PaidOut(BaseModel):
    """What a member paid for the home in a month: their own money (B58)."""

    # Both parts below, confirmed.
    total: Decimal
    # Put in a fund.
    fund: Decimal
    # Groceries' and bills' pocket parts (B22).
    pocket: Decimal
    # Of either, still waiting to be confirmed; not in the total.
    waiting: Decimal


class ShopperOut(BaseModel):
    """A member with money given to them left: grocery money, or for bills (B27)."""

    id: uuid.UUID
    name: str
    # What their latest money given from this fund was for: a bill the home
    # owes (B27), or its own words, "Plumber" (Phase 5, B62); neither for
    # grocery money.
    bill: BillRef | None
    given_for: str | None
    # Nothing spent since they got that money (Phase 5, B118).
    not_spent: bool
    # With them now, a hand-back still waiting included.
    left: Decimal
    # Handed back, waiting for the holder to confirm it: locked.
    handing_back: Decimal
    # What they can still spend: what is left, less what they hand back.
    can_spend: Decimal


class FundOut(BaseModel):
    """A fund, its keepers and who has its cash now (B12, B13; Phase 5, B118)."""

    id: uuid.UUID
    kind: FundKind
    name: str
    keepers: list[MemberRef]
    # All of it now: what its holders hold, and the money with shoppers.
    total: Decimal
    with_shoppers_total: Decimal
    # The grocery fund's holders hold under ৳500 (FR-70).
    running_low: bool
    # The keepers, then the owner and managers, each A to Z (B53).
    holders: list[HolderOut]
    # The members with money given to them left, A to Z.
    with_shoppers: list[ShopperOut]
    # Its money put in, given, refunded or handed over and not confirmed yet,
    # whatever its month, oldest first (B65; Phase 5, B63).
    waiting: list[WaitingRowOut]


class SavedEntryOut(EntryOut):
    """An entry just saved or decided, and what it changed (B61).

    So the page shows the new cash without reading the funds again.
    """

    # The funds it changed, as they are now; none when it is all from the pocket,
    # and for a new expense, as Expenses shows no funds (Phase 5, B93).
    funds: list[FundOut] | None
    # What the entry's month came to in those funds; none with them (Phase 5,
    # B120).
    totals: list[FundTotalsOut] | None
    # What its month spent, for groceries and bills paid; none for other kinds.
    spent: SpentOut | None
    # What its month still has to pay, for a bill paid (Phase 5, B93); none
    # for other kinds, which change no bill.
    to_pay: ToPaySummaryOut | None


class KeepersIn(BaseModel):
    """A fund's keepers from now on: the whole list (B13)."""

    membership_ids: list[uuid.UUID]


class BillIn(PaidToFields):
    """A bill the home owes, not paid yet (Phase 5, B10)."""

    # Made by the client, so a retried save is saved once (NFR-08).
    id: uuid.UUID
    # Its bill category, or a new one saved to our bills with it (B58).
    bill_category_id: uuid.UUID | None = None
    new_bill: NewBillIn | None = None
    # The month it is charged in: its 1st.
    month: date
    amount: Amount
    due_on: date | None = None
    # "October salary".
    note: Note | None = None
    # Nobody paid it yet, so parts are refused, not lost (Phase 5, B158).
    parts: None = None

    @field_validator("month")
    @classmethod
    def a_months_first(cls, month: date) -> date:
        """Refuse a month that isn't its 1st (B19).

        Returns:
            The month.

        Raises:
            ValueError: For any other day.
        """
        if month.day != 1:
            raise ValueError("A bill's month is its 1st.")
        return month

    @model_validator(mode="after")
    def of_one_bill(self) -> Self:
        """Check it names one of our bills or a new one (B58).

        Returns:
            The same bill.

        Raises:
            ValueError: For both, or neither.
        """
        if (self.bill_category_id is None) == (self.new_bill is None):
            raise ValueError("Send the bill category, or a new bill.")
        return self


class BillEditIn(PaidToFields):
    """A bill the home owes as changed: never below what is paid or waiting (B18)."""

    amount: Amount
    due_on: date | None = None
    note: Note | None = None
    # Why it was changed, for the history.
    reason: Note | None = None


class BillRemoveIn(BaseModel):
    """Why a bill the home owes is removed, for its history (B18)."""

    reason: Note | None = None


class BillStatus(StrEnum):
    """How much of a bill the home owes is paid (B12)."""

    NOT_PAID = "not_paid"
    PART_PAID = "part_paid"
    PAID = "paid"


class BillOut(BaseModel):
    """A bill the home owes, with what is paid, waiting and left (B12)."""

    id: uuid.UUID
    # What it shows by: a one-off bill's own name (Phase 5, B57).
    name: str
    bill_category: BillCategoryRef
    month: date
    amount: Decimal
    due_on: date | None
    note: str | None
    # Its category's Paid to now: name and primary phone (FR-111).
    paid_to: BillPaidToOut | None
    # Confirmed payments toward it, those waiting, and what neither covers.
    paid: Decimal
    waiting: Decimal
    left: Decimal
    status: BillStatus
    # Who added it.
    created_by: str
    removed_at: datetime | None
    # The owner and managers change and remove bills (B18).
    can_edit: bool


class BillPaymentFields(SpendFields):
    """What a bill paid is: saved new, edited or corrected (B11, B28, B39)."""

    occurred_on: date
    # What it was: household things say it, or their priced items do (B55).
    note: Note | None = None
    receipt_id: uuid.UUID

    @model_validator(mode="after")
    def amount_or_priced(self) -> Self:
        """Check it says what it cost: an amount, or priced items (B55, B56).

        Returns:
            The same bill paid.

        Raises:
            ValueError: For neither, or items with an amount or a note.
        """
        if self.lines is None:
            if self.amount is None:
                raise ValueError("Send the amount, or priced items.")
        elif (self.amount, self.note) != (None, None):
            raise ValueError("Priced items are sent without an amount or a note.")
        return self


class BillPaymentIn(PartsFields, BillPaymentFields):
    """A bill paid: on the spot, or toward a bill the home owes (B11, B16)."""

    # Made by the client, so a retried save never counts twice (NFR-08).
    id: uuid.UUID
    # Who paid it; none means me.
    member_id: uuid.UUID | None = None
    parts: Annotated[list[PartIn], Field(min_length=2, max_length=PARTS_MAX)] | None = (
        None
    )
    # The bill it pays, or, paid on the spot, its bill category or a new one
    # saved to our bills with it (B58): one of them.
    bill_id: uuid.UUID | None = None
    bill_category_id: uuid.UUID | None = None
    new_bill: NewBillIn | None = None

    @model_validator(mode="after")
    def names_its_bill(self) -> Self:
        """Check it names its bill, its category or a new one (B19, B56, B58).

        Returns:
            The same payment.

        Raises:
            ValueError: For none or more than one of them, or items of a bill
                the home owes.
        """
        if [self.bill_id, self.bill_category_id, self.new_bill].count(None) != 2:
            raise ValueError("Send the bill, its bill category or a new bill.")
        if self.bill_id is not None and self.lines is not None:
            raise ValueError(OWED_BILL_NO_ITEMS)
        return self


class BillPaymentEditIn(PartsFields, BillPaymentFields):
    """A bill paid as edited: its bill never changes (B28).

    Nor does its payer with no parts; with them, whoever they name (B165).
    """

    kind: Literal["bill"]
    # Why it was edited, for the history.
    reason: Note | None = None


# An edit's body: groceries, money put in or a bill paid, told apart by its
# kind (B41, B8, B28).
EntryEditIn = Annotated[
    GroceryEditIn | FundInEditIn | BillPaymentEditIn, Field(discriminator="kind")
]


class GroceryCorrectionIn(GroceryFields):
    """A correction of confirmed groceries: a new version (Phase 5, B39, B42)."""

    kind: Literal["grocery"]
    # Made by the client, so a retried correction is saved once (NFR-08).
    id: uuid.UUID
    # Why it is corrected: required (FR-103).
    reason: Note


class FundInCorrectionIn(FundInFields):
    """A correction of confirmed money put in: a new version (Phase 5, B39)."""

    kind: Literal["fund_in"]
    # Who got it: one of the fund's holders.
    holder_id: uuid.UUID
    id: uuid.UUID
    reason: Note


class BillCorrectionIn(BillPaymentFields):
    """A correction of a confirmed bill paid: a new version (Phase 5, B39).

    On the spot, it may name another bill category.
    """

    kind: Literal["bill"]
    id: uuid.UUID
    reason: Note
    bill_category_id: uuid.UUID | None = None


class PartCorrectionIn(SpendFields):
    """A correction of one part of an expense in parts (Phase 5, B169).

    The date, the name, the items, Paid to and the bill are the whole expense's.
    """

    kind: Literal["part"]
    id: uuid.UUID
    receipt_id: uuid.UUID
    reason: Note

    @model_validator(mode="after")
    def only_the_parts_own(self) -> Self:
        """Check it says nothing of the whole expense, and its own amount.

        Returns:
            The same correction.

        Raises:
            ValueError: For items, a Paid to or no amount.
        """
        if self.amount is None or self.lines is not None:
            raise ValueError("Send the part's amount, without items.")
        if {"paid_to_contact_id", "new_paid_to"} & self.model_fields_set:
            raise ValueError("Paid to belongs to the whole expense.")
        return self


# A correction's body: groceries, money put in, a bill paid or one part of an
# expense in parts, told apart by its kind (Phase 5, B39, B169).
CorrectionIn = Annotated[
    GroceryCorrectionIn | FundInCorrectionIn | BillCorrectionIn | PartCorrectionIn,
    Field(discriminator="kind"),
]


class ReturnIn(BaseModel):
    """Something bought given back to the shop, perhaps for something else (FR-102)."""

    # Made by the client, so a retried save never counts twice (NFR-08).
    id: uuid.UUID
    occurred_on: date
    # The value given back to the shop.
    returned: Amount
    # The value taken instead, ৳0 for none; what it was, and its receipt.
    taken: Part = Decimal(0)
    note: Note | None = None
    taken_receipt_id: uuid.UUID | None = None
    reason: ReturnReason
    # The shop's return slip, or a photo with a note.
    receipt_id: uuid.UUID

    @model_validator(mode="after")
    def says_what_was_taken(self) -> Self:
        """Check that something taken says what it was and has its receipt.

        Returns:
            The same return.

        Raises:
            ValueError: For something taken without both, or nothing taken
                with either.
        """
        named = self.note is not None and self.taken_receipt_id is not None
        unnamed = self.note is None and self.taken_receipt_id is None
        if (self.taken > 0 and not named) or (self.taken == 0 and not unnamed):
            raise ValueError("Say what was taken instead, with its receipt.")
        return self


class BillPageOut(BillOut):
    """A bill the home owes on its page: its payments and history (B18)."""

    # Every payment toward it, latest first.
    payments: list[EntryOut]
    # Added, changed, removed: latest first.
    history: list[HistoryOut]


class ToPayLine(BaseModel):
    """One line of Bills to pay: a bill with something left, or worked out (B13, B14).

    A worked-out line (Landlord rent from the home's rent, or a default
    estimate) has no bill until it is entered or paid.
    """

    # The bill; none for a worked-out line.
    bill_id: uuid.UUID | None
    # What it shows by: a one-off bill's own name (Phase 5, B57).
    name: str
    bill_category: BillCategoryRef
    month: date
    due_on: date | None
    note: str | None
    paid_to: BillPaidToOut | None
    # What is left to pay of it.
    amount: Decimal
    # Worked out, not entered: shown "Estimated".
    estimated: bool


class EarlierMonthOut(BaseModel):
    """An earlier month's bills with something left: "From September" (B13)."""

    month: date
    lines: list[ToPayLine]


class BillsToPayOut(BaseModel):
    """What the home still owes in a month, and what it can pay it with (B13–B15)."""

    month: date
    # The months the page offers: the home's first month to this month.
    months: list[date]
    # The month's bills with something left, then its worked-out lines.
    lines: list[ToPayLine]
    # Earlier months' bills with something left, oldest month first.
    earlier: list[EarlierMonthOut]
    # What is left of all of them.
    total: Decimal
    # Every holder's home fund cash they can spend now (deposits: Phase 7).
    free_to_spend: Decimal
    # How much more the bills are than that; none when they aren't.
    short_by: Decimal | None
    # The one asking holds any fund: Mark paid is theirs (Phase 5, B153).
    can_pay: bool
