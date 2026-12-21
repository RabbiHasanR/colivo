import uuid
from datetime import date

from fastapi import Request, Response
from starlette.exceptions import HTTPException

from app.api.deps import CurrentMemberDep, OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.homes.dates import home_today, month_start
from app.modules.meals import away, defaults, eating, requests, service
from app.modules.meals.constants import NOT_YOUR_AWAY, NOT_YOUR_MEALS
from app.modules.meals.schemas import (
    AwayChangedOut,
    AwayChangeIn,
    AwayIn,
    AwayOut,
    ChangeRequestIn,
    ChangeRequestOut,
    ConfirmedOut,
    ConfirmIn,
    HomeGuestsIn,
    HomeSummaryOut,
    MealDayKeyIn,
    MealDayOut,
    MealDefaultsIn,
    MealDefaultsOut,
    MealEntryIn,
    MealEntryOut,
    MealMonthOut,
    MealPlanIn,
    MealPlanOut,
    MealSessionOut,
    MealSessionsIn,
    MealUndoIn,
    MyDefaultsIn,
    NewMealSessionIn,
    PlannedOut,
    RequestDecidedOut,
    TodaysMealsOut,
)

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


@router.get("/home/summary")
def home_summary(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> HomeSummaryOut:
    """The numbers on Home's cards: the home fund and this month's (B58)."""
    set_response_message(request, "Home summary")
    response.status_code = 200
    return service.home_summary(session, membership, clock())


@router.get("/meals")
def meal_month(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
    month: date | None = None,
) -> MealMonthOut:
    """The meal grid for a month, by its 1st; this month when none (B12)."""
    now = clock()
    chosen = month or month_start(home_today(session, membership.home_id, now))
    set_response_message(request, "Meals")
    response.status_code = 200
    return service.meal_month(session, membership, chosen, now)


@router.put("/meal-entries")
def save_meal_entry(
    request: Request,
    response: Response,
    data: MealEntryIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> MealEntryOut:
    """Set a member's own and guest meals for one date and session (B2, B16).

    Raises:
        HTTPException: 403 for a member sending someone else's meals.
    """
    if not service.may_change_meals_of(membership, data.membership_id):
        raise HTTPException(403, NOT_YOUR_MEALS)
    set_response_message(request, "Meals saved")
    response.status_code = 200
    return service.save_meal_entry(session, membership, data, clock())


@router.post("/meal-entries/plan")
def plan_meals(
    request: Request,
    response: Response,
    data: MealPlanIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> MealPlanOut:
    """Set own meals, eating or not, with the mark, mine or others' (B55, B78).

    Raises:
        HTTPException: 403 for a member naming anyone but themselves (B79).
    """
    if not all(
        service.may_change_meals_of(membership, each)
        for each in data.membership_ids or []
    ):
        raise HTTPException(403, NOT_YOUR_MEALS)
    set_response_message(request, "Meals planned")
    response.status_code = 200
    return eating.plan_meals(session, membership, data, clock())


@router.get("/meal-entries/planned")
def planned_meals(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[PlannedOut]:
    """My answered meals from today to the end of this month, as runs (B65, B74)."""
    set_response_message(request, "Planned meals")
    response.status_code = 200
    return eating.planned_meals(session, membership, clock())


@router.post("/meal-entries/undo")
def undo_meals(
    request: Request,
    response: Response,
    data: MealUndoIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> MealPlanOut:
    """Put meals back to the default, clearing the mark, mine or others' (B57, B84).

    Raises:
        HTTPException: 403 for a member naming anyone but themselves (B84).
    """
    if not all(
        service.may_change_meals_of(membership, each)
        for each in data.membership_ids or []
    ):
        raise HTTPException(403, NOT_YOUR_MEALS)
    set_response_message(request, "Meal back to the default")
    response.status_code = 200
    return eating.undo_meals(session, membership, data, clock())


@router.put("/meal-days")
def save_home_guests(
    request: Request,
    response: Response,
    data: HomeGuestsIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[MealDayOut]:
    """Set a day's home guests in one or more sessions; staff only (B17, B71)."""
    set_response_message(request, "Home guests saved")
    response.status_code = 200
    return service.save_home_guests(session, membership, data, clock())


@router.post("/meal-days/confirm")
def confirm_days(
    request: Request,
    response: Response,
    data: ConfirmIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> ConfirmedOut:
    """Confirm sessions of one date or a range; staff only (B19, B22, B37)."""
    set_response_message(request, "Meals confirmed")
    response.status_code = 200
    return service.confirm_days(session, membership, data, clock())


@router.post("/meal-days/undo-confirm")
def undo_confirm(
    request: Request,
    response: Response,
    data: MealDayKeyIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> ConfirmedOut:
    """Undo a session's confirmation before it closes; staff only (B38, B39)."""
    set_response_message(request, "Confirmation undone")
    response.status_code = 200
    return service.undo_confirm(session, membership, data, clock())


@router.get("/meal-sessions")
def list_meal_sessions(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[MealSessionOut]:
    """The home's meal sessions, with their weights this month (B26)."""
    set_response_message(request, "Meal sessions")
    response.status_code = 200
    return service.list_meal_sessions(session, membership, clock())


@router.post("/meal-sessions", status_code=201)
def add_meal_session(
    request: Request,
    data: NewMealSessionIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[MealSessionOut]:
    """Add a session, on and last (B50)."""
    set_response_message(request, "Meal session added")
    return service.add_meal_session(session, membership, data, clock())


@router.delete("/meal-sessions/{meal_session_id}")
def remove_meal_session(
    request: Request,
    meal_session_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[MealSessionOut]:
    """Remove a session from today; its past meals stay (B53)."""
    set_response_message(request, "Meal session removed")
    return service.remove_meal_session(session, membership, meal_session_id, clock())


@router.put("/meal-sessions")
def save_meal_sessions(
    request: Request,
    response: Response,
    data: MealSessionsIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[MealSessionOut]:
    """Turn the meal sessions on or off and set their weights (B26-B29, B32)."""
    set_response_message(request, "Meal sessions saved")
    response.status_code = 200
    return service.save_meal_sessions(session, membership, data, clock())


@router.post("/meal-change-requests")
def ask_change(
    request: Request,
    response: Response,
    data: ChangeRequestIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> ChangeRequestOut:
    """Ask to change one's own meals after the lock (B40)."""
    asked = requests.ask_change(session, membership, data, clock())
    set_response_message(request, "Request sent")
    response.status_code = 201
    return asked


@router.get("/meal-change-requests")
def pending_requests(
    membership: CurrentMemberDep, session: SessionDep, clock: ClockDep
) -> list[ChangeRequestOut]:
    """Open change requests: everyone's for staff, a member's own (B41)."""
    return requests.pending_requests(session, membership, clock())


@router.post("/meal-change-requests/{request_id}/approve")
def approve_request(
    request: Request,
    response: Response,
    request_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RequestDecidedOut:
    """Approve a change request: the meal changes at once; staff only (B41)."""
    set_response_message(request, "Request approved")
    response.status_code = 200
    return requests.decide_request(
        session, membership, request_id, approve=True, now=clock()
    )


@router.post("/meal-change-requests/{request_id}/decline")
def decline_request(
    request: Request,
    response: Response,
    request_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> RequestDecidedOut:
    """Decline a change request; staff only (B41)."""
    set_response_message(request, "Request declined")
    response.status_code = 200
    return requests.decide_request(
        session, membership, request_id, approve=False, now=clock()
    )


@router.get("/meal-defaults")
def read_defaults(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
) -> MealDefaultsOut:
    """Each session's default meals: the home's and one's own (B44-B46)."""
    set_response_message(request, "Meal defaults")
    response.status_code = 200
    return defaults.read_defaults(session, membership)


@router.put("/meal-defaults/me")
def save_my_defaults(
    request: Request,
    response: Response,
    data: MyDefaultsIn,
    membership: CurrentMemberDep,
    session: SessionDep,
) -> MealDefaultsOut:
    """Set one's own default meals, all of them, and the switch (B44, B46)."""
    set_response_message(request, "My default meals saved")
    response.status_code = 200
    return defaults.save_my_defaults(session, membership, data)


@router.put("/meal-defaults/home")
def save_home_defaults(
    request: Request,
    response: Response,
    data: MealDefaultsIn,
    membership: OwnerOrManagerDep,
    session: SessionDep,
) -> MealDefaultsOut:
    """Set the home's default meals for everyone; staff only (B45)."""
    set_response_message(request, "Default meals saved")
    response.status_code = 200
    return defaults.save_home_defaults(session, membership, data)


@router.get("/away-days")
def list_away(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    membership_id: uuid.UUID | None = None,
) -> list[AwayOut]:
    """A member's away days, latest first: mine when none is named (B1).

    Raises:
        HTTPException: 403 for a member naming anyone but themselves (B10).
    """
    if membership_id and not service.may_change_meals_of(membership, membership_id):
        raise HTTPException(403, NOT_YOUR_AWAY)
    set_response_message(request, "Away days")
    response.status_code = 200
    return away.list_away(session, membership, membership_id)


@router.post("/away-days")
def add_away(
    request: Request,
    response: Response,
    data: AwayIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> AwayChangedOut:
    """Add away days: their meals become Not eating (B1, B2).

    Raises:
        HTTPException: 403 for a member naming anyone but themselves (B10).
    """
    if data.membership_id and not service.may_change_meals_of(
        membership, data.membership_id
    ):
        raise HTTPException(403, NOT_YOUR_AWAY)
    set_response_message(request, "Away days added")
    response.status_code = 201
    return away.add_away(session, membership, data, clock())


@router.get("/away-days/requests")
def away_requests(
    request: Request,
    response: Response,
    membership: OwnerOrManagerDep,
    session: SessionDep,
) -> list[AwayOut]:
    """The home's away requests waiting for an answer; staff only (B16)."""
    set_response_message(request, "Away requests")
    response.status_code = 200
    return away.away_requests(session, membership)


@router.post("/away-days/{away_id}/approve")
def approve_away(
    request: Request,
    response: Response,
    away_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> AwayChangedOut:
    """Approve an away request: the meals become Not eating; staff only (B16)."""
    set_response_message(request, "Away request approved")
    response.status_code = 200
    return away.approve_away(session, membership, away_id, clock())


@router.post("/away-days/{away_id}/decline")
def decline_away(
    request: Request,
    response: Response,
    away_id: uuid.UUID,
    membership: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> AwayOut:
    """Decline an away request: kept, no meal written; staff only (B16)."""
    set_response_message(request, "Away request declined")
    response.status_code = 200
    return away.decline_away(session, membership, away_id, clock())


@router.patch("/away-days/{away_id}")
def change_away(
    request: Request,
    response: Response,
    away_id: uuid.UUID,
    data: AwayChangeIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> AwayChangedOut:
    """Change the dates or note of away days (B5)."""
    set_response_message(request, "Away days changed")
    response.status_code = 200
    return away.change_away(session, membership, away_id, data, clock())


@router.post("/away-days/{away_id}/cancel")
def cancel_away(
    request: Request,
    response: Response,
    away_id: uuid.UUID,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> AwayChangedOut:
    """Cancel away days: a member's days already past stay (B5, B13)."""
    set_response_message(request, "Away days cancelled")
    response.status_code = 200
    return away.cancel_away(session, membership, away_id, clock())
