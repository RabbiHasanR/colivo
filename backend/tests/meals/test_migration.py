import uuid
from datetime import date, time
from decimal import Decimal

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from tests.conftest import ALEMBIC_INI

# The revision just before meal entries (02f87232b295), named so later
# revisions don't move it.
BEFORE_MEALS = "b3e8d15f40c7"
# The revision just before closing times (f19362aee933).
BEFORE_CLOSING_TIMES = "7c4e1a9d2b60"
# The revision just before the home's own sessions (default meals).
BEFORE_OWN_SESSIONS = "5f9314dc74e7"


def test_migration_gives_existing_homes_their_three_meal_sessions(
    engine: Engine,
) -> None:
    """
    GIVEN a home made before meals existed (the database before that revision)
    WHEN  the meal entries revision is applied
    THEN  that home has Breakfast (off), Lunch (on) and Dinner (on)
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_MEALS)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )

            command.upgrade(config, "head")

            sessions = connection.execute(
                text(
                    "SELECT name, is_on FROM meal_session WHERE home_id = :id "
                    "ORDER BY sort_order"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in sessions] == [
                ("Breakfast", False),
                ("Lunch", True),
                ("Dinner", True),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()


def test_migration_gives_existing_homes_their_weights_from_their_first_month(
    engine: Engine,
) -> None:
    """
    GIVEN a home made before meals existed, its first month October 2026
    WHEN  the meal revisions are applied
    THEN  from 1 Oct breakfast counts as half a meal, lunch and dinner as 1
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_MEALS)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )

            command.upgrade(config, "head")

            weights = connection.execute(
                text(
                    "SELECT s.name, w.starts_on, w.weight FROM meal_session_weight w "
                    "JOIN meal_session s ON s.id = w.meal_session_id "
                    "WHERE w.home_id = :id ORDER BY s.sort_order"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in weights] == [
                ("Breakfast", date(2026, 10, 1), Decimal("0.5")),
                ("Lunch", date(2026, 10, 1), Decimal("1.0")),
                ("Dinner", date(2026, 10, 1), Decimal("1.0")),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()


def test_migration_gives_existing_homes_closing_times(engine: Engine) -> None:
    """
    GIVEN a home made before closing times, with Breakfast, Lunch and Dinner
    WHEN  the closing times revision is applied
    THEN  Breakfast closes at 7:00, Lunch at 12:00 and Dinner at 18:00
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_CLOSING_TIMES)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )
            for kind in ["breakfast", "lunch", "dinner"]:
                connection.execute(
                    text(
                        "INSERT INTO meal_session (id, home_id, kind, is_on) "
                        "VALUES (:id, :home_id, :kind, true)"
                    ),
                    {"id": uuid.uuid7(), "home_id": home_id, "kind": kind},
                )

            command.upgrade(config, "head")

            closing_times = connection.execute(
                text(
                    "SELECT closes_at, name FROM meal_session "
                    "WHERE home_id = :id ORDER BY closes_at"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in closing_times] == [
                (time(7), "Breakfast"),
                (time(12), "Lunch"),
                (time(18), "Dinner"),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()


def test_migration_names_and_orders_the_starting_sessions(engine: Engine) -> None:
    """
    GIVEN a home made before its own sessions, with Dinner, Breakfast and
          Lunch made in that order
    WHEN  the own sessions revision is applied
    THEN  they are named Breakfast, Lunch and Dinner, in that order of the
          day, and none is removed
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_OWN_SESSIONS)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )
            for kind in ["dinner", "breakfast", "lunch"]:
                connection.execute(
                    text(
                        "INSERT INTO meal_session (id, home_id, kind, is_on, "
                        "closes_at) VALUES (:id, :home_id, :kind, true, '12:00')"
                    ),
                    {"id": uuid.uuid7(), "home_id": home_id, "kind": kind},
                )

            command.upgrade(config, "head")

            sessions = connection.execute(
                text(
                    "SELECT name, sort_order, removed_at FROM meal_session "
                    "WHERE home_id = :id ORDER BY sort_order"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in sessions] == [
                ("Breakfast", 1, None),
                ("Lunch", 2, None),
                ("Dinner", 3, None),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()
