from datetime import date

import pytest
from sqlmodel import Session, select
from starlette.exceptions import HTTPException

from app.modules.accounts import service, stays
from app.modules.accounts.models import Membership, MembershipPeriod, Role
from app.modules.accounts.schemas import DeactivateIn, StayChangeIn, StayMealsIn
from app.modules.bills.models import BillCategory, BillClass
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.homes.models import ExpenseShare, Room, RoomAssignment
from tests.conftest import MovableClock, new_member


def stays_of(session: Session, member: Membership) -> list[MembershipPeriod]:
    """A member's stays, earliest first."""
    return list(
        session.exec(
            select(MembershipPeriod)
            .where(MembershipPeriod.membership_id == member.id)
            .order_by(MembershipPeriod.starts_on)  # type: ignore[arg-type]
        )
    )


def left_and_came_back(
    session: Session, member: Membership, left_on: date, back_on: date
) -> None:
    """End the member's stay on ``left_on`` and open a new one from ``back_on``."""
    [stay] = stays_of(session, member)
    stay.ends_on = left_on
    session.add(
        MembershipPeriod(
            home_id=member.home_id, membership_id=member.id, starts_on=back_on
        )
    )
    session.flush()


def test_stays_are_listed_latest_first(session: Session, owner: Membership) -> None:
    """
    GIVEN "Our Flat": Maruf lived there from 1 Nov, left on 12 Nov and came
          back on 13 Nov; the owner doesn't live there (no stay)
    WHEN  the owner lists Maruf's stays, and their own
    THEN  Maruf's open stay comes first, then the one that ended; the owner
          has none
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    left_and_came_back(session, maruf, date(2026, 11, 12), date(2026, 11, 13))
    for stay in stays_of(session, owner):
        session.delete(stay)
    session.flush()

    listed = stays.list_stays(session, owner, maruf.id)
    none = stays.list_stays(session, owner, owner.id)

    assert [(each.starts_on, each.ends_on) for each in listed.stays] == [
        (date(2026, 11, 13), None),
        (date(2026, 11, 1), date(2026, 11, 12)),
    ]
    assert none.stays == []


def test_owner_changes_a_stays_dates_and_history_keeps_both(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in "Our Flat" from 1 Nov 2026, left on 12 Nov and came
          back on 13 Nov
    WHEN  the owner changes his first stay to run from 3 Nov to 10 Nov
    THEN  the answer and the stay have the new dates, and one history row
          keeps the old and the new
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    left_and_came_back(session, maruf, date(2026, 11, 12), date(2026, 11, 13))
    first = stays_of(session, maruf)[0]
    change = StayChangeIn(starts_on=date(2026, 11, 3), ends_on=date(2026, 11, 10))

    answer = stays.change_stay(session, owner, maruf.id, first.id, change, clock())

    assert [(each.starts_on, each.ends_on) for each in answer.stays] == [
        (date(2026, 11, 13), None),
        (date(2026, 11, 3), date(2026, 11, 10)),
    ]
    [row] = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEMBERSHIP_PERIOD,
            ChangeLog.entity_id == first.id,
        )
    ).all()
    assert (row.action, row.changed_by) == (ChangeAction.UPDATE, owner.id)
    assert row.old_values == {"starts_on": "2026-11-01", "ends_on": "2026-11-12"}
    assert row.new_values == {"starts_on": "2026-11-03", "ends_on": "2026-11-10"}


@pytest.mark.parametrize(
    ("which", "change", "message"),
    [
        pytest.param(
            0,
            StayChangeIn(ends_on=date(2026, 10, 31)),
            "The day they left can't be before the start.",
            id="left before the start",
        ),
        pytest.param(
            0,
            StayChangeIn(starts_on=date(2026, 11, 13)),
            "The day they left can't be before the start.",
            id="start after the day they left",
        ),
        pytest.param(
            0,
            StayChangeIn(ends_on=date(2026, 11, 22)),
            "The day they left is today or earlier.",
            id="left after today",
        ),
        pytest.param(
            1,
            StayChangeIn(ends_on=date(2026, 11, 20)),
            "This stay hasn't ended. Deactivate them to end it.",
            id="an end for the open stay",
        ),
        pytest.param(
            1,
            StayChangeIn(starts_on=date(2026, 11, 10)),
            "This overlaps their stay from 1 Nov 2026. If they never left, use"
            " Undo leaving.",
            id="overlaps the other stay",
        ),
    ],
)
def test_a_stay_change_that_doesnt_fit_is_refused(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    which: int,
    change: StayChangeIn,
    message: str,
) -> None:
    """
    GIVEN on 21 Nov 2026, Maruf lived in "Our Flat" from 1 Nov, left on
          12 Nov and came back on 13 Nov
    WHEN  the owner changes one of his stays so that it doesn't fit
    THEN  it is refused with 400 and why, and both stays are unchanged
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    left_and_came_back(session, maruf, date(2026, 11, 12), date(2026, 11, 13))
    stay = stays_of(session, maruf)[which]

    with pytest.raises(HTTPException) as error:
        stays.change_stay(session, owner, maruf.id, stay.id, change, clock())

    assert (error.value.status_code, error.value.detail) == (400, message)
    session.expire_all()
    assert [(each.starts_on, each.ends_on) for each in stays_of(session, maruf)] == [
        (date(2026, 11, 1), date(2026, 11, 12)),
        (date(2026, 11, 13), None),
    ]


def test_a_stay_may_end_on_the_day_the_next_starts(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in "Our Flat" from 1 Nov 2026, left on 12 Nov and came
          back on 13 Nov
    WHEN  the owner moves his second stay to start on 12 Nov
    THEN  it is saved: the stays touch, with no day between them
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    left_and_came_back(session, maruf, date(2026, 11, 12), date(2026, 11, 13))
    second = stays_of(session, maruf)[1]
    change = StayChangeIn(starts_on=date(2026, 11, 12))

    answer = stays.change_stay(session, owner, maruf.id, second.id, change, clock())

    assert answer.stays[0].starts_on == date(2026, 11, 12)


# Who may change whose stays (B9): editor, whose, allowed.
WHO_MAY = [
    pytest.param("owner", "owner", True, id="owner, their own"),
    pytest.param("owner", "hijam", True, id="owner, a manager's"),
    pytest.param("owner", "maruf", True, id="owner, a member's"),
    pytest.param("hijam", "maruf", True, id="manager, a member's"),
    pytest.param("hijam", "nabil", False, id="manager, another manager's"),
    pytest.param("hijam", "hijam", False, id="manager, their own"),
    pytest.param("hijam", "owner", False, id="manager, the owner's"),
]


def household(session: Session, owner: Membership) -> dict[str, Membership]:
    """Our Flat from 1 Nov 2026: the owner, managers Hijam and Nabil, Maruf."""
    return {
        "owner": owner,
        "hijam": new_member(
            session, owner.home_id, "Hijam", "+8801912345678", Role.MANAGER
        ),
        "nabil": new_member(
            session, owner.home_id, "Nabil", "+8801612345678", Role.MANAGER
        ),
        "maruf": new_member(session, owner.home_id, "Maruf", "+8801812345678"),
    }


@pytest.mark.parametrize(("editor", "whose", "allowed"), WHO_MAY)
def test_who_may_change_a_stay(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    editor: str,
    whose: str,
    allowed: bool,
) -> None:
    """
    GIVEN "Our Flat": the owner, managers Hijam and Nabil, and Maruf, a
          member, each living there from 1 Nov 2026
    WHEN  one of them moves the start of someone's stay to 2 Nov
    THEN  the owner may for anyone, a manager only for a member; otherwise
          403 and the stay is unchanged
    """
    people = household(session, owner)
    [stay] = stays_of(session, people[whose])
    change = StayChangeIn(starts_on=date(2026, 11, 2))

    try:
        stays.change_stay(
            session, people[editor], people[whose].id, stay.id, change, clock()
        )
        status = 200
    except HTTPException as error:
        status = error.status_code

    session.expire_all()
    assert status == (200 if allowed else 403)
    assert stays_of(session, people[whose])[0].starts_on == (
        date(2026, 11, 2) if allowed else date(2026, 11, 1)
    )


@pytest.mark.parametrize(("editor", "whose", "allowed"), WHO_MAY)
def test_stays_say_whether_the_viewer_may_change_them(
    session: Session, owner: Membership, editor: str, whose: str, allowed: bool
) -> None:
    """
    GIVEN "Our Flat": the owner, managers Hijam and Nabil, and Maruf
    WHEN  one of them reads someone's stays
    THEN  ``editable`` says whether they may change them, as above
    """
    people = household(session, owner)

    listed = stays.list_stays(session, people[editor], people[whose].id)

    assert listed.editable is allowed


def test_moving_the_first_stays_start_moves_the_join_date(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has lived in "Our Flat" since 1 Nov 2026
    WHEN  the owner moves the start of his stay to 5 Nov
    THEN  the members list says he joined on 5 Nov
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    [stay] = stays_of(session, maruf)
    change = StayChangeIn(starts_on=date(2026, 11, 5))

    stays.change_stay(session, owner, maruf.id, stay.id, change, clock())

    listed = service.list_members(session, owner, clock())
    assert {each.name: each.joined_on for each in listed}["Maruf"] == date(2026, 11, 5)


def test_moving_a_leaving_moves_the_room_stay_and_shares_that_ended_with_it(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in Room B in October, in Room A from 1 Nov 2026, and
          shared the Landlord rent from 1 Nov; he was deactivated on 10 Nov,
          which ended his Room A stay and his share that day
    WHEN  the owner moves the day he left to 12 Nov
    THEN  his Room A stay and his share now end on 12 Nov; Room B's is as it
          was
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    room_a = Room(home_id=owner.home_id, name="Room A")
    room_b = Room(home_id=owner.home_id, name="Room B")
    rent = BillCategory(
        home_id=owner.home_id, name="Landlord rent", bill_class=BillClass.RENT
    )
    session.add_all([room_a, room_b, rent])
    session.flush()
    in_b = RoomAssignment(
        home_id=owner.home_id,
        room_id=room_b.id,
        membership_id=maruf.id,
        starts_on=date(2026, 10, 1),
        ends_on=date(2026, 11, 1),
    )
    in_a = RoomAssignment(
        home_id=owner.home_id,
        room_id=room_a.id,
        membership_id=maruf.id,
        starts_on=date(2026, 11, 1),
    )
    share = ExpenseShare(
        home_id=owner.home_id,
        membership_id=maruf.id,
        bill_category_id=rent.id,
        starts_on=date(2026, 11, 1),
    )
    session.add_all([in_b, in_a, share])
    session.flush()
    service.deactivate(
        session, owner, maruf.id, DeactivateIn(on=date(2026, 11, 10)), clock()
    )
    [stay] = stays_of(session, maruf)
    change = StayChangeIn(ends_on=date(2026, 11, 12))

    stays.change_stay(session, owner, maruf.id, stay.id, change, clock())

    session.expire_all()
    assert (in_a.ends_on, share.ends_on, in_b.ends_on) == (
        date(2026, 11, 12),
        date(2026, 11, 12),
        date(2026, 11, 1),
    )


# Group 4: undo a leaving.


def test_undoing_a_leaving_joins_it_with_the_next_stay(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in "Our Flat" from 1 Nov 2026, left on 12 Nov by
          mistake and came back on 13 Nov
    WHEN  the owner undoes the leaving of his first stay
    THEN  he has one open stay from 1 Nov; history keeps the joined-away
          stay as deleted and the first stay's old dates
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    left_and_came_back(session, maruf, date(2026, 11, 12), date(2026, 11, 13))
    first, later = stays_of(session, maruf)

    answer = stays.undo_leaving(
        session, owner, maruf.id, first.id, StayMealsIn(meals=[]), clock()
    )

    assert [(each.starts_on, each.ends_on) for each in answer.stays] == [
        (date(2026, 11, 1), None)
    ]
    assert [(each.id, each.ends_on) for each in stays_of(session, maruf)] == [
        (first.id, None)
    ]
    rows = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.MEMBERSHIP_PERIOD)
    ).all()
    assert {(row.entity_id, row.action) for row in rows} == {
        (first.id, ChangeAction.UPDATE),
        (later.id, ChangeAction.DELETE),
    }
    deleted = next(row for row in rows if row.action == ChangeAction.DELETE)
    assert deleted.old_values == {"starts_on": "2026-11-13", "ends_on": None}


def test_undoing_a_stay_that_hasnt_ended_is_refused(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf has lived in "Our Flat" since 1 Nov 2026
    WHEN  the owner undoes the leaving of his stay
    THEN  it is refused with 409 "This stay hasn't ended.", and the stay is
          unchanged
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    [stay] = stays_of(session, maruf)

    with pytest.raises(HTTPException) as refused:
        stays.undo_leaving(
            session, owner, maruf.id, stay.id, StayMealsIn(meals=[]), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "This stay hasn't ended.",
    )
    assert [(each.starts_on, each.ends_on) for each in stays_of(session, maruf)] == [
        (date(2026, 11, 1), None)
    ]


def test_undoing_the_last_leaving_reopens_the_stay_room_and_shares(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in Room B in October, in Room A from 1 Nov 2026, and
          shared the Landlord rent from 1 Nov; he was deactivated on 10 Nov
          by mistake, which ended his stay, his Room A stay and his share
    WHEN  the owner undoes the leaving of his stay
    THEN  he is active, with his stay, his Room A stay and his share open
          again; Room B's is as it was; history keeps his status change
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    room_a = Room(home_id=owner.home_id, name="Room A")
    room_b = Room(home_id=owner.home_id, name="Room B")
    rent = BillCategory(
        home_id=owner.home_id, name="Landlord rent", bill_class=BillClass.RENT
    )
    session.add_all([room_a, room_b, rent])
    session.flush()
    in_b = RoomAssignment(
        home_id=owner.home_id,
        room_id=room_b.id,
        membership_id=maruf.id,
        starts_on=date(2026, 10, 1),
        ends_on=date(2026, 11, 1),
    )
    in_a = RoomAssignment(
        home_id=owner.home_id,
        room_id=room_a.id,
        membership_id=maruf.id,
        starts_on=date(2026, 11, 1),
    )
    share = ExpenseShare(
        home_id=owner.home_id,
        membership_id=maruf.id,
        bill_category_id=rent.id,
        starts_on=date(2026, 11, 1),
    )
    session.add_all([in_b, in_a, share])
    session.flush()
    service.deactivate(
        session, owner, maruf.id, DeactivateIn(on=date(2026, 11, 10)), clock()
    )
    [stay] = stays_of(session, maruf)

    answer = stays.undo_leaving(
        session, owner, maruf.id, stay.id, StayMealsIn(meals=[]), clock()
    )

    session.expire_all()
    assert maruf.status == "active"
    assert [(each.starts_on, each.ends_on) for each in answer.stays] == [
        (date(2026, 11, 1), None)
    ]
    assert (in_a.ends_on, share.ends_on, in_b.ends_on) == (
        None,
        None,
        date(2026, 11, 1),
    )
    statuses = [
        (row.old_values, row.new_values)
        for row in session.exec(
            select(ChangeLog).where(
                ChangeLog.entity == ChangeEntity.MEMBERSHIP,
                ChangeLog.entity_id == maruf.id,
            )
        )
        if row.new_values and row.new_values.get("status") == "active"
    ]
    assert statuses == [({"status": "inactive"}, {"status": "active"})]


@pytest.mark.parametrize(
    ("meanwhile", "message"),
    [
        pytest.param("Sumi", "Room B is full now.", id="room full"),
        pytest.param("Maruf", "Someone in this home already has that name.", id="name"),
    ],
)
def test_undoing_the_last_leaving_is_refused_when_the_room_is_full_or_the_name_is_taken(
    session: Session,
    owner: Membership,
    clock: MovableClock,
    meanwhile: str,
    message: str,
) -> None:
    """
    GIVEN Maruf lived in Room B (1 bed) from 1 Nov 2026 and was deactivated
          on 10 Nov; since then someone else joined: Sumi, now in Room B, or
          another Maruf
    WHEN  the owner undoes Maruf's leaving
    THEN  it is refused with 409 and why; his stay and Room B stay are still
          ended and he is still inactive
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    room_b = Room(home_id=owner.home_id, name="Room B")
    session.add(room_b)
    session.flush()
    in_b = RoomAssignment(
        home_id=owner.home_id,
        room_id=room_b.id,
        membership_id=maruf.id,
        starts_on=date(2026, 11, 1),
    )
    session.add(in_b)
    session.flush()
    service.deactivate(
        session, owner, maruf.id, DeactivateIn(on=date(2026, 11, 10)), clock()
    )
    other = new_member(session, owner.home_id, meanwhile, "+8801912345678")
    if meanwhile == "Sumi":
        session.add(
            RoomAssignment(
                home_id=owner.home_id,
                room_id=room_b.id,
                membership_id=other.id,
                starts_on=date(2026, 11, 15),
            )
        )
        session.flush()
    [stay] = stays_of(session, maruf)

    with pytest.raises(HTTPException) as refused:
        stays.undo_leaving(
            session, owner, maruf.id, stay.id, StayMealsIn(meals=[]), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (409, message)
    assert (stay.ends_on, in_b.ends_on, maruf.status) == (
        date(2026, 11, 10),
        date(2026, 11, 10),
        "inactive",
    )


def test_a_manager_cant_undo_a_managers_leaving(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat": manager Nabil left on 12 Nov 2026 and came back on
          13 Nov; Hijam is a manager too
    WHEN  Hijam undoes Nabil's leaving
    THEN  it is refused with 403, and Nabil still has both stays
    """
    people = household(session, owner)
    nabil = people["nabil"]
    left_and_came_back(session, nabil, date(2026, 11, 12), date(2026, 11, 13))
    first = stays_of(session, nabil)[0]

    with pytest.raises(HTTPException) as refused:
        stays.undo_leaving(
            session, people["hijam"], nabil.id, first.id, StayMealsIn(meals=[]), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        403,
        "Only the owner can change a manager's or the owner's stays.",
    )
    assert [(each.starts_on, each.ends_on) for each in stays_of(session, nabil)] == [
        (date(2026, 11, 1), date(2026, 11, 12)),
        (date(2026, 11, 13), None),
    ]
