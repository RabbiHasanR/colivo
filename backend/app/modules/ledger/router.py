"""The ledger's endpoints: groceries, confirming and the month's entries (Phase 4)."""

from fastapi import Request, Response

from app.api.deps import CurrentMemberDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.ledger import service
from app.modules.ledger.schemas import EntryOut, GroceryIn

router = CoreRouter()


@router.post("/entries/groceries")
def record_groceries(
    request: Request,
    response: Response,
    data: GroceryIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> EntryOut:
    """Record groceries (B1)."""
    entry, _ = service.record_groceries(session, membership, data, clock())
    set_response_message(request, "Groceries saved")
    response.status_code = 201
    return entry


@router.get("/entries/waiting")
def waiting_for(membership: CurrentMemberDep, session: SessionDep) -> list[EntryOut]:
    """The entries waiting for me to confirm, oldest first: Needs you (B3)."""
    return service.waiting_for(session, membership)
