import re
import secrets
import uuid
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import zip_longest
from typing import NamedTuple
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement
from sqlmodel import Session, and_, col, func, or_, select
from starlette.exceptions import HTTPException

from app.modules.accounts.members import get_member
from app.modules.accounts.models import (
    STAFF,
    Membership,
    MembershipPeriod,
    MembershipStatus,
    Role,
)
from app.modules.bills.models import BillCategory, StartingBill
from app.modules.contacts import service as contacts_service
from app.modules.files import service as files_service
from app.modules.files.models import AttachmentPurpose
from app.modules.files.schemas import PhotoOut
from app.modules.history import service as history
from app.modules.history.models import ChangeAction, ChangeEntity
from app.modules.homes.constants import (
    ALREADY_IN_ROOM,
    BEDS_BELOW_PEOPLE,
    HAS_A_ROOM,
    HOME_PHOTOS_MAX,
    MOVE_NOT_LIVING_HERE,
    MOVE_PAST_MEMBER,
    NOT_IN_ROOM,
    OWNER_SHARES_RENT,
    PHOTO_IN_USE,
    PHOTO_NOT_FOUND,
    PHOTOS_FULL,
    PHOTOS_OVER,
    RENT_CHANGE_MONTH,
    RENT_CHANGE_MONTHS_AHEAD,
    RENT_CHANGE_NOT_FOUND,
    RENT_NOT_SET,
    RENT_STARTED,
    ROOM_FULL,
    ROOM_FULL_NOW,
    ROOM_HAS_PEOPLE,
    ROOM_MONTHS,
    ROOM_NAME_TAKEN,
    ROOM_NOT_FOUND,
    ROOM_PHOTOS_MAX,
    ROOM_TOO_EARLY,
    SETUP_STEPS,
)
from app.modules.homes.dates import (
    home_today,
    month_start,
    month_text,
    next_month_start,
)
from app.modules.homes.models import (
    ExpenseShare,
    Home,
    HomePhoto,
    HomeRent,
    HomeRentBasis,
    HomeRulesVersion,
    RentBasis,
    Room,
    RoomAssignment,
    RoomPhoto,
    RoomRent,
)
from app.modules.homes.schemas import (
    HomeDetailsOut,
    HomeDetailsPatch,
    HomeDetailsPublicOut,
    HomePhotosIn,
    HomeRulesIn,
    HomeRulesOut,
    RentBasisChangeOut,
    RentBasisFrom,
    RentChangeIn,
    RentOut,
    RentShareIn,
    RoomIn,
    RoomLeaveIn,
    RoomOut,
    RoomPatch,
    RoomPersonIn,
    RoomPersonOut,
    RoomPhotosIn,
    RoomRefOut,
    RoomsOut,
    SetupOut,
    SetupStep,
)

PAISA = Decimal("0.01")


def check_first_month(first_month: date, now: datetime, time_zone: str) -> None:
    """Allow only this month or next as a new home's first month (FR-83).

    "This month" is the month in the home's time zone, not the server's.

    Args:
        first_month: The chosen first month, as its 1st.
        now: The current time.
        time_zone: The home's time zone, e.g. ``Asia/Dhaka``.

    Raises:
        HTTPException: 400 when it is another month or not on the 1st.
    """
    today = now.astimezone(ZoneInfo(time_zone)).date()
    if first_month not in {month_start(today), next_month_start(today)}:
        raise HTTPException(400, "The first month must be this month or next.")


def home_code_for(name: str, digits: str) -> str:
    """Make a Home ID such as ``OF-4827`` from a home's name (FR-88).

    The letters are the first letters of the name's first two words ("Our
    Flat" → ``OF``), or the first two of a one-word name ("Sunrise" → ``SU``).
    Only Latin letters count; missing letters are ``X``.

    Args:
        name: The home's name.
        digits: Four drawn digits.

    Returns:
        The Home ID.
    """
    words = re.findall(r"[A-Za-z]+", name)
    letters = (
        "".join(word[0] for word in words[:2]) if len(words) > 1 else "".join(words)
    )
    return f"{letters[:2].upper():X<2}-{digits}"


def random_digits() -> str:
    """Draw four random digits for a Home ID.

    Returns:
        Four digits, e.g. ``"0482"``.
    """
    return f"{secrets.randbelow(10_000):04d}"


def create_home(
    session: Session,
    *,
    name: str,
    address: str | None,
    first_month: date,
    draw_digits: Callable[[], str] = random_digits,
) -> Home:
    """Add a new home with a Home ID no other home has (not committed).

    A taken ID is drawn again. Two sign-ups drawing the same free ID at the
    same moment are stopped by the unique index (a 500, very unlikely with
    10,000 IDs per pair of letters).

    Args:
        session: The database session.
        name: The home's name.
        address: Its optional address.
        first_month: Its first month, as the 1st.
        draw_digits: Where the Home ID's digits come from (tests fix them).

    Returns:
        The home, flushed.
    """
    code = home_code_for(name, draw_digits())
    while session.exec(select(Home.id).where(Home.code == code)).first():
        code = home_code_for(name, draw_digits())
    home = Home(
        code=code,
        name=name,
        address=address,
        first_month=first_month,
    )
    session.add(home)
    session.flush()
    return home


def has_rooms(session: Session, home_id: uuid.UUID) -> bool:
    """Whether the home has a room (not archived).

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        True once a room was added and not removed.
    """
    found = session.exec(
        select(Room.id).where(Room.home_id == home_id, col(Room.archived_at).is_(None))
    ).first()
    return found is not None


def get_setup(session: Session, home_id: uuid.UUID) -> SetupOut:
    """The new-home checklist of ``home_id`` (FR-95).

    The home exists, so "home created" is done; "landlord" once the
    landlord's rent is set (Phase 2 group 9); "members" is done once anyone
    besides the owner is active; "rooms" once it has a room in use, and
    "rules" once the owner has saved the home rules; "bills" once the home
    has a bill of its own besides Household and Landlord rent.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The steps in order, each done or not.
    """
    done = {"home_created"}
    if home_rents(session, home_id):
        done.add("landlord")
    if other_active_members(session, home_id) > 0:
        done.add("members")
    if has_rooms(session, home_id):
        done.add("rooms")
    if current_rules(session, home_id) is not None:
        done.add("rules")
    if has_own_bill(session, home_id):
        done.add("bills")
    return SetupOut(steps=[SetupStep(key=key, done=key in done) for key in SETUP_STEPS])


def setup_done(session: Session, home_id: uuid.UUID) -> bool:
    """Whether every step of the new-home checklist is done (B65).

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        True once the checklist has nothing left to do.
    """
    return all(step.done for step in get_setup(session, home_id).steps)


def has_own_bill(session: Session, home_id: uuid.UUID) -> bool:
    """Whether the home uses a bill of its own, not only the two it starts with.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        True once an active bill other than Household and Landlord rent exists.
    """
    return (
        session.exec(
            select(BillCategory.id).where(
                BillCategory.home_id == home_id,
                col(BillCategory.archived_at).is_(None),
                col(BillCategory.starting).is_(None),
            )
        ).first()
        is not None
    )


def other_active_members(session: Session, home_id: uuid.UUID) -> int:
    """How many active members the home has besides its owner.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The count.
    """
    return session.exec(
        select(func.count())
        .select_from(Membership)
        .where(
            Membership.home_id == home_id,
            Membership.status == MembershipStatus.ACTIVE,
            Membership.role != Role.OWNER,
        )
    ).one()


def money_text(amount: Decimal) -> str:
    """Money as the history keeps it: a string to the paisa, "8000.00".

    Args:
        amount: An amount in ৳.

    Returns:
        The amount with two decimals.
    """
    return str(amount.quantize(PAISA))


def add_room(session: Session, editor: Membership, data: RoomIn, now: datetime) -> Room:
    """Add a room to the editor's home, with its rent (FR-02).

    The rent applies from this month, or from the home's first month if that
    is still to come. Its photos and people are saved with it, or nothing is
    (B116, B121).

    Args:
        session: The database session.
        editor: The owner or manager adding it.
        data: The room's name, rent, beds, photos and people.
        now: The current time.

    Returns:
        The new room.

    Raises:
        HTTPException: 409 for a name in use; as ``attach_room_photos`` and
            ``move_in`` for a photo or a person.
    """
    home = session.get_one(Home, editor.home_id)
    check_room_name_free(session, home.id, data.name)
    starts_on = max(home.first_month, month_start(home_today(session, home.id, now)))
    room = Room(home_id=home.id, name=data.name, beds=data.beds)
    session.add(room)
    session.flush()
    session.add(
        RoomRent(
            home_id=home.id, room_id=room.id, starts_on=starts_on, amount=data.rent
        )
    )
    history.record_change(
        session,
        home_id=home.id,
        changed_by=editor.id,
        entity=ChangeEntity.ROOM,
        entity_id=room.id,
        action=ChangeAction.CREATE,
        new_values={
            "name": room.name,
            "rent": money_text(data.rent),
            "beds": room.beds,
        },
    )
    attach_room_photos(session, editor, room, data.photo_ids)
    for person in data.people:
        move_in(session, editor, room.id, person, now)
    session.commit()
    session.refresh(room)
    return room


def check_room_name_free(
    session: Session,
    home_id: uuid.UUID,
    name: str,
    except_id: uuid.UUID | None = None,
) -> None:
    """Refuse a room name the home already uses, in any letter case.

    Removed (archived) rooms free their names, as the unique index does.

    Args:
        session: The database session.
        home_id: The home.
        name: The wanted name.
        except_id: A room that may keep its own name (when renaming it).

    Raises:
        HTTPException: 409 naming the room that has it.
    """
    query = select(Room.name).where(
        Room.home_id == home_id,
        func.lower(Room.name) == name.lower(),
        col(Room.archived_at).is_(None),
    )
    if except_id is not None:
        query = query.where(Room.id != except_id)
    taken = session.exec(query).first()
    if taken is not None:
        raise HTTPException(409, ROOM_NAME_TAKEN.format(name=taken))


def get_room(
    session: Session, home_id: uuid.UUID, room_id: uuid.UUID, *, lock: bool = False
) -> Room:
    """One of the home's rooms; another home's, or a removed one, is not found.

    Args:
        session: The database session.
        home_id: The home asking.
        room_id: The room.
        lock: Lock its row until the transaction ends (``SELECT … FOR UPDATE``).

    Returns:
        The room.

    Raises:
        HTTPException: 404, never saying whether another home has it.
    """
    query = select(Room).where(
        Room.id == room_id,
        Room.home_id == home_id,
        col(Room.archived_at).is_(None),
    )
    if lock:
        query = query.with_for_update()
    room = session.exec(query).first()
    if room is None:
        raise HTTPException(404, ROOM_NOT_FOUND)
    return room


def update_room(
    session: Session,
    editor: Membership,
    room_id: uuid.UUID,
    data: RoomPatch,
    now: datetime,
) -> Room:
    """Change a room's name, rent or beds.

    No month is closed before Phase 6, so a rent change corrects the room's
    current rent in place; the old value stays in the history.

    Args:
        session: The database session.
        editor: The owner or manager changing it.
        room_id: The room.
        data: The fields to change.
        now: The current time (dated rent changes use it in Phase 6).

    Returns:
        The changed room.

    Raises:
        HTTPException: 404 for another home's room; 409 for a name in use;
            400 for fewer beds than the people in it.
    """
    room = get_room(session, editor.home_id, room_id, lock=True)
    rent = current_rent(session, room)
    old_values: dict[str, object] = {}
    new_values: dict[str, object] = {}
    if data.name is not None and data.name != room.name:
        check_room_name_free(session, room.home_id, data.name, except_id=room.id)
        old_values["name"], new_values["name"] = room.name, data.name
        room.name = data.name
    if data.beds is not None and data.beds != room.beds:
        people = busiest(session, room, home_today(session, room.home_id, now))
        if data.beds < people:
            raise HTTPException(
                400, BEDS_BELOW_PEOPLE.format(name=room.name, people=people)
            )
        old_values["beds"], new_values["beds"] = room.beds, data.beds
        room.beds = data.beds
    if data.rent is not None and data.rent != rent.amount:
        old_values["rent"] = money_text(rent.amount)
        new_values["rent"] = money_text(data.rent)
        rent.amount = data.rent
    if new_values:
        history.record_change(
            session,
            home_id=room.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.ROOM,
            entity_id=room.id,
            action=ChangeAction.UPDATE,
            old_values=old_values,
            new_values=new_values,
        )
    session.commit()
    session.refresh(room)
    return room


def remove_room(
    session: Session, editor: Membership, room_id: uuid.UUID, now: datetime
) -> Room:
    """Remove a room: it is archived, never deleted (FR-96).

    Args:
        session: The database session.
        editor: The owner or manager removing it.
        room_id: The room.
        now: The current time.

    Returns:
        The archived room.

    Raises:
        HTTPException: 400 while anyone lives in it.
    """
    room = get_room(session, editor.home_id, room_id, lock=True)
    if busiest(session, room, home_today(session, room.home_id, now)):
        raise HTTPException(400, ROOM_HAS_PEOPLE)
    room.archived_at = now
    history.record_change(
        session,
        home_id=room.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.ROOM,
        entity_id=room.id,
        action=ChangeAction.DELETE,
        old_values={"name": room.name},
    )
    session.commit()
    session.refresh(room)
    return room


def in_force(
    table: type[RoomAssignment] | type[ExpenseShare], day: date
) -> ColumnElement[bool]:
    """The rows in force on a day: started, and not ended by it (B124)."""
    return and_(
        col(table.starts_on) <= day,
        or_(col(table.ends_on).is_(None), col(table.ends_on) > day),
    )


def to_come(day: date) -> ColumnElement[bool]:
    """The room stays planned after a day: a replaced plan has an end."""
    return and_(
        col(RoomAssignment.starts_on) > day, col(RoomAssignment.ends_on).is_(None)
    )


def room_stay(
    session: Session, member: Membership, when: ColumnElement[bool]
) -> RoomAssignment | None:
    """A member's room stay, in force or planned.

    Args:
        session: The database session.
        member: The member.
        when: ``in_force`` on a day, or ``to_come`` after it.

    Returns:
        The stay, or None.
    """
    return session.exec(
        select(RoomAssignment).where(RoomAssignment.membership_id == member.id, when)
    ).first()


def room_ref(session: Session, stay: RoomAssignment | None) -> RoomRefOut | None:
    """A room stay as the members list and My profile show it."""
    if stay is None:
        return None
    room = session.get_one(Room, stay.room_id)
    return RoomRefOut(
        id=room.id, name=room.name, since=stay.starts_on, leaves_on=stay.ends_on
    )


def room_of(session: Session, member: Membership, now: datetime) -> RoomRefOut | None:
    """The room a member lives in now, for the members list and My profile.

    Args:
        session: The database session.
        member: The member.
        now: The current time.

    Returns:
        The room, since when, and when they leave it if that is planned; None
        when they are in no room.
    """
    today = home_today(session, member.home_id, now)
    return room_ref(
        session, room_stay(session, member, in_force(RoomAssignment, today))
    )


def coming_room_of(
    session: Session, member: Membership, now: datetime
) -> RoomRefOut | None:
    """The room a member has a plan to live in from next month (B124), if any."""
    today = home_today(session, member.home_id, now)
    return room_ref(session, room_stay(session, member, to_come(today)))


def end_from(
    session: Session,
    table: type[RoomAssignment] | type[ExpenseShare],
    member: Membership,
    day: date,
) -> None:
    """End a member's rows that go on past ``day``; later ones never start.

    Args:
        session: The database session.
        table: Their room stays, or the bills they share without a room.
        member: The member.
        day: The first day they no longer count.
    """
    rows = session.exec(
        select(table).where(
            table.membership_id == member.id,
            or_(col(table.ends_on).is_(None), col(table.ends_on) > day),
        )
    ).all()
    for row in rows:
        row.ends_on = max(row.starts_on, day)
    session.flush()


def leave_home(session: Session, member: Membership, on: date) -> None:
    """End a leaving member's room stays and shares on ``on`` (not committed).

    Args:
        session: The database session.
        member: The member being deactivated.
        on: The day their stay in the home ends.
    """
    end_from(session, RoomAssignment, member, on)
    end_from(session, ExpenseShare, member, on)


def move_leaving(
    session: Session, member: Membership, old_end: date, new_end: date
) -> None:
    """Move the room stays and shares that ended with a stay (not committed).

    The counterpart of ``leave_home`` when the day a member left is corrected
    (Phase 3b, B12); no beds check, since past days hold no new bed.

    Args:
        session: The database session.
        member: Whose stay was corrected.
        old_end: The day they left before.
        new_end: The day they left now.
    """
    for table in (RoomAssignment, ExpenseShare):
        rows = session.exec(
            select(table).where(
                table.membership_id == member.id, table.ends_on == old_end
            )
        ).all()
        for row in rows:
            row.ends_on = new_end
    session.flush()


def reopen_leaving(session: Session, member: Membership, left_on: date) -> None:
    """Reopen the room stays and shares that ended with a stay (not committed).

    The counterpart of ``leave_home`` when a member's last leaving is undone
    (Phase 3b, B16). Each room must have their bed from that day on.

    Args:
        session: The database session.
        member: Whose leaving is undone.
        left_on: The day they left.

    Raises:
        HTTPException: 409 when one of those rooms is full now (B17).
    """
    room_stays = session.exec(
        select(RoomAssignment).where(
            RoomAssignment.membership_id == member.id,
            RoomAssignment.ends_on == left_on,
        )
    ).all()
    for stay in room_stays:
        room = get_room(session, member.home_id, stay.room_id, lock=True)
        if busiest(session, room, left_on) >= room.beds:
            raise HTTPException(409, ROOM_FULL_NOW.format(name=room.name))
    for table in (RoomAssignment, ExpenseShare):
        rows = session.exec(
            select(table).where(
                table.membership_id == member.id, table.ends_on == left_on
            )
        ).all()
        for row in rows:
            row.ends_on = None
    session.flush()


def room_months(today: date) -> list[date]:
    """The months, by their 1st, a room may be joined or left from (B123)."""
    return [month_start(today), next_month_start(today)]


def first_room_month(
    session: Session, member: Membership, now: datetime
) -> date | None:
    """The first month a member's room may start in: their own, or this one.

    Args:
        session: The database session.
        member: The member.
        now: The current time.

    Returns:
        The month's 1st, later than next month for someone joining later; None
        for someone who doesn't live in the home now (a past member, or an
        owner who only runs it).
    """
    lives_from = session.exec(
        select(col(MembershipPeriod.starts_on)).where(
            MembershipPeriod.membership_id == member.id,
            col(MembershipPeriod.ends_on).is_(None),
        )
    ).first()
    if lives_from is None:
        return None
    today = home_today(session, member.home_id, now)
    return max(month_start(today), month_start(lives_from))


def months_allowed(session: Session, member: Membership, now: datetime) -> list[date]:
    """The months a member's room may change from: one or both of two (B123).

    Args:
        session: The database session.
        member: The member.
        now: The current time.

    Returns:
        The months' 1sts.

    Raises:
        HTTPException: 400 for a past member, someone who doesn't live in the
            home, or someone who joins after next month.
    """
    if member.status != MembershipStatus.ACTIVE:
        raise HTTPException(400, MOVE_PAST_MEMBER)
    first = first_room_month(session, member, now)
    if first is None:
        raise HTTPException(400, MOVE_NOT_LIVING_HERE)
    today = home_today(session, member.home_id, now)
    months = [month for month in room_months(today) if month >= first]
    if not months:
        before = month_start(first - timedelta(days=1))
        raise HTTPException(
            400,
            ROOM_TOO_EARLY.format(joins=month_text(first), month=month_text(before)),
        )
    return months


def move_to_room(
    session: Session,
    editor: Membership,
    member: Membership,
    room_id: uuid.UUID | None,
    starts_on: date,
    now: datetime,
) -> None:
    """Put a member in a room, or in none, from a month (not committed).

    Whatever was planned is replaced, so nobody is in two rooms in one month
    (B123, B124). The room they are in then, chosen again, simply goes on.

    Args:
        session: The database session.
        editor: The owner or manager doing it.
        member: Who moves, their row locked.
        room_id: The room; None takes them out of theirs.
        starts_on: The month's 1st.
        now: The current time.

    Raises:
        HTTPException: 400 for a month not allowed, the room they are already
            in, or a full one; 404 for a room the home doesn't have; as
            ``months_allowed``.
    """
    months = months_allowed(session, member, now)
    if starts_on not in months:
        names = " or ".join(month_text(month) for month in months)
        raise HTTPException(400, ROOM_MONTHS.format(months=names))
    stay = room_stay(session, member, in_force(RoomAssignment, starts_on))
    if room_id is None:
        leave_room(session, editor, member, stay, starts_on, now)
        return
    room = get_room(session, member.home_id, room_id, lock=True)
    if stay is None or stay.room_id != room.id:
        stay = RoomAssignment(
            home_id=member.home_id,
            room_id=room.id,
            membership_id=member.id,
            starts_on=starts_on,
        )
    elif stay.ends_on is None:
        raise HTTPException(400, ALREADY_IN_ROOM.format(name=room.name))
    # A stay that goes on needs its bed only from the day it was to end.
    needed_from = stay.ends_on or starts_on
    end_from(session, RoomAssignment, member, starts_on)
    if busiest(session, room, needed_from) >= room.beds:
        raise HTTPException(
            400, ROOM_FULL.format(name=room.name, beds=beds_text(room.beds))
        )
    stay.ends_on = None
    session.add(stay)
    session.flush()
    # With a room they share as everyone does (B128).
    end_from(session, ExpenseShare, member, starts_on)
    history.record_change(
        session,
        home_id=member.home_id,
        changed_by=editor.id,
        entity=ChangeEntity.ROOM_ASSIGNMENT,
        entity_id=stay.id,
        action=ChangeAction.CREATE,
        new_values={
            "member": member.name,
            "room": room.name,
            "on": starts_on.isoformat(),
        },
    )


def leave_room(
    session: Session,
    editor: Membership,
    member: Membership,
    stay: RoomAssignment | None,
    starts_on: date,
    now: datetime,
) -> None:
    """Take a member out of their room, and any plan, from a month (not committed).

    Args:
        session: The database session.
        editor: The owner or manager doing it.
        member: Who leaves.
        stay: The room they would be in then, if any: kept in the history.
        starts_on: The month's 1st.
        now: The current time.
    """
    today = home_today(session, member.home_id, now)
    plan = room_stay(session, member, to_come(today))
    end_from(session, RoomAssignment, member, starts_on)
    if plan is not None:
        # They were to stop sharing the rent without a room when it began.
        until_then = and_(
            col(ExpenseShare.ends_on) == plan.starts_on,
            col(ExpenseShare.starts_on) < plan.starts_on,
        )
        for share in shares_of(session, member, until_then):
            share.ends_on = None
    if stay is not None:
        history.record_change(
            session,
            home_id=member.home_id,
            changed_by=editor.id,
            entity=ChangeEntity.ROOM_ASSIGNMENT,
            entity_id=stay.id,
            action=ChangeAction.DELETE,
            old_values={
                "member": member.name,
                "room": session.get_one(Room, stay.room_id).name,
            },
            new_values={"on": starts_on.isoformat()},
        )


def busiest(session: Session, room: Room, day: date) -> int:
    """The most people in a room at once from ``day`` on, plans included (B125).

    Args:
        session: The database session.
        room: The room, locked when a bed is about to be taken.
        day: The first day that counts.

    Returns:
        The most people on any day from then on.
    """
    stays = session.exec(
        select(RoomAssignment).where(
            RoomAssignment.room_id == room.id,
            or_(
                col(RoomAssignment.ends_on).is_(None), col(RoomAssignment.ends_on) > day
            ),
        )
    ).all()
    # It only gets busier on the days someone moves in.
    days = {day} | {stay.starts_on for stay in stays if stay.starts_on > day}
    return max(
        sum(
            stay.starts_on <= each and (stay.ends_on is None or stay.ends_on > each)
            for stay in stays
        )
        for each in days
    )


def add_room_person(
    session: Session,
    editor: Membership,
    room_id: uuid.UUID,
    person: RoomPersonIn,
    now: datetime,
) -> None:
    """Put someone living in the home in a room, or keep them in it (B119, B126).

    Args:
        session: The database session.
        editor: The owner or manager doing it.
        room_id: The room.
        person: Who, and from which month.
        now: The current time.

    Raises:
        HTTPException: As ``move_in``.
    """
    move_in(session, editor, room_id, person, now)
    session.commit()


def move_in(
    session: Session,
    editor: Membership,
    room_id: uuid.UUID,
    person: RoomPersonIn,
    now: datetime,
) -> None:
    """Move a member to a room, their row locked first (not committed).

    Args:
        session: The database session.
        editor: The owner or manager doing it.
        room_id: The room.
        person: Who, and from which month.
        now: The current time.

    Raises:
        HTTPException: 404 for another home's member; as ``move_to_room``.
    """
    member = get_member(session, editor.home_id, person.membership_id, lock=True)
    move_to_room(session, editor, member, room_id, person.starts_on, now)


def remove_room_person(
    session: Session,
    editor: Membership,
    room_id: uuid.UUID,
    member_id: uuid.UUID,
    data: RoomLeaveIn,
    now: datetime,
) -> None:
    """Take someone out of a room, from a month; they stay a member (B126).

    Someone who only has a plan to live in it loses the plan, and stays where
    they are now.

    Args:
        session: The database session.
        editor: The owner or manager doing it.
        room_id: The room.
        member_id: Who leaves it.
        data: From which month, and whether they go on sharing the rent with
            no room (the owner only, B128).
        now: The current time.

    Raises:
        HTTPException: 404 for another home's room or member, or someone who
            isn't in the room; 403 for a manager sharing the rent; as
            ``move_to_room``.
    """
    if data.shares_rent and editor.role != Role.OWNER:
        raise HTTPException(403, OWNER_SHARES_RENT)
    room = get_room(session, editor.home_id, room_id)
    member = get_member(session, editor.home_id, member_id, lock=True)
    today = home_today(session, member.home_id, now)
    stay = room_stay(session, member, in_force(RoomAssignment, today))
    plan = room_stay(session, member, to_come(today))
    if plan is not None and plan.room_id == room.id:
        # From the first month they may have a room: that is before the plan,
        # or the plan's own month for someone who joins then.
        first = months_allowed(session, member, now)[0]
        back_to = stay.room_id if stay else None
        move_to_room(session, editor, member, back_to, first, now)
    elif stay is not None and stay.room_id == room.id:
        move_to_room(session, editor, member, None, data.starts_on, now)
        if data.shares_rent:
            add_rent_share(session, member, data.starts_on)
            record_rent_share(session, editor, member, True)
    else:
        raise HTTPException(404, NOT_IN_ROOM)
    session.commit()


def landlord_rent_id(session: Session, home_id: uuid.UUID) -> uuid.UUID:
    """The home's Landlord rent bill, which every home has from the start."""
    return session.exec(
        select(BillCategory.id).where(
            BillCategory.home_id == home_id,
            BillCategory.starting == StartingBill.LANDLORD_RENT,
        )
    ).one()


def shares_of(
    session: Session, member: Membership, when: ColumnElement[bool]
) -> list[ExpenseShare]:
    """The bills a member with no room shares, at some time."""
    return list(
        session.exec(
            select(ExpenseShare).where(ExpenseShare.membership_id == member.id, when)
        ).all()
    )


def shares_rent(session: Session, member: Membership, now: datetime) -> bool:
    """Whether a member with no room is included in the rent now (B128)."""
    today = home_today(session, member.home_id, now)
    return bool(shares_of(session, member, in_force(ExpenseShare, today)))


def add_rent_share(session: Session, member: Membership, starts_on: date) -> None:
    """Include a member with no room in the rent from a month (not committed)."""
    session.add(
        ExpenseShare(
            home_id=member.home_id,
            membership_id=member.id,
            bill_category_id=landlord_rent_id(session, member.home_id),
            starts_on=starts_on,
        )
    )
    session.flush()


def record_rent_share(
    session: Session, owner: Membership, member: Membership, included: bool
) -> None:
    """Keep in the member's history whether they share the rent with no room."""
    history.record_change(
        session,
        home_id=member.home_id,
        changed_by=owner.id,
        entity=ChangeEntity.MEMBERSHIP,
        entity_id=member.id,
        action=ChangeAction.UPDATE,
        old_values={"shares_rent": not included},
        new_values={"shares_rent": included},
    )


def set_rent_share(
    session: Session,
    owner: Membership,
    member_id: uuid.UUID,
    data: RentShareIn,
    now: datetime,
) -> Membership:
    """Include a member with no room in the rent, or stop it (B128, owner only).

    It counts from this month, and only while the rent is shared equally; it
    ends when they get a room or leave the home.

    Args:
        session: The database session.
        owner: The owner.
        member_id: The member.
        data: Whether they share it.
        now: The current time.

    Returns:
        The member.

    Raises:
        HTTPException: 404 for another home's member; 400 for someone with a
            room, or as ``months_allowed``.
    """
    member = get_member(session, owner.home_id, member_id, lock=True)
    first = months_allowed(session, member, now)[0]
    if room_stay(session, member, in_force(RoomAssignment, first)) is not None:
        raise HTTPException(400, HAS_A_ROOM)
    if shares_rent(session, member, now) != data.shares_rent:
        end_from(session, ExpenseShare, member, first)
        if data.shares_rent:
            add_rent_share(session, member, first)
            plan = room_stay(session, member, to_come(first))
            if plan is not None:
                end_from(session, ExpenseShare, member, plan.starts_on)
        record_rent_share(session, owner, member, data.shares_rent)
    session.commit()
    session.refresh(member)
    return member


def beds_text(beds: int) -> str:
    """Say how many beds: "1 bed", "2 beds".

    Args:
        beds: The number of beds.

    Returns:
        The count with the right word.
    """
    return f"{beds} bed" if beds == 1 else f"{beds} beds"


def current_rent(session: Session, room: Room) -> RoomRent:
    """The room's latest rent row.

    Args:
        session: The database session.
        room: The room.

    Returns:
        The rent row with the latest start.
    """
    return session.exec(
        select(RoomRent)
        .where(RoomRent.room_id == room.id)
        .order_by(col(RoomRent.starts_on).desc())
    ).first()  # pyright: ignore[reportReturnType]  (every room has a rent row)


def people_of(
    session: Session, room: Room, when: ColumnElement[bool]
) -> list[RoomPersonOut]:
    """Who is in a room, or is coming to it, A to Z.

    Args:
        session: The database session.
        room: The room.
        when: ``in_force`` on a day, or ``to_come`` after it.

    Returns:
        Their membership ids, names and photos, from when, and until when if
        that is planned.
    """
    rows = session.exec(
        select(Membership, RoomAssignment)
        .join(RoomAssignment, col(RoomAssignment.membership_id) == Membership.id)
        .where(RoomAssignment.room_id == room.id, when)
        .order_by(func.lower(Membership.name))
    ).all()
    return [
        RoomPersonOut(
            membership_id=member.id,
            name=member.name,
            since=stay.starts_on,
            leaves_on=stay.ends_on,
            photo_url=files_service.file_url(member.home_id, member.photo_id),
        )
        for member, stay in rows
    ]


def people_in(session: Session, room: Room, now: datetime) -> list[RoomPersonOut]:
    """Who lives in the room now, A to Z."""
    today = home_today(session, room.home_id, now)
    return people_of(session, room, in_force(RoomAssignment, today))


def each_pays(rent: Decimal, people: int) -> Decimal | None:
    """What each person in a room pays: rent ÷ people, to the paisa (BR-3).

    Rounded half up for showing; statements (Phase 6) work from full precision
    (BR-10).

    Args:
        rent: The room's total rent.
        people: How many live in it.

    Returns:
        The share, or None for an empty room.
    """
    if people == 0:
        return None
    return (rent / people).quantize(PAISA, rounding=ROUND_HALF_UP)


class RentSharing(NamedTuple):
    """How a home shares this month's rent, and under Equal what each pays."""

    basis: RentBasis
    # A new way saved this month, from the next 1st.
    change: RentBasisChangeOut | None
    # Who shares an equal rent: the members with a room, and those the owner
    # included with none, by name.
    members: int
    without_room: list[str]
    # The landlord's rent ÷ members under Equal; None By room or without rent.
    share: Decimal | None


def members_with_a_room(session: Session, home_id: uuid.UUID, today: date) -> int:
    """How many members have a room today: they share an equal rent (B127)."""
    return session.exec(
        select(func.count())
        .select_from(RoomAssignment)
        .where(RoomAssignment.home_id == home_id, in_force(RoomAssignment, today))
    ).one()


def sharers_without_room(
    session: Session, home_id: uuid.UUID, today: date
) -> list[str]:
    """The members with no room whom the owner included in the rent, A to Z (B128)."""
    return list(
        session.exec(
            select(Membership.name)
            .join(ExpenseShare, col(ExpenseShare.membership_id) == Membership.id)
            .where(ExpenseShare.home_id == home_id, in_force(ExpenseShare, today))
            .order_by(func.lower(Membership.name))
        ).all()
    )


def rent_bases(session: Session, home_id: uuid.UUID) -> list[HomeRentBasis]:
    """The home's ways of sharing rent, newest first.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        Each way with the month it starts in; none: by room from the start.
    """
    return list(
        session.exec(
            select(HomeRentBasis)
            .where(HomeRentBasis.home_id == home_id)
            .order_by(col(HomeRentBasis.starts_on).desc())
        )
    )


def rent_basis_for(session: Session, home_id: uuid.UUID, month: date) -> RentBasis:
    """How the home shares a month's rent (BR-3).

    Args:
        session: The database session.
        home_id: The home.
        month: The 1st of the month.

    Returns:
        The latest way that has started by then, or By room.
    """
    started = (each for each in rent_bases(session, home_id) if each.starts_on <= month)
    latest = next(started, None)
    return latest.rent_basis if latest else RentBasis.BY_ROOM


def rent_basis_change(
    session: Session, home_id: uuid.UUID, today: date
) -> RentBasisChangeOut | None:
    """A new way of sharing rent that waits for next month (B86).

    Args:
        session: The database session.
        home_id: The home.
        today: Today in the home.

    Returns:
        The new way and the 1st it starts on, or None when nothing waits.
    """
    this_month = month_start(today)
    latest = next(iter(rent_bases(session, home_id)), None)
    if latest is None or latest.starts_on <= this_month:
        return None
    if latest.rent_basis == rent_basis_for(session, home_id, this_month):
        return None
    return RentBasisChangeOut(rent_basis=latest.rent_basis, starts_on=latest.starts_on)


def set_rent_basis(
    session: Session, home_id: uuid.UUID, data: HomeRulesIn, today: date
) -> None:
    """Keep how rent is shared, from this month or the next (not committed).

    Without a month, the way last chosen stays with its month, so saving
    other rules changes nothing (B87); another way starts this month. A
    change still waiting is dropped when the new way starts before it: it
    never took effect, and the rules' history keeps it.

    Args:
        session: The database session.
        home_id: The home, locked.
        data: The rules being saved.
        today: Today in the home.
    """
    ways = rent_bases(session, home_id)
    chosen = ways[0].rent_basis if ways else RentBasis.BY_ROOM
    if data.rent_basis_from is None and data.rent_basis == chosen:
        return
    next_month = data.rent_basis_from == RentBasisFrom.NEXT_MONTH
    month = next_month_start(today) if next_month else month_start(today)
    for waiting in ways:
        if waiting.starts_on > month:
            session.delete(waiting)
    way = next((each for each in ways if each.starts_on == month), None)
    if way is None:
        way = HomeRentBasis(
            home_id=home_id, starts_on=month, rent_basis=data.rent_basis
        )
        session.add(way)
    way.rent_basis = data.rent_basis


def rent_sharing(session: Session, home_id: uuid.UUID, now: datetime) -> RentSharing:
    """How the home shares this month's rent (BR-3).

    Args:
        session: The database session.
        home_id: The home.
        now: The current time.

    Returns:
        The way, the members living there, and under Equal each one's share.
    """
    today = home_today(session, home_id, now)
    basis = rent_basis_for(session, home_id, month_start(today))
    without_room = sharers_without_room(session, home_id, today)
    members = members_with_a_room(session, home_id, today) + len(without_room)
    landlord_rent = home_rent_for(session, home_id, month_start(today))
    share = (
        each_pays(landlord_rent.amount, members)
        if basis == RentBasis.EQUAL and landlord_rent
        else None
    )
    return RentSharing(
        basis=basis,
        change=rent_basis_change(session, home_id, today),
        members=members,
        without_room=without_room,
        share=share,
    )


def room_out(
    session: Session, room: Room, now: datetime, sharing: RentSharing | None = None
) -> RoomOut:
    """Describe a room for the Rooms page.

    Args:
        session: The database session.
        room: The room.
        now: The current time.
        sharing: How the home shares its rent, when the caller has it.

    Returns:
        Its name, rent, beds, people and what each pays: rent ÷ people By
        room, the home's share under Equal.
    """
    sharing = sharing or rent_sharing(session, room.home_id, now)
    rent = current_rent(session, room).amount
    today = home_today(session, room.home_id, now)
    people = people_of(session, room, in_force(RoomAssignment, today))
    return RoomOut(
        id=room.id,
        name=room.name,
        rent=rent,
        beds=room.beds,
        people=people,
        coming=people_of(session, room, to_come(today)),
        each_pays=(
            each_pays(rent, len(people))
            if sharing.basis == RentBasis.BY_ROOM
            else sharing.share
            if people
            else None
        ),
        photos=room_photos(session, room.id),
    )


def list_rooms(session: Session, home_id: uuid.UUID, now: datetime) -> RoomsOut:
    """The home's rooms, A to Z, with the All rooms row.

    Args:
        session: The database session.
        home_id: The home.
        now: The current time.

    Returns:
        Each room, the people and rent of all of them, and how rent is shared.
    """
    rooms = session.exec(
        select(Room)
        .where(Room.home_id == home_id, col(Room.archived_at).is_(None))
        .order_by(func.lower(Room.name))
    ).all()
    sharing = rent_sharing(session, home_id, now)
    described = [room_out(session, room, now, sharing) for room in rooms]
    rent_total = sum((room.rent for room in described), Decimal("0.00"))
    this_month = month_start(home_today(session, home_id, now))
    landlord_rent = home_rent_for(session, home_id, this_month)
    # Under Equal, members pay exactly the landlord's rent: no gap.
    by_room = sharing.basis == RentBasis.BY_ROOM
    return RoomsOut(
        rooms=described,
        people=sum(len(room.people) for room in described),
        rent_basis=sharing.basis,
        rent_basis_change=sharing.change,
        members=sharing.members,
        share=sharing.share,
        rent_total=rent_total,
        landlord_rent=landlord_rent.amount if landlord_rent else None,
        rent_gap=(
            rent_total - landlord_rent.amount if landlord_rent and by_room else None
        ),
        # By room, a room's rent is shared by the people in it alone.
        sharers_without_room=[] if by_room else sharing.without_room,
        room_months=room_months(this_month),
        room_photos_max=ROOM_PHOTOS_MAX,
    )


def current_rules(session: Session, home_id: uuid.UUID) -> HomeRulesVersion | None:
    """The home's latest rules (FR-28); None until the owner first saves them.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        The latest rules version, or None.
    """
    return session.exec(
        select(HomeRulesVersion)
        .where(HomeRulesVersion.home_id == home_id)
        .order_by(col(HomeRulesVersion.starts_on).desc())
    ).first()


def rules_out(
    session: Session, version: HomeRulesVersion, now: datetime
) -> HomeRulesOut:
    """Describe the home's rules, with how rent is shared.

    Args:
        session: The database session.
        version: The rules version.
        now: The current time.

    Returns:
        The rules, the way of sharing last chosen, and one still waiting.
    """
    today = home_today(session, version.home_id, now)
    latest = next(iter(rent_bases(session, version.home_id)), None)
    return HomeRulesOut(
        deposit_months=version.deposit_months,
        notice_months=version.notice_months,
        rent_basis=latest.rent_basis if latest else RentBasis.BY_ROOM,
        rent_split=version.rent_split,
        rent_gap_policy=version.rent_gap_policy,
        starts_on=version.starts_on,
        rent_basis_change=rent_basis_change(session, version.home_id, today),
    )


def save_rules(
    session: Session, owner: Membership, data: HomeRulesIn, now: datetime
) -> HomeRulesVersion:
    """Save the home's rules, applying from today (US-R1).

    Earlier days' versions are kept, so each member keeps the rules in force
    on their join date (BR-11); a second save on the same day changes that
    day's version. How rent is shared has its own months (``set_rent_basis``).

    Args:
        session: The database session.
        owner: The owner saving them.
        data: The rules.
        now: The current time.

    Returns:
        The saved version.
    """
    # Locked, so two saves can't both write one month's way of sharing.
    home = session.get_one(Home, owner.home_id, with_for_update=True)
    today = home_today(session, home.id, now)
    latest = current_rules(session, home.id)
    old_values = (
        rules_out(session, latest, now).model_dump(mode="json") if latest else None
    )
    fields = data.model_dump(exclude={"rent_basis", "rent_basis_from"})
    if latest is not None and latest.starts_on == today:
        version = latest
        for field, value in fields.items():
            setattr(version, field, value)
    else:
        version = HomeRulesVersion(home_id=home.id, starts_on=today, **fields)
        session.add(version)
    set_rent_basis(session, home.id, data, today)
    session.flush()
    history.record_change(
        session,
        home_id=home.id,
        changed_by=owner.id,
        entity=ChangeEntity.HOME_RULES_VERSION,
        entity_id=version.id,
        action=ChangeAction.UPDATE if version is latest else ChangeAction.CREATE,
        old_values=old_values,
        new_values=rules_out(session, version, now).model_dump(mode="json"),
    )
    session.commit()
    session.refresh(version)
    return version


def home_rents(session: Session, home_id: uuid.UUID) -> list[HomeRent]:
    """The landlord's rents for the home, newest first.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        Every rent row, one per month it starts in.
    """
    return list(
        session.exec(
            select(HomeRent)
            .where(HomeRent.home_id == home_id)
            .order_by(col(HomeRent.starts_on).desc())
        )
    )


def home_rent_for(session: Session, home_id: uuid.UUID, month: date) -> HomeRent | None:
    """The landlord's rent in force for a month (FR-51).

    Args:
        session: The database session.
        home_id: The home.
        month: The 1st of the month.

    Returns:
        The latest rent that has started by then; the home's first rent
        before it starts; None until the rent is set.
    """
    rents = home_rents(session, home_id)
    started = [rent for rent in rents if rent.starts_on <= month]
    return next(iter(started or rents[-1:]), None)


def rent_history(session: Session, home_id: uuid.UUID, today: date) -> list[RentOut]:
    """The landlord's rents, newest first, with what changed and why (B84).

    Args:
        session: The database session.
        home_id: The home.
        today: Today in the home.

    Returns:
        Each rent with its difference from the one before it (the first has
        none), its reason, and whether it is still to come.
    """
    rents = home_rents(session, home_id)
    current = home_rent_for(session, home_id, month_start(today))
    return [
        RentOut(
            starts_on=rent.starts_on,
            amount=rent.amount,
            difference=rent.amount - before.amount if before else None,
            reason=rent.reason,
            coming=current is not None and rent.starts_on > current.starts_on,
        )
        for rent, before in zip_longest(rents, rents[1:])
    ]


def rent_change_months(session: Session, home_id: uuid.UUID, today: date) -> list[date]:
    """The months a new landlord's rent may start in (B83).

    Args:
        session: The database session.
        home_id: The home.
        today: Today in the home.

    Returns:
        Each month's 1st: after the month the current rent began in, from
        this month up to 12 months ahead. None until the rent is set.
    """
    this_month = month_start(today)
    current = home_rent_for(session, home_id, this_month)
    if current is None:
        return []
    ahead = [this_month]
    for _ in range(RENT_CHANGE_MONTHS_AHEAD):
        ahead.append(next_month_start(ahead[-1]))
    return [month for month in ahead if month > current.starts_on]


def change_home_rent(
    session: Session, owner: Membership, data: RentChangeIn, now: datetime
) -> None:
    """Change the landlord's rent from a month, with the reason (B83, FR-48).

    Changing it again for the same coming month replaces that change (B85).

    Args:
        session: The database session.
        owner: The owner changing it.
        data: The new rent, the month it starts and why.
        now: The current time.

    Raises:
        HTTPException: 400 before the rent is set, or for a month a change
            can't start in.
    """
    home = session.get_one(Home, owner.home_id, with_for_update=True)
    months = rent_change_months(session, home.id, home_today(session, home.id, now))
    if not months:
        raise HTTPException(400, RENT_NOT_SET)
    if data.starts_on not in months:
        raise HTTPException(400, RENT_CHANGE_MONTH)
    rents = home_rents(session, home.id)
    rent = next((each for each in rents if each.starts_on == data.starts_on), None)
    old_values = rent_values(rent) if rent else None
    if rent is None:
        rent = HomeRent(home_id=home.id, **data.model_dump())
        session.add(rent)
    rent.amount, rent.reason = data.amount, data.reason
    history.record_change(
        session,
        home_id=home.id,
        changed_by=owner.id,
        entity=ChangeEntity.HOME,
        entity_id=home.id,
        action=ChangeAction.UPDATE,
        old_values=old_values,
        new_values=rent_values(rent),
        reason=data.reason,
    )
    session.commit()


def remove_rent_change(
    session: Session, owner: Membership, month: date, now: datetime
) -> None:
    """Remove a landlord's rent change that hasn't started (owner only, B101).

    Its row never took effect, so it is deleted; the history keeps it.

    Args:
        session: The database session.
        owner: The owner removing it.
        month: The 1st of the month it would start in.
        now: The current time.

    Raises:
        HTTPException: 404 when no rent starts that month; 400 for the rent
            in force or an earlier one.
    """
    home = session.get_one(Home, owner.home_id, with_for_update=True)
    rents = home_rents(session, home.id)
    rent = next((each for each in rents if each.starts_on == month), None)
    if rent is None:
        raise HTTPException(404, RENT_CHANGE_NOT_FOUND)
    this_month = month_start(home_today(session, home.id, now))
    current = home_rent_for(session, home.id, this_month)
    if current is None or rent.starts_on <= current.starts_on:
        raise HTTPException(400, RENT_STARTED)
    session.delete(rent)
    history.record_change(
        session,
        home_id=home.id,
        changed_by=owner.id,
        entity=ChangeEntity.HOME,
        entity_id=home.id,
        action=ChangeAction.UPDATE,
        old_values=rent_values(rent),
    )
    session.commit()


def rent_values(rent: HomeRent) -> dict[str, object]:
    """A landlord's rent change as the history keeps it.

    Args:
        rent: The rent row.

    Returns:
        Its amount, month and reason.
    """
    return {
        "rent": money_text(rent.amount),
        "from": rent.starts_on.isoformat(),
        "reason": rent.reason,
    }


def update_home_details(
    session: Session, owner: Membership, data: HomeDetailsPatch, now: datetime
) -> Home:
    """Change the home on Home & landlord (owner only, FR-28).

    The first landlord rent applies from this month, or from the home's first
    month if that is still to come; until a month is closed (Phase 6), a
    change corrects the rent in force in place. A rent that really changed is
    a new one from its month (``change_home_rent``). The landlord's start date
    follows the lease start (B105). The old values stay in the history.

    Args:
        session: The database session.
        owner: The owner changing it.
        data: The fields to change.
        now: The current time.

    Returns:
        The home.
    """
    home = session.get_one(Home, owner.home_id, with_for_update=True)
    old_values: dict[str, object] = {}
    new_values: dict[str, object] = {}
    for field in ("name", "address", "lease_started_on"):
        if field not in data.model_fields_set or (field == "name" and not data.name):
            continue
        old, new = getattr(home, field), getattr(data, field)
        if old != new:
            old_values[field] = old.isoformat() if isinstance(old, date) else old
            new_values[field] = new.isoformat() if isinstance(new, date) else new
            setattr(home, field, new)
    if data.lease_started_on is not None:
        contacts_service.follow_lease_start(session, owner, data.lease_started_on)
    if data.rent is not None:
        this_month = month_start(home_today(session, home.id, now))
        rent = home_rent_for(session, home.id, this_month)
        old_rent = money_text(rent.amount) if rent else None
        if old_rent != money_text(data.rent):
            old_values["rent"], new_values["rent"] = old_rent, money_text(data.rent)
            if rent is None:
                starts_on = max(home.first_month, this_month)
                session.add(
                    HomeRent(home_id=home.id, starts_on=starts_on, amount=data.rent)
                )
            else:
                rent.amount = data.rent
    if new_values:
        history.record_change(
            session,
            home_id=home.id,
            changed_by=owner.id,
            entity=ChangeEntity.HOME,
            entity_id=home.id,
            action=ChangeAction.UPDATE,
            old_values=old_values,
            new_values=new_values,
        )
    session.commit()
    session.refresh(home)
    return home


def get_home_details(
    session: Session, home_id: uuid.UUID, now: datetime
) -> HomeDetailsOut:
    """Describe the home for Home & landlord.

    Args:
        session: The database session.
        home_id: The home.
        now: The current time.

    Returns:
        Its name, Home ID, address and lease start; the landlord's
        rent, the rooms' total and the gap; the rent history and the months a
        change may start in; and the landlord.
    """
    home = session.get_one(Home, home_id)
    today = home_today(session, home_id, now)
    rooms = list_rooms(session, home_id, now)
    landlord = contacts_service.active_landlord(session, home_id)
    return HomeDetailsOut(
        name=home.name,
        code=home.code,
        address=home.address,
        lease_started_on=home.lease_started_on,
        rent=rooms.landlord_rent,
        rooms_total=rooms.rent_total,
        rent_gap=rooms.rent_gap,
        rents=rent_history(session, home_id, today),
        rent_change_months=rent_change_months(session, home_id, today),
        landlord=contacts_service.contact_out(session, landlord) if landlord else None,
        photos=home_photos(session, home_id),
        photos_max=HOME_PHOTOS_MAX,
    )


def get_home_details_for(
    session: Session, viewer: Membership, now: datetime
) -> HomeDetailsOut | HomeDetailsPublicOut:
    """Describe the home as ``viewer`` may see it (B81).

    Args:
        session: The database session.
        viewer: Who is reading it.
        now: The current time.

    Returns:
        Everything for the owner and managers; for a member, the home's
        facts and the landlord's name.
    """
    details = get_home_details(session, viewer.home_id, now)
    if viewer.role in STAFF:
        return details
    return HomeDetailsPublicOut(
        name=details.name,
        code=details.code,
        address=details.address,
        lease_started_on=details.lease_started_on,
        rent=details.rent,
        rents=details.rents,
        landlord_name=details.landlord.name if details.landlord else None,
        photos=details.photos,
    )


def rent_gap(session: Session, home_id: uuid.UUID, now: datetime) -> Decimal | None:
    """Members' rent against the landlord's: rooms' total - landlord rent.

    Negative means members pay less than the landlord asks (a shortfall,
    US-C5); positive, more. None until the landlord's rent is set.

    Args:
        session: The database session.
        home_id: The home.
        now: The current time.

    Returns:
        The gap, or None.
    """
    return list_rooms(session, home_id, now).rent_gap


def home_photos(session: Session, home_id: uuid.UUID) -> list[PhotoOut]:
    """The home's photos, oldest first; removed ones are left out.

    Args:
        session: The database session.
        home_id: The home.

    Returns:
        Each photo's file and a 5-minute link to it.
    """
    photos = session.exec(
        select(HomePhoto)
        .where(HomePhoto.home_id == home_id, col(HomePhoto.removed_at).is_(None))
        .order_by(col(HomePhoto.created_at), col(HomePhoto.id))
    ).all()
    return [
        PhotoOut(
            id=photo.attachment_id,
            url=files_service.link_to(home_id, photo.attachment_id),
        )
        for photo in photos
    ]


def record_home_change(
    session: Session,
    editor: Membership,
    entity: ChangeEntity,
    entity_id: uuid.UUID,
    old_values: dict[str, object] | None,
    new_values: dict[str, object] | None,
) -> None:
    """Keep a change to a home's or a room's photos in the history (B47)."""
    history.record_change(
        session,
        home_id=editor.home_id,
        changed_by=editor.id,
        entity=entity,
        entity_id=entity_id,
        action=ChangeAction.UPDATE,
        old_values=old_values,
        new_values=new_values,
    )


# Whose photos they are, and the most there can be (B109, B114).
PHOTO_LIMITS = {
    AttachmentPurpose.HOME_PHOTO: ("home", HOME_PHOTOS_MAX),
    AttachmentPurpose.ROOM_PHOTO: ("room", ROOM_PHOTOS_MAX),
}


def check_photos(
    session: Session,
    home_id: uuid.UUID,
    photo_ids: list[uuid.UUID],
    purpose: AttachmentPurpose,
    have: int,
) -> None:
    """Check that photos can be added to the home or a room, before any is.

    Args:
        session: The database session.
        home_id: The home.
        photo_ids: The files to add.
        purpose: A home's photos or a room's.
        have: How many photos it has now.

    Raises:
        HTTPException: 404 for another home's file; 400 for an unfinished
            upload, another kind of file, a photo already used (B122), or
            more photos than fit.
    """
    whose, most = PHOTO_LIMITS[purpose]
    left = most - have
    if len(photo_ids) > left:
        refusal = PHOTOS_OVER if left > 0 else PHOTOS_FULL
        raise HTTPException(400, refusal.format(whose=whose, most=most, left=left))
    for photo_id in photo_ids:
        photo = files_service.ready_attachment(session, home_id, photo_id, purpose)
        if files_service.is_shared_photo(session, photo):
            raise HTTPException(400, PHOTO_IN_USE)


def add_home_photos(session: Session, owner: Membership, data: HomePhotosIn) -> None:
    """Add photos of the home (FR-58), all or none, each kept in the history.

    Args:
        session: The database session.
        owner: The owner.
        data: Finished home photo uploads, in the order to show them.

    Raises:
        HTTPException: 404 for another home's file; 400 for an unfinished
            upload, another kind of file, or more photos than a home can have.
    """
    # Locked: two saves at once can't both take the last place.
    session.get_one(Home, owner.home_id, with_for_update=True)
    check_photos(
        session,
        owner.home_id,
        data.attachment_ids,
        AttachmentPurpose.HOME_PHOTO,
        have=len(home_photos(session, owner.home_id)),
    )
    for attachment_id in data.attachment_ids:
        session.add(HomePhoto(home_id=owner.home_id, attachment_id=attachment_id))
        session.flush()
        record_home_change(
            session,
            owner,
            ChangeEntity.HOME,
            owner.home_id,
            None,
            {"photo_id": str(attachment_id)},
        )
    session.commit()


def room_photos(session: Session, room_id: uuid.UUID) -> list[PhotoOut]:
    """A room's photos, oldest first; removed ones are left out.

    Args:
        session: The database session.
        room_id: The room.

    Returns:
        Each photo's file and a 5-minute link to it.
    """
    photos = session.exec(
        select(RoomPhoto)
        .where(RoomPhoto.room_id == room_id, col(RoomPhoto.removed_at).is_(None))
        .order_by(col(RoomPhoto.created_at), col(RoomPhoto.id))
    ).all()
    return [
        PhotoOut(
            id=photo.attachment_id,
            url=files_service.link_to(photo.home_id, photo.attachment_id),
        )
        for photo in photos
    ]


def add_room_photos(
    session: Session, editor: Membership, room_id: uuid.UUID, data: RoomPhotosIn
) -> Room:
    """Add photos of a room (B114), all or none, each kept in the history.

    Args:
        session: The database session.
        editor: The owner or a manager.
        room_id: The room.
        data: Finished room photo uploads, in the order to show them.

    Returns:
        The room.

    Raises:
        HTTPException: 404 for another home's room; as ``check_photos``.
    """
    # Locked: two saves at once can't both take the last place.
    room = get_room(session, editor.home_id, room_id, lock=True)
    attach_room_photos(session, editor, room, data.attachment_ids)
    session.commit()
    session.refresh(room)
    return room


def attach_room_photos(
    session: Session, editor: Membership, room: Room, photo_ids: list[uuid.UUID]
) -> None:
    """Put photos on a room, each kept in the history (not committed).

    Args:
        session: The database session.
        editor: The owner or a manager.
        room: The room.
        photo_ids: Finished room photo uploads, in the order to show them.

    Raises:
        HTTPException: As ``check_photos``.
    """
    check_photos(
        session,
        room.home_id,
        photo_ids,
        AttachmentPurpose.ROOM_PHOTO,
        have=len(room_photos(session, room.id)),
    )
    for attachment_id in photo_ids:
        session.add(
            RoomPhoto(
                home_id=room.home_id, room_id=room.id, attachment_id=attachment_id
            )
        )
        session.flush()
        record_home_change(
            session,
            editor,
            ChangeEntity.ROOM,
            room.id,
            None,
            {"photo_id": str(attachment_id)},
        )


def remove_room_photo(
    session: Session,
    editor: Membership,
    room_id: uuid.UUID,
    attachment_id: uuid.UUID,
    now: datetime,
) -> Room:
    """Take a photo off a room (B114): it is kept, marked removed.

    Args:
        session: The database session.
        editor: The owner or a manager.
        room_id: The room.
        attachment_id: The photo's file.
        now: The current time.

    Returns:
        The room.

    Raises:
        HTTPException: 404 for another home's room, or a file that isn't one
            of the room's photos.
    """
    room = get_room(session, editor.home_id, room_id)
    photo = session.exec(
        select(RoomPhoto).where(
            RoomPhoto.room_id == room.id,
            RoomPhoto.attachment_id == attachment_id,
            col(RoomPhoto.removed_at).is_(None),
        )
    ).first()
    if photo is None:
        raise HTTPException(404, PHOTO_NOT_FOUND)
    photo.removed_at = now
    session.add(photo)
    record_home_change(
        session,
        editor,
        ChangeEntity.ROOM,
        room.id,
        {"photo_id": str(attachment_id)},
        None,
    )
    session.commit()
    session.refresh(room)
    return room


def remove_home_photo(
    session: Session, owner: Membership, attachment_id: uuid.UUID, now: datetime
) -> None:
    """Take a photo off the home (B47): it is kept, marked removed (owner only).

    Args:
        session: The database session.
        owner: The owner.
        attachment_id: The photo's file.
        now: The current time.

    Raises:
        HTTPException: 404 for a file that isn't one of the home's photos.
    """
    photo = session.exec(
        select(HomePhoto).where(
            HomePhoto.home_id == owner.home_id,
            HomePhoto.attachment_id == attachment_id,
            col(HomePhoto.removed_at).is_(None),
        )
    ).first()
    if photo is None:
        raise HTTPException(404, PHOTO_NOT_FOUND)
    photo.removed_at = now
    session.add(photo)
    record_home_change(
        session,
        owner,
        ChangeEntity.HOME,
        owner.home_id,
        {"photo_id": str(attachment_id)},
        None,
    )
    session.commit()
