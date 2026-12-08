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
# The revision just before the starting default of 1 (the home's own sessions).
BEFORE_HOME_DEFAULT = "2209e1080a39"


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


def test_migration_gives_existing_homes_a_default_of_1(engine: Engine) -> None:
    """
    GIVEN a home made before the starting default, with a home default lunch
          of 2, no default for dinner, and a removed breakfast
    WHEN  the starting default revision is applied
    THEN  dinner gets a home default of 1, lunch keeps 2, and the removed
          breakfast gets none
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_HOME_DEFAULT)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )
            ids = {}
            for order, (name, removed) in enumerate(
                [("Breakfast", "now()"), ("Lunch", "NULL"), ("Dinner", "NULL")], 1
            ):
                ids[name] = uuid.uuid7()
                connection.execute(
                    text(
                        "INSERT INTO meal_session (id, home_id, name, sort_order, "
                        "is_on, closes_at, removed_at) VALUES (:id, :home_id, "
                        f":name, :order, true, '12:00', {removed})"
                    ),
                    {"id": ids[name], "home_id": home_id, "name": name, "order": order},
                )
            connection.execute(
                text(
                    "INSERT INTO meal_default (id, home_id, meal_session_id, own) "
                    "VALUES (:id, :home_id, :session_id, 2)"
                ),
                {"id": uuid.uuid7(), "home_id": home_id, "session_id": ids["Lunch"]},
            )

            command.upgrade(config, "head")

            defaults = connection.execute(
                text(
                    "SELECT s.name, d.membership_id, d.own FROM meal_default d "
                    "JOIN meal_session s ON s.id = d.meal_session_id "
                    "WHERE d.home_id = :id ORDER BY s.sort_order"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in defaults] == [
                ("Lunch", None, Decimal("2.0")),
                ("Dinner", None, Decimal("1.0")),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()
