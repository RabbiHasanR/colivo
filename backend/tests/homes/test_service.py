from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, Person, Role
from app.modules.history.models import ChangeAction, ChangeLog
from app.modules.homes import service
from app.modules.homes.models import Home, Room, RoomAssignment, RoomRent
from app.modules.homes.schemas import RoomIn, RoomPatch, SetupStep
from tests.conftest import MovableClock, new_member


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
        area=None,
        first_month=date(2026, 11, 1),
        draw_digits=lambda: next(draws),
    )

    assert home.code == "OF-2222"


def test_new_home_checklist_has_only_home_created_done(session: Session) -> None:
    """
    GIVEN "Our Flat", just created
    WHEN  its setup checklist is read
    THEN  it lists, in order, home created (done), then members, rooms and rent,
          home rules and bills (not done)
    """
    home = service.create_home(
        session, name="Our Flat", area=None, first_month=date(2026, 11, 1)
    )

    setup = service.get_setup(session, home.id)

    assert setup.steps == [
        SetupStep(key="home_created", done=True),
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
        session, name="Our Flat", area=None, first_month=date(2026, 11, 1)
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

    [listed] = service.list_rooms(session, owner.home_id).rooms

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

    rooms = service.list_rooms(session, owner.home_id)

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

    assert [room.id for room in service.list_rooms(session, owner.home_id).rooms] == [
        new.id
    ]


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

    assert service.list_rooms(session, owner.home_id).rooms == []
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
