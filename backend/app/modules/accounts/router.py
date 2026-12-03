import uuid

from fastapi import Request, Response
from starlette.exceptions import HTTPException

from app.api.deps import (
    CurrentMemberDep,
    CurrentPersonDep,
    OwnerDep,
    OwnerOrManagerDep,
)
from app.core.clock import ClockDep
from app.core.config import settings
from app.core.database import SessionDep
from app.core.notifier import NotifierDep
from app.core.redis import RedisDep
from app.core.router import CoreRouter
from app.core.schemas import StandardResponse
from app.core.utils import set_response_message
from app.modules.accounts import service, sessions
from app.modules.accounts.constants import SESSION_COOKIE, SESSION_LIFETIME
from app.modules.accounts.members import get_member
from app.modules.accounts.models import Role
from app.modules.accounts.schemas import (
    CodeErrorOut,
    CodeRequestIn,
    CodeSentOut,
    ContactChangeIn,
    ContactKind,
    DeactivateIn,
    HomeChoiceOut,
    HomeRefusalOut,
    IdDocumentIn,
    IdDocumentOut,
    LogInIn,
    LogInOut,
    MemberIn,
    MemberOut,
    MemberPublicOut,
    MemberUpdateIn,
    MeOut,
    MePersonOut,
    MeUpdateIn,
    PhotoIn,
    ReactivateIn,
    RoleIn,
    SignUpIn,
)
from app.modules.homes import service as homes_service
from app.modules.homes.schemas import RentShareIn, RoomAssignIn

router = CoreRouter()

# A refused one-time code: why, and what the person can do next.
CODE_ERRORS: dict[int | str, dict[str, object]] = {
    400: {"model": StandardResponse[CodeErrorOut]},
    429: {"model": StandardResponse[CodeErrorOut]},
}

# Any endpoint that acts in a home can answer these (Phase 1b); declared on
# GET /me so the contract carries the refusal's shape once.
HOME_ERRORS: dict[int | str, dict[str, object]] = {
    403: {"model": StandardResponse[HomeRefusalOut]},
    409: {"model": StandardResponse[HomeRefusalOut]},
}


def set_session_cookie(response: Response, token: str) -> None:
    """Send the session cookie, valid as long as the session (30 days).

    ``HttpOnly``: page scripts can't read it, so an XSS bug can't steal it.
    ``SameSite=Lax``: other sites can't send it with their forms (CSRF).
    ``Secure`` (on outside localhost): it travels over HTTPS only.

    Args:
        response: The response to set it on.
        token: The session token.
    """
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
    )


@router.post("/auth/codes", responses=CODE_ERRORS)
def request_code(
    request: Request,
    response: Response,
    data: CodeRequestIn,
    redis_client: RedisDep,
    notifier: NotifierDep,
    clock: ClockDep,
) -> CodeSentOut:
    """Send a one-time code by SMS or email; the same answer for any contact."""
    sent = service.request_code(redis_client, notifier, data.contact, clock())
    set_response_message(request, "Code sent")
    response.status_code = 200
    return sent


@router.post("/auth/sign-up", status_code=201, responses=CODE_ERRORS)
def sign_up(
    request: Request,
    response: Response,
    data: SignUpIn,
    session: SessionDep,
    redis_client: RedisDep,
    clock: ClockDep,
) -> MeOut:
    """Create a home; the person signing up becomes its owner and is logged in."""
    membership = service.sign_up(session, redis_client, data, clock())
    token = sessions.create_session(redis_client, membership.person_id, clock())
    set_session_cookie(response, token)
    set_response_message(request, "Home created")
    response.status_code = 201
    return service.get_me(session, membership, clock())


@router.post("/auth/log-in", responses=CODE_ERRORS)
def log_in(
    request: Request,
    response: Response,
    data: LogInIn,
    session: SessionDep,
    redis_client: RedisDep,
    clock: ClockDep,
) -> LogInOut:
    """Log in with a phone or email and its one-time code.

    The answer is ``me`` for a person in one home, or their homes to choose
    from.
    """
    person, answer = service.log_in(session, redis_client, data, clock())
    token = sessions.create_session(redis_client, person.id, clock())
    set_session_cookie(response, token)
    set_response_message(request, "Logged in")
    response.status_code = 200
    return answer


@router.post("/auth/log-out")
def log_out(
    request: Request,
    response: Response,
    person: CurrentPersonDep,
    redis_client: RedisDep,
) -> None:
    """End the session and clear its cookie; needs no home (Phase 1b)."""
    service.log_out(redis_client, request.cookies[SESSION_COOKIE])
    response.delete_cookie(SESSION_COOKIE)
    set_response_message(request, "Logged out")
    response.status_code = 200


@router.get("/me", responses=HOME_ERRORS)
def get_me(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> MeOut:
    """Who is logged in, and in which home; renews the cookie for 30 days."""
    set_session_cookie(response, request.cookies[SESSION_COOKIE])
    set_response_message(request, "Logged in")
    response.status_code = 200
    return service.get_me(session, membership, clock())


@router.get("/me/homes")
def my_homes(
    request: Request,
    response: Response,
    person: CurrentPersonDep,
    session: SessionDep,
) -> list[HomeChoiceOut]:
    """The logged-in person's active homes, to choose one; needs no home."""
    set_response_message(request, "Your homes")
    response.status_code = 200
    return service.active_homes(session, person)


@router.get("/members")
def list_members(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> list[MemberOut] | list[MemberPublicOut]:
    """The home's members, as the one asking may see them (B80).

    Everyone with everything for the owner and managers; for a member, the
    current members' names, roles, join dates, rooms and photos.
    """
    set_response_message(request, "Members")
    response.status_code = 200
    return service.list_members(session, membership, clock())


@router.post("/members", status_code=201)
def add_member(
    request: Request,
    response: Response,
    data: MemberIn,
    adder: OwnerOrManagerDep,
    session: SessionDep,
    notifier: NotifierDep,
    clock: ClockDep,
) -> MemberOut:
    """Add a member to the home; they get an SMS or email to log in."""
    if data.role == Role.MANAGER and adder.role != Role.OWNER:
        # FR-64: only the owner makes managers.
        raise HTTPException(403, "Only the owner can add a manager.")
    member = service.add_member(session, notifier, adder, data, clock())
    set_response_message(request, "Member added")
    response.status_code = 201
    return service.member_out(session, member, adder, clock())


@router.patch("/members/{member_id}")
def update_member(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: MemberUpdateIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Change a member's name or join date."""
    member = service.update_member(session, editor, member_id, data, clock())
    set_response_message(request, "Member changed")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.put("/members/{member_id}/room")
def move_member(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: RoomAssignIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Put a member in a room, move them, or take them out, from a date."""
    member = service.move_member(session, editor, member_id, data, clock())
    set_response_message(request, "Room changed")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.put("/members/{member_id}/rent-share")
def set_rent_share(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: RentShareIn,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Include a member with no room in the rent, or stop it (owner only, B128)."""
    member = homes_service.set_rent_share(session, owner, member_id, data, clock())
    set_response_message(request, "Rent share saved")
    response.status_code = 200
    return service.member_out(session, member, owner, clock())


@router.put("/members/{member_id}/id-document")
def set_id_document(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: IdDocumentIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Save a member's ID document: type, number, front and back images.

    Answers with the member, whose ID type changed (B93).
    """
    service.set_id_document(session, editor, member_id, data, clock())
    member = get_member(session, editor.home_id, member_id)
    set_response_message(request, "ID document saved")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.get("/members/{member_id}/id-document")
def read_id_document(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    viewer: OwnerOrManagerDep,
    session: SessionDep,
) -> IdDocumentOut | None:
    """A member's current ID document, or none; past members' too."""
    document = service.read_id_document(session, viewer, member_id)
    set_response_message(request, "ID document")
    response.status_code = 200
    return document


@router.get("/me/id-document")
def read_my_id_document(
    request: Request,
    response: Response,
    membership: CurrentMemberDep,
    session: SessionDep,
) -> IdDocumentOut | None:
    """Your own current ID document in this home, or none."""
    document = service.read_id_document(session, membership, membership.id)
    set_response_message(request, "Your ID document")
    response.status_code = 200
    return document


@router.patch("/me")
def update_me(
    request: Request,
    response: Response,
    data: MeUpdateIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> MeOut:
    """Fix your own name; this also finishes the first log-in check."""
    changed = service.update_me(session, membership, data, clock())
    set_response_message(request, "Details checked")
    response.status_code = 200
    return service.get_me(session, changed, clock())


@router.put("/me/photo")
def set_my_photo(
    request: Request,
    response: Response,
    data: PhotoIn,
    membership: CurrentMemberDep,
    session: SessionDep,
    clock: ClockDep,
) -> MeOut:
    """Set or remove your own profile photo (a finished upload)."""
    changed = service.set_my_photo(session, membership, data)
    set_response_message(request, "Photo saved")
    response.status_code = 200
    return service.get_me(session, changed, clock())


@router.put("/members/{member_id}/photo")
def set_member_photo(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: PhotoIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Set or remove a member's profile photo (owner or manager)."""
    member = service.set_member_photo(session, editor, member_id, data)
    set_response_message(request, "Photo saved")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.put("/members/{member_id}/role")
def change_role(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: RoleIn,
    owner: OwnerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Give or take away the Manager role; the owner only."""
    member = service.change_role(session, owner, member_id, data, clock())
    set_response_message(request, "Role changed")
    response.status_code = 200
    return service.member_out(session, member, owner, clock())


@router.post("/members/{member_id}/deactivate")
def deactivate(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: DeactivateIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Deactivate a member from a date; they can't log in from then on."""
    member = service.deactivate(session, editor, member_id, data, clock())
    set_response_message(request, "Member deactivated")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.post("/members/{member_id}/reactivate")
def reactivate(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: ReactivateIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    clock: ClockDep,
) -> MemberOut:
    """Reactivate a member from the date charges start again."""
    member = service.reactivate(session, editor, member_id, data, clock())
    set_response_message(request, "Member reactivated")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.post("/members/{member_id}/contact/code", responses=CODE_ERRORS)
def request_member_contact_code(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: CodeRequestIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    redis_client: RedisDep,
    notifier: NotifierDep,
    clock: ClockDep,
) -> CodeSentOut:
    """Send a code to a member's new phone or email, to confirm it."""
    sent = service.request_member_contact_code(
        session, redis_client, notifier, editor, member_id, data.contact, clock()
    )
    set_response_message(request, "Code sent")
    response.status_code = 200
    return sent


@router.put("/members/{member_id}/contact", responses=CODE_ERRORS)
def set_member_contact(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    data: ContactChangeIn,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    redis_client: RedisDep,
    notifier: NotifierDep,
    clock: ClockDep,
) -> MemberOut:
    """Save a member's new phone or email with the code sent to it."""
    member = service.set_member_contact(
        session,
        redis_client,
        notifier,
        editor,
        member_id,
        data,
        clock(),
        keep_token=request.cookies[SESSION_COOKIE],
    )
    set_response_message(request, "Log-in changed")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.delete("/members/{member_id}/contact/{channel}")
def remove_member_contact(
    request: Request,
    response: Response,
    member_id: uuid.UUID,
    channel: ContactKind,
    editor: OwnerOrManagerDep,
    session: SessionDep,
    redis_client: RedisDep,
    notifier: NotifierDep,
    clock: ClockDep,
) -> MemberOut:
    """Stop a member logging in with their phone or their email."""
    member = service.remove_member_contact(
        session,
        redis_client,
        notifier,
        editor,
        member_id,
        channel,
        clock(),
        keep_token=request.cookies[SESSION_COOKIE],
    )
    set_response_message(request, "Log-in changed")
    response.status_code = 200
    return service.member_out(session, member, editor, clock())


@router.post("/me/contact/code", responses=CODE_ERRORS)
def request_my_contact_code(
    request: Request,
    response: Response,
    data: CodeRequestIn,
    person: CurrentPersonDep,
    redis_client: RedisDep,
    notifier: NotifierDep,
    clock: ClockDep,
) -> CodeSentOut:
    """Send a code to your new phone or email; needs no home (Phase 1c)."""
    sent = service.request_contact_code(
        redis_client, notifier, person, data.contact, clock(), yourself=True
    )
    set_response_message(request, "Code sent")
    response.status_code = 200
    return sent


@router.put("/me/contact", responses=CODE_ERRORS)
def set_my_contact(
    request: Request,
    response: Response,
    data: ContactChangeIn,
    person: CurrentPersonDep,
    session: SessionDep,
    redis_client: RedisDep,
    notifier: NotifierDep,
    clock: ClockDep,
) -> MePersonOut:
    """Save your new phone or email with its code; your other browsers log out."""
    changed = service.set_contact(
        session,
        redis_client,
        notifier,
        person,
        data,
        clock(),
        keep_token=request.cookies[SESSION_COOKIE],
    )
    set_response_message(request, "Log-in changed")
    response.status_code = 200
    return MePersonOut.model_validate(changed, from_attributes=True)


@router.delete("/me/contact/{channel}")
def remove_my_contact(
    request: Request,
    response: Response,
    channel: ContactKind,
    person: CurrentPersonDep,
    session: SessionDep,
    redis_client: RedisDep,
    notifier: NotifierDep,
) -> MePersonOut:
    """Stop logging in with your phone or your email; other browsers log out."""
    changed = service.remove_contact(
        session,
        redis_client,
        notifier,
        person,
        channel,
        keep_token=request.cookies[SESSION_COOKIE],
        yourself=True,
    )
    set_response_message(request, "Log-in changed")
    response.status_code = 200
    return MePersonOut.model_validate(changed, from_attributes=True)
