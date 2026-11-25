import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Index, Numeric, Text, func, text
from sqlmodel import Field

from app.core.models import TableBase, check_in, short_text_check
from app.modules.bills.constants import BILL_NAME_MAX


class BillClass(StrEnum):
    """A bill's group (FR-05): how it is split and shown on the statement."""

    RENT = "rent"
    PREPAID = "prepaid"
    POSTPAID = "postpaid"
    OTHER = "other"


class StartingBill(StrEnum):
    """The two bills every home starts with (FR-05)."""

    HOUSEHOLD = "household"
    LANDLORD_RENT = "landlord_rent"


class BillCategory(TableBase, table=True):
    """A bill the home pays (FR-05, FR-100, FR-111). Removed ones are archived."""

    __table_args__ = (
        short_text_check("name", max_length=BILL_NAME_MAX),
        check_in("bill_class", BillClass),
        check_in("starting", StartingBill),
        CheckConstraint(
            "default_estimate IS NULL OR default_estimate >= 0",
            name="default_estimate",
        ),
        # Names unique among the home's bills, any letter case.
        Index(
            "uq_bill_category_active_name",
            "home_id",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("archived_at IS NULL"),
        ),
        # One Household and one Landlord rent per home.
        Index(
            "uq_bill_category_starting",
            "home_id",
            "starting",
            unique=True,
            postgresql_where=text("starting IS NOT NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    name: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    bill_class: BillClass = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # Whom it is paid to (FR-111); each payment keeps its own (Phase 5).
    paid_to_contact_id: uuid.UUID | None = Field(default=None, foreign_key="contact.id")
    # Charged every month until the actual bill is entered; None: "Actual only".
    default_estimate: Decimal | None = Field(
        default=None,
        sa_type=Numeric(12, 2),  # pyright: ignore[reportArgumentType]
    )
    # Which starting bill this is; None for bills the home added.
    starting: StartingBill | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    archived_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
