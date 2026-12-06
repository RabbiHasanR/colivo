import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

# Meals are counted in half-meal steps (FR-08). 0.5 is exact in binary, and
# Pydantic checks the step on the Decimal value.
HALF_STEP = 0.5


class MealEntryIn(BaseModel):
    """A member's own and guest meals for one date and session (FR-08)."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    # 0, 0.5 or 1.
    own: Decimal = Field(ge=0, le=1, multiple_of=HALF_STEP)
    # 0 or more, in half steps.
    guests: Decimal = Field(default=Decimal(0), ge=0, multiple_of=HALF_STEP)


class MealEntryOut(BaseModel):
    """A saved meal entry, with the totals of its day the screens show."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    own: Decimal
    guests: Decimal
    # The member's meals that day: own + guests, every session that is on.
    member_total: Decimal
    # Plates to cook for the session that day (BR-24), and for the whole day.
    cook_for: Decimal
    cook_for_total: Decimal
