from fastapi import Request, Response
from starlette.exceptions import HTTPException

from app.api.deps import CurrentMemberDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.meals import service
from app.modules.meals.constants import NOT_YOUR_MEALS
from app.modules.meals.schemas import MealEntryIn, MealEntryOut, TodaysMealsOut

router = CoreRouter()


@router.get("/meals/today")
def todays_meals(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> TodaysMealsOut:
    """Today's meals in the home, with Cook for (B9)."""
    set_response_message(request, "Today's meals")
    response.status_code = 200
    return service.todays_meals(session, membership, clock())


@router.put("/meal-entries")
def save_meal_entry(
    request: Request,
    response: Response,
    data: MealEntryIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> MealEntryOut:
    """Set a member's own and guest meals for one date and session (B2).

    Raises:
        HTTPException: 403 for someone else's meals.
    """
    if data.membership_id != membership.id:
        raise HTTPException(403, NOT_YOUR_MEALS)
    set_response_message(request, "Meals saved")
    response.status_code = 200
    return service.save_meal_entry(session, membership, data, clock())
