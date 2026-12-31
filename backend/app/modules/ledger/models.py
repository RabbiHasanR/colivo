"""The ledger's tables (Phase 4): `fund`, `fund_keeper` and `entry`.

See specs/data-model.md → Groceries and funds.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlmodel import Field

from app.core.models import AppendOnlyBase, TableBase, check_in, short_text_check
from app.modules.ledger.constants import (
    FUND_NAME_MAX,
    ITEM_NAME_MAX,
    NOTE_MAX,
    TRANSACTION_REF_MAX,
)


class FundKind(StrEnum):
    """Which pot of shared cash: every home has one grocery and one home fund.

    The owner and managers make the others, with a name (Phase 5, B127).
    """

    GROCERY = "grocery"
    HOME = "home"
    CUSTOM = "custom"


class Fund(TableBase, table=True):
    """A pot of shared cash (FR-65). Its cash is summed from entries, never stored."""

    __table_args__ = (
        check_in("kind", FundKind),
        # One grocery fund and one home fund per home.
        Index(
            "uq_fund_home_id_kind",
            "home_id",
            "kind",
            unique=True,
            postgresql_where=text("kind <> 'custom'"),
        ),
        # A new fund has a name and closes; the starting two do neither.
        short_text_check("name", optional=True, max_length=FUND_NAME_MAX),
        CheckConstraint("(kind = 'custom') = (name IS NOT NULL)", name="named"),
        CheckConstraint("closed_at IS NULL OR kind = 'custom'", name="closed_at"),
        # No two open funds of a home share a name, in any letter case.
        Index(
            "uq_fund_open_name",
            "home_id",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("closed_at IS NULL AND name IS NOT NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    kind: FundKind = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    name: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Closed, never deleted: its entries name it.
    closed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class FundKeeper(TableBase, table=True):
    """A member chosen to keep a fund (FR-65); ended when removed, never deleted."""

    __table_args__ = (
        CheckConstraint("ended_on >= started_on", name="ended_on"),
        # One current link per fund and member; who holds this fund.
        Index(
            "uq_fund_keeper_current",
            "fund_id",
            "membership_id",
            unique=True,
            postgresql_where=text("ended_on IS NULL"),
        ),
        # Which funds a member keeps.
        Index("ix_fund_keeper_home_id_membership_id", "home_id", "membership_id"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    fund_id: uuid.UUID = Field(foreign_key="fund.id")
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    started_on: date
    ended_on: date | None = None


class EntryKind(StrEnum):
    """What an entry records."""

    GROCERY = "grocery"
    # Money a member put into a fund, received by a holder (FR-68).
    FUND_IN = "fund_in"
    # Money a holder gives a member: for groceries, or for a bill (FR-69, FR-71).
    GIVE = "give"
    # Cash handed to a holder: a shopper's leftover (FR-105).
    HANDOVER = "handover"
    # A bill paid: on the spot, or toward a bill the home owes (Phase 5).
    BILL = "bill"
    # Something bought given back to the shop, perhaps for something else
    # (FR-102); its amount is the money back.
    RETURN = "return"
    # Money the home pays a member back, from a holder's home fund cash (FR-17).
    REFUND = "refund"


class SharedFrom(StrEnum):
    """Which cash of the spender pays an entry's shared part."""

    # The fund cash the spender holds (BR-23).
    HELD = "held"
    # Money a holder gave them for groceries (FR-69).
    GIVEN = "given"


class EntryStatus(StrEnum):
    """Where an entry is: only `confirmed` counts (FR-75)."""

    WAITING = "waiting"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    # Taken out of every total and list, kept with its history (FR-96).
    DELETED = "deleted"
    # A version a confirmed correction took the place of (Phase 5, B40).
    REPLACED = "replaced"


class RejectReason(StrEnum):
    """Why an entry was rejected (FR-91)."""

    AMOUNT_MISMATCH = "amount_mismatch"
    RECEIPT_UNCLEAR = "receipt_unclear"
    NOT_RECEIVED = "not_received"
    WRONG_PURPOSE = "wrong_purpose"
    OTHER = "other"


class DeleteReason(StrEnum):
    """Why groceries were deleted (FR-96)."""

    ENTERED_TWICE = "entered_twice"
    WRONG_AMOUNT = "wrong_amount"
    WRONG_DATE = "wrong_date"
    OTHER = "other"


class PaidFor(StrEnum):
    """What a payment into the home fund is for (FR-75, FR-16)."""

    RENT = "rent"
    PREPAID = "prepaid"
    POSTPAID = "postpaid"
    GENERAL = "general"


class PaymentMethod(StrEnum):
    """How money was paid to a holder (FR-16)."""

    CASH = "cash"
    BKASH = "bkash"
    NAGAD = "nagad"
    BANK = "bank"


class ReturnReason(StrEnum):
    """Why something went back to the shop (FR-102)."""

    NOT_NEEDED = "not_needed"
    WRONG_ITEM = "wrong_item"
    DAMAGED = "damaged"
    OTHER = "other"


class Entry(TableBase, table=True):
    """One movement of money: the ledger's header row.

    Never changed except its decision (status, who decided, when, why), or
    while it waits an edit (B41); each is in ``change_log``. Its ``id``
    comes from the client, so a retried save is answered with the saved
    entry (NFR-08).
    """

    __table_args__ = (
        check_in("kind", EntryKind),
        check_in("status", EntryStatus),
        check_in("reject_reason", RejectReason),
        check_in("shared_from", SharedFrom),
        check_in("delete_reason", DeleteReason),
        check_in("paid_for", PaidFor),
        check_in("method", PaymentMethod),
        check_in("return_reason", ReturnReason),
        # A return may bring nothing back: all of a shop credit used (FR-102).
        CheckConstraint(
            "amount > 0 OR (kind = 'return' AND amount >= 0)", name="amount"
        ),
        CheckConstraint(
            "pocket_part >= 0 AND pocket_part <= amount", name="pocket_part"
        ),
        short_text_check("note", optional=True, max_length=NOTE_MAX),
        short_text_check("reject_note", optional=True, max_length=NOTE_MAX),
        short_text_check("delete_note", optional=True, max_length=NOTE_MAX),
        short_text_check(
            "transaction_ref", optional=True, max_length=TRANSACTION_REF_MAX
        ),
        # A payment's purpose and method are on money paid to a holder (B3); a
        # refund has a method too.
        CheckConstraint("paid_for IS NULL OR kind = 'fund_in'", name="paid_for_kind"),
        CheckConstraint(
            "method IS NULL OR kind IN ('fund_in', 'refund')", name="method_kind"
        ),
        CheckConstraint(
            "transaction_ref IS NULL OR method IS NOT NULL", name="transaction_method"
        ),
        # A shared part says whose cash paid it; none means all pocket.
        CheckConstraint(
            "(shared_from IS NULL) = (pocket_part = amount)", name="shared"
        ),
        # Groceries, bills paid and returns name a fund when its cash paid
        # (or gets back) a part; money put in always.
        CheckConstraint(
            "(kind IN ('grocery', 'bill', 'return')"
            " AND (fund_id IS NULL) = (shared_from IS NULL))"
            " OR (kind NOT IN ('grocery', 'bill', 'return') AND fund_id IS NOT NULL)",
            name="fund",
        ),
        # The other side: who received money put in; groceries, bills paid
        # and returns have none.
        CheckConstraint(
            "(kind IN ('grocery', 'bill', 'return')) = (holder_id IS NULL)",
            name="holder",
        ),
        # Money given, handed over or refunded goes from one person to another;
        # only a move between the funds may go to yourself.
        CheckConstraint(
            "kind NOT IN ('give', 'handover', 'refund') OR holder_id <> member_id"
            " OR to_fund_id IS NOT NULL",
            name="two_people",
        ),
        # A handover may move cash into the other fund.
        CheckConstraint(
            "to_fund_id IS NULL OR (kind = 'handover' AND to_fund_id <> fund_id)",
            name="to_fund",
        ),
        CheckConstraint(
            "kind NOT IN ('grocery', 'fund_in', 'bill', 'return', 'refund')"
            " OR receipt_id IS NOT NULL",
            name="receipt",
        ),
        CheckConstraint("(decided_by IS NULL) = (decided_at IS NULL)", name="decided"),
        CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="rejected"
        ),
        # A delete needs a reason (FR-96).
        CheckConstraint(
            "(status = 'deleted') = (delete_reason IS NOT NULL)", name="deleted"
        ),
        # A bill paid names its bill; only bills have a bill (B19), and money
        # given names the bill it is for (B23). Only what left the home, bills
        # and groceries, has a Paid to (B99).
        CheckConstraint(
            "(kind = 'bill') = (bill_category_id IS NOT NULL)", name="bill_category"
        ),
        CheckConstraint(
            "bill_id IS NULL OR kind IN ('bill', 'give')", name="bill_kind"
        ),
        CheckConstraint(
            "paid_to_contact_id IS NULL OR kind IN ('bill', 'grocery')",
            name="paid_to_kind",
        ),
        # A return names its entry, what went back, what was taken and why;
        # nothing else does. Its amount is the money back, and something
        # taken needs its own receipt (FR-102).
        CheckConstraint("kind <> 'return' OR original_id IS NOT NULL", name="original"),
        CheckConstraint(
            "(kind = 'return') = (returned IS NOT NULL)"
            " AND (kind = 'return') = (taken IS NOT NULL)"
            " AND (kind = 'return') = (return_reason IS NOT NULL)",
            name="return_fields",
        ),
        CheckConstraint("returned > 0", name="returned"),
        CheckConstraint("taken >= 0", name="taken"),
        CheckConstraint("amount = returned - taken", name="money_back"),
        CheckConstraint(
            "(kind = 'return' AND taken > 0) = (taken_receipt_id IS NOT NULL)",
            name="taken_receipt",
        ),
        # Only what the home bought or paid is paid by several people (Phase 5,
        # B159).
        CheckConstraint(
            "split_id IS NULL OR kind IN ('grocery', 'bill')", name="split_kind"
        ),
        # Only money put in is confirmed by its member first (B68).
        CheckConstraint(
            "member_confirmed_at IS NULL OR kind = 'fund_in'", name="member_confirmed"
        ),
        # The cost per meal and the Expenses total: a month's confirmed groceries.
        Index(
            "ix_entry_confirmed",
            "home_id",
            "kind",
            "occurred_on",
            postgresql_where=text("status = 'confirmed'"),
        ),
        # A page of a month's entries, latest first (Phase 5, B82).
        Index(
            "ix_entry_home_id_occurred_on",
            "home_id",
            "occurred_on",
            "created_at",
            "id",
        ),
        # Needs you and the Waiting rows.
        Index(
            "ix_entry_waiting", "home_id", postgresql_where=text("status = 'waiting'")
        ),
        # A member's own entries.
        Index(
            "ix_entry_home_id_member_id_occurred_on",
            "home_id",
            "member_id",
            "occurred_on",
        ),
        # Cash per holder, the fund page and the spending cap (B19 to B23).
        Index("ix_entry_home_id_fund_id", "home_id", "fund_id"),
        # One receipt, one entry; a correction may keep its version's
        # (Phase 5, B39), and an expense's parts share the first one's (B163).
        Index(
            "uq_entry_receipt_id",
            "receipt_id",
            unique=True,
            postgresql_where=text(
                "(original_id IS NULL OR kind = 'return')"
                " AND (split_id IS NULL OR split_id = id)"
            ),
        ),
        # One version of an entry counts, and one correction of it waits
        # (Phase 5, B43); returns aren't versions.
        Index(
            "uq_entry_counting_version",
            text("COALESCE(original_id, id)"),
            unique=True,
            postgresql_where=text("kind <> 'return' AND status = 'confirmed'"),
        ),
        Index(
            "uq_entry_waiting_correction",
            "original_id",
            unique=True,
            postgresql_where=text("kind <> 'return' AND status = 'waiting'"),
        ),
        # An entry's returns; the "left to return" cap (Phase 5, B35).
        Index(
            "ix_entry_original_id",
            "original_id",
            postgresql_where=text("original_id IS NOT NULL"),
        ),
        # An expense's parts (Phase 5, B167).
        Index(
            "ix_entry_split_id",
            "split_id",
            postgresql_where=text("split_id IS NOT NULL"),
        ),
        # What is paid of each bill; Bills to pay; the bill cap (B16, B20).
        Index(
            "ix_entry_bill_id",
            "bill_id",
            postgresql_where=text("bill_id IS NOT NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    kind: EntryKind = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # The day bought; its month is the month it counts in.
    occurred_on: date
    # The whole amount: the cost per meal uses all of it (FR-98).
    amount: Decimal = Field(sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
    # The member's own money, credited to them (BR-6); the rest is shared.
    pocket_part: Decimal = Field(sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
    # Which cash paid the shared part (amount - pocket_part); none when all pocket.
    shared_from: SharedFrom | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Which fund's cash moved.
    fund_id: uuid.UUID | None = Field(default=None, foreign_key="fund.id")
    # A handover's other fund: the cash moves into it (FR-105).
    to_fund_id: uuid.UUID | None = Field(default=None, foreign_key="fund.id")
    # Whose entry: the buyer of groceries, the member who put money in, the
    # shopper given money, the shopper handing it back.
    member_id: uuid.UUID = Field(foreign_key="membership.id")
    # The other side: the holder who received money put in, who gave grocery
    # money, who receives a handover.
    holder_id: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    # Groceries' items, or what a general payment or money given from the
    # home fund is for, in the member's own words (Phase 5, B66, B67).
    note: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    receipt_id: uuid.UUID | None = Field(default=None, foreign_key="attachment.id")
    status: EntryStatus = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Who entered it decides who confirms it (FR-75).
    created_by: uuid.UUID = Field(foreign_key="membership.id")
    # When the member confirmed money put in that someone else recorded for
    # them, before its holder does (B68).
    member_confirmed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
    # Who confirmed, rejected or withdrew it, and when; none when saved confirmed.
    decided_by: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    decided_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
    reject_reason: RejectReason | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    reject_note: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Why it was deleted, and a note (FR-96); who and when are decided_by
    # and decided_at.
    delete_reason: DeleteReason | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    delete_note: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    # What money paid into the home fund is for; none for the grocery fund.
    paid_for: PaidFor | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    # How it was paid, and the transaction ID of a bKash, Nagad or bank payment.
    method: PaymentMethod | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    transaction_ref: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    # A bill paid: which bill category, the bill it pays (none on the spot),
    # and whom it was paid to (FR-111), which never changes after. Money
    # given from the home fund to pay a bill the home owes names it (B23).
    bill_category_id: uuid.UUID | None = Field(
        default=None, foreign_key="bill_category.id"
    )
    bill_id: uuid.UUID | None = Field(default=None, foreign_key="bill.id")
    paid_to_contact_id: uuid.UUID | None = Field(default=None, foreign_key="contact.id")
    # A return: the entry it gives back part of, the value given back, the
    # value taken instead (what it was in ``note``) with its receipt, and
    # why (FR-102). Its amount is the money back: returned - taken.
    original_id: uuid.UUID | None = Field(default=None, foreign_key="entry.id")
    returned: Decimal | None = Field(default=None, sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
    taken: Decimal | None = Field(default=None, sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
    taken_receipt_id: uuid.UUID | None = Field(
        default=None, foreign_key="attachment.id", unique=True
    )
    return_reason: ReturnReason | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    # An expense paid by several people: its first part, on every part, the first
    # too. The first keeps the receipt, the items and the history of them all.
    split_id: uuid.UUID | None = Field(default=None, foreign_key="entry.id")


class EntryItem(AppendOnlyBase, table=True):
    """One priced item of groceries (B38); the entry's amount is their sum.

    Never changed: while its entry waits, an edit replaces them (group 9).
    """

    __table_args__ = (
        CheckConstraint("price > 0", name="price"),
        CheckConstraint("position >= 0", name="position"),
        short_text_check("name", max_length=ITEM_NAME_MAX),
        # Also reads an entry's items, in order.
        UniqueConstraint("entry_id", "position"),
    )

    entry_id: uuid.UUID = Field(foreign_key="entry.id")
    # The order the items were typed in.
    position: int = Field(sa_type=SmallInteger)  # pyright: ignore[reportArgumentType]
    name: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    price: Decimal = Field(sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
