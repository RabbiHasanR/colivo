import uuid

from sqlmodel import Session, func, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, MembershipStatus

MEMBER_NOT_FOUND = "Member not found."
NAME_TAKEN = "Someone in this home already has that name."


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


def check_name_free(
    session: Session,
    home_id: uuid.UUID,
    name: str,
    except_id: uuid.UUID | None = None,
) -> None:
    """Refuse a name an active member of the home already has (FR-04).

    Letter case doesn't count: "Maruf" and "maruf" are the same name.

    Args:
        session: The database session.
        home_id: The home.
        name: The name wanted.
        except_id: A member whose own current name doesn't count (editing).

    Raises:
        HTTPException: 409 when the name is taken.
    """
    query = select(Membership.id).where(
        Membership.home_id == home_id,
        Membership.status == MembershipStatus.ACTIVE,
        func.lower(Membership.name) == name.lower(),
    )
    if except_id is not None:
        query = query.where(Membership.id != except_id)
    if session.exec(query).first():
        raise HTTPException(409, NAME_TAKEN)
