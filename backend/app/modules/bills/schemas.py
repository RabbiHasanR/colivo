import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.core.schemas import Money
from app.modules.bills.constants import BILL_NAME_MAX
from app.modules.bills.models import BillClass, StartingBill

BillName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=BILL_NAME_MAX),
]


class BillCategoryIn(BaseModel):
    """A new bill: name, group, estimate every month and whom it is paid to."""

    name: BillName
    bill_class: BillClass
    default_estimate: Money | None = None
    paid_to_contact_id: uuid.UUID | None = None


class NewBillIn(BaseModel):
    """A bill saved to our bills with what is paid or owed for it (Phase 5, B58)."""

    name: BillName
    # The home already has the rent it pays: Landlord rent.
    bill_class: Literal[BillClass.PREPAID, BillClass.POSTPAID, BillClass.OTHER]


class BillCategoryPatch(BaseModel):
    """Changes to a bill; only the fields sent change.

    ``default_estimate: null`` makes it "Actual only"; ``paid_to_contact_id:
    null`` takes the contact off.
    """

    name: BillName | None = None
    bill_class: BillClass | None = None
    default_estimate: Money | None = None
    paid_to_contact_id: uuid.UUID | None = None


class BillPaidToOut(BaseModel):
    """Whom a bill is paid to, as Bills to pay shows them (FR-111)."""

    id: uuid.UUID
    name: str
    kind: str
    # Their primary phone, as people write it; None when they have no phone.
    phone: str | None
    # They have left (FR-110); the bill keeps them until it is changed.
    left: bool


class BillCategoryOut(BaseModel):
    """A bill for Bills & categories."""

    id: uuid.UUID
    name: str
    bill_class: BillClass
    # From the group: rent by room, every other bill equally (BR-3, BR-4).
    split: Literal["by_room", "equal"]
    default_estimate: Decimal | None
    paid_to: BillPaidToOut | None
    # Household or Landlord rent, whatever the home calls them: every home
    # keeps those.
    starting: StartingBill | None
    removable: bool
