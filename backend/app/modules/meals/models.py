import uuid
from datetime import date, datetime, time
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

# The most characters in a session's name (B50).
SESSION_NAME_MAX = 30


class MealSession(TableBase, table=True):
    """One of the home's own meal sessions, on or off (FR-106, B50)."""

    __table_args__ = (
        short_text_check("name", max_length=SESSION_NAME_MAX),
        CheckConstraint("sort_order >= 1", name="sort_order"),
        # Names unique among the home's sessions, any letter case; a removed
        # session's name can be used again (B52, B53).
        Index(
            "uq_meal_session_active_name",
            "home_id",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    name: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Its place in the day: 1 first (B51).
    sort_order: int = Field(sa_type=SmallInteger)  # pyright: ignore[reportArgumentType]
    # Off: no new meals; its past meals are kept.
    is_on: bool
    # A member's meals for it lock at this time on its date, in the home's
    # time zone (B34).
    closes_at: time
    # Removed: off from then on and no longer listed; past meals kept (B53).
    removed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class MealEntry(TableBase, table=True):
    """A member's own and guest meals for one date and session (FR-08)."""

    __table_args__ = (
        CheckConstraint(
            "own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)", name="own"
        ),
        CheckConstraint(
            "guests >= 0 AND guests * 2 = floor(guests * 2)", name="guests"
        ),
        UniqueConstraint("membership_id", "served_on", "meal_session_id"),
        # The month grid and today's meals read a home's dates.
        Index("ix_meal_entry_home_id_served_on", "home_id", "served_on"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    meal_session_id: uuid.UUID = Field(foreign_key="meal_session.id")
    served_on: date
    # 0 or more in half steps, up to 10 (B35).
    own: Decimal = Field(
        default=Decimal(0),
        sa_type=Numeric(3, 1),  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": "0"},
    )
    guests: Decimal = Field(
        default=Decimal(0),
        sa_type=Numeric(4, 1),  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": "0"},
    )
    # "✓ I'm eating": set and cleared by the member until the lock (B43);
    # it doesn't change billing.
    sure_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class MealSessionWeight(TableBase, table=True):
    """How many meals one serving of a session counts as, from a month (FR-106).

    A month uses the latest row that has started.
    """

    __table_args__ = (
        CheckConstraint("weight > 0 AND weight <= 10", name="weight"),
        CheckConstraint("EXTRACT(DAY FROM starts_on) = 1", name="starts_on"),
        UniqueConstraint("meal_session_id", "starts_on"),
        Index("ix_meal_session_weight_home_id", "home_id"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    meal_session_id: uuid.UUID = Field(foreign_key="meal_session.id")
    # A month's 1st: a change covers the whole month.
    starts_on: date
    # Above 0, up to 10: 0.5 for half a meal, 0.75, 1, 2 …
    weight: Decimal = Field(
        sa_type=Numeric(4, 2),  # pyright: ignore[reportArgumentType]
    )


class MealSessionDay(TableBase, table=True):
    """Home guests and the confirmation of one session on one date (FR-107, FR-108).

    Made when home guests are first set or the session is confirmed.
    """

    __table_args__ = (
        CheckConstraint("home_guests >= 0", name="home_guests"),
        CheckConstraint(
            "(confirmed_by IS NULL) = (confirmed_at IS NULL)", name="confirmed"
        ),
        UniqueConstraint("meal_session_id", "served_on"),
        # The month grid and today's meals read a home's dates.
        Index("ix_meal_session_day_home_id_served_on", "home_id", "served_on"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    meal_session_id: uuid.UUID = Field(foreign_key="meal_session.id")
    served_on: date
    # Guests of the whole home: cooked for, never billable.
    home_guests: int = Field(
        default=0,
        sa_type=SmallInteger,  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": "0"},
    )
    # Who confirmed it, and when; never undone.
    confirmed_by: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    confirmed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class RequestStatus(StrEnum):
    """Where a change request is: waiting, or decided (B40, B41)."""

    PENDING = "pending"
    APPROVED = "approved"
    DECLINED = "declined"


class MealChangeRequest(TableBase, table=True):
    """A member's ask to change their meals after the lock (B40).

    The owner or a manager approves it, which changes the meal entry in the
    same transaction, or declines it (B41).
    """

    __table_args__ = (
        CheckConstraint(
            "own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)", name="own"
        ),
        CheckConstraint(
            "guests >= 0 AND guests * 2 = floor(guests * 2)", name="guests"
        ),
        check_in("status", RequestStatus),
        CheckConstraint(
            "(decided_by IS NULL) = (decided_at IS NULL)"
            " AND (status = 'pending') = (decided_at IS NULL)",
            name="decided",
        ),
        # One open request per meal.
        Index(
            "uq_meal_change_request_pending",
            "membership_id",
            "meal_session_id",
            "served_on",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        # The owner's and managers' list.
        Index("ix_meal_change_request_home_id_status", "home_id", "status"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    # Whose meal: the member who asks.
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    meal_session_id: uuid.UUID = Field(foreign_key="meal_session.id")
    served_on: date
    # The counts asked for.
    own: Decimal = Field(sa_type=Numeric(3, 1))  # pyright: ignore[reportArgumentType]
    guests: Decimal = Field(sa_type=Numeric(4, 1))  # pyright: ignore[reportArgumentType]
    status: RequestStatus = Field(
        default=RequestStatus.PENDING,
        sa_type=Text,  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": "pending"},
    )
    requested_at: datetime = Field(
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": func.now()},
    )
    # The owner or a manager who decided, and when.
    decided_by: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    decided_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )


class MealDefault(TableBase, table=True):
    """Default own meals in a session: the home's for everyone, or a member's.

    Read live: it counts only where a member set nothing for that date and
    session. Confirming writes it as meals (B44-B48).
    """

    __table_args__ = (
        CheckConstraint(
            "own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)", name="own"
        ),
        # One home default and one per member for each session.
        UniqueConstraint(
            "home_id",
            "membership_id",
            "meal_session_id",
            postgresql_nulls_not_distinct=True,
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    # A member's own, which beats the home's; None is the home's.
    membership_id: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    meal_session_id: uuid.UUID = Field(foreign_key="meal_session.id")
    own: Decimal = Field(sa_type=Numeric(3, 1))  # pyright: ignore[reportArgumentType]


# The most characters in an away days note (B8).
AWAY_NOTE_MAX = 200


class AbsenceStatus(StrEnum):
    """Where away days are.

    Approved (away), cancelled (kept, B5), or a member's request for past
    days, pending or declined (B15, B16).
    """

    APPROVED = "approved"
    CANCELLED = "cancelled"
    PENDING = "pending"
    DECLINED = "declined"


class Absence(TableBase, table=True):
    """A member's away days, ``first_day`` to ``last_day``, both counted (Phase 3c).

    Only approved rows make someone away; their meals are written as entries
    (own 0, Not eating). Changed in place, each change in the change log.
    """

    __table_args__ = (
        CheckConstraint("last_day >= first_day", name="days"),
        short_text_check("note", optional=True, max_length=AWAY_NOTE_MAX),
        check_in("status", AbsenceStatus),
        # Who answered a request, and when, are set together; a request
        # waiting has neither (B16).
        CheckConstraint(
            "(decided_by IS NULL) = (decided_at IS NULL)"
            " AND (status <> 'pending' OR decided_at IS NULL)",
            name="decided",
        ),
        # Home's "Away today", the guard on defaults.
        Index(
            "ix_absence_home_id_last_day",
            "home_id",
            "last_day",
            postgresql_where=text("status = 'approved'"),
        ),
        # The overlap check under the member's lock; a member's own list.
        Index("ix_absence_membership_id_first_day", "membership_id", "first_day"),
        # The away requests on Needs you and Change requests (B16).
        Index(
            "ix_absence_home_id_pending",
            "home_id",
            postgresql_where=text("status = 'pending'"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    first_day: date
    last_day: date
    # "Visiting family": seen by the member, the owner and managers (B8).
    note: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    status: AbsenceStatus = Field(
        default=AbsenceStatus.APPROVED,
        sa_type=Text,  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": "approved"},
    )
    # Who added them: the member, or the owner or a manager.
    created_by: uuid.UUID = Field(foreign_key="membership.id")
    # The owner or a manager who answered a request, and when (B16).
    decided_by: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    decided_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
