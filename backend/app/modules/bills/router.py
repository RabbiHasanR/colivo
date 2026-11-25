from fastapi import Request, Response

from app.api.deps import OwnerOrManagerDep
from app.core.clock import ClockDep
from app.core.database import SessionDep
from app.core.router import CoreRouter
from app.core.utils import set_response_message
from app.modules.bills import service
from app.modules.bills.schemas import BillCategoryIn, BillCategoryOut

router = CoreRouter()


@router.get("/bill-categories")
def list_bills(
    request: Request,
    response: Response,
    membership: OwnerOrManagerDep,
    session: SessionDep,
) -> list[BillCategoryOut]:
    """The home's bills, A to Z (owner or manager)."""
    set_response_message(request, "Bills")
    response.status_code = 200
    return service.list_bills(session, membership.home_id)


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
