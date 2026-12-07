import uuid
from decimal import Decimal

from sqlmodel import Session, col, select

from app.modules.accounts.models import Membership
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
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
            history.record_change(
                session,
                home_id=member.home_id,
                changed_by=member.id,
                entity=ChangeEntity.MEAL_DEFAULT,
                entity_id=row.id,
                action=ChangeAction.DELETE,
                old_values=default_values(row.own),
            )
            session.delete(row)
    for meal_session_id, own in wanted.items():
        put_default(
            session, member, mine.get(meal_session_id), member.id, meal_session_id, own
        )
    if member.uses_home_meal_default != data.uses_home_default:
        history.record_change(
            session,
            home_id=member.home_id,
            changed_by=member.id,
            entity=ChangeEntity.MEMBERSHIP,
            entity_id=member.id,
            action=ChangeAction.UPDATE,
            old_values={"uses_home_meal_default": member.uses_home_meal_default},
            new_values={"uses_home_meal_default": data.uses_home_default},
        )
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
        put_default(
            session,
            editor,
            homes.get(each.meal_session_id),
            None,
            each.meal_session_id,
            each.own,
        )
    session.commit()
    return read_defaults(session, editor)


def put_default(
    session: Session,
    editor: Membership,
    row: MealDefault | None,
    membership_id: uuid.UUID | None,
    meal_session_id: uuid.UUID,
    own: Decimal,
) -> None:
    """Set one default, making its row when there is none, with its history (B49).

    One already at ``own`` is left as it is, with nothing recorded.

    Args:
        session: The database session.
        editor: Who sets it.
        row: The default's row, if it has one.
        membership_id: Whose default; None for the home's.
        meal_session_id: The session.
        own: The default own meals.
    """
    old = row and default_values(row.own)
    if old == default_values(own):
        return
    row = row or MealDefault(
        home_id=editor.home_id,
        membership_id=membership_id,
        meal_session_id=meal_session_id,
        own=own,
    )
    row.own = own
    session.add(row)
    session.flush()
    history.record_change(
        session,
        home_id=editor.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.MEAL_DEFAULT,
        entity_id=row.id,
        action=ChangeAction.UPDATE if old else ChangeAction.CREATE,
        old_values=old,
        new_values=default_values(own),
    )


def default_values(own: Decimal) -> dict[str, str]:
    """A default's own meals for the history, as the database keeps them: ``1.0``.

    Args:
        own: The default own meals.

    Returns:
        Own meals as text.
    """
    return {"own": str(own.quantize(Decimal("0.1")))}
