from decimal import Decimal

from sqlmodel import Session, col, select

from app.modules.accounts.models import Membership
from app.modules.meals import service
from app.modules.meals.models import MealDefault
from app.modules.meals.schemas import (
    MealDefaultIn,
    MealDefaultsOut,
    MyDefaultsIn,
    SessionDefaultOut,
)


def read_defaults(session: Session, viewer: Membership) -> MealDefaultsOut:
    """Each session's default meals: the home's and the viewer's own (B44-B46).

    Args:
        session: The database session.
        viewer: Who is asking.

    Returns:
        Every session of the home, in the order of the day, with its defaults,
        and whether the home's count for the viewer.
    """
    rows = session.exec(
        select(MealDefault).where(MealDefault.home_id == viewer.home_id)
    ).all()
    return MealDefaultsOut(
        uses_home_default=viewer.uses_home_meal_default,
        sessions=[
            SessionDefaultOut(
                meal_session_id=each.id,
                kind=each.kind,
                is_on=each.is_on,
                home=service.own_default(rows, None, each.id) or Decimal(0),
                mine=service.own_default(rows, viewer.id, each.id),
            )
            for each in service.home_sessions(session, viewer.home_id)
        ],
    )


def save_my_defaults(
    session: Session, member: Membership, data: MyDefaultsIn
) -> MealDefaultsOut:
    """Set a member's own default meals and whether the home's count (B44, B46).

    The defaults sent become all of theirs: a session left out has none.

    Args:
        session: The database session.
        member: Whose defaults.
        data: Their defaults, all of them, and the switch.

    Returns:
        Each session's defaults after.

    Raises:
        HTTPException: 404 for another home's session.
    """
    for each in data.defaults:
        service.get_meal_session(session, member.home_id, each.meal_session_id)
    mine = {
        row.meal_session_id: row
        for row in session.exec(
            select(MealDefault).where(MealDefault.membership_id == member.id)
        )
    }
    wanted = {each.meal_session_id: each.own for each in data.defaults}
    for meal_session_id, row in mine.items():
        if meal_session_id not in wanted:
            session.delete(row)
    for meal_session_id, own in wanted.items():
        row = mine.get(meal_session_id) or MealDefault(
            home_id=member.home_id,
            membership_id=member.id,
            meal_session_id=meal_session_id,
            own=own,
        )
        row.own = own
        session.add(row)
    member.uses_home_meal_default = data.uses_home_default
    session.add(member)
    session.commit()
    return read_defaults(session, member)


def save_home_defaults(
    session: Session, editor: Membership, data: list[MealDefaultIn]
) -> MealDefaultsOut:
    """Set the home's default meals for everyone (B45).

    Args:
        session: The database session.
        editor: The owner or a manager.
        data: The sessions to set; others keep theirs.

    Returns:
        Each session's defaults after.

    Raises:
        HTTPException: 404 for another home's session.
    """
    homes = {
        row.meal_session_id: row
        for row in session.exec(
            select(MealDefault).where(
                MealDefault.home_id == editor.home_id,
                col(MealDefault.membership_id).is_(None),
            )
        )
    }
    for each in data:
        service.get_meal_session(session, editor.home_id, each.meal_session_id)
        row = homes.get(each.meal_session_id) or MealDefault(
            home_id=editor.home_id, meal_session_id=each.meal_session_id, own=each.own
        )
        row.own = each.own
        session.add(row)
    session.commit()
    return read_defaults(session, editor)
