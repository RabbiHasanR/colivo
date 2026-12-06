from decimal import Decimal

from app.modules.meals.models import MealSessionKind

# The sessions a home starts with (FR-106): Lunch and Dinner on, Breakfast
# off; breakfast counts as half a meal, lunch and dinner as 1.
STARTING_SESSIONS = (
    (MealSessionKind.BREAKFAST, False, Decimal("0.5")),
    (MealSessionKind.LUNCH, True, Decimal(1)),
    (MealSessionKind.DINNER, True, Decimal(1)),
)

MEAL_LOCKED = "This day has ended. Ask the owner or a manager to change it."
OUT_OF_RANGE = "Meals can be set up to {last}."
NOT_YOUR_MEALS = "You can change only your own meals."
SESSION_OFF = "{session} is off in this home."
SESSION_NOT_FOUND = "Meal session not found."
OUTSIDE_STAY = "{name} doesn't live in the home on {day}."
MONTH_NOT_OFFERED = "Choose a month from {first} to {last}."
BEFORE_FIRST_MONTH = "Meals can be set from {first}."
TOO_EARLY = "{session} on {day} can't be confirmed yet."
SESSION_CONFIRMED = (
    "{session} was confirmed by {name}, so only the owner or a manager can "
    "change it now."
)
NO_SESSION_ON = "Keep at least one meal session on."
