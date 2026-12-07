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
)
from sqlmodel import Field

from app.core.models import TableBase, check_in


class MealSessionKind(StrEnum):
    """A meal the home may serve each day (FR-106), in the order of the day."""

    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"


class MealSession(TableBase, table=True):
    """One of the home's meal sessions, on or off (FR-106)."""

    __table_args__ = (
        check_in("kind", MealSessionKind),
        UniqueConstraint("home_id", "kind"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    kind: MealSessionKind = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Off: no new meals; its past meals are kept.
    is_on: bool
    # A member's meals for it lock at this time on its date, in the home's
    # time zone (B34).
    closes_at: time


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
