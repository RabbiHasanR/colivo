"""The ledger's tables (Phase 4): `fund`, `fund_keeper` and `entry`.

See specs/data-model.md → Groceries and funds.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Index, Numeric, Text, text
from sqlmodel import Field

from app.core.models import TableBase, check_in, short_text_check
from app.modules.ledger.constants import NOTE_MAX


class EntryKind(StrEnum):
    """What an entry records. Groups 4 and 5 add `fund_in`, `give`, `handover`."""

    GROCERY = "grocery"


class EntryStatus(StrEnum):
    """Where an entry is: only `confirmed` counts (FR-75)."""

    WAITING = "waiting"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class RejectReason(StrEnum):
    """Why an entry was rejected (FR-91)."""

    AMOUNT_MISMATCH = "amount_mismatch"
    RECEIPT_UNCLEAR = "receipt_unclear"
    NOT_RECEIVED = "not_received"
    WRONG_PURPOSE = "wrong_purpose"
    OTHER = "other"


class Entry(TableBase, table=True):
    """One movement of money: the ledger's header row.

    Never changed except its decision (status, who decided, when, why); each
    decision is in ``change_log``. Its ``id`` comes from the client, so a
    retried save is answered with the saved entry (NFR-08).
    """

    __table_args__ = (
        check_in("kind", EntryKind),
        check_in("status", EntryStatus),
        check_in("reject_reason", RejectReason),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(
            "pocket_part >= 0 AND pocket_part <= amount", name="pocket_part"
        ),
        short_text_check("note", optional=True, max_length=NOTE_MAX),
        short_text_check("reject_note", optional=True, max_length=NOTE_MAX),
        CheckConstraint("kind <> 'grocery' OR receipt_id IS NOT NULL", name="receipt"),
        CheckConstraint("(decided_by IS NULL) = (decided_at IS NULL)", name="decided"),
        CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="rejected"
        ),
        # The cost per meal and the Expenses total: a month's confirmed groceries.
        Index(
            "ix_entry_confirmed",
            "home_id",
            "kind",
            "occurred_on",
            postgresql_where=text("status = 'confirmed'"),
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
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    kind: EntryKind = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # The day bought; its month is the month it counts in.
    occurred_on: date
    # The whole amount: the cost per meal uses all of it (FR-98).
    amount: Decimal = Field(sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
    # The member's own money, credited to them (BR-6).
    pocket_part: Decimal = Field(sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
    # Whose entry: the buyer of groceries.
    member_id: uuid.UUID = Field(foreign_key="membership.id")
    # Groceries' items.
    note: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    receipt_id: uuid.UUID | None = Field(
        default=None, foreign_key="attachment.id", unique=True
    )
    status: EntryStatus = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Who entered it decides who confirms it (FR-75).
    created_by: uuid.UUID = Field(foreign_key="membership.id")
    # Who confirmed, rejected or withdrew it, and when; none when saved confirmed.
    decided_by: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    decided_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
    reject_reason: RejectReason | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    reject_note: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
