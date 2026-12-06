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

from app.core.models import TableBase, check_in, short_text_check
from app.modules.homes.constants import (
    ADDRESS_MAX,
    DEFAULT_TIME_ZONE,
    RENT_REASON_MAX,
    ROOM_NAME_MAX,
    RULE_MONTHS_MAX,
)


class Home(TableBase, table=True):
    """A shared home: the tenant every home-owned table points to."""

    __table_args__ = (
        UniqueConstraint("code"),
        CheckConstraint("code ~ '^[A-Z]{2}-[0-9]{4}$'", name="code"),
        short_text_check("name"),
        short_text_check("address", optional=True, max_length=ADDRESS_MAX),
        CheckConstraint("extract(day FROM first_month) = 1", name="first_month"),
    )

    code: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    name: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    first_month: date
    time_zone: str = Field(
        default=DEFAULT_TIME_ZONE,
        sa_type=Text,  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": DEFAULT_TIME_ZONE},
    )
    # A typed address (no map, FR-57), asked for at sign-up, and the lease.
    address: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    lease_started_on: date | None = None


class RentBasis(StrEnum):
    """How the home shares its rent (BR-3): by room, or everyone equally."""

    BY_ROOM = "by_room"
    EQUAL = "equal"


class RentSplit(StrEnum):
    """How a landlord's rent change is shared by default (BR-19)."""

    EQUAL = "equal"
    PERCENT = "percent"


class RentGapPolicy(StrEnum):
    """Who covers the gap when members' rent and the landlord's differ (BR-20)."""

    SPLIT_EQUALLY = "split_equally"
    SPLIT_BY_RENT_SHARE = "split_by_rent_share"
    HOME_FUND = "home_fund"
    ASK_MEMBERS = "ask_members"


def first_of_month_check(column: str) -> CheckConstraint:
    """A ``CHECK`` that a date column is the 1st of its month.

    Args:
        column: The column name.

    Returns:
        The check constraint, named ``ck_<table>_<column>``.
    """
    return CheckConstraint(f"extract(day FROM {column}) = 1", name=column)


class Room(TableBase, table=True):
    """A room of the home (FR-02). Removed rooms are archived, never deleted."""

    __table_args__ = (
        short_text_check("name", max_length=ROOM_NAME_MAX),
        CheckConstraint("beds >= 1", name="beds"),
        # Names unique among the home's rooms, any letter case (NFR-03).
        Index(
            "uq_room_active_name",
            "home_id",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("archived_at IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    name: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # The most people it holds; Each pays divides by the people in it (BR-3).
    beds: int = Field(default=1, sa_column_kwargs={"server_default": "1"})
    archived_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class RoomPhoto(TableBase, table=True):
    """One of a room's photos (FR-58, B114): helps new members see it.

    Removing one sets ``removed_at``; the row and the file stay (B47).
    """

    __table_args__ = (
        # A file belongs to one record.
        UniqueConstraint("attachment_id"),
        Index(
            "ix_room_photo_current",
            "room_id",
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    room_id: uuid.UUID = Field(foreign_key="room.id")
    attachment_id: uuid.UUID = Field(foreign_key="attachment.id")
    removed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class RoomRent(TableBase, table=True):
    """A room's total rent from a month on (FR-51)."""

    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount"),
        first_of_month_check("starts_on"),
        # The rent in force for a month.
        UniqueConstraint("room_id", "starts_on"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    room_id: uuid.UUID = Field(foreign_key="room.id")
    starts_on: date
    amount: Decimal = Field(sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]


class RoomAssignment(TableBase, table=True):
    """A member living in a room, from a month until they leave it.

    Next month's is a plan (B124). One replaced before it started ends on the
    day it starts, so it is never in force.
    """

    __table_args__ = (
        CheckConstraint("ends_on IS NULL OR ends_on >= starts_on", name="ends_on"),
        # One room per member at a time.
        Index(
            "uq_room_assignment_open",
            "membership_id",
            unique=True,
            postgresql_where=text("ends_on IS NULL"),
        ),
        # Who is in each room now.
        Index(
            "ix_room_assignment_open_room",
            "home_id",
            "room_id",
            postgresql_where=text("ends_on IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    room_id: uuid.UUID = Field(foreign_key="room.id")
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    starts_on: date
    ends_on: date | None = None


class ExpenseShare(TableBase, table=True):
    """A bill a member with no room shares, from a month (B128); none: they don't.

    Only the Landlord rent for now; the other bills when they are split
    (Phase 6).
    """

    __table_args__ = (
        CheckConstraint("ends_on IS NULL OR ends_on >= starts_on", name="ends_on"),
        first_of_month_check("starts_on"),
        # One open row per member and bill.
        Index(
            "uq_expense_share_open",
            "membership_id",
            "bill_category_id",
            unique=True,
            postgresql_where=text("ends_on IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    bill_category_id: uuid.UUID = Field(foreign_key="bill_category.id")
    starts_on: date
    ends_on: date | None = None


class HomeRulesVersion(TableBase, table=True):
    """The home's rules from a date on (FR-28, FR-55); none until first saved."""

    __table_args__ = (
        CheckConstraint(
            f"deposit_months BETWEEN 0 AND {RULE_MONTHS_MAX}", name="deposit_months"
        ),
        CheckConstraint(
            f"notice_months BETWEEN 0 AND {RULE_MONTHS_MAX}", name="notice_months"
        ),
        check_in("rent_split", RentSplit),
        check_in("rent_gap_policy", RentGapPolicy),
        # The rules in force on a date.
        UniqueConstraint("home_id", "starts_on"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    # A new member gets the version in force on their join date (BR-11).
    starts_on: date
    deposit_months: int = Field(sa_type=SmallInteger)  # pyright: ignore[reportArgumentType]
    notice_months: int = Field(sa_type=SmallInteger)  # pyright: ignore[reportArgumentType]
    rent_split: RentSplit = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    rent_gap_policy: RentGapPolicy = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]


class HomeRent(TableBase, table=True):
    """The landlord's monthly rent for the home, from a month on (FR-28)."""

    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount"),
        first_of_month_check("starts_on"),
        short_text_check("reason", optional=True, max_length=RENT_REASON_MAX),
        # The landlord's rent for a month.
        UniqueConstraint("home_id", "starts_on"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    starts_on: date
    amount: Decimal = Field(sa_type=Numeric(12, 2))  # pyright: ignore[reportArgumentType]
    # Why it changed (FR-48); None for the home's first rent.
    reason: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]


class HomeRentBasis(TableBase, table=True):
    """How the home shares its rent, from a month on (BR-3); none: by room."""

    __table_args__ = (
        check_in("rent_basis", RentBasis),
        first_of_month_check("starts_on"),
        # The way of sharing in a month.
        UniqueConstraint("home_id", "starts_on"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    # This month or the next when it was chosen (B86).
    starts_on: date
    rent_basis: RentBasis = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]


class HomePhoto(TableBase, table=True):
    """One of the home's photos (FR-58), added by the owner.

    Removing one sets ``removed_at``; the row and the file stay (B47).
    """

    __table_args__ = (
        # A file belongs to one record.
        UniqueConstraint("attachment_id"),
        Index(
            "ix_home_photo_current",
            "home_id",
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    attachment_id: uuid.UUID = Field(foreign_key="attachment.id")
    removed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
