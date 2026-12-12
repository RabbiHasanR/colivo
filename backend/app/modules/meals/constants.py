from datetime import time
from decimal import Decimal

# The sessions a home starts with, in the order of the day (FR-106, B50):
# Lunch and Dinner on, Breakfast off; breakfast counts as half a meal, lunch
# and dinner as 1; they close at 7:00 am, 12:00 pm and 6:00 pm (B34).
STARTING_SESSIONS = (
    ("Breakfast", False, Decimal("0.5"), time(7)),
    ("Lunch", True, Decimal(1), time(12)),
    ("Dinner", True, Decimal(1), time(18)),
)

# Every session starts with a home default of 1 plate: plates, never the
# weight, which turns them into billable meals (B54).
STARTING_DEFAULT = Decimal(1)

OUT_OF_RANGE = "Meals can be set up to {last}."
PLAN_OUT_OF_RANGE = "Plan from today up to {last}."
NOT_TODAY = "Plan later days with Plan days."
NOT_YOUR_MEALS = "You can change only your own meals."
SESSION_OFF = "{session} is off in this home."
MEALS_OUTSIDE = (
    "Meals can only be set on the days that come back, before today, in"
    " sessions that are on."
)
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
SESSIONS_CHANGED = "The meal sessions changed. Reload the page."
SESSION_NAME_TAKEN = "There's already a session called {name}."
SESSION_CLOSED = "{session} closed at {time}. Ask the owner or a manager to change it."
CONFIRMATION_STAYS = "{session} closed at {time}, so its confirmation stays."
NOT_LOCKED = "{session} is still open, so change it yourself."
REQUEST_OPEN = (
    "You already asked to change {session} on {day}. Wait for the owner or a manager."
)
REQUEST_NOT_FOUND = "Change request not found."
ALREADY_DECIDED = "This request was already {status}."

# Away days (Phase 3c): longer than this is leaving the home (Deactivate).
AWAY_MOST_DAYS = 92
AWAY_ON_DAY = "You're away on {day}. Shorten your away days first."
ALREADY_AWAY = "{name} is already away {days}."
AWAY_PAST_DAYS = "Days before today stay as they are."
AWAY_CANCELLED = "These away days were already cancelled."
AWAY_WAITING = (
    "These away days wait for the owner or a manager. Cancel them and ask again."
)
AWAY_DECLINED = "These away days were declined."
AWAY_ANSWERED = "This away request was already answered or cancelled."
AWAY_REQUEST_GUESTS = (
    "Guest meals can't be set on days that wait for the owner or a manager."
)
AWAY_TOO_LONG = (
    f"Away days are at most {AWAY_MOST_DAYS} days. Deactivate a member who is leaving."
)
NOT_YOUR_AWAY = (
    "Only the owner or a manager can see or change someone else's away days."
)
AWAY_NOT_FOUND = "Away days not found."
