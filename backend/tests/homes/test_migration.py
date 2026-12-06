import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, text

from tests.conftest import ALEMBIC_INI

# The revision just before rent basis (b907ef5b7866), named so later
# revisions don't move it.
BEFORE_RENT_BASIS = "e2cfcde7282e"
RENT_BASIS = "b907ef5b7866"
# The revision that gives the way of sharing rent its own months.
RENT_CHANGES = "55f4a30f315e"
# The revision that gives a room several photos.
ROOM_PHOTOS = "6d1f0c7a92be"


def test_rules_saved_before_rent_basis_keep_by_room(engine: Engine) -> None:
    """
    GIVEN a home whose rules were saved before rent basis existed
    WHEN  the rent basis revision is applied
    THEN  those rules share rent by room, as before
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_RENT_BASIS)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )
            connection.execute(
                text(
                    "INSERT INTO home_rules_version (id, home_id, starts_on, "
                    "deposit_months, notice_months, rent_split, rent_gap_policy) "
                    "VALUES (:id, :home_id, '2026-10-01', 2, 2, 'equal', "
                    "'split_equally')"
                ),
                {"id": uuid.uuid7(), "home_id": home_id},
            )

            command.upgrade(config, RENT_BASIS)

            basis = connection.execute(
                text("SELECT rent_basis FROM home_rules_version WHERE home_id = :id"),
                {"id": home_id},
            ).scalar_one()
            assert basis == "by_room"
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()


@contextmanager
def database_at(engine: Engine, revision: str) -> Iterator[tuple[Connection, Config]]:
    """The test database as it was at ``revision``; put back afterwards."""
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, revision)
            yield connection, config
        finally:
            transaction.rollback()


def add_old_home(connection: Connection, code: str) -> uuid.UUID:
    """A home from before the revision."""
    home_id = uuid.uuid7()
    connection.execute(
        text(
            "INSERT INTO home (id, code, name, first_month) "
            "VALUES (:id, :code, 'Old Home', '2026-10-01')"
        ),
        {"id": home_id, "code": code},
    )
    return home_id


def test_rules_saved_before_keep_each_months_way_of_sharing(engine: Engine) -> None:
    """
    GIVEN a home that saved By room on 21 Oct 2026, Everyone equally on 5 Nov,
          By room on 9 Nov and Everyone equally on 1 Jan 2027
    WHEN  the rent changes revision is applied, and then undone
    THEN  October is by room, the last save of November counts from December,
          and January is shared equally; undoing gives each save the way its
          month used
    """
    saves = [
        (date(2026, 10, 21), "by_room"),
        (date(2026, 11, 5), "equal"),
        (date(2026, 11, 9), "by_room"),
        (date(2027, 1, 1), "equal"),
    ]
    with database_at(engine, RENT_BASIS) as (connection, config):
        home_id = add_old_home(connection, "OL-0001")
        for starts_on, basis in saves:
            connection.execute(
                text(
                    "INSERT INTO home_rules_version (id, home_id, starts_on, "
                    "deposit_months, notice_months, rent_basis, rent_split, "
                    "rent_gap_policy) VALUES (:id, :home_id, :starts_on, 2, 2, "
                    ":basis, 'equal', 'split_equally')"
                ),
                {
                    "id": uuid.uuid7(),
                    "home_id": home_id,
                    "starts_on": starts_on,
                    "basis": basis,
                },
            )

        command.upgrade(config, RENT_CHANGES)
        months = connection.execute(
            text(
                "SELECT starts_on, rent_basis FROM home_rent_basis "
                "WHERE home_id = :id ORDER BY starts_on"
            ),
            {"id": home_id},
        ).all()
        command.downgrade(config, RENT_BASIS)
        undone = connection.execute(
            text(
                "SELECT starts_on, rent_basis FROM home_rules_version "
                "WHERE home_id = :id ORDER BY starts_on"
            ),
            {"id": home_id},
        ).all()

    assert [tuple(row) for row in months] == [
        (date(2026, 10, 1), "by_room"),
        (date(2026, 12, 1), "by_room"),
        (date(2027, 1, 1), "equal"),
    ]
    # 5 Nov's way never applied to a month: 9 Nov's replaced it.
    assert [tuple(row) for row in undone] == [
        (date(2026, 10, 21), "by_room"),
        (date(2026, 11, 5), "by_room"),
        (date(2026, 11, 9), "by_room"),
        (date(2027, 1, 1), "equal"),
    ]


def test_an_old_area_becomes_the_address_of_a_home_with_none(engine: Engine) -> None:
    """
    GIVEN homes from before: one with only an area, one with an area and an
          address, and one with neither
    WHEN  the rent changes revision is applied
    THEN  the first's area is its address; the others' addresses are unchanged
    """
    homes = {
        "AR-0001": ("Banasree, Dhaka", None),
        "AR-0002": ("Mirpur", "House 12, Road 5, Mirpur"),
        "AR-0003": (None, None),
    }
    with database_at(engine, RENT_BASIS) as (connection, config):
        for code, (area, address) in homes.items():
            home_id = add_old_home(connection, code)
            connection.execute(
                text("UPDATE home SET area = :area, address = :address WHERE id = :id"),
                {"area": area, "address": address, "id": home_id},
            )

        command.upgrade(config, RENT_CHANGES)
        addresses = connection.execute(
            text("SELECT code, address FROM home WHERE code LIKE 'AR-%'")
        ).all()

    assert {code: address for code, address in addresses} == {
        "AR-0001": "Banasree, Dhaka",
        "AR-0002": "House 12, Road 5, Mirpur",
        "AR-0003": None,
    }


def test_a_rooms_photo_becomes_its_first_photo(engine: Engine) -> None:
    """
    GIVEN rooms from before: Room A with a photo, Room B with none, and Room C,
          removed, with a photo
    WHEN  the room photos revision is applied, and then undone
    THEN  Room A and Room C have their photo as one of several; undoing gives
          each room the photo it had
    """
    with database_at(engine, RENT_CHANGES) as (connection, config):
        home_id = add_old_home(connection, "PH-0001")
        ids = {"home": home_id, "person": uuid.uuid7(), "owner": uuid.uuid7()}
        connection.execute(
            text("INSERT INTO person (id, phone) VALUES (:person, '+8801500000009')"),
            ids,
        )
        connection.execute(
            text(
                "INSERT INTO membership (id, home_id, person_id, name, role, status) "
                "VALUES (:owner, :home, :person, 'Owner', 'owner', 'active')"
            ),
            ids,
        )
        photos = {"Room A": uuid.uuid7(), "Room B": None, "Room C": uuid.uuid7()}
        for name, photo in photos.items():
            if photo:
                connection.execute(
                    text(
                        "INSERT INTO attachment (id, home_id, purpose, status, "
                        "content_type, size_bytes, filename, created_by) VALUES "
                        "(:id, :home, 'room_photo', 'ready', 'image/png', 9, "
                        "'room.png', :owner)"
                    ),
                    ids | {"id": photo},
                )
            connection.execute(
                text(
                    "INSERT INTO room (id, home_id, name, photo_id, archived_at) "
                    "VALUES (:id, :home, :name, :photo, :archived)"
                ),
                {
                    "id": uuid.uuid7(),
                    "home": home_id,
                    "name": name,
                    "photo": photo,
                    "archived": datetime(2026, 11, 5, tzinfo=UTC)
                    if name == "Room C"
                    else None,
                },
            )

        command.upgrade(config, ROOM_PHOTOS)
        moved = connection.execute(
            text(
                "SELECT room.name, photo.attachment_id FROM room_photo photo "
                "JOIN room ON room.id = photo.room_id "
                "WHERE photo.home_id = :home AND photo.removed_at IS NULL "
                "ORDER BY room.name"
            ),
            ids,
        ).all()
        command.downgrade(config, RENT_CHANGES)
        undone = connection.execute(
            text("SELECT name, photo_id FROM room WHERE home_id = :home"), ids
        ).all()

    assert [tuple(row) for row in moved] == [
        ("Room A", photos["Room A"]),
        ("Room C", photos["Room C"]),
    ]
    assert {name: photo for name, photo in undone} == photos
