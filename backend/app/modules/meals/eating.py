from datetime import datetime
from decimal import Decimal

from sqlmodel import Session, select

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership
from app.modules.meals import service
from app.modules.meals.models import MealDefault
from app.modules.meals.schemas import MealPlanIn, MealPlanOut


def plan_meals(
    session: Session, member: Membership, data: MealPlanIn, now: datetime
) -> MealPlanOut:
    """Set my own meals, eating or not, with the mark (B55, B56).

    Args:
        session: The database session.
        member: Whose meals: the one asking.
        data: The date, eating or not, and the sessions.
        now: The current time.

    Returns:
        How many meals were saved, and today's meals after.

    Raises:
        HTTPException: 404 for another home's session.
    """
    # Two saves for one member wait for each other on the member's row.
    member = get_member(session, member.home_id, member.id, lock=True)
    # Every session is the home's before anything is saved.
    for wanted in data.sessions:
        service.get_meal_session(session, member.home_id, wanted.meal_session_id)
    defaults = session.exec(
        select(MealDefault).where(MealDefault.home_id == member.home_id)
    ).all()
    saved = 0
    for wanted in data.sessions:
        own = wanted.own or eating_own(
            service.default_own(defaults, member, wanted.meal_session_id)
        )
        service.put_entry(
            session,
            member,
            member,
            wanted.meal_session_id,
            data.served_on,
            own=own,
            sure=True,
            now=now,
        )
        saved += 1
    session.commit()
    return MealPlanOut(
        saved=saved, skipped=[], today=service.todays_meals(session, member, now)
    )


def eating_own(default: Decimal | None) -> Decimal:
    """My own meals when I say I'm eating with no count (B55).

    Args:
        default: My default in the session, if any.

    Returns:
        My default when it is above 0, else 1.
    """
    return default if default else Decimal(1)
