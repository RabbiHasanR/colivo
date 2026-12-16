import uuid
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from redis import Redis
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select
from starlette.exceptions import HTTPException

from app.core.exceptions import AppError
from app.core.notifier import Channel, Notifier
from app.modules.accounts import codes, sessions, stays
from app.modules.accounts.constants import CODE_LIFETIME
from app.modules.accounts.contact import Contact, partly_hidden
from app.modules.accounts.members import check_name_free, get_member
from app.modules.accounts.models import (
    STAFF,
    IdDocType,
    IdDocument,
    Membership,
    MembershipPeriod,
    MembershipStatus,
    Person,
    Role,
)
from app.modules.accounts.schemas import (
    CodeSentOut,
    ContactChangeIn,
    ContactKind,
    DeactivateIn,
    HomeChoiceOut,
    HomeRefusalOut,
    HomeRefusalReason,
    IdDocumentIn,
    IdDocumentOut,
    LogInIn,
    LogInOut,
    MeHomeOut,
    MemberIn,
    MemberOut,
    MemberPublicOut,
    MemberUpdateIn,
    MeMembershipOut,
    MeOut,
    MePersonOut,
    MeUpdateIn,
    PhotoIn,
    ReactivateIn,
    RoleIn,
    SignUpIn,
)
from app.modules.bills import service as bills_service
from app.modules.files import service as files_service
from app.modules.files.models import AttachmentPurpose
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes import service as homes_service
from app.modules.homes.constants import DEFAULT_TIME_ZONE
from app.modules.homes.models import Home
from app.modules.homes.schemas import RoomAssignIn
from app.modules.ledger import service as ledger_service
from app.modules.meals import service as meals_service

ALREADY_IN_THIS_HOME = "Already a member of this home."
CHOOSE_HOME = "Choose a home."
NOT_IN_HOME = "You're no longer a member of this home."
PAST_MEMBER = "This person was a member of this home. Reactivate them instead."
NO_STAY = "Only someone who lives in the home has a join date."
OWNER_ROLE_FIXED = "The owner's role can't change."
DEACTIVATE_LATER = "Deactivation starts today or earlier."
ALREADY_INACTIVE = "This member is already deactivated."
OWNER_STAYS = "The owner can't be deactivated."
MANAGER_FOR_OWNER = "Only the owner can deactivate a manager."
REACTIVATE_MANAGER_FOR_OWNER = "Only the owner can reactivate a manager."
OWNER_DETAILS_FOR_OWNER = "Only the owner can change the owner's details."
REACTIVATE_TOO_EARLY = "Charges can start again only after their last stay ended."
ALREADY_ACTIVE = "This member is already active."
DEACTIVATE_BEFORE_STAY = "Deactivation can't start before their stay began."
LAST_CONTACT = "They need a phone or an email to log in."
LAST_CONTACT_YOURS = "You need a phone or an email to log in."
CONTACT_TAKEN = "Someone else logs in with that phone or email."
SAME_CONTACT = "That's already your phone or email."
CHANGE_YOURS = "Change yours on My profile."
ONLY_THEY_CAN = "Only they can change their log-in, from My profile."
REACTIVATE_FIRST = "Reactivate them first."
BACK_NEEDED = "Add a photo of the back too; only a passport has one page."
# Told to a phone or email that no longer logs in.
CONTACT_REMOVED = (
    "This {kind} no longer logs in to your Colivo account. "
    "If this wasn't you, tell your home's owner or a manager."
)
# Told to a person's other phone or email when one is added or changed.
CONTACT_ADDED = (
    "{shown} can now log in to your Colivo account. "
    "If this wasn't you, tell your home's owner or a manager."
)
NOT_ADDED = (
    "Not added yet. Ask your home's owner or manager to add you, or create a new home."
)


def find_person(session: Session, contact: Contact) -> Person | None:
    """Return the person who logs in with ``contact``, if anyone does.

    Args:
        session: The database session.
        contact: A phone or email.

    Returns:
        The person, or None.
    """
    column = Person.email if contact.channel == Channel.EMAIL else Person.phone
    return session.exec(select(Person).where(column == contact.value)).first()


def new_person(contact: Contact) -> Person:
    """A person who logs in with ``contact``: their phone or their email.

    Args:
        contact: A phone or email.

    Returns:
        The new person, not yet added to the session.
    """
    if contact.channel == Channel.EMAIL:
        return Person(email=contact.value)
    return Person(phone=contact.value)


def membership_for(
    session: Session, person: Person, home_id: uuid.UUID | None
) -> Membership:
    """The person's active membership of the home a request names.

    A request that names no home acts in the person's only home; with
    several, it must say which (Phase 1b), so a missing header never sends
    a change to the wrong home.

    Args:
        session: The database session.
        person: The logged-in person.
        home_id: The home named in the ``X-Colivo-Home`` header, if any.

    Returns:
        The active membership.

    Raises:
        AppError: 409 "Choose a home." when no home is named and the person
            is active in several; 403 when the named home isn't one they are
            active in now, whether or not it exists.
        HTTPException: 401 when they are active in no home.
    """
    query = select(Membership).where(
        Membership.person_id == person.id,
        Membership.status == MembershipStatus.ACTIVE,
    )
    if home_id is not None:
        query = query.where(Membership.home_id == home_id)
    memberships = session.exec(query.limit(2)).all()
    if home_id is None and len(memberships) > 1:
        raise AppError(
            409, CHOOSE_HOME, HomeRefusalOut(reason=HomeRefusalReason.CHOOSE_HOME)
        )
    if not memberships and home_id is not None:
        # The same answer whether the home exists or not, so nobody learns
        # which homes exist.
        raise AppError(
            403, NOT_IN_HOME, HomeRefusalOut(reason=HomeRefusalReason.NOT_IN_HOME)
        )
    if not memberships:
        raise HTTPException(401, "Log in first.")
    return memberships[0]


def membership_in(
    session: Session, person: Person, home_id: uuid.UUID
) -> Membership | None:
    """The person's membership of one home, active or not (one per home).

    Args:
        session: The database session.
        person: The person.
        home_id: The home.

    Returns:
        The membership, or None if they were never in that home.
    """
    return session.exec(
        select(Membership).where(
            Membership.person_id == person.id, Membership.home_id == home_id
        )
    ).first()


def sign_up(
    session: Session, redis_client: Redis, data: SignUpIn, now: datetime
) -> Membership:
    """Create a home and make the person signing up its owner (FR-83).

    The person, the home, the owner's membership and, when they live there,
    their stay from the first month are saved in one transaction.

    Args:
        session: The database session.
        redis_client: Where one-time codes are kept.
        data: The sign-up form, with the code sent to its contact.
        now: The current time.

    Returns:
        The owner's new membership.

    Raises:
        HTTPException: 400 for a first month that isn't this month or next.
    """
    # The first month says nothing about who someone is, so it is checked
    # before the code (a wrong month doesn't use the code up). Someone already
    # in other homes gets one more (Phase 1b).
    homes_service.check_first_month(data.first_month, now, DEFAULT_TIME_ZONE)
    codes.use_code(redis_client, data.contact, data.code, now)
    person = find_person(session, data.contact) or new_person(data.contact)
    home = homes_service.create_home(
        session, name=data.home_name, address=data.address, first_month=data.first_month
    )
    bills_service.add_starting_bills(session, home)
    ledger_service.add_starting_funds(session, home)
    meals_service.add_meal_sessions(session, home)
    # No ORM relationships, so the session doesn't order inserts by foreign
    # key: flush the parents first.
    session.add(person)
    session.flush()
    meals_service.add_starting_defaults(session, home)
    # The owner signed up themselves: no first log-in check to show.
    membership = Membership(
        home_id=home.id,
        person_id=person.id,
        name=data.name,
        role=Role.OWNER,
        details_checked_at=now,
    )
    session.add(membership)
    if data.lives_here:
        # "I live here too": the owner pays from the first month; otherwise
        # they run the home without a stay and are never charged.
        session.flush()
        session.add(
            MembershipPeriod(
                home_id=home.id,
                membership_id=membership.id,
                starts_on=data.first_month,
            )
        )
    session.commit()
    session.refresh(membership)
    return membership


def get_me(session: Session, membership: Membership, now: datetime) -> MeOut:
    """Describe who is logged in through ``membership``, and their home.

    Args:
        session: The database session.
        membership: The logged-in membership.
        now: The current time, for the room they live in now.

    Returns:
        The person, the membership and the home.
    """
    person = session.get_one(Person, membership.person_id)
    home = session.get_one(Home, membership.home_id)
    adder = membership.created_by and session.get(Membership, membership.created_by)
    document = current_id_document(session, membership)
    return MeOut(
        person=MePersonOut.model_validate(person, from_attributes=True),
        membership=MeMembershipOut(
            id=membership.id,
            name=membership.name,
            role=membership.role,
            status=membership.status,
            joined_on=joined_on(session, membership),
            added_by_name=adder.name if adder else None,
            details_checked=membership.details_checked_at is not None,
            room=homes_service.room_of(session, membership, now),
            id_document_type=document.doc_type if document else None,
            photo_url=files_service.file_url(membership.home_id, membership.photo_id),
        ),
        home=MeHomeOut(
            id=home.id,
            code=home.code,
            name=home.name,
            address=home.address,
            first_month=home.first_month,
            setup_done=homes_service.setup_done(session, home.id),
        ),
        other_homes=[
            each for each in active_homes(session, person) if each.id != home.id
        ],
    )


def request_code(
    redis_client: Redis,
    notifier: Notifier,
    contact: Contact,
    now: datetime,
    scope: str = codes.LOG_IN_SCOPE,
) -> CodeSentOut:
    """Send a one-time code to ``contact`` by SMS or email (FR-94).

    The answer is the same whether or not anyone uses ``contact``, so nobody
    can find out who has an account.

    Args:
        redis_client: Where codes are kept.
        notifier: Sends the SMS or email.
        contact: The phone or email to send it to.
        now: The current time.
        scope: What the code is for: logging in, or one person's change.

    Returns:
        How it was sent, how long it works and when a new one can be sent.
    """
    code = codes.issue_code(redis_client, contact, now, scope)
    minutes = int(CODE_LIFETIME.total_seconds() // 60)
    notifier.send(
        contact.channel,
        contact.value,
        f"Your Colivo code is {code}. It works for {minutes} minutes.",
    )
    return CodeSentOut(
        channel=contact.channel,
        expires_in_seconds=int(CODE_LIFETIME.total_seconds()),
    )


def log_out(redis_client: Redis, token: str) -> None:
    """End the session behind ``token``.

    Args:
        redis_client: Where sessions are kept.
        token: The session cookie's token.
    """
    sessions.end_session(redis_client, token)


def active_homes(session: Session, person: Person) -> list[HomeChoiceOut]:
    """The homes ``person`` is an active member of, by name, with their role.

    Args:
        session: The database session.
        person: The person.

    Returns:
        One row per active home; empty when they are active nowhere.
    """
    rows = session.exec(
        select(Home, Membership.role)
        .join(Membership, col(Membership.home_id) == col(Home.id))
        .where(
            Membership.person_id == person.id,
            Membership.status == MembershipStatus.ACTIVE,
        )
        .order_by(col(Home.name))
    ).all()
    return [
        HomeChoiceOut(id=home.id, name=home.name, address=home.address, role=Role(role))
        for home, role in rows
    ]


def log_in(
    session: Session, redis_client: Redis, data: LogInIn, now: datetime
) -> tuple[Person, LogInOut]:
    """Log in with a one-time code (FR-84).

    A person in one home goes straight to it: the answer is ``me``. With
    several, it is their homes, and the client asks which one (Phase 1b).

    Args:
        session: The database session.
        redis_client: Where one-time codes are kept.
        data: The phone or email, and the code sent to it.
        now: The current time.

    Returns:
        The person, for the session, and the answer: ``me`` when they are in
        one home, otherwise their homes (B96).

    Raises:
        HTTPException: 404 "Not added yet" when the person is active in no
            home: never added, or deactivated (FR-87).
    """
    codes.use_code(redis_client, data.contact, data.code, now)
    person = find_person(session, data.contact)
    homes = active_homes(session, person) if person else []
    if not person or not homes:
        # Only after the right code, so nobody learns who has an account.
        raise HTTPException(404, NOT_ADDED)
    if len(homes) > 1:
        return person, LogInOut(homes=homes)
    membership = membership_for(session, person, homes[0].id)
    return person, LogInOut(me=get_me(session, membership, now))


def add_member(
    session: Session,
    notifier: Notifier,
    adder: Membership,
    data: MemberIn,
    now: datetime,
) -> Membership:
    """Add a member to the adder's home, and tell them so (FR-79).

    The notice goes out only after the member is saved, so nobody is told
    they were added when they weren't.

    Args:
        session: The database session.
        notifier: Sends the SMS or email.
        adder: The owner or manager adding them.
        data: The new member's name, phone or email, join date, role, room
            and ID document, if any.
        now: The current time.

    Returns:
        The new membership.

    Raises:
        HTTPException: 409 when the person is already an active member of
            this home, was one (they are reactivated instead), or an active
            member already has the name. Being active in another home is
            fine (Phase 1b). 404 for a room the home doesn't have, 400 for a
            full one, or when they join after next month (B123). 400 or 404
            for an ID document that ``save_id_document`` refuses.
    """
    person = find_person(session, data.contact)
    existing = person and membership_in(session, person, adder.home_id)
    if existing:
        # One membership per person per home: an active one is a duplicate,
        # an inactive one is reactivated instead.
        active = existing.status == MembershipStatus.ACTIVE
        raise HTTPException(409, ALREADY_IN_THIS_HOME if active else PAST_MEMBER)
    check_name_free(session, adder.home_id, data.name)
    person = person or new_person(data.contact)
    session.add(person)
    session.flush()
    member = Membership(
        home_id=adder.home_id,
        person_id=person.id,
        name=data.name,
        role=data.role,
        created_by=adder.id,
    )
    session.add(member)
    session.flush()
    session.add(
        MembershipPeriod(
            home_id=adder.home_id, membership_id=member.id, starts_on=data.joined_on
        )
    )
    if data.room_id is not None:
        # From their first month, or this one when they joined before it (B123).
        starts_on = homes_service.months_allowed(session, member, now)[0]
        homes_service.move_to_room(session, adder, member, data.room_id, starts_on, now)
    if data.id_document is not None:
        save_id_document(session, member, data.id_document, now)
    record_member_change(
        session,
        member,
        changed_by=adder,
        action=ChangeAction.CREATE,
        new_values={
            "name": member.name,
            "role": member.role,
            "joined_on": data.joined_on.isoformat(),
        },
    )
    session.commit()
    session.refresh(member)
    home = session.get_one(Home, adder.home_id)
    notifier.send(
        data.contact.channel,
        data.contact.value,
        f"{adder.name} added you to {home.name} on Colivo. "
        "Log in with this phone or email and a one-time code.",
    )
    return member


def move_member(
    session: Session,
    editor: Membership,
    member_id: uuid.UUID,
    data: RoomAssignIn,
    now: datetime,
) -> Membership:
    """Move a member to a room, or out of theirs, from a month (B123).

    The member's row is locked first; the room rules are the homes module's.

    Args:
        session: The database session.
        editor: The owner or manager moving them.
        member_id: The member.
        data: The room (or none) and the month.
        now: The current time.

    Returns:
        The member.
    """
    member = get_member(session, editor.home_id, member_id, lock=True)
    homes_service.move_to_room(
        session, editor, member, data.room_id, data.starts_on, now
    )
    session.commit()
    session.refresh(member)
    return member


def joined_on(session: Session, membership: Membership) -> date | None:
    """The member's join date: the start of their first stay; None for none.

    Args:
        session: The database session.
        membership: The member.

    Returns:
        The date, or None for an owner who doesn't live in the home.
    """
    return session.exec(
        select(func.min(MembershipPeriod.starts_on)).where(
            MembershipPeriod.membership_id == membership.id
        )
    ).one()


def member_out(
    session: Session, membership: Membership, viewer: Membership, now: datetime
) -> MemberOut:
    """Describe a member for the members list.

    Args:
        session: The database session.
        membership: The member.
        viewer: The owner or manager reading it, for ``contact_editable``.
        now: The current time, for the room they live in now.

    Returns:
        Their name, phone and email, role, status, join date, whether
        ``viewer`` may change their log-in, the last day they are away, and
        the money they still hold.
    """
    person = session.get_one(Person, membership.person_id)
    document = current_id_document(session, membership)
    return MemberOut(
        id=membership.id,
        name=membership.name,
        phone=person.phone,
        email=person.email,
        role=membership.role,
        status=membership.status,
        joined_on=joined_on(session, membership),
        room=homes_service.room_of(session, membership, now),
        coming_room=homes_service.coming_room_of(session, membership, now),
        move_from=homes_service.first_room_month(session, membership, now),
        shares_rent=homes_service.shares_rent(session, membership, now),
        contact_editable=contact_refusal(session, viewer, membership) is None,
        id_document_type=document.doc_type if document else None,
        photo_url=files_service.file_url(membership.home_id, membership.photo_id),
        away_until=away_until(session, membership, now),
        still_holds=ledger_service.still_holds(session, membership),
    )


def member_public_out(
    session: Session, membership: Membership, now: datetime
) -> MemberPublicOut:
    """Describe a member for the home's other members (B80).

    Args:
        session: The database session.
        membership: The member.
        now: The current time, for the room they live in now.

    Returns:
        Their name, phone and email, role, join date, room, photo, and the
        last day they are away.
    """
    person = session.get_one(Person, membership.person_id)
    return MemberPublicOut(
        id=membership.id,
        name=membership.name,
        phone=person.phone,
        email=person.email,
        role=membership.role,
        joined_on=joined_on(session, membership),
        room=homes_service.room_of(session, membership, now),
        photo_url=files_service.file_url(membership.home_id, membership.photo_id),
        away_until=away_until(session, membership, now),
    )


def away_until(session: Session, membership: Membership, now: datetime) -> date | None:
    """A member's last away day when away today (Phase 3c, B19).

    Args:
        session: The database session.
        membership: The member.
        now: The current time.

    Returns:
        The last day of their approved away days covering today; None when
        they aren't away.
    """
    today = homes_service.home_today(session, membership.home_id, now)
    return meals_service.away_today(session, membership.home_id, today).get(
        membership.id
    )


def list_members(
    session: Session, viewer: Membership, now: datetime
) -> list[MemberOut] | list[MemberPublicOut]:
    """The people in the viewer's home, A to Z, as they may see them (B80).

    Args:
        session: The database session.
        viewer: Who is reading it.
        now: The current time, for the rooms they live in now.

    Returns:
        For the owner and managers, everyone, active and deactivated, with
        everything; for a member, the active ones' public details.
    """
    members = session.exec(
        select(Membership)
        .where(Membership.home_id == viewer.home_id)
        .order_by(func.lower(Membership.name))
    ).all()
    if viewer.role in STAFF:
        return [member_out(session, member, viewer, now) for member in members]
    return [
        member_public_out(session, member, now)
        for member in members
        if member.status == MembershipStatus.ACTIVE
    ]


def update_member(
    session: Session,
    redis_client: Redis,
    notifier: Notifier,
    editor: Membership,
    member_id: uuid.UUID,
    data: MemberUpdateIn,
    now: datetime,
) -> Membership:
    """Change a member's details, for the owner or a manager: all or nothing.

    The join date is the start of the member's first stay, so that stay moves
    (FR-86) under the stays' date rule, the member's meals following (B8).
    A phone or email is changed with no code (B133), unlike your own.

    Args:
        session: The database session.
        redis_client: Where sessions are kept.
        notifier: Tells the member that their log-in changed.
        editor: The owner or manager making the change.
        member_id: The member to change.
        data: The new name, join date, phone or email; what is left out stays.
        now: The current time.

    Returns:
        The changed membership.

    Raises:
        HTTPException: 404 for a member of another home; 403 for a manager
            changing the owner; 400 for a join date they can't have; 409 for
            a name an active member already has; as ``change_log_in``.
    """
    member = get_member(session, editor.home_id, member_id)
    if member.role == Role.OWNER and editor.role != Role.OWNER:
        raise HTTPException(403, OWNER_DETAILS_FOR_OWNER)
    old_values: dict[str, Any] = {}
    new_values: dict[str, Any] = {}
    if data.name is not None and data.name != member.name:
        check_name_free(session, member.home_id, data.name, except_id=member.id)
        old_values["name"], new_values["name"] = member.name, data.name
        member.name = data.name
    if data.joined_on is not None:
        stay = first_stay(session, member)
        if stay is None:
            raise HTTPException(400, NO_STAY)
        before = stay.starts_on
        # The one rule for a stay's dates, as on the Stays card (B8).
        # The Edit form asks for no meals: days it adds start at 0.
        stays.apply_dates(
            session, editor, member, stay, data.joined_on, stay.ends_on, [], now
        )
        if before != data.joined_on:
            old_values["joined_on"] = before.isoformat() if before else None
            new_values["joined_on"] = data.joined_on.isoformat()
    if new_values:
        record_member_change(
            session,
            member,
            changed_by=editor,
            action=ChangeAction.UPDATE,
            old_values=old_values,
            new_values=new_values,
        )
    tell = change_log_in(session, redis_client, notifier, editor, member, data)
    session.commit()
    # Only once it is saved: a refused change tells nobody.
    tell()
    session.refresh(member)
    return member


def change_log_in(
    session: Session,
    redis_client: Redis,
    notifier: Notifier,
    editor: Membership,
    member: Membership,
    data: MemberUpdateIn,
) -> Callable[[], None]:
    """Change the phone and email a member logs in with (not committed, B133).

    Args:
        session: The database session.
        redis_client: Where sessions are kept.
        notifier: Tells the member.
        editor: The owner or manager making the change.
        member: The member.
        data: Only the phone or email sent counts; null removes it.

    Returns:
        What to do once it is saved: tell the member on their old and new
        phone or email, and end their sessions when one was taken away.

    Raises:
        HTTPException: As ``contact_refusal``; 400 for the last way they log
            in; 409 when someone else logs in with it.
    """
    # Locked: their own change at the same moment can't leave them with none.
    person = session.get_one(
        Person, member.person_id, with_for_update=True, populate_existing=True
    )
    new = {
        kind: getattr(data, kind)
        for kind in ContactKind
        if kind in data.model_fields_set
        and getattr(data, kind) != getattr(person, kind)
    }
    if not new:
        return lambda: None
    refusal = contact_refusal(session, editor, member)
    if refusal is not None:
        raise refusal
    before = contacts_of(person)
    old = {kind: getattr(person, kind) for kind in new}
    added = [
        Contact(channel=channel_of(kind), value=value)
        for kind, value in new.items()
        if value is not None
    ]
    if not added and all(kind in new for kind in map(kind_of, before)):
        raise HTTPException(400, LAST_CONTACT)
    for contact in added:
        # Not their own: that one didn't change.
        if find_person(session, contact) is not None:
            raise HTTPException(409, CONTACT_TAKEN)
    try:
        for kind, value in new.items():
            setattr(person, kind, value)
        record_log_in_change(
            session,
            person,
            editor,
            {str(kind): value for kind, value in old.items()},
            {str(kind): value for kind, value in new.items()},
        )
        session.flush()
    except IntegrityError as error:
        # Taken by someone else after the check above: the unique index decides.
        session.rollback()
        raise HTTPException(409, CONTACT_TAKEN) from error

    def tell() -> None:
        if any(value is not None for value in old.values()):
            # A way to log in was taken away: they log in again everywhere.
            sessions.end_sessions(redis_client, person.id)
        for contact in added:
            tell_added(notifier, before, contact)
        for kind, value in old.items():
            if value is not None and new[kind] is None:
                tell_removed(notifier, kind, value)

    return tell


def first_stay(session: Session, member: Membership) -> MembershipPeriod | None:
    """The member's earliest stay, the one their join date belongs to.

    Args:
        session: The database session.
        member: The member.

    Returns:
        The stay, or None for an owner who doesn't live in the home.
    """
    return session.exec(
        select(MembershipPeriod)
        .where(MembershipPeriod.membership_id == member.id)
        .order_by(col(MembershipPeriod.starts_on))
    ).first()


def update_me(
    session: Session, membership: Membership, data: MeUpdateIn, now: datetime
) -> Membership:
    """Fix your own name, and finish the first log-in check (FR-86).

    The room and join date stay with the owner and managers.

    Args:
        session: The database session.
        membership: The logged-in member.
        data: Their name.
        now: The current time.

    Returns:
        The changed membership.

    Raises:
        HTTPException: 409 for a name another active member has.
    """
    check_name_free(session, membership.home_id, data.name, except_id=membership.id)
    if data.name != membership.name:
        record_member_change(
            session,
            membership,
            changed_by=membership,
            action=ChangeAction.UPDATE,
            old_values={"name": membership.name},
            new_values={"name": data.name},
        )
    membership.name = data.name
    membership.details_checked_at = now
    session.commit()
    session.refresh(membership)
    return membership


def record_member_change(
    session: Session,
    member: Membership,
    *,
    changed_by: Membership,
    action: ChangeAction,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
) -> None:
    """Keep a change to ``member`` in the history (FR-27), not yet committed.

    Args:
        session: The database session the change is made in.
        member: The member changed.
        changed_by: Who changed it.
        action: Created or updated.
        old_values: The changed fields before.
        new_values: The changed fields after.
    """
    history.record_change(
        session,
        home_id=member.home_id,
        changed_by=changed_by.id,
        entity=ChangeEntity.MEMBERSHIP,
        entity_id=member.id,
        action=action,
        old_values=old_values,
        new_values=new_values,
    )


def change_role(
    session: Session,
    owner: Membership,
    member_id: uuid.UUID,
    data: RoleIn,
    now: datetime,
) -> Membership:
    """Give or take away the Manager role (FR-62, FR-63), for the owner only.

    Args:
        session: The database session.
        owner: The home's owner.
        member_id: The member whose role changes.
        data: Their new role, member or manager.
        now: The current time.

    Returns:
        The changed membership.

    Raises:
        HTTPException: 404 for another home's member; 400 for the owner,
            whose role never changes, and for taking the Manager role from
            someone who still holds money of the funds (Phase 4, B32).
    """
    member = get_member(session, owner.home_id, member_id)
    if member.role == Role.OWNER:
        raise HTTPException(400, OWNER_ROLE_FIXED)
    if member.role == Role.MANAGER and data.role != Role.MANAGER:
        # A manager holds both funds; a member doesn't.
        ledger_service.check_holds_nothing(session, member)
    if member.role != data.role:
        record_member_change(
            session,
            member,
            changed_by=owner,
            action=ChangeAction.UPDATE,
            old_values={"role": member.role},
            new_values={"role": data.role},
        )
        member.role = data.role
    session.commit()
    session.refresh(member)
    return member


def deactivate(
    session: Session,
    editor: Membership,
    member_id: uuid.UUID,
    data: DeactivateIn,
    now: datetime,
) -> Membership:
    """Deactivate a member from a date (FR-80, FR-92); they can't log in after.

    Their open stay, and their room stay (Phase 2), end on that date; their
    meals and pending change requests from that date on are removed
    (Phase 3b). The member's row is locked first.

    Args:
        session: The database session.
        editor: The owner or manager deactivating them.
        member_id: The member.
        data: The date it starts, and an optional reason.
        now: The current time.

    Returns:
        The deactivated membership.

    Raises:
        HTTPException: 404 for another home's member; 400 for the owner;
            403 for a manager deactivating a manager; 409 when already
            inactive; 400 for a date after today or before their stay began,
            or while they still hold money of the funds (Phase 4, B32).
    """
    member = get_member(session, editor.home_id, member_id, lock=True)
    if member.role == Role.OWNER:
        raise HTTPException(400, OWNER_STAYS)
    if member.role == Role.MANAGER and editor.role != Role.OWNER:
        # A manager can't make managers (FR-64), so can't remove one either.
        raise HTTPException(403, MANAGER_FOR_OWNER)
    if member.status == MembershipStatus.INACTIVE:
        raise HTTPException(409, ALREADY_INACTIVE)
    ledger_service.check_holds_nothing(session, member)
    if data.on > homes_service.home_today(session, member.home_id, now):
        raise HTTPException(400, DEACTIVATE_LATER)
    stay = open_stay(session, member)
    if stay is not None and data.on < stay.starts_on:
        raise HTTPException(400, DEACTIVATE_BEFORE_STAY)
    if stay is not None:
        stay.ends_on = data.on
    homes_service.leave_home(session, member, data.on)
    # Days from then are no longer theirs: their meals and pending requests
    # there go, as when a stay is shortened (Phase 3b, B11).
    meals_service.remove_meals_between(
        session, editor, member, data.on, stays.LAST_DAY, now
    )
    record_member_change(
        session,
        member,
        changed_by=editor,
        action=ChangeAction.UPDATE,
        old_values={"status": member.status},
        new_values={"status": MembershipStatus.INACTIVE, "on": data.on.isoformat()},
    )
    member.status = MembershipStatus.INACTIVE
    session.commit()
    session.refresh(member)
    return member


def open_stay(session: Session, member: Membership) -> MembershipPeriod | None:
    """The member's current stay, the one with no end yet.

    Args:
        session: The database session.
        member: The member.

    Returns:
        The stay, or None when they have none open.
    """
    return session.exec(
        select(MembershipPeriod).where(
            MembershipPeriod.membership_id == member.id,
            col(MembershipPeriod.ends_on).is_(None),
        )
    ).first()


def reactivate(
    session: Session,
    editor: Membership,
    member_id: uuid.UUID,
    data: ReactivateIn,
    now: datetime,
) -> Membership:
    """Reactivate a member from the date charges start again (FR-92).

    A new stay opens on that date; the old ones are kept. The member's row is
    locked first.

    Args:
        session: The database session.
        editor: The owner or manager reactivating them.
        member_id: The member.
        data: The date charges start again.
        now: The current time.

    Returns:
        The reactivated membership.

    Raises:
        HTTPException: 404 for another home's member; 403 for a manager
            reactivating a manager; 409 when already active, or an active
            member has their name; 400 for a date not after their last stay
            ended.
    """
    member = get_member(session, editor.home_id, member_id, lock=True)
    if member.role == Role.MANAGER and editor.role != Role.OWNER:
        # Bringing a manager back is the owner's call, as removing one is.
        raise HTTPException(403, REACTIVATE_MANAGER_FOR_OWNER)
    if member.status == MembershipStatus.ACTIVE:
        raise HTTPException(409, ALREADY_ACTIVE)
    last_end = last_stay_end(session, member)
    if last_end is not None and data.on <= last_end:
        raise HTTPException(400, REACTIVATE_TOO_EARLY)
    # Joining another home meanwhile is fine (Phase 1b); only the name must
    # still be free here.
    check_name_free(session, member.home_id, member.name, except_id=member.id)
    session.add(
        MembershipPeriod(
            home_id=member.home_id, membership_id=member.id, starts_on=data.on
        )
    )
    record_member_change(
        session,
        member,
        changed_by=editor,
        action=ChangeAction.UPDATE,
        old_values={"status": member.status},
        new_values={"status": MembershipStatus.ACTIVE, "on": data.on.isoformat()},
    )
    member.status = MembershipStatus.ACTIVE
    session.commit()
    session.refresh(member)
    return member


def last_stay_end(session: Session, member: Membership) -> date | None:
    """The day the member's latest stay ended, if any stay ended.

    Args:
        session: The database session.
        member: The member.

    Returns:
        The date, or None when no stay has ended.
    """
    return session.exec(
        select(func.max(MembershipPeriod.ends_on)).where(
            MembershipPeriod.membership_id == member.id
        )
    ).one()


# Phase 1c: the phone or email a person logs in with.


def kind_of(contact: Contact) -> ContactKind:
    """Whether ``contact`` is a phone or an email; also its ``person`` column."""
    return ContactKind.EMAIL if contact.channel == Channel.EMAIL else ContactKind.PHONE


def channel_of(kind: ContactKind) -> Channel:
    """How a phone or an email is reached: by SMS or by email."""
    return Channel.EMAIL if kind == ContactKind.EMAIL else Channel.SMS


def contacts_of(person: Person) -> list[Contact]:
    """The phone and email ``person`` logs in with now."""
    return [
        Contact(channel=channel_of(kind), value=value)
        for kind in ContactKind
        if (value := getattr(person, kind)) is not None
    ]


def record_log_in_change(
    session: Session,
    person: Person,
    changed_by: Membership | None,
    old_values: dict[str, Any],
    new_values: dict[str, Any],
) -> None:
    """Keep a change to ``person``'s log-in in every home they are in (FR-27).

    A log-in is the same in every home, so each home keeps its own proof,
    under the person's membership there. The editor is named in their own
    home; elsewhere (and for the person's own change) the person is.

    Args:
        session: The database session the change is made in.
        person: Whose log-in changed.
        changed_by: The owner or manager who changed it; None for the person.
        old_values: The phone or email before, e.g. ``{"email": None}``.
        new_values: The phone or email after.
    """
    memberships = session.exec(
        select(Membership).where(Membership.person_id == person.id)
    ).all()
    for member in memberships:
        editor_here = changed_by is not None and changed_by.home_id == member.home_id
        record_member_change(
            session,
            member,
            changed_by=changed_by if changed_by is not None and editor_here else member,
            action=ChangeAction.UPDATE,
            old_values=old_values,
            new_values=new_values,
        )


def other_kind(kind: ContactKind) -> ContactKind:
    """The other way to log in: the email for a phone, the phone for an email."""
    return ContactKind.PHONE if kind == ContactKind.EMAIL else ContactKind.EMAIL


def tell_added(notifier: Notifier, before: list[Contact], added: Contact) -> None:
    """Tell someone on their phone and email so far, and on the new one (B16)."""
    text = CONTACT_ADDED.format(shown=partly_hidden(added))
    for contact in before:
        notifier.send(contact.channel, contact.value, text)
    notifier.send(
        added.channel,
        added.value,
        f"You can now log in to Colivo with this {kind_of(added)}.",
    )


def tell_removed(notifier: Notifier, kind: ContactKind, removed: str) -> None:
    """Tell someone, on the phone or email removed, that it no longer logs in."""
    notifier.send(channel_of(kind), removed, CONTACT_REMOVED.format(kind=kind))


def request_contact_code(
    redis_client: Redis,
    notifier: Notifier,
    person: Person,
    contact: Contact,
    now: datetime,
) -> CodeSentOut:
    """Send a code to your new phone or email, from My profile.

    Args:
        redis_client: Where codes are kept.
        notifier: Sends the SMS or email.
        person: Whose log-in changes.
        contact: The new phone or email.
        now: The current time.

    Returns:
        How the code was sent, how long it works and when a new one can be
        sent.

    Raises:
        HTTPException: 400 when it is the one they already have.
    """
    if getattr(person, kind_of(contact)) == contact.value:
        raise HTTPException(400, SAME_CONTACT)
    scope = codes.change_scope(person.id)
    return request_code(redis_client, notifier, contact, now, scope)


def set_contact(
    session: Session,
    redis_client: Redis,
    notifier: Notifier,
    person: Person,
    data: ContactChangeIn,
    now: datetime,
    *,
    keep_token: str | None = None,
) -> Person:
    """Save your new phone or email, with the code sent to it (My profile).

    A phone replaces their phone and an email their email.

    Args:
        session: The database session.
        redis_client: Where codes and sessions are kept.
        notifier: Tells the person on their old and new phone or email.
        person: Whose log-in changes.
        data: The new phone or email and its code.
        now: The current time.
        keep_token: The caller's session, kept when theirs ends.

    Returns:
        The changed person.

    Raises:
        HTTPException: 409 when someone else logs in with it; checked only
            after the right code, so nobody learns who has an account.
    """
    scope = codes.change_scope(person.id)
    codes.use_code(redis_client, data.contact, data.code, now, scope)
    holder = find_person(session, data.contact)
    if holder is not None and holder.id != person.id:
        raise HTTPException(409, CONTACT_TAKEN)
    kind = kind_of(data.contact)
    before = contacts_of(person)
    old_value = getattr(person, kind)
    try:
        setattr(person, kind, data.contact.value)
        record_log_in_change(
            session, person, None, {kind: old_value}, {kind: data.contact.value}
        )
        session.commit()
    except IntegrityError as error:
        # Taken by someone else after the check above: the unique index decides.
        session.rollback()
        raise HTTPException(409, CONTACT_TAKEN) from error
    session.refresh(person)
    if old_value is not None:
        # A way to log in was taken away: every other browser logs in again.
        sessions.end_sessions(redis_client, person.id, keep_token)
    tell_added(notifier, before, data.contact)
    return person


def in_another_home(session: Session, member: Membership) -> bool:
    """Whether ``member``'s person is also a member of another home.

    Args:
        session: The database session.
        member: The member.

    Returns:
        True when they have a membership in another home, active or past:
        a past one can be reactivated, and would then log in with it.
    """
    other = session.exec(
        select(Membership.id).where(
            Membership.person_id == member.person_id,
            Membership.home_id != member.home_id,
        )
    ).first()
    return other is not None


def contact_refusal(
    session: Session, editor: Membership, member: Membership
) -> HTTPException | None:
    """Why ``editor`` may not change ``member``'s log-in, or None if they may.

    A log-in belongs to the person in every home, so for someone also in
    another home only they may change it; otherwise one home's owner could
    take over their log-in everywhere. Your own needs a code, on My profile:
    without one, anyone at your open browser could take your account (B134).

    Args:
        session: The database session.
        editor: The owner or manager.
        member: The member whose log-in would change.

    Returns:
        The refusal to raise, or None.
    """
    if member.status != MembershipStatus.ACTIVE:
        return HTTPException(400, REACTIVATE_FIRST)
    if member.role == Role.OWNER and editor.role != Role.OWNER:
        return HTTPException(403, OWNER_DETAILS_FOR_OWNER)
    if editor.person_id == member.person_id:
        return HTTPException(403, CHANGE_YOURS)
    if in_another_home(session, member):
        return HTTPException(403, ONLY_THEY_CAN)
    return None


def remove_contact(
    session: Session,
    redis_client: Redis,
    notifier: Notifier,
    person: Person,
    kind: ContactKind,
    *,
    keep_token: str | None = None,
) -> Person:
    """Stop logging in with your phone or your email (My profile).

    Your sessions end, except the caller's.

    Args:
        session: The database session.
        redis_client: Where sessions are kept.
        notifier: Tells the removed phone or email.
        person: Whose log-in changes.
        kind: Which one to remove.
        keep_token: The caller's session, kept when theirs ends.

    Returns:
        The changed person.

    Raises:
        HTTPException: 400 when they have none of that kind, or it is the last
            way they log in.
    """
    removed = getattr(person, kind)
    if removed is None:
        raise HTTPException(400, f"You have no {kind} to remove.")
    last = HTTPException(400, LAST_CONTACT_YOURS)
    if getattr(person, other_kind(kind)) is None:
        raise last
    try:
        setattr(person, kind, None)
        record_log_in_change(session, person, None, {kind: removed}, {kind: None})
        session.commit()
    except IntegrityError as error:
        # The other one was removed at the same moment, after the check above:
        # the database's "a phone or an email" rule decides.
        session.rollback()
        raise last from error
    session.refresh(person)
    sessions.end_sessions(redis_client, person.id, keep_token)
    tell_removed(notifier, kind, removed)
    return person


def current_id_document(session: Session, member: Membership) -> IdDocument | None:
    """The member's current ID document, if any (FR-60).

    Args:
        session: The database session.
        member: The member.

    Returns:
        The one not replaced, or None: "ID missing".
    """
    return session.exec(
        select(IdDocument).where(
            IdDocument.membership_id == member.id,
            col(IdDocument.replaced_at).is_(None),
        )
    ).first()


def id_document_out(document: IdDocument) -> IdDocumentOut:
    """Describe an ID document for its member, the owner and managers.

    Args:
        document: The ID document.

    Returns:
        Its type, number, links to its images and when it was saved.
    """
    return IdDocumentOut.model_validate(
        {
            "id": document.id,
            "doc_type": document.doc_type,
            "number": document.number,
            "front_url": files_service.link_to(document.home_id, document.front_id),
            "back_url": files_service.file_url(document.home_id, document.back_id),
            "created_at": document.created_at,
        }
    )


def read_id_document(
    session: Session, viewer: Membership, member_id: uuid.UUID
) -> IdDocumentOut | None:
    """A member's current ID document, past members' too (FR-61).

    Args:
        session: The database session.
        viewer: The owner or a manager.
        member_id: The member.

    Returns:
        The ID document, or None: "ID missing".

    Raises:
        HTTPException: 404 for another home's member.
    """
    document = current_id_document(
        session, get_member(session, viewer.home_id, member_id)
    )
    return id_document_out(document) if document else None


def save_id_document(
    session: Session, member: Membership, data: IdDocumentIn, now: datetime
) -> IdDocument:
    """Save ``data`` as the member's ID document (FR-60), not yet committed.

    The current one, if any, is kept as replaced (B41).

    Args:
        session: The database session.
        member: The member.
        data: The ID's type and number, and its uploaded front and back.
        now: The current time.

    Returns:
        The new ID document.

    Raises:
        HTTPException: 400 for an ID other than a passport with no back, or
            an image that isn't a finished ID document upload; 404 for
            another home's image.
    """
    if data.back_id is None and data.doc_type != IdDocType.PASSPORT:
        raise HTTPException(400, BACK_NEEDED)
    for image_id in (data.front_id, data.back_id):
        if image_id is not None:
            files_service.ready_attachment(
                session, member.home_id, image_id, AttachmentPurpose.ID_DOCUMENT
            )
    replaced = current_id_document(session, member)
    if replaced is not None:
        replaced.replaced_at = now
        session.add(replaced)
        # Before the new one, so one current ID per member holds throughout.
        session.flush()
    document = IdDocument(
        home_id=member.home_id,
        membership_id=member.id,
        doc_type=data.doc_type,
        number=data.number,
        front_id=data.front_id,
        back_id=data.back_id,
    )
    session.add(document)
    session.flush()
    return document


def set_id_document(
    session: Session,
    editor: Membership,
    member_id: uuid.UUID,
    data: IdDocumentIn,
    now: datetime,
) -> IdDocument:
    """Save a member's ID document (FR-60): the owner or a manager.

    Args:
        session: The database session.
        editor: The owner or manager saving it.
        member_id: The member, past members included.
        data: The ID's type and number, and its uploaded front and back.
        now: The current time.

    Returns:
        The member's ID document.

    Raises:
        HTTPException: 404 for another home's member or image; 400 as
            ``save_id_document``.
    """
    member = get_member(session, editor.home_id, member_id, lock=True)
    document = save_id_document(session, member, data, now)
    session.commit()
    session.refresh(document)
    return document


def set_photo(
    session: Session, editor: Membership, member: Membership, data: PhotoIn
) -> Membership:
    """Set or remove a member's profile photo (FR-59), kept in the history.

    Args:
        session: The database session.
        editor: Who sets it: the member, or the owner or a manager.
        member: Whose photo it is.
        data: A finished profile photo upload, or None to remove it.

    Returns:
        The member.

    Raises:
        HTTPException: 404 for another home's file; 400 for an unfinished
            upload or another kind of file.
    """
    if data.attachment_id is not None:
        files_service.ready_attachment(
            session, member.home_id, data.attachment_id, AttachmentPurpose.PROFILE_PHOTO
        )
    record_member_change(
        session,
        member,
        changed_by=editor,
        action=ChangeAction.UPDATE,
        old_values={"photo_id": member.photo_id and str(member.photo_id)},
        new_values={"photo_id": data.attachment_id and str(data.attachment_id)},
    )
    member.photo_id = data.attachment_id
    session.add(member)
    session.commit()
    session.refresh(member)
    return member


def set_my_photo(session: Session, membership: Membership, data: PhotoIn) -> Membership:
    """Set or remove your own profile photo (My profile, the first check).

    Args:
        session: The database session.
        membership: The logged-in member.
        data: A finished profile photo upload, or None to remove it.

    Returns:
        The member.
    """
    return set_photo(session, membership, membership, data)


def set_member_photo(
    session: Session, editor: Membership, member_id: uuid.UUID, data: PhotoIn
) -> Membership:
    """Set or remove a member's profile photo: the owner or a manager.

    Args:
        session: The database session.
        editor: The owner or manager.
        member_id: The member.
        data: A finished profile photo upload, or None to remove it.

    Returns:
        The member.

    Raises:
        HTTPException: 404 for another home's member.
    """
    return set_photo(
        session, editor, get_member(session, editor.home_id, member_id), data
    )
