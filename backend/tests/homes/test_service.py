import threading
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.core.notifier import Channel
from app.modules.accounts import service as accounts_service
from app.modules.accounts.contact import Contact
from app.modules.accounts.models import (
    Membership,
    MembershipPeriod,
    MembershipStatus,
    Person,
    Role,
)
from app.modules.accounts.schemas import DeactivateIn, MemberIn, ReactivateIn
from app.modules.bills import service as bills_service
from app.modules.bills.models import BillClass
from app.modules.bills.schemas import BillCategoryIn
from app.modules.files.models import Attachment, AttachmentPurpose
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes import service
from app.modules.homes.models import (
    Home,
    HomePhoto,
    HomeRent,
    HomeRentBasis,
    HomeRulesVersion,
    RentBasis,
    RentGapPolicy,
    RentSplit,
    Room,
    RoomAssignment,
    RoomRent,
)
from app.modules.homes.schemas import (
    HomeDetailsPatch,
    HomeDetailsPublicOut,
    HomePhotosIn,
    HomeRulesIn,
    RentBasisChangeOut,
    RentBasisFrom,
    RentChangeIn,
    RentShareIn,
    RoomAssignIn,
    RoomIn,
    RoomLeaveIn,
    RoomPatch,
    RoomPersonIn,
    RoomPhotosIn,
    RoomRefOut,
    SetupStep,
)
from tests.conftest import FakeNotifier, MovableClock, a_file, new_member


@pytest.mark.parametrize(
    ("name", "code"),
    [
        pytest.param("Our Flat", "OF-4827", id="two words"),
        pytest.param("our flat 2", "OF-4827", id="lower case, three words"),
        pytest.param("Sunrise", "SU-4827", id="one word"),
        pytest.param("A", "AX-4827", id="one letter"),
        pytest.param("বাড়ি", "XX-4827", id="no Latin letters"),
    ],
)
def test_home_code_takes_two_letters_from_the_name(name: str, code: str) -> None:
    """
    GIVEN a home name and the drawn digits 4827
    WHEN  its Home ID is made
    THEN  it is two letters from the name, a dash and the digits
    """
    assert service.home_code_for(name, "4827") == code


def test_home_code_is_drawn_again_when_taken(session: Session) -> None:
    """
    GIVEN "Our Flat" already has the Home ID OF-1111
    WHEN  another "Our Flat" is created and the first digits drawn are 1111
    THEN  new digits are drawn, and it gets OF-2222
    """
    session.add(Home(name="Our Flat", code="OF-1111", first_month=date(2026, 11, 1)))
    session.flush()
    draws = iter(["1111", "2222"])

    home = service.create_home(
        session,
        name="Our Flat",
        address=None,
        first_month=date(2026, 11, 1),
        draw_digits=lambda: next(draws),
    )

    assert home.code == "OF-2222"


def test_new_home_checklist_has_only_home_created_done(session: Session) -> None:
    """
    GIVEN "Our Flat", just created
    WHEN  its setup checklist is read
    THEN  it lists, in order, home created (done), then the landlord and
          rent, members, rooms and rent, home rules and bills (not done)
    """
    home = service.create_home(
        session, name="Our Flat", address=None, first_month=date(2026, 11, 1)
    )

    setup = service.get_setup(session, home.id)

    assert setup.steps == [
        SetupStep(key="home_created", done=True),
        SetupStep(key="landlord", done=False),
        SetupStep(key="members", done=False),
        SetupStep(key="rooms", done=False),
        SetupStep(key="rules", done=False),
        SetupStep(key="bills", done=False),
    ]


def test_members_step_is_done_once_another_member_is_active(session: Session) -> None:
    """
    GIVEN "Our Flat" with its owner and one active member, Maruf
    WHEN  its setup checklist is read
    THEN  "Add members" is done
    """

    home = service.create_home(
        session, name="Our Flat", address=None, first_month=date(2026, 11, 1)
    )
    people = [Person(phone="+8801712345678"), Person(phone="+8801812345678")]
    session.add_all(people)
    session.flush()
    session.add_all(
        [
            Membership(
                home_id=home.id, person_id=people[0].id, name="Rabbi", role=Role.OWNER
            ),
            Membership(home_id=home.id, person_id=people[1].id, name="Maruf"),
        ]
    )
    session.flush()

    setup = service.get_setup(session, home.id)

    assert SetupStep(key="members", done=True) in setup.steps


def test_landlord_step_is_done_once_the_landlords_rent_is_set(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" with no landlord's rent yet
    WHEN  the owner sets it to ৳15,645
    THEN  "Add the landlord and rent" was not done before, and is after
    """
    before = service.get_setup(session, owner.home_id).steps

    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal("15645")), clock()
    )

    assert SetupStep(key="landlord", done=False) in before
    assert SetupStep(key="landlord", done=True) in (
        service.get_setup(session, owner.home_id).steps
    )


def test_setup_done_only_when_every_step_is_done(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", just created
    WHEN  the owner does every step but the last (a bill), then adds the bill
    THEN  setup is not done until the bill is added, and done after
    """
    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal("15645")), clock()
    )
    new_member(session, owner.home_id, "Maruf", "+8801812345678")
    service.add_room(session, owner, room_b(), clock())
    service.save_rules(session, owner, our_rules(), clock())
    before = service.setup_done(session, owner.home_id)

    bills_service.add_bill(
        session,
        owner,
        BillCategoryIn(name="Cook", bill_class=BillClass.POSTPAID),
        clock(),
    )

    assert before is False
    assert service.setup_done(session, owner.home_id) is True


def put_in_room(session: Session, room: Room, member: Membership) -> None:
    """Seat ``member`` in ``room`` from 1 Nov 2026, straight in the database."""
    session.add(
        RoomAssignment(
            home_id=room.home_id,
            room_id=room.id,
            membership_id=member.id,
            starts_on=date(2026, 11, 1),
        )
    )
    session.flush()


def room_b(**changes: object) -> RoomIn:
    """Room B of the October sheet: ৳7,775 for 2 beds, with changes."""
    return RoomIn.model_validate(
        {"name": "Room B", "rent": Decimal("7775.00"), "beds": 2} | changes
    )


@pytest.mark.parametrize(
    ("rent", "people", "each_pays"),
    [
        pytest.param("7775.00", 2, Decimal("3887.50"), id="two people"),
        pytest.param("6670.00", 3, Decimal("2223.33"), id="rounded to the paisa"),
        pytest.param("6670.00", 0, None, id="nobody in it"),
    ],
)
def test_each_pays_divides_room_rent_by_the_people_in_it(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    rent: str,
    people: int,
    each_pays: Decimal | None,
) -> None:
    """
    GIVEN a room with a rent and some people in it
    WHEN  the home's rooms are listed
    THEN  each person in it pays the rent divided by the people in it, to the
          paisa; nobody pays for an empty room
    """
    room = service.add_room(session, owner, room_b(rent=Decimal(rent), beds=3), clock())
    for number in range(people):
        put_in_room(
            session,
            room,
            new_member(
                session, owner.home_id, f"Member {number}", f"+88018123456{number}"
            ),
        )

    [listed] = service.list_rooms(session, owner.home_id, clock()).rooms

    assert listed.each_pays == each_pays
    assert len(listed.people) == people


def test_rooms_total_counts_people_and_adds_rents(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room A (৳6,670, Rabbi in it), Room B (৳7,775, Hijam and Maruf in
          it) and an archived Room C (৳1,000)
    WHEN  the home's rooms are listed
    THEN  the All rooms row has 3 people and ৳14,445; Room C isn't counted
    """
    room_a = service.add_room(
        session, owner, room_b(name="Room A", rent=Decimal("6670.00"), beds=1), clock()
    )
    put_in_room(session, room_a, owner)
    room = service.add_room(session, owner, room_b(), clock())
    for name, phone in (
        ("Hijam Shusil", "+8801911223344"),
        ("Maruf", "+8801812345678"),
    ):
        put_in_room(session, room, new_member(session, owner.home_id, name, phone))
    archived = service.add_room(
        session, owner, room_b(name="Room C", rent=Decimal("1000.00")), clock()
    )
    archived.archived_at = clock()
    session.flush()

    rooms = service.list_rooms(session, owner.home_id, clock())

    assert (rooms.people, rooms.rent_total) == (3, Decimal("14445.00"))
    assert [room.name for room in rooms.rooms] == ["Room A", "Room B"]


@pytest.mark.parametrize(
    ("now", "starts_on"),
    [
        pytest.param(
            datetime(2026, 10, 20, 10, 0, tzinfo=UTC),
            date(2026, 11, 1),
            id="before the first month: from the first month",
        ),
        pytest.param(
            datetime(2026, 12, 31, 19, 0, tzinfo=UTC),
            date(2027, 1, 1),
            id="later: from this month in Dhaka",
        ),
    ],
)
def test_a_new_rooms_rent_starts_this_month_or_the_homes_first_month(
    session: Session, owner: Membership, now: datetime, starts_on: date
) -> None:
    """
    GIVEN "Our Flat", whose first month is November 2026
    WHEN  a room is added in October, or at 1 a.m. on 1 Jan 2027 in Dhaka
    THEN  its rent starts in November, or in January 2027
    """
    room = service.add_room(session, owner, room_b(), now)

    assert service.current_rent(session, room).starts_on == starts_on


def test_a_room_name_taken_in_any_case_is_refused(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" has Room B
    WHEN  another room called "room b" is added
    THEN  it is refused with 409 "There's already a room called Room B."
    """
    service.add_room(session, owner, room_b(), clock())

    with pytest.raises(HTTPException) as refused:
        service.add_room(session, owner, room_b(name="room b"), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "There's already a room called Room B.",
    )


def test_an_archived_rooms_name_can_be_used_again(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" had a Room B, now removed (archived)
    WHEN  a new Room B is added
    THEN  it is added, and only the new one is listed
    """
    old = service.add_room(session, owner, room_b(), clock())
    old.archived_at = clock()
    session.flush()

    new = service.add_room(session, owner, room_b(), clock())

    assert [
        room.id for room in service.list_rooms(session, owner.home_id, clock()).rooms
    ] == [new.id]


def test_a_rent_edit_corrects_the_current_rent_and_keeps_the_old_in_history(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B at ৳7,775
    WHEN  the owner changes its rent to ৳8,000
    THEN  it still has one rent row, now ৳8,000, and the history keeps
          ৳7,775 → ৳8,000 with who changed it
    """
    room = service.add_room(session, owner, room_b(), clock())

    service.update_room(
        session, owner, room.id, RoomPatch(rent=Decimal("8000.00")), clock()
    )

    rents = session.exec(select(RoomRent).where(RoomRent.room_id == room.id)).all()
    assert [rent.amount for rent in rents] == [Decimal("8000.00")]
    change = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == room.id, ChangeLog.action == ChangeAction.UPDATE
        )
    ).one()
    assert (change.changed_by, change.old_values, change.new_values) == (
        owner.id,
        {"rent": "7775.00"},
        {"rent": "8000.00"},
    )


def test_removing_an_empty_room_archives_it(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B, with nobody in it
    WHEN  the owner removes it
    THEN  it leaves the rooms list, its row is kept as archived, and the
          history keeps the removal
    """
    room = service.add_room(session, owner, room_b(), clock())

    service.remove_room(session, owner, room.id, clock())

    assert service.list_rooms(session, owner.home_id, clock()).rooms == []
    assert session.get_one(Room, room.id).archived_at == clock()
    removal = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity_id == room.id, ChangeLog.action == ChangeAction.DELETE
        )
    ).one()
    assert (removal.changed_by, removal.old_values) == (owner.id, {"name": "Room B"})


def test_a_room_with_people_in_it_cannot_be_removed(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room A, with Rabbi in it
    WHEN  the owner removes it
    THEN  it is refused with 400 "Move its people to another room first.",
          and the room stays
    """
    room = service.add_room(session, owner, room_b(name="Room A"), clock())
    put_in_room(session, room, owner)

    with pytest.raises(HTTPException) as refused:
        service.remove_room(session, owner, room.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Move its people to another room first.",
    )
    assert session.get_one(Room, room.id).archived_at is None


def room_stays(
    session: Session, member: Membership
) -> list[tuple[str, date, date | None]]:
    """The member's room stays, oldest first: (room name, from, to)."""
    rows = session.exec(
        select(Room.name, col(RoomAssignment.starts_on), col(RoomAssignment.ends_on))
        .join(Room, col(Room.id) == RoomAssignment.room_id)
        .where(RoomAssignment.membership_id == member.id)
        .order_by(col(RoomAssignment.starts_on), col(RoomAssignment.created_at))
    ).all()
    return [(name, starts_on, ends_on) for name, starts_on, ends_on in rows]


def month(number: int, year: int = 2026) -> date:
    """A month's 1st, as rooms are joined from."""
    return date(year, number, 1)


@pytest.mark.parametrize(
    ("joined_on", "room_from"),
    [
        pytest.param(date(2026, 11, 21), month(11), id="this month"),
        pytest.param(date(2026, 9, 5), month(11), id="an earlier month"),
        pytest.param(date(2026, 12, 10), month(12), id="next month"),
    ],
)
def test_a_new_members_room_starts_in_their_first_month_or_this_one(
    session: Session,
    owner: Membership,
    notifier: FakeNotifier,
    clock: MovableClock,
    joined_on: date,
    room_from: date,
) -> None:
    """
    GIVEN Room B, in November 2026
    WHEN  the owner adds Maruf in Room B, joining this month, in September, or
          next month
    THEN  his room starts in November, November, or December; his join date is
          the one given
    """
    room = service.add_room(session, owner, room_b(), clock())

    maruf = accounts_service.add_member(
        session, notifier, owner, maruf_in(room, joined_on), clock()
    )

    assert room_stays(session, maruf) == [("Room B", room_from, None)]
    assert accounts_service.joined_on(session, maruf) == joined_on


def maruf_in(room: Room, joined_on: date) -> MemberIn:
    """Adding Maruf in a room, with his join date."""
    return MemberIn.model_validate(
        {
            "name": "Maruf",
            "contact": Contact(channel=Channel.SMS, value="+8801812345678"),
            "joined_on": joined_on,
            "room_id": room.id,
        }
    )


def maruf_in_room_a(
    session: Session, owner: Membership, clock: MovableClock
) -> tuple[Membership, Room]:
    """Maruf, living in Room A from 1 Nov 2026; also returns an empty Room B."""
    room_a = service.add_room(session, owner, room_b(name="Room A"), clock())
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    put_in_room(session, room_a, maruf)
    return maruf, service.add_room(session, owner, room_b(), clock())


def move(
    session: Session,
    owner: Membership,
    member: Membership,
    room: Room | None,
    starts_on: date,
    clock: MovableClock,
) -> None:
    """The owner puts ``member`` in ``room``, or in none, from a month."""
    accounts_service.move_member(
        session,
        owner,
        member.id,
        RoomAssignIn(room_id=room.id if room else None, starts_on=starts_on),
        clock(),
    )


def in_rooms(
    session: Session, owner: Membership, clock: MovableClock
) -> dict[str, list[str]]:
    """Who lives in each room now, as Rooms lists them."""
    rooms = service.list_rooms(session, owner.home_id, clock()).rooms
    return {room.name: [person.name for person in room.people] for room in rooms}


def test_a_planned_move_changes_nothing_until_its_month(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf in Room A (৳7,775) and nobody in Room B, on 21 Nov 2026
    WHEN  the owner moves him to Room B from December
    THEN  in November he lives in, and pays for, Room A until December, and
          Room B has him coming; on 1 Dec he is in Room B
    """
    maruf, room = maruf_in_room_a(session, owner, clock)

    move(session, owner, maruf, room, month(12), clock)

    room_a, planned = service.list_rooms(session, owner.home_id, clock()).rooms
    [leaving] = room_a.people
    [coming] = planned.coming
    assert (leaving.name, leaving.leaves_on) == ("Maruf", month(12))
    assert room_a.each_pays == Decimal("7775.00")
    assert (coming.name, coming.since) == ("Maruf", month(12))
    assert (planned.people, planned.each_pays) == ([], None)
    clock.advance(timedelta(days=10))
    assert in_rooms(session, owner, clock) == {"Room A": [], "Room B": ["Maruf"]}
    assert service.room_of(session, maruf, clock()) == RoomRefOut(
        id=room.id, name="Room B", since=month(12), leaves_on=None
    )


def test_choosing_again_replaces_a_plan(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf in Room A, with a plan for Room B from December
    WHEN  the owner puts him in Room B from this month, November, instead
    THEN  he is in Room B now, and in no other room in any month
    """
    maruf, room = maruf_in_room_a(session, owner, clock)
    move(session, owner, maruf, room, month(12), clock)

    move(session, owner, maruf, room, month(11), clock)

    assert in_rooms(session, owner, clock) == {"Room A": [], "Room B": ["Maruf"]}
    clock.advance(timedelta(days=10))
    assert in_rooms(session, owner, clock) == {"Room A": [], "Room B": ["Maruf"]}


MONTHS_ALLOWED = "Choose November 2026 or December 2026."


@pytest.mark.parametrize(
    ("starts_on", "detail"),
    [
        pytest.param(date(2026, 10, 1), MONTHS_ALLOWED, id="an earlier month"),
        pytest.param(date(2027, 1, 1), MONTHS_ALLOWED, id="the month after next"),
        pytest.param(date(2026, 11, 20), MONTHS_ALLOWED, id="not a 1st"),
    ],
)
def test_a_room_starts_this_month_or_the_next(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    starts_on: date,
    detail: str,
) -> None:
    """
    GIVEN Maruf in Room A, on 21 Nov 2026
    WHEN  the owner moves him to Room B from October, January or 20 Nov
    THEN  it is refused with 400, naming the two months; his room stays
    """
    maruf, room = maruf_in_room_a(session, owner, clock)

    with pytest.raises(HTTPException) as refused:
        move(session, owner, maruf, room, starts_on, clock)

    assert (refused.value.status_code, refused.value.detail) == (400, detail)
    assert room_stays(session, maruf) == [("Room A", month(11), None)]


@pytest.mark.parametrize(
    ("joined_on", "detail"),
    [
        pytest.param(date(2026, 12, 10), "Choose December 2026.", id="next month"),
        pytest.param(
            date(2027, 2, 1),
            "They join in February 2027. Choose their room from January 2027 on.",
            id="later",
        ),
    ],
)
def test_who_joins_next_month_gets_a_room_from_then(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    joined_on: date,
    detail: str,
) -> None:
    """
    GIVEN Maruf, who joins next month, or in February 2027
    WHEN  the owner puts him in Room B from this month, November
    THEN  it is refused with 400, saying from when he can
    """
    maruf = new_member(
        session, owner.home_id, "Maruf", "+8801812345678", joined_on=joined_on
    )
    room = service.add_room(session, owner, room_b(), clock())

    with pytest.raises(HTTPException) as refused:
        move(session, owner, maruf, room, month(11), clock)

    assert (refused.value.status_code, refused.value.detail) == (400, detail)


@pytest.mark.parametrize(
    ("past_member", "detail"),
    [
        pytest.param(False, "They're already in Room A.", id="own room"),
        pytest.param(True, "Reactivate them first.", id="past member"),
    ],
)
def test_a_move_is_refused_to_their_own_room_or_when_past(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    past_member: bool,
    detail: str,
) -> None:
    """
    GIVEN Maruf in Room A
    WHEN  he is moved to Room A, or moved after being deactivated
    THEN  it is refused with 400 and why; his room doesn't change
    """
    maruf, _ = maruf_in_room_a(session, owner, clock)
    ref = service.room_of(session, maruf, clock())
    assert ref is not None
    if past_member:
        maruf.status = MembershipStatus.INACTIVE
        session.flush()

    with pytest.raises(HTTPException) as refused:
        move(session, owner, maruf, session.get_one(Room, ref.id), month(11), clock)

    assert (refused.value.status_code, refused.value.detail) == (400, detail)
    assert room_stays(session, maruf) == [("Room A", month(11), None)]


def full_room_b(session: Session, owner: Membership, clock: MovableClock) -> Room:
    """Room B (2 beds) with Hijam and Maruf in it."""
    room = service.add_room(session, owner, room_b(), clock())
    for name, phone in (
        ("Hijam Shusil", "+8801911223344"),
        ("Maruf", "+8801812345678"),
    ):
        put_in_room(session, room, new_member(session, owner.home_id, name, phone))
    return room


@pytest.mark.parametrize("how", ["move", "add"])
def test_a_full_room_refuses_another_member(
    session: Session,
    owner: Membership,
    notifier: FakeNotifier,
    clock: MovableClock,
    how: str,
) -> None:
    """
    GIVEN Room B has 2 beds, with Hijam and Maruf in it
    WHEN  Rabbi is moved into Room B, or Karim is added in Room B
    THEN  it is refused with 400 "Room B is full: 2 beds."
    """
    room = full_room_b(session, owner, clock)

    with pytest.raises(HTTPException) as refused:
        if how == "move":
            accounts_service.move_member(
                session,
                owner,
                owner.id,
                RoomAssignIn(room_id=room.id, starts_on=month(11)),
                clock(),
            )
        else:
            accounts_service.add_member(
                session,
                notifier,
                owner,
                MemberIn.model_validate(
                    {
                        "name": "Karim",
                        "contact": Contact(channel=Channel.SMS, value="+8801611998877"),
                        "joined_on": date(2026, 11, 21),
                        "room_id": room.id,
                    }
                ),
                clock(),
            )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Room B is full: 2 beds.",
    )


@pytest.mark.parametrize("starts_on", [month(11), month(12)])
def test_a_planned_move_keeps_its_bed(
    session: Session, owner: Membership, clock: MovableClock, starts_on: date
) -> None:
    """
    GIVEN Room B (2 beds) with Hijam, and Maruf coming from December
    WHEN  the owner puts Rabbi in it from November, or from December
    THEN  it is refused with 400: in December there is no bed left
    """
    room = service.add_room(session, owner, room_b(), clock())
    hijam = new_member(session, owner.home_id, "Hijam", "+8801911223344")
    put_in_room(session, room, hijam)
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    move(session, owner, maruf, room, month(12), clock)

    with pytest.raises(HTTPException) as refused:
        move(session, owner, owner, room, starts_on, clock)

    assert refused.value.detail == "Room B is full: 2 beds."


def test_a_bed_that_frees_next_month_can_be_taken_from_then(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B (2 beds) with Hijam and Maruf, who leaves it from December
    WHEN  the owner puts Rabbi in it from November, then from December
    THEN  November is refused, and from December he is coming
    """
    room = full_room_b(session, owner, clock)
    maruf = next(
        each
        for each in service.people_in(session, room, clock())
        if each.name == "Maruf"
    )
    move(
        session,
        owner,
        session.get_one(Membership, maruf.membership_id),
        None,
        month(12),
        clock,
    )

    with pytest.raises(HTTPException) as refused:
        move(session, owner, owner, room, month(11), clock)
    move(session, owner, owner, room, month(12), clock)

    assert refused.value.detail == "Room B is full: 2 beds."
    [shown] = service.list_rooms(session, owner.home_id, clock()).rooms
    assert [person.name for person in shown.coming] == ["Rabbi Hasan"]


def test_a_planned_move_counts_for_beds_and_for_removing_the_room(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B (2 beds) with nobody in it, and Maruf and Rabbi coming from
          December
    WHEN  its beds are set to 1, and it is removed
    THEN  both are refused with 400
    """
    maruf, room = maruf_in_room_a(session, owner, clock)
    for member in (maruf, owner):
        move(session, owner, member, room, month(12), clock)

    with pytest.raises(HTTPException) as fewer:
        service.update_room(session, owner, room.id, RoomPatch(beds=1), clock())
    with pytest.raises(HTTPException) as removed:
        service.remove_room(session, owner, room.id, clock())

    assert (fewer.value.status_code, removed.value.status_code) == (400, 400)


def test_removing_someone_from_a_room(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B (৳7,775) with Hijam and Maruf, each paying ৳3,887.50
    WHEN  the owner removes Maruf from it, from this month
    THEN  Hijam pays all of it at once; Maruf is in no room and still a member;
          the history keeps who left
    """
    room = full_room_b(session, owner, clock)
    maruf = member_called(session, owner, "Maruf")

    service.remove_room_person(
        session, owner, room.id, maruf.id, RoomLeaveIn(starts_on=month(11)), clock()
    )

    [shown] = service.list_rooms(session, owner.home_id, clock()).rooms
    assert [person.name for person in shown.people] == ["Hijam Shusil"]
    assert shown.each_pays == Decimal("7775.00")
    assert service.room_of(session, maruf, clock()) is None
    assert maruf.status == MembershipStatus.ACTIVE
    [left] = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.ROOM_ASSIGNMENT,
            ChangeLog.action == ChangeAction.DELETE,
        )
    ).all()
    assert left.old_values == {"member": "Maruf", "room": "Room B"}
    assert left.new_values == {"on": "2026-11-01"}


def member_called(session: Session, owner: Membership, name: str) -> Membership:
    """The home's member with this name."""
    return session.exec(
        select(Membership).where(
            Membership.home_id == owner.home_id, Membership.name == name
        )
    ).one()


def test_keep_undoes_a_planned_leaving(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf in Room B, removed from it from December
    WHEN  the owner keeps him: puts him in Room B again, from this month
    THEN  he lives there since the day he did, with no end
    """
    room = full_room_b(session, owner, clock)
    maruf = member_called(session, owner, "Maruf")
    service.remove_room_person(
        session, owner, room.id, maruf.id, RoomLeaveIn(starts_on=month(12)), clock()
    )
    november = in_rooms(session, owner, clock)

    service.add_room_person(
        session,
        owner,
        room.id,
        RoomPersonIn(membership_id=maruf.id, starts_on=month(11)),
        clock(),
    )

    assert november == {"Room B": ["Hijam Shusil", "Maruf"]}
    assert room_stays(session, maruf) == [("Room B", month(11), None)]


def test_removing_a_plan_keeps_them_where_they_were(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf in Room A (2 beds), with a plan for Room B from December
    WHEN  the owner removes him from Room B, where he is coming
    THEN  the plan is gone and he lives in Room A with no end
    """
    maruf, room = maruf_in_room_a(session, owner, clock)
    move(session, owner, maruf, room, month(12), clock)

    service.remove_room_person(
        session, owner, room.id, maruf.id, RoomLeaveIn(starts_on=month(12)), clock()
    )

    room_a, planned = service.list_rooms(session, owner.home_id, clock()).rooms
    assert [(each.name, each.leaves_on) for each in room_a.people] == [("Maruf", None)]
    assert planned.coming == []


def test_a_plan_isnt_removed_when_their_old_bed_is_promised(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf in Room A (1 bed), going to Room B from December, when Rabbi
          takes his bed
    WHEN  the owner removes Maruf from Room B
    THEN  it is refused with 400: Room A is full
    """
    maruf, room = maruf_in_room_a(session, owner, clock)
    ref = service.room_of(session, maruf, clock())
    assert ref is not None
    service.update_room(session, owner, ref.id, RoomPatch(beds=1), clock())
    move(session, owner, maruf, room, month(12), clock)
    move(session, owner, owner, session.get_one(Room, ref.id), month(12), clock)

    with pytest.raises(HTTPException) as refused:
        service.remove_room_person(
            session, owner, room.id, maruf.id, RoomLeaveIn(starts_on=month(12)), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Room A is full: 1 bed.",
    )


def test_beds_cannot_be_set_below_the_people_in_the_room(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B has 2 beds, with Hijam and Maruf in it
    WHEN  its beds are set to 1
    THEN  it is refused with 400, and it keeps 2 beds
    """
    room = full_room_b(session, owner, clock)

    with pytest.raises(HTTPException) as refused:
        service.update_room(session, owner, room.id, RoomPatch(beds=1), clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Room B has 2 people in it; it needs at least 2 beds.",
    )
    assert session.get_one(Room, room.id).beds == 2


def test_two_members_put_in_the_last_bed_at_once_only_one_gets_it(
    engine: Engine,
) -> None:
    """
    GIVEN a room with 1 empty bed and two members in no room, committed
    WHEN  both are moved into it at the same moment, on two connections
    THEN  one gets the bed and the other is refused "Room 1 is full: 1 bed."
    """
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)
    with Session(engine) as setup:
        home = Home(code="RC-0001", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000001", Role.OWNER)
        room = service.add_room(setup, owner, room_b(name="Room 1", beds=1), now)
        movers = [
            new_member(setup, home.id, f"Mover {n}", f"+880150000001{n}")
            for n in (1, 2)
        ]
        setup.commit()
        home_id, owner_id, room_id = home.id, owner.id, room.id
        mover_ids = [mover.id for mover in movers]
    start = threading.Barrier(2)
    outcomes: list[str] = []

    def move(mover_id: uuid.UUID) -> None:
        with Session(engine) as own:
            editor = own.get_one(Membership, owner_id)
            start.wait()
            try:
                accounts_service.move_member(
                    own,
                    editor,
                    mover_id,
                    RoomAssignIn(room_id=room_id, starts_on=month(11)),
                    now,
                )
                outcomes.append("moved in")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    try:
        threads = [threading.Thread(target=move, args=(each,)) for each in mover_ids]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == ["Room 1 is full: 1 bed.", "moved in"]
    finally:
        with engine.begin() as cleanup:
            for table in (
                "change_log",
                "room_assignment",
                "room_rent",
                "room",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(text("DELETE FROM person WHERE phone LIKE '+88015000000%'"))
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


def test_deactivating_a_member_ends_their_room_stay_on_that_date(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lives in Room A from 1 Nov 2026
    WHEN  the owner deactivates him from 20 Nov
    THEN  his Room A stay ends on 20 Nov, and Room A has nobody in it
    """
    maruf, _ = maruf_in_room_a(session, owner, clock)

    accounts_service.deactivate(
        session, owner, maruf.id, DeactivateIn(on=date(2026, 11, 20)), clock()
    )

    assert room_stays(session, maruf) == [
        ("Room A", date(2026, 11, 1), date(2026, 11, 20))
    ]


def test_a_reactivated_member_is_in_no_room(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in Room A until he was deactivated on 15 Nov 2026
    WHEN  the owner reactivates him from 20 Nov
    THEN  he is in no room until one is chosen
    """
    maruf, _ = maruf_in_room_a(session, owner, clock)
    accounts_service.deactivate(
        session, owner, maruf.id, DeactivateIn(on=date(2026, 11, 15)), clock()
    )

    accounts_service.reactivate(
        session, owner, maruf.id, ReactivateIn(on=date(2026, 11, 20)), clock()
    )

    assert service.room_of(session, maruf, clock()) is None


def test_a_home_has_no_rules_until_they_are_first_saved(
    session: Session, owner: Membership
) -> None:
    """
    GIVEN "Our Flat", new, whose owner hasn't saved any rules
    WHEN  its rules are read
    THEN  there are none
    """
    assert service.current_rules(session, owner.home_id) is None


def our_rules(**changes: object) -> HomeRulesIn:
    """A 2-month deposit and notice, rent by room, changes and gaps equally."""
    fields: dict[str, object] = {
        "deposit_months": 2,
        "notice_months": 2,
        "rent_basis": RentBasis.BY_ROOM,
        "rent_split": RentSplit.EQUAL,
        "rent_gap_policy": RentGapPolicy.SPLIT_EQUALLY,
    }
    return HomeRulesIn.model_validate(fields | changes)


def rules_versions(session: Session, owner: Membership) -> list[tuple[date, int]]:
    """The home's rules versions, oldest first: (from, deposit months)."""
    rows = session.exec(
        select(col(HomeRulesVersion.starts_on), col(HomeRulesVersion.deposit_months))
        .where(HomeRulesVersion.home_id == owner.home_id)
        .order_by(col(HomeRulesVersion.starts_on))
    ).all()
    return [(starts_on, months) for starts_on, months in rows]


def test_two_saves_on_one_day_keep_one_version(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the owner saved a 2-month deposit today, 21 Nov 2026
    WHEN  he saves a 1-month deposit an hour later
    THEN  the home has one version, from 21 Nov, with a 1-month deposit
    """
    service.save_rules(session, owner, our_rules(), clock())
    clock.advance(timedelta(hours=1))

    service.save_rules(session, owner, our_rules(deposit_months=1), clock())

    assert rules_versions(session, owner) == [(date(2026, 11, 21), 1)]


def test_rules_saved_on_a_later_day_keep_the_earlier_version(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the owner saved a 2-month deposit on 21 Nov 2026
    WHEN  he saves a 1-month deposit on 24 Nov
    THEN  both versions are kept, and the 24 Nov one is the current rules
    """
    service.save_rules(session, owner, our_rules(), clock())
    clock.advance(timedelta(days=3))

    service.save_rules(session, owner, our_rules(deposit_months=1), clock())

    assert rules_versions(session, owner) == [
        (date(2026, 11, 21), 2),
        (date(2026, 11, 24), 1),
    ]
    assert service.current_rules(session, owner.home_id).deposit_months == 1  # pyright: ignore[reportOptionalMemberAccess]


def setup_done(session: Session, owner: Membership) -> set[str]:
    """The setup checklist's done steps."""
    steps = service.get_setup(session, owner.home_id).steps
    return {step.key for step in steps if step.done}


def test_setup_ticks_rooms_once_a_room_exists_and_rules_once_saved(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", new, whose only room was removed
    WHEN  the owner adds a room, and then saves the home rules
    THEN  "rooms" is done only once a room is in use, and "rules" once saved
    """
    removed = service.add_room(session, owner, room_b(name="Old room"), clock())
    service.remove_room(session, owner, removed.id, clock())
    before = setup_done(session, owner)

    service.add_room(session, owner, room_b(), clock())
    with_room = setup_done(session, owner)
    service.save_rules(session, owner, our_rules(), clock())

    assert "rooms" not in before
    assert with_room - before == {"rooms"}
    assert setup_done(session, owner) - with_room == {"rules"}


def home_history(session: Session, owner: Membership) -> list[tuple[object, object]]:
    """The home's history rows, oldest first: (old values, new values)."""
    rows = session.exec(
        select(ChangeLog)
        .where(
            ChangeLog.entity == ChangeEntity.HOME, ChangeLog.entity_id == owner.home_id
        )
        .order_by(col(ChangeLog.created_at), col(ChangeLog.id))
    ).all()
    return [(row.old_values, row.new_values) for row in rows]


def test_landlord_rent_starts_this_month_or_the_first_month_and_a_change_corrects_it(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" (first month November 2026), with no landlord rent yet
    WHEN  the owner sets it to ৳15,645, and then corrects it to ৳16,000
    THEN  it has one rent row, from November, at ৳16,000, and the history
          keeps none → 15,645 → 16,000
    """
    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal("15645")), clock()
    )

    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal("16000")), clock()
    )

    rents = session.exec(
        select(HomeRent).where(HomeRent.home_id == owner.home_id)
    ).all()
    assert [(rent.starts_on, rent.amount) for rent in rents] == [
        (date(2026, 11, 1), Decimal("16000.00"))
    ]
    assert home_history(session, owner) == [
        ({"rent": None}, {"rent": "15645.00"}),
        ({"rent": "15645.00"}, {"rent": "16000.00"}),
    ]


def test_home_detail_changes_are_kept_in_history(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat", with no address or lease start
    WHEN  the owner renames it "Our Flat 2", types the address and the lease
          start (1 Jan 2025)
    THEN  the home has them, and the history keeps the old and new values
    """
    home = service.update_home_details(
        session,
        owner,
        HomeDetailsPatch(
            name="Our Flat 2",
            address="House 12, Road 5, Mirpur",
            lease_started_on=date(2025, 1, 1),
        ),
        clock(),
    )

    assert (home.name, home.address, home.lease_started_on) == (
        "Our Flat 2",
        "House 12, Road 5, Mirpur",
        date(2025, 1, 1),
    )
    assert home_history(session, owner) == [
        (
            {"name": "Our Flat", "address": None, "lease_started_on": None},
            {
                "name": "Our Flat 2",
                "address": "House 12, Road 5, Mirpur",
                "lease_started_on": "2025-01-01",
            },
        )
    ]


def test_rent_gap_is_rooms_total_minus_landlord_rent(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room A (৳6,670) and Room B (৳7,775): ৳14,445 in all
    WHEN  the gap is read before and after the landlord's rent is set to ৳15,645
    THEN  there is no gap before; after, it is -৳1,200 (members pay less)
    """
    service.add_room(
        session, owner, room_b(name="Room A", rent=Decimal("6670")), clock()
    )
    service.add_room(session, owner, room_b(), clock())
    before = service.rent_gap(session, owner.home_id, clock())

    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal("15645")), clock()
    )

    assert before is None
    assert service.rent_gap(session, owner.home_id, clock()) == Decimal("-1200.00")


def share_rent_equally(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """Save rules that share rent equally (a home's first rules apply at once)."""
    service.save_rules(session, owner, our_rules(rent_basis=RentBasis.EQUAL), clock())


def equal_home(session: Session, owner: Membership, clock: MovableClock) -> Room:
    """The landlord's ৳15,645 shared equally, and Room B (4 beds), empty."""
    home = session.get_one(Home, owner.home_id)
    bills_service.add_starting_bills(session, home)
    share_rent_equally(session, owner, clock)
    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal("15645")), clock()
    )
    return service.add_room(session, owner, room_b(beds=4), clock())


def shares(
    session: Session, owner: Membership, clock: MovableClock
) -> tuple[int, Decimal | None, list[str]]:
    """How many share the rent, what each pays, and who of them has no room."""
    rooms = service.list_rooms(session, owner.home_id, clock())
    return rooms.members, rooms.share, rooms.sharers_without_room


def test_equal_share_divides_landlord_rent_by_members_with_a_room(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN rent of ৳15,645 shared equally; Rabbi, Maruf and Hijam in Room B;
          Ayesha lives there with no room; Nadia is coming to Room B next month
    WHEN  the home's rooms are listed, with nobody in a room and then so
    THEN  nobody shares at first; then the 3 in a room do: ৳5,215.00 each
    """
    room = equal_home(session, owner, clock)
    before = shares(session, owner, clock)

    put_in_room(session, room, owner)
    for name, phone in (("Maruf", "+8801812345678"), ("Hijam", "+8801911223344")):
        put_in_room(session, room, new_member(session, owner.home_id, name, phone))
    new_member(session, owner.home_id, "Ayesha", "+8801511223344")
    nadia = new_member(session, owner.home_id, "Nadia", "+8801311223344")
    move(session, owner, nadia, room, month(12), clock)

    assert before == (0, None, [])
    assert shares(session, owner, clock) == (3, Decimal("5215.00"), [])


def share_rent(
    session: Session,
    owner: Membership,
    member: Membership,
    shares_rent: bool,
    clock: MovableClock,
) -> None:
    """The owner includes ``member`` in the rent, or takes them out of it."""
    service.set_rent_share(
        session, owner, member.id, RentShareIn(shares_rent=shares_rent), clock()
    )


def test_the_owner_includes_a_member_with_no_room_in_the_rent(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN rent of ৳15,645 shared equally; Rabbi in Room B, Maruf in no room
    WHEN  the owner includes Maruf in the rent, and then takes him out
    THEN  both pay ৳7,822.50, with Maruf named as having no room; then Rabbi
          pays all of it; the history keeps both
    """
    put_in_room(session, equal_home(session, owner, clock), owner)
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")

    share_rent(session, owner, maruf, True, clock)
    included = shares(session, owner, clock)
    share_rent(session, owner, maruf, False, clock)

    assert included == (2, Decimal("7822.50"), ["Maruf"])
    assert shares(session, owner, clock) == (1, Decimal("15645.00"), [])
    assert [each.new_values for each in history_of(session, maruf.id)] == [
        {"shares_rent": True},
        {"shares_rent": False},
    ]


@pytest.mark.parametrize("how", ["a room", "leaving"])
def test_a_rent_share_ends_with_a_room_or_leaving(
    session: Session, owner: Membership, clock: MovableClock, how: str
) -> None:
    """
    GIVEN Maruf, in no room and included in the rent
    WHEN  he gets a room and is removed from it again, or he is deactivated
    THEN  he no longer shares the rent
    """
    room = equal_home(session, owner, clock)
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    share_rent(session, owner, maruf, True, clock)

    if how == "a room":
        move(session, owner, maruf, room, month(11), clock)
        move(session, owner, maruf, None, month(11), clock)
    else:
        accounts_service.deactivate(
            session, owner, maruf.id, DeactivateIn(on=date(2026, 11, 20)), clock()
        )

    assert shares(session, owner, clock) == (0, None, [])


def test_a_rent_share_goes_on_when_the_plan_for_a_room_is_cancelled(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf, in no room and included in the rent, coming to Room B from
          December
    WHEN  the owner removes him from Room B
    THEN  in November and in December he shares the rent with no room
    """
    room = equal_home(session, owner, clock)
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    share_rent(session, owner, maruf, True, clock)
    move(session, owner, maruf, room, month(12), clock)

    service.remove_room_person(
        session, owner, room.id, maruf.id, RoomLeaveIn(starts_on=month(12)), clock()
    )

    assert shares(session, owner, clock)[2] == ["Maruf"]
    clock.advance(timedelta(days=10))
    assert shares(session, owner, clock)[2] == ["Maruf"]


def test_someone_removed_from_a_room_can_go_on_sharing_the_rent(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Rabbi and Maruf in Room B, sharing ৳15,645 equally
    WHEN  the owner removes Maruf from December, still sharing the rent
    THEN  nothing changes in November; in December both still pay ৳7,822.50,
          with Maruf in no room
    """
    room = equal_home(session, owner, clock)
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    for member in (owner, maruf):
        put_in_room(session, room, member)

    service.remove_room_person(
        session,
        owner,
        room.id,
        maruf.id,
        RoomLeaveIn(starts_on=month(12), shares_rent=True),
        clock(),
    )

    assert shares(session, owner, clock) == (2, Decimal("7822.50"), [])
    clock.advance(timedelta(days=10))
    assert shares(session, owner, clock) == (2, Decimal("7822.50"), ["Maruf"])


def test_equal_share_is_none_until_the_landlord_rent_is_set(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" shares rent equally, Rabbi is in Room B, and the
          landlord's rent isn't set
    WHEN  the home's rooms are listed
    THEN  there is no share yet
    """
    share_rent_equally(session, owner, clock)
    put_in_room(session, service.add_room(session, owner, room_b(), clock()), owner)

    rooms = service.list_rooms(session, owner.home_id, clock())

    assert (rooms.members, rooms.share) == (1, None)


def test_under_equal_each_room_shows_the_share_and_no_gap(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" shares the landlord's ৳15,645 equally; Rabbi and Maruf
          live in Room B (৳7,775) and Room A (৳6,670) is empty
    WHEN  the home's rooms are listed
    THEN  each in Room B pays the share, ৳7,822.50; Room A shows none; and
          there is no gap against the landlord's rent
    """
    share_rent_equally(session, owner, clock)
    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal("15645")), clock()
    )
    service.add_room(
        session, owner, room_b(name="Room A", rent=Decimal("6670")), clock()
    )
    room = service.add_room(session, owner, room_b(), clock())
    put_in_room(session, room, owner)
    put_in_room(
        session, room, new_member(session, owner.home_id, "Maruf", "+8801812345678")
    )

    rooms = service.list_rooms(session, owner.home_id, clock())

    assert [(each.name, each.each_pays) for each in rooms.rooms] == [
        ("Room A", None),
        ("Room B", Decimal("7822.50")),
    ]
    assert rooms.rent_gap is None


def test_a_change_of_rent_basis_applies_from_the_next_first(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" first saved its rules By room on 21 Nov 2026
    WHEN  the owner saves Everyone equally from next month on 22 Nov, then By
          room from this month on 1 Dec
    THEN  November stays By room, with Equal pending from 1 Dec; December is
          Equal until the save on 1 Dec, which applies to December at once
    """
    home_id = owner.home_id
    service.save_rules(session, owner, our_rules(), clock())
    clock.advance(timedelta(days=1))

    service.save_rules(
        session,
        owner,
        our_rules(rent_basis=RentBasis.EQUAL, rent_basis_from=RentBasisFrom.NEXT_MONTH),
        clock(),
    )
    november = service.rent_basis_for(session, home_id, date(2026, 11, 1))
    pending = service.rent_basis_change(session, home_id, date(2026, 11, 22))
    december = service.rent_basis_for(session, home_id, date(2026, 12, 1))
    clock.advance(timedelta(days=9))
    service.save_rules(session, owner, our_rules(), clock())

    assert (november, december) == (RentBasis.BY_ROOM, RentBasis.EQUAL)
    assert pending == RentBasisChangeOut(
        rent_basis=RentBasis.EQUAL, starts_on=date(2026, 12, 1)
    )
    assert service.rent_basis_for(session, home_id, date(2026, 12, 1)) == (
        RentBasis.BY_ROOM
    )
    assert service.rent_basis_change(session, home_id, date(2026, 12, 1)) is None


def test_a_homes_first_rules_apply_at_once(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" has no rules yet
    WHEN  the owner first saves Everyone equally, on 21 Nov 2026
    THEN  November is already shared equally, with nothing pending
    """
    share_rent_equally(session, owner, clock)

    november = service.rent_basis_for(session, owner.home_id, date(2026, 11, 1))

    assert november == RentBasis.EQUAL
    assert service.rent_basis_change(session, owner.home_id, date(2026, 11, 21)) is None


def test_a_home_without_rules_shares_rent_by_room(
    session: Session, owner: Membership
) -> None:
    """
    GIVEN "Our Flat" has never saved its rules
    WHEN  how November's rent is shared is read
    THEN  it is By room, with nothing pending
    """
    november = service.rent_basis_for(session, owner.home_id, date(2026, 11, 1))

    assert november == RentBasis.BY_ROOM
    assert service.rent_basis_change(session, owner.home_id, date(2026, 11, 21)) is None


def test_a_member_joining_next_month_isnt_counted_yet(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN rent of ৳15,645 shared equally; Rabbi in Room B, and Maruf, who joins
          on 5 Dec 2026, with Room B from then
    WHEN  the home's rooms are listed on 21 Nov, and on 1 Dec
    THEN  Rabbi pays all of November's rent, and half of December's
    """
    room = equal_home(session, owner, clock)
    put_in_room(session, room, owner)
    maruf = new_member(
        session, owner.home_id, "Maruf", "+8801812345678", joined_on=date(2026, 12, 5)
    )
    move(session, owner, maruf, room, month(12), clock)

    november = shares(session, owner, clock)
    clock.advance(timedelta(days=10))

    assert november == (1, Decimal("15645.00"), [])
    assert shares(session, owner, clock) == (2, Decimal("7822.50"), [])


def history_of(session: Session, entity_id: object) -> list[ChangeLog]:
    """One record's history, oldest first."""
    return list(
        session.exec(
            select(ChangeLog)
            .where(ChangeLog.entity_id == entity_id)
            .order_by(col(ChangeLog.created_at), col(ChangeLog.id))
        ).all()
    )


def photos_in(*photos: Attachment) -> HomePhotosIn:
    """These files, as the photos to add to the home."""
    return HomePhotosIn(attachment_ids=[photo.id for photo in photos])


def test_owner_adds_home_photos_in_order(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the owner of "Our Flat" uploaded two photos of the home
    WHEN  they add both in one save
    THEN  Home & landlord shows them in that order, and the history keeps
          each addition, by the owner
    """
    first, second = (
        a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO) for _ in range(2)
    )

    service.add_home_photos(session, owner, photos_in(first, second))

    shown = service.get_home_details(session, owner.home_id, clock())
    assert [photo.id for photo in shown.photos] == [first.id, second.id]
    assert [
        (each.entity, each.changed_by, each.new_values)
        for each in history_of(session, owner.home_id)
    ] == [
        (ChangeEntity.HOME, owner.id, {"photo_id": str(first.id)}),
        (ChangeEntity.HOME, owner.id, {"photo_id": str(second.id)}),
    ]


def test_home_photos_are_saved_together_or_not_at_all(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the owner uploaded a photo of the home and one of a room
    WHEN  they add both to the home in one save
    THEN  it is refused with 400, and the home has no photos
    """
    good = a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO)
    wrong = a_file(session, owner, purpose=AttachmentPurpose.ROOM_PHOTO)

    with pytest.raises(HTTPException) as refused:
        service.add_home_photos(session, owner, photos_in(good, wrong))

    assert refused.value.status_code == 400
    assert service.get_home_details(session, owner.home_id, clock()).photos == []


def home_with_photos(session: Session, owner: Membership, count: int) -> None:
    """Give the home ``count`` photos."""
    service.add_home_photos(
        session, owner, photos_in(*home_files(session, owner, count))
    )


def home_files(session: Session, owner: Membership, count: int) -> list[Attachment]:
    """``count`` uploaded photos of the home, not added to it yet."""
    return [
        a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO)
        for _ in range(count)
    ]


def test_a_home_has_at_most_five_photos(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" has 3 photos
    WHEN  the owner adds 3 more, then 2 more
    THEN  the first is refused with 400, saying 2 fit, and none are saved;
          the second makes 5
    """
    home_with_photos(session, owner, 3)
    files = home_files(session, owner, 3)

    with pytest.raises(HTTPException) as refused:
        service.add_home_photos(session, owner, photos_in(*files))
    after_refusal = service.get_home_details(session, owner.home_id, clock())
    service.add_home_photos(session, owner, photos_in(*files[:2]))

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "A home can have 5 photos. You can add 2 more.",
    )
    assert len(after_refusal.photos) == 3
    shown = service.get_home_details(session, owner.home_id, clock())
    assert (len(shown.photos), shown.photos_max) == (5, 5)


def test_removing_a_home_photo_makes_room_for_another(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" has 5 photos
    WHEN  the owner adds another, then removes one and adds it again
    THEN  it is refused with 400 at first, and added after the removal
    """
    home_with_photos(session, owner, 5)
    [extra] = home_files(session, owner, 1)

    with pytest.raises(HTTPException) as refused:
        service.add_home_photos(session, owner, photos_in(extra))
    first = service.get_home_details(session, owner.home_id, clock()).photos[0]
    service.remove_home_photo(session, owner, first.id, clock())
    service.add_home_photos(session, owner, photos_in(extra))

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "A home can have 5 photos. Remove one first.",
    )
    shown = service.get_home_details(session, owner.home_id, clock())
    assert [photo.id for photo in shown.photos][-1] == extra.id


def test_two_photo_saves_at_once_never_pass_five(engine: Engine) -> None:
    """
    GIVEN a home with 4 photos and two more uploaded, committed
    WHEN  each is added at the same moment, on two connections
    THEN  one is added and the other is refused
    """
    with Session(engine) as setup:
        home = Home(code="RC-0002", name="Race", first_month=date(2026, 11, 1))
        setup.add(home)
        setup.flush()
        owner = new_member(setup, home.id, "Owner", "+8801500000002", Role.OWNER)
        home_with_photos(setup, owner, 4)
        file_ids = [each.id for each in home_files(setup, owner, 2)]
        setup.commit()
        home_id, owner_id = home.id, owner.id
    start = threading.Barrier(2)
    outcomes: list[str] = []

    def add(file_id: uuid.UUID) -> None:
        with Session(engine) as own:
            editor = own.get_one(Membership, owner_id)
            start.wait()
            try:
                service.add_home_photos(
                    own, editor, HomePhotosIn(attachment_ids=[file_id])
                )
                outcomes.append("added")
            except HTTPException as refused:
                outcomes.append(str(refused.detail))

    try:
        threads = [threading.Thread(target=add, args=(each,)) for each in file_ids]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert sorted(outcomes) == [
            "A home can have 5 photos. Remove one first.",
            "added",
        ]
    finally:
        with engine.begin() as cleanup:
            for table in (
                "change_log",
                "home_photo",
                "attachment",
                "membership_period",
                "membership",
            ):
                cleanup.execute(
                    text(f"DELETE FROM {table} WHERE home_id = :home"),
                    {"home": home_id},
                )
            cleanup.execute(text("DELETE FROM person WHERE phone = '+8801500000002'"))
            cleanup.execute(
                text("DELETE FROM home WHERE id = :home"), {"home": home_id}
            )


def room_files(session: Session, uploader: Membership, count: int) -> list[Attachment]:
    """``count`` uploaded photos of a room, not added to one yet."""
    return [
        a_file(session, uploader, purpose=AttachmentPurpose.ROOM_PHOTO)
        for _ in range(count)
    ]


def room_photos_in(*photos: Attachment) -> RoomPhotosIn:
    """These files, as the photos to add to a room."""
    return RoomPhotosIn(attachment_ids=[photo.id for photo in photos])


def photo_ids_of(session: Session, room: Room, clock: MovableClock) -> list[uuid.UUID]:
    """The photos Rooms shows for a room, in order."""
    return [photo.id for photo in service.room_out(session, room, clock()).photos]


def test_staff_add_and_remove_room_photos(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B; Hijam, a manager, uploaded two photos of it
    WHEN  Hijam adds both in one save, then removes the first
    THEN  Room B showed both in that order, then the second; the history keeps
          each change, by Hijam
    """
    hijam = new_member(session, owner.home_id, "Hijam", "+8801912345678", Role.MANAGER)
    room = service.add_room(session, owner, room_b(), clock())
    first, second = room_files(session, hijam, 2)

    service.add_room_photos(session, hijam, room.id, room_photos_in(first, second))
    after_adding = photo_ids_of(session, room, clock)
    service.remove_room_photo(session, hijam, room.id, first.id, clock())

    assert after_adding == [first.id, second.id]
    assert photo_ids_of(session, room, clock) == [second.id]
    assert [
        (each.changed_by, each.old_values, each.new_values)
        for each in history_of(session, room.id)[1:]
    ] == [
        (hijam.id, None, {"photo_id": str(first.id)}),
        (hijam.id, None, {"photo_id": str(second.id)}),
        (hijam.id, {"photo_id": str(first.id)}, None),
    ]


def test_room_photos_are_saved_together_or_not_at_all(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B; the owner uploaded a photo of it and one of the home
    WHEN  they add both to Room B in one save
    THEN  it is refused with 400, and Room B has no photos
    """
    room = service.add_room(session, owner, room_b(), clock())
    [good] = room_files(session, owner, 1)
    wrong = a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO)

    with pytest.raises(HTTPException) as refused:
        service.add_room_photos(session, owner, room.id, room_photos_in(good, wrong))

    assert refused.value.status_code == 400
    assert photo_ids_of(session, room, clock) == []


@pytest.mark.parametrize(
    ("wrong", "refusal"),
    [
        pytest.param(
            "another kind of file",
            "That file was uploaded for something else.",
            id="another kind of file",
        ),
        pytest.param(
            "six photos", "A room can have 5 photos. You can add 5 more.", id="6 photos"
        ),
        pytest.param(
            "two people", "Room C is full: 1 bed.", id="more people than beds"
        ),
        pytest.param("January", MONTHS_ALLOWED, id="a month too late"),
    ],
)
def test_a_room_is_added_with_everything_or_not_at_all(
    session: Session, owner: Membership, clock: MovableClock, wrong: str, refusal: str
) -> None:
    """
    GIVEN Room B with Hijam and Maruf in it
    WHEN  the owner adds Room C (1 bed) with a photo and Hijam from this month,
          but with one thing wrong: a photo of the home, 6 photos, Maruf too, or
          Hijam from January
    THEN  it is refused with 400, there is no Room C, and both are in Room B
    """
    room = full_room_b(session, owner, clock)
    hijam, maruf = service.people_in(session, room, clock())
    photos = room_files(session, owner, 6 if wrong == "six photos" else 1)
    if wrong == "another kind of file":
        photos.append(a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO))
    moving = [hijam, maruf] if wrong == "two people" else [hijam]
    starts_on = month(1, 2027) if wrong == "January" else month(11)
    fields = room_b(
        name="Room C",
        beds=1,
        photo_ids=[photo.id for photo in photos],
        people=[
            {"membership_id": each.membership_id, "starts_on": starts_on}
            for each in moving
        ],
    )
    session.commit()

    with pytest.raises(HTTPException) as refused:
        service.add_room(session, owner, fields, clock())
    # As the end of the request does: what wasn't committed goes.
    session.rollback()

    assert (refused.value.status_code, refused.value.detail) == (400, refusal)
    [only] = service.list_rooms(session, owner.home_id, clock()).rooms
    assert [person.name for person in only.people] == ["Hijam Shusil", "Maruf"]


def test_a_room_has_at_most_five_photos(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Room B has 4 photos, one of them removed since
    WHEN  the owner adds 3 more, then 2 more
    THEN  the first is refused with 400, saying 2 fit, and none are saved;
          the second makes 5: a removed photo doesn't count
    """
    room = service.add_room(session, owner, room_b(), clock())
    four = room_files(session, owner, 4)
    service.add_room_photos(session, owner, room.id, room_photos_in(*four))
    service.remove_room_photo(session, owner, room.id, four[0].id, clock())
    files = room_files(session, owner, 3)

    with pytest.raises(HTTPException) as refused:
        service.add_room_photos(session, owner, room.id, room_photos_in(*files))
    after_refusal = photo_ids_of(session, room, clock)
    service.add_room_photos(session, owner, room.id, room_photos_in(*files[:2]))

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "A room can have 5 photos. You can add 2 more.",
    )
    assert len(after_refusal) == 3
    assert len(photo_ids_of(session, room, clock)) == 5
    assert service.list_rooms(session, owner.home_id, clock()).room_photos_max == 5


def test_removing_a_home_photo_keeps_it_as_removed(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" has one photo
    WHEN  the owner removes it
    THEN  it is no longer shown; its row stays, removed at that time, and
          the history keeps the removal
    """
    photo = a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO)
    service.add_home_photos(session, owner, photos_in(photo))

    service.remove_home_photo(session, owner, photo.id, clock())

    kept = session.exec(
        select(HomePhoto).where(HomePhoto.attachment_id == photo.id)
    ).one()
    assert service.get_home_details(session, owner.home_id, clock()).photos == []
    assert kept.removed_at == clock()
    assert history_of(session, owner.home_id)[-1].old_values == {
        "photo_id": str(photo.id)
    }


def test_a_home_with_no_landlord_or_rent_answers_a_member_none_for_both(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" with no landlord and no rent yet, and Hijam, a member
    WHEN  Hijam reads Home & landlord
    THEN  it has the home's name, and None for the landlord's name and the rent
    """
    hijam = new_member(session, owner.home_id, "Hijam", "+8801912345678")

    home = service.get_home_details_for(session, hijam, clock())

    assert isinstance(home, HomeDetailsPublicOut)
    assert (home.name, home.landlord_name, home.rent) == ("Our Flat", None, None)


def set_rent(
    session: Session, owner: Membership, amount: str, clock: MovableClock
) -> None:
    """Set, or correct, the landlord's monthly rent on Home & landlord."""
    service.update_home_details(
        session, owner, HomeDetailsPatch(rent=Decimal(amount)), clock()
    )


def rent_change(amount: str, starts_on: date, reason: str = "Yearly") -> RentChangeIn:
    """The landlord's new rent from a month."""
    return RentChangeIn(amount=Decimal(amount), starts_on=starts_on, reason=reason)


def rents_of(
    session: Session, owner: Membership
) -> list[tuple[date, Decimal, str | None]]:
    """The home's rent rows, oldest first: month, amount and reason."""
    rows = session.exec(
        select(HomeRent)
        .where(HomeRent.home_id == owner.home_id)
        .order_by(col(HomeRent.starts_on))
    ).all()
    return [(row.starts_on, row.amount, row.reason) for row in rows]


def test_a_rent_change_is_kept_with_its_month_and_reason(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the landlord's rent of "Our Flat" is ৳20,000 since November 2026
    WHEN  the owner changes it to ৳21,000 from January 2027: "Yearly increase"
    THEN  both rents are kept, and the history says what changed and why
    """
    set_rent(session, owner, "20000", clock)

    service.change_home_rent(
        session,
        owner,
        rent_change("21000", date(2027, 1, 1), "Yearly increase"),
        clock(),
    )

    assert rents_of(session, owner) == [
        (date(2026, 11, 1), Decimal("20000.00"), None),
        (date(2027, 1, 1), Decimal("21000.00"), "Yearly increase"),
    ]
    assert home_history(session, owner)[-1] == (
        None,
        {"rent": "21000.00", "from": "2027-01-01", "reason": "Yearly increase"},
    )


@pytest.mark.parametrize(
    ("rent_set", "starts_on", "detail"),
    [
        pytest.param(
            True, date(2026, 11, 1), "Choose one of the months", id="began then"
        ),
        pytest.param(
            True, date(2026, 10, 1), "Choose one of the months", id="an earlier month"
        ),
        pytest.param(
            True, date(2027, 12, 1), "Choose one of the months", id="13 months ahead"
        ),
        pytest.param(
            True, date(2026, 12, 2), "Choose one of the months", id="not on the 1st"
        ),
        pytest.param(
            False, date(2026, 12, 1), "Set the monthly rent first.", id="no rent yet"
        ),
    ],
)
def test_a_rent_change_from_a_month_not_allowed_is_refused(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    rent_set: bool,
    starts_on: date,
    detail: str,
) -> None:
    """
    GIVEN the landlord's rent since November 2026 (or none yet); it is 21 Nov
    WHEN  the owner changes it from the month it began, an earlier one, one 13
          months ahead, a day that isn't a 1st, or before it was ever set
    THEN  it is refused with 400 and why, and nothing is kept
    """
    if rent_set:
        set_rent(session, owner, "20000", clock)
    before = rents_of(session, owner)

    with pytest.raises(HTTPException) as refused:
        service.change_home_rent(
            session, owner, rent_change("21000", starts_on), clock()
        )

    assert refused.value.status_code == 400
    assert str(refused.value.detail).startswith(detail)
    assert rents_of(session, owner) == before


@pytest.mark.parametrize(
    ("began", "first"),
    [
        pytest.param(date(2026, 11, 1), date(2026, 12, 1), id="began this month"),
        pytest.param(date(2026, 9, 1), date(2026, 11, 1), id="began earlier"),
    ],
)
def test_rent_change_months_start_after_the_current_rent_began(
    session: Session, owner: Membership, began: date, first: date
) -> None:
    """
    GIVEN the current rent began this month (November 2026), or in September
    WHEN  the months a change may start in are listed on 21 Nov
    THEN  they run from December, or from November itself, to November 2027
    """
    session.add(HomeRent(home_id=owner.home_id, starts_on=began, amount=Decimal(1)))
    session.flush()

    months = service.rent_change_months(session, owner.home_id, date(2026, 11, 21))

    assert (months[0], months[-1]) == (first, date(2027, 11, 1))
    assert months == sorted(set(months))
    assert all(month.day == 1 for month in months)
    assert len(months) == 13 - (first.month - 11)


@pytest.mark.parametrize("basis", [RentBasis.BY_ROOM, RentBasis.EQUAL])
def test_rooms_use_the_current_rent_until_the_new_one_starts(
    session: Session, owner: Membership, clock: MovableClock, basis: RentBasis
) -> None:
    """
    GIVEN "Our Flat", with only Rabbi in Room B (৳7,775), shares rent by room
          or equally; the landlord's ৳20,000 becomes ৳21,000 from
          December
    WHEN  Rooms is listed on 21 Nov and on 1 Dec
    THEN  November's gap or share uses ৳20,000, and December's ৳21,000
    """
    service.save_rules(session, owner, our_rules(rent_basis=basis), clock())
    put_in_room(session, service.add_room(session, owner, room_b(), clock()), owner)
    set_rent(session, owner, "20000", clock)
    service.change_home_rent(
        session, owner, rent_change("21000", date(2026, 12, 1)), clock()
    )

    november = service.list_rooms(session, owner.home_id, clock())
    clock.advance(timedelta(days=10))
    december = service.list_rooms(session, owner.home_id, clock())

    rents = [november.landlord_rent, december.landlord_rent]
    assert rents == [Decimal("20000.00"), Decimal("21000.00")]
    if basis == RentBasis.EQUAL:
        assert [november.share, december.share] == rents
    else:
        assert [november.rent_gap, december.rent_gap] == [
            Decimal("-12225.00"),
            Decimal("-13225.00"),
        ]


def test_changing_the_same_coming_month_again_replaces_it(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the landlord's ৳20,000 becomes ৳21,000 from January 2027
    WHEN  the owner changes it again from January, to ৳20,500: "Agreed less"
    THEN  January has one rent, ৳20,500, and the history has the old change
    """
    january = date(2027, 1, 1)
    set_rent(session, owner, "20000", clock)
    service.change_home_rent(session, owner, rent_change("21000", january), clock())

    service.change_home_rent(
        session, owner, rent_change("20500", january, "Agreed less"), clock()
    )

    assert rents_of(session, owner)[1:] == [
        (january, Decimal("20500.00"), "Agreed less")
    ]
    assert home_history(session, owner)[-1] == (
        {"rent": "21000.00", "from": "2027-01-01", "reason": "Yearly"},
        {"rent": "20500.00", "from": "2027-01-01", "reason": "Agreed less"},
    )


def test_monthly_rent_corrects_the_current_rent_not_the_coming_one(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the landlord's ৳20,000 becomes ৳21,000 from January 2027
    WHEN  the owner corrects the monthly rent to ৳20,200 in November
    THEN  November's rent is ৳20,200 and January's is still ৳21,000
    """
    set_rent(session, owner, "20000", clock)
    service.change_home_rent(
        session, owner, rent_change("21000", date(2027, 1, 1)), clock()
    )

    set_rent(session, owner, "20200", clock)

    assert rents_of(session, owner) == [
        (date(2026, 11, 1), Decimal("20200.00"), None),
        (date(2027, 1, 1), Decimal("21000.00"), "Yearly"),
    ]


def test_a_home_starting_next_month_shows_its_first_rent(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" starts in December 2026 and it is 21 Nov
    WHEN  the owner sets the landlord's rent
    THEN  Home & landlord shows it already, and Rooms compares with it
    """
    session.get_one(Home, owner.home_id).first_month = date(2026, 12, 1)

    set_rent(session, owner, "20000", clock)

    shown = service.get_home_details(session, owner.home_id, clock())
    assert (shown.rent, shown.rent_gap) == (Decimal("20000.00"), Decimal("-20000.00"))


def test_rent_history_is_newest_first_with_each_difference(
    session: Session, owner: Membership
) -> None:
    """
    GIVEN the landlord's rent was ৳20,000 from January 2026, ৳19,500 from June
          ("Lift broken"), and becomes ৳21,000 from January 2027 ("Yearly")
    WHEN  the rent history is read on 21 Nov 2026
    THEN  it lists them newest first: +৳1,500 still to come, -৳500, and the
          first with no difference or reason
    """
    for starts_on, amount, reason in (
        (date(2026, 1, 1), "20000", None),
        (date(2026, 6, 1), "19500", "Lift broken"),
        (date(2027, 1, 1), "21000", "Yearly"),
    ):
        session.add(
            HomeRent(
                home_id=owner.home_id,
                starts_on=starts_on,
                amount=Decimal(amount),
                reason=reason,
            )
        )
    session.flush()

    listed = service.rent_history(session, owner.home_id, date(2026, 11, 21))

    assert [
        (each.starts_on.isoformat(), each.difference, each.reason, each.coming)
        for each in listed
    ] == [
        ("2027-01-01", Decimal("1500.00"), "Yearly", True),
        ("2026-06-01", Decimal("-500.00"), "Lift broken", False),
        ("2026-01-01", None, None, False),
    ]


def test_removing_a_coming_rent_change_keeps_it_in_history(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN the landlord's ৳20,000 becomes ৳21,000 from January 2027
    WHEN  the owner removes that change on 21 Nov 2026
    THEN  only ৳20,000 is left, and the history keeps what was removed
    """
    january = date(2027, 1, 1)
    set_rent(session, owner, "20000", clock)
    service.change_home_rent(session, owner, rent_change("21000", january), clock())

    service.remove_rent_change(session, owner, january, clock())

    assert rents_of(session, owner) == [(date(2026, 11, 1), Decimal("20000.00"), None)]
    assert home_history(session, owner)[-1] == (
        {"rent": "21000.00", "from": "2027-01-01", "reason": "Yearly"},
        None,
    )


@pytest.mark.parametrize(
    ("month", "status"),
    [
        pytest.param(date(2026, 11, 1), 400, id="the current rent"),
        pytest.param(date(2026, 12, 1), 404, id="no change then"),
    ],
)
def test_only_a_coming_rent_change_can_be_removed(
    session: Session, owner: Membership, clock: MovableClock, month: date, status: int
) -> None:
    """
    GIVEN the landlord's ৳20,000 since November 2026 becomes ৳21,000 from
          January 2027
    WHEN  the owner removes November's rent, or a change from December
    THEN  it is refused, 400 and 404, and both rents stay
    """
    set_rent(session, owner, "20000", clock)
    service.change_home_rent(
        session, owner, rent_change("21000", date(2027, 1, 1)), clock()
    )

    with pytest.raises(HTTPException) as refused:
        service.remove_rent_change(session, owner, month, clock())

    assert refused.value.status_code == status
    assert len(rents_of(session, owner)) == 2


def ways_of_sharing(
    session: Session, owner: Membership
) -> list[tuple[date, RentBasis]]:
    """The home's ways of sharing rent, oldest first, with their months."""
    rows = session.exec(
        select(HomeRentBasis)
        .where(HomeRentBasis.home_id == owner.home_id)
        .order_by(col(HomeRentBasis.starts_on))
    ).all()
    return [(row.starts_on, row.rent_basis) for row in rows]


def equal_from_december(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """Choose Everyone equally from next month (December 2026)."""
    rules = our_rules(
        rent_basis=RentBasis.EQUAL, rent_basis_from=RentBasisFrom.NEXT_MONTH
    )
    service.save_rules(session, owner, rules, clock())


def test_sharing_changed_from_this_month_applies_at_once_and_drops_a_waiting_change(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" shares by room, with Everyone equally waiting for December
    WHEN  the owner chooses By room from this month, and then Everyone
          equally, without saying when
    THEN  after the first nothing waits; after the second November itself is
          shared equally
    """
    november = date(2026, 11, 1)
    equal_from_december(session, owner, clock)

    by_room = our_rules(rent_basis_from=RentBasisFrom.THIS_MONTH)
    service.save_rules(session, owner, by_room, clock())
    after_first = ways_of_sharing(session, owner)
    service.save_rules(session, owner, our_rules(rent_basis=RentBasis.EQUAL), clock())

    assert after_first == [(november, RentBasis.BY_ROOM)]
    assert ways_of_sharing(session, owner) == [(november, RentBasis.EQUAL)]


def test_saving_other_rules_keeps_a_waiting_change(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" shares by room, with Everyone equally waiting for December
    WHEN  the owner changes only the deposit, twice that day and once on 5 Dec
    THEN  rent is still shared by room in November and equally from December
    """
    equal_from_december(session, owner, clock)
    before = ways_of_sharing(session, owner)

    for months, wait in ((1, 0), (3, 0), (0, 14)):
        clock.advance(timedelta(days=wait))
        rules = our_rules(rent_basis=RentBasis.EQUAL, deposit_months=months)
        service.save_rules(session, owner, rules, clock())

    assert ways_of_sharing(session, owner) == before
    assert before == [(date(2026, 12, 1), RentBasis.EQUAL)]


def test_a_member_reactivated_gets_a_room_from_this_month(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf, in Room A, was deactivated today, 21 Nov 2026, and reactivated
          from tomorrow
    WHEN  the owner puts him in Room B from this month
    THEN  he lives in Room B from 1 Nov, and in no other room in November
    """
    maruf, room = maruf_in_room_a(session, owner, clock)
    accounts_service.deactivate(
        session, owner, maruf.id, DeactivateIn(on=date(2026, 11, 21)), clock()
    )
    accounts_service.reactivate(
        session, owner, maruf.id, ReactivateIn(on=date(2026, 11, 22)), clock()
    )

    move(session, owner, maruf, room, month(11), clock)

    assert room_stays(session, maruf) == [
        ("Room A", month(11), month(11)),
        ("Room B", month(11), None),
    ]


def test_an_owner_not_living_there_cant_be_put_in_a_room(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN an owner who only runs "Our Flat": he has no stay in it
    WHEN  he puts himself in Room B
    THEN  it is refused with 400 "They don't live in this home."
    """
    room = service.add_room(session, owner, room_b(), clock())
    for stay in session.exec(select(MembershipPeriod)):
        session.delete(stay)
    session.flush()

    with pytest.raises(HTTPException) as refused:
        move(session, owner, owner, room, month(11), clock)

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "They don't live in this home.",
    )
