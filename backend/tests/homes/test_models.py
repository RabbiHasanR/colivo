from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.modules.accounts.models import Membership, Person
from app.modules.bills.models import BillCategory, BillClass
from app.modules.files.models import AttachmentPurpose
from app.modules.homes.models import (
    ExpenseShare,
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
    RoomPhoto,
    RoomRent,
)
from tests.conftest import a_file


def test_two_homes_cannot_share_a_code(session: Session) -> None:
    """
    GIVEN a home with the Home ID OF-4827
    WHEN  another home is saved with the same ID, past the service's check
    THEN  the database refuses it
    """
    session.add(Home(code="OF-4827", name="Our Flat", first_month=date(2026, 11, 1)))
    session.flush()

    session.add(Home(code="OF-4827", name="Old Fort", first_month=date(2026, 11, 1)))

    with pytest.raises(IntegrityError):
        session.flush()


def our_flat(session: Session) -> Home:
    """Save "Our Flat" (first month November 2026)."""
    home = Home(code="OF-4827", name="Our Flat", first_month=date(2026, 11, 1))
    session.add(home)
    session.flush()
    return home


def test_database_refuses_two_active_rooms_with_one_name(session: Session) -> None:
    """
    GIVEN "Our Flat" has Room B
    WHEN  another room called "ROOM B" is saved, past the service's check
    THEN  the database refuses it
    """
    home = our_flat(session)
    session.add(Room(home_id=home.id, name="Room B", beds=2))
    session.flush()

    session.add(Room(home_id=home.id, name="ROOM B", beds=2))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    ("beds", "amount", "starts_on"),
    [
        pytest.param(0, Decimal("7775.00"), date(2026, 11, 1), id="no beds"),
        pytest.param(2, Decimal("-1.00"), date(2026, 11, 1), id="negative rent"),
        pytest.param(2, Decimal("7775.00"), date(2026, 11, 2), id="not on the 1st"),
    ],
)
def test_database_checks_room_beds_and_rent(
    session: Session, beds: int, amount: Decimal, starts_on: date
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  a room with no beds, a negative rent, or a rent starting on another
          day than the 1st is saved, past the API's checks
    THEN  the database refuses it
    """
    home = our_flat(session)
    room = Room(home_id=home.id, name="Room B", beds=beds)
    session.add(room)

    with pytest.raises(IntegrityError):
        session.flush()
        session.add(
            RoomRent(
                home_id=home.id, room_id=room.id, starts_on=starts_on, amount=amount
            )
        )
        session.flush()


def test_database_refuses_two_open_room_stays_for_one_member(session: Session) -> None:
    """
    GIVEN Maruf lives in Room A, with no end date
    WHEN  a second open stay, in Room B, is saved past the service
    THEN  the database refuses it
    """
    home = our_flat(session)
    person = Person(phone="+8801812345678")
    session.add(person)
    session.flush()
    maruf = Membership(home_id=home.id, person_id=person.id, name="Maruf")
    rooms = [Room(home_id=home.id, name=name, beds=2) for name in ("Room A", "Room B")]
    session.add_all([maruf, *rooms])
    session.flush()
    for room in rooms:
        session.add(
            RoomAssignment(
                home_id=home.id,
                room_id=room.id,
                membership_id=maruf.id,
                starts_on=date(2026, 11, 1),
            )
        )

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "starts",
    [
        pytest.param([date(2026, 11, 1), date(2026, 12, 1)], id="two open at once"),
        pytest.param([date(2026, 11, 2)], id="not from a month's 1st"),
    ],
)
def test_database_checks_who_shares_a_bill(
    session: Session, owner: Membership, starts: list[date]
) -> None:
    """
    GIVEN Rabbi, a member of "Our Flat", and its Landlord rent
    WHEN  two open shares of it, or one from 2 Nov, are saved past the service
    THEN  the database refuses them
    """
    rent = BillCategory(
        home_id=owner.home_id, name="Landlord rent", bill_class=BillClass.RENT
    )
    session.add(rent)
    session.flush()
    for starts_on in starts:
        session.add(
            ExpenseShare(
                home_id=owner.home_id,
                membership_id=owner.id,
                bill_category_id=rent.id,
                starts_on=starts_on,
            )
        )

    with pytest.raises(IntegrityError):
        session.flush()


def rules(home: Home, **changes: object) -> HomeRulesVersion:
    """A rules version of ``home`` from 21 Nov 2026, with changes."""
    fields: dict[str, object] = {
        "home_id": home.id,
        "starts_on": date(2026, 11, 21),
        "deposit_months": 2,
        "notice_months": 2,
        "rent_split": RentSplit.EQUAL,
        "rent_gap_policy": RentGapPolicy.SPLIT_EQUALLY,
    }
    return HomeRulesVersion.model_validate(fields | changes)


def test_database_refuses_two_rules_versions_from_one_date(session: Session) -> None:
    """
    GIVEN "Our Flat" has rules from 21 Nov 2026
    WHEN  other rules from the same day are saved, past the service
    THEN  the database refuses them
    """
    home = our_flat(session)
    session.add(rules(home))
    session.flush()

    session.add(rules(home, deposit_months=1))

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"deposit_months": 13}, id="deposit over 12"),
        pytest.param({"deposit_months": -1}, id="negative deposit"),
        pytest.param({"notice_months": 13}, id="notice over 12"),
        pytest.param({"notice_months": -1}, id="negative notice"),
    ],
)
def test_database_checks_deposit_and_notice_months(
    session: Session, changes: dict[str, object]
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  rules with more than 12 or fewer than 0 months are saved, past the API
    THEN  the database refuses them
    """
    session.add(rules(our_flat(session), **changes))

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_takes_a_home_photo_once(session: Session, owner: Membership) -> None:
    """
    GIVEN a photo of "Our Flat" added to its photos
    WHEN  the same file is added again, past the service
    THEN  the database refuses it: a file belongs to one record
    """
    photo = a_file(session, owner, purpose=AttachmentPurpose.HOME_PHOTO)
    for _ in range(2):
        session.add(HomePhoto(home_id=owner.home_id, attachment_id=photo.id))

    with pytest.raises(IntegrityError):
        session.flush()


def test_database_takes_a_room_photo_once(session: Session, owner: Membership) -> None:
    """
    GIVEN a photo added to Room B's photos
    WHEN  the same file is added to it again, past the service
    THEN  the database refuses it: a file belongs to one record
    """
    room = Room(home_id=owner.home_id, name="Room B")
    session.add(room)
    session.flush()
    photo = a_file(session, owner, purpose=AttachmentPurpose.ROOM_PHOTO)
    for _ in range(2):
        session.add(
            RoomPhoto(home_id=owner.home_id, room_id=room.id, attachment_id=photo.id)
        )

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize("reason", ["  ", "x" * 201], ids=["blank", "over 200"])
def test_database_checks_why_the_landlords_rent_changed(
    session: Session, reason: str
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  a rent with a blank reason, or a very long one, is saved, past the API
    THEN  the database refuses it
    """
    session.add(
        HomeRent(
            home_id=our_flat(session).id,
            starts_on=date(2026, 12, 1),
            amount=Decimal("16645"),
            reason=reason,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "months",
    [
        pytest.param([date(2026, 12, 1), date(2026, 12, 1)], id="two from one month"),
        pytest.param([date(2026, 12, 2)], id="not from a 1st"),
    ],
)
def test_database_takes_one_way_of_sharing_rent_per_month(
    session: Session, months: list[date]
) -> None:
    """
    GIVEN "Our Flat"
    WHEN  two ways of sharing rent start in one month, or one on a day that
          isn't a 1st, past the service
    THEN  the database refuses them
    """
    home = our_flat(session)
    for month in months:
        session.add(
            HomeRentBasis(home_id=home.id, starts_on=month, rent_basis=RentBasis.EQUAL)
        )

    with pytest.raises(IntegrityError):
        session.flush()
