import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from app.modules.meals.models import MealSessionKind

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


class MealCountOut(BaseModel):
    """A member's own and guest meals in one session."""

    meal_session_id: uuid.UUID
    own: Decimal
    guests: Decimal


class TodaySessionOut(BaseModel):
    """A session served today, and how many plates to cook for it (BR-24)."""

    id: uuid.UUID
    kind: MealSessionKind
    cook_for: Decimal


class TodayMemberOut(BaseModel):
    """Someone who lives in the home today, with their meals per session."""

    membership_id: uuid.UUID
    name: str
    meals: list[MealCountOut]
    total: Decimal


class TodaysMealsOut(BaseModel):
    """Today's meals on Home: who eats what, and Cook for (B9)."""

    date: date
    # The sessions that are on, in the order of the day.
    sessions: list[TodaySessionOut]
    cook_for_total: Decimal
    # Everyone who lives in the home today, A to Z.
    members: list[TodayMemberOut]
    # The one asking, when they live there today: their own row.
    my_membership_id: uuid.UUID | None
