from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from app.modules.accounts.members import get_member
from app.modules.accounts.models import Membership
from app.modules.homes.models import Home
from app.modules.meals import service
from app.modules.meals.models import MealDefault, MealSession
from app.modules.meals.schemas import MealPlanIn, MealPlanOut, SkippedOut, SkipReason


def plan_meals(
    session: Session, member: Membership, data: MealPlanIn, now: datetime
) -> MealPlanOut:
    """Set my own meals, eating or not, with the mark (B55, B56).

    A meal that can't change is left as it is and listed with why.

    Args:
        session: The database session.
        member: Whose meals: the one asking.
        data: The dates, eating or not, and the sessions.
        now: The current time.

    Returns:
        How many meals were saved, which were skipped, and today's meals
        after.

    Raises:
        HTTPException: 404 for another home's session.
    """
    # Two saves for one member wait for each other on the member's row.
    member = get_member(session, member.home_id, member.id, lock=True)
    # Every session is the home's before anything is saved.
    sessions = [
        service.get_meal_session(session, member.home_id, wanted.meal_session_id)
        for wanted in data.sessions
    ]
    zone = ZoneInfo(session.get_one(Home, member.home_id).time_zone)
    defaults = session.exec(
        select(MealDefault).where(MealDefault.home_id == member.home_id)
    ).all()
    saved = 0
    skipped: list[SkippedOut] = []
    for day in service.dates_between(data.served_on, data.until or data.served_on):
        for meal_session, wanted in zip(sessions, data.sessions, strict=True):
            reason = skip_reason(session, member, meal_session, day, now, zone)
            if reason:
                skipped.append(
                    SkippedOut(
                        meal_session_id=meal_session.id, served_on=day, reason=reason
                    )
                )
                continue
            own = planned_own(
                data.eating,
                wanted.own,
                service.default_own(defaults, member, meal_session.id),
            )
            service.put_entry(
                session,
                member,
                member,
                meal_session.id,
                day,
                own=own,
                sure=True,
                now=now,
            )
            saved += 1
    session.commit()
    return MealPlanOut(
        saved=saved,
        skipped=skipped,
        today=service.todays_meals(session, member, now),
    )


def skip_reason(
    session: Session,
    member: Membership,
    meal_session: MealSession,
    day: date,
    now: datetime,
    zone: ZoneInfo,
) -> SkipReason | None:
    """Why my meal in a session on a date can't change now, if it can't (B56).

    Args:
        session: The database session.
        member: Whose meal.
        meal_session: The session.
        day: The date.
        now: The current time.
        zone: The home's time zone.

    Returns:
        Off, outside my stay, or locked (closed or confirmed); None when it
        can change.
    """
    if not meal_session.is_on:
        return SkipReason.OFF
    if not service.lives_on(session, member, day):
        return SkipReason.OUTSIDE_STAY
    closed = service.is_closed(member, meal_session, day, now, zone)
    if closed or service.is_locked(
        member, service.session_day(session, meal_session, day)
    ):
        return SkipReason.LOCKED
    return None


def planned_own(eating: bool, sent: Decimal | None, default: Decimal | None) -> Decimal:
    """My own meals in a planned session (B55, B56).

    Args:
        eating: Whether I'm eating.
        sent: The count I sent, if any.
        default: My default in the session, if any.

    Returns:
        0 when not eating; else the count sent, else my default when it is
        above 0, else 1.
    """
    if not eating:
        return Decimal(0)
    return sent or default or Decimal(1)
