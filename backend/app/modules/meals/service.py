from sqlmodel import Session

from app.modules.homes.models import Home
from app.modules.meals.constants import STARTING_SESSIONS
from app.modules.meals.models import MealSession


def add_meal_sessions(session: Session, home: Home) -> None:
    """Give a new home its Breakfast, Lunch and Dinner (not committed).

    Args:
        session: The database session.
        home: The new home.
    """
    for kind, is_on in STARTING_SESSIONS:
        session.add(MealSession(home_id=home.id, kind=kind, is_on=is_on))
