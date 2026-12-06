import uuid

from fastapi import Request, Response

from app.api.deps import CurrentMemberDep, OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.bills import service
from app.modules.bills.schemas import (
    BillCategoryIn,
    BillCategoryOut,
    BillCategoryPatch,
)

router = CoreRouter()


@router.get("/bill-categories")
def list_bills(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
) -> list[BillCategoryOut]:
    """The home's bills, A to Z, as the one asking may see them (B82)."""
    set_response_message(request, "Bills")
    response.status_code = 200
    return service.list_bills_for(session, membership)


@router.post("/bill-categories")
def add_bill(
    request: Request,
    response: Response,
    data: BillCategoryIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> BillCategoryOut:
    """Add a bill: name, group, estimate and Paid to (owner or manager)."""
    bill = service.add_bill(session, editor, data, clock())
    set_response_message(request, "Bill added")
    response.status_code = 201
    return service.bill_out(session, bill)


@router.patch("/bill-categories/{bill_id}")
def update_bill(
    request: Request,
    response: Response,
    bill_id: uuid.UUID,
    data: BillCategoryPatch,
    editor: OwnerOrManagerDep,
    session: SessionDep,
) -> BillCategoryOut:
    """Change a bill: name, group, estimate or Paid to (owner or manager)."""
    bill = service.update_bill(session, editor, bill_id, data)
    set_response_message(request, "Bill saved")
    response.status_code = 200
    return service.bill_out(session, bill)


@router.delete("/bill-categories/{bill_id}")
def remove_bill(
    request: Request,
    response: Response,
    bill_id: uuid.UUID,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> BillCategoryOut:
    """Remove a bill the home added; it is archived (owner or manager)."""
    bill = service.remove_bill(session, editor, bill_id, clock())
    set_response_message(request, "Bill removed")
    response.status_code = 200
    return service.bill_out(session, bill)
