import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class MealEntryIn(BaseModel):
    """A member's own and guest meals for one date and session (FR-08)."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    own: Decimal
    guests: Decimal = Decimal(0)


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
