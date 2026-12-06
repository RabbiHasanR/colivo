import uuid

from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership

MEMBER_NOT_FOUND = "Member not found."


def get_member(
    session: Session,
    home_id: uuid.UUID,
    member_id: uuid.UUID,
    *,
    lock: bool = False,
) -> Membership:
    """A member of ``home_id``; another home's members are never found.

    Args:
        session: The database session.
        home_id: The home the request is for.
        member_id: The member asked for.
        lock: Lock their row until the commit (status changes), so two
            changes at the same moment can't both pass their checks.

    Returns:
        The membership.

    Raises:
        HTTPException: 404 for another home's member or an unknown id, so
            nobody learns another home's members exist (NFR-03).
    """
    query = select(Membership).where(Membership.id == member_id)
    if lock:
        query = query.with_for_update()
    member = session.exec(query).first()
    if member is None or member.home_id != home_id:
        raise HTTPException(404, MEMBER_NOT_FOUND)
    return member
