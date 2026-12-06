from app.modules.meals.models import MealSessionKind

# The sessions a home starts with (FR-106): Lunch and Dinner on, Breakfast off.
STARTING_SESSIONS = (
    (MealSessionKind.BREAKFAST, False),
    (MealSessionKind.LUNCH, True),
    (MealSessionKind.DINNER, True),
)
