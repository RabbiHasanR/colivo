import uuid
from datetime import date
from decimal import Decimal

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from tests.conftest import ALEMBIC_INI

# The revision just before meal entries (02f87232b295), named so later
# revisions don't move it.
BEFORE_MEALS = "b3e8d15f40c7"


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
                    "SELECT kind, is_on FROM meal_session WHERE home_id = :id "
                    "ORDER BY array_position("
                    "ARRAY['breakfast', 'lunch', 'dinner'], kind)"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in sessions] == [
                ("breakfast", False),
                ("lunch", True),
                ("dinner", True),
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
                    "SELECT s.kind, w.starts_on, w.weight FROM meal_session_weight w "
                    "JOIN meal_session s ON s.id = w.meal_session_id "
                    "WHERE w.home_id = :id ORDER BY s.kind"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in weights] == [
                ("breakfast", date(2026, 10, 1), Decimal("0.5")),
                ("dinner", date(2026, 10, 1), Decimal("1.0")),
                ("lunch", date(2026, 10, 1), Decimal("1.0")),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()
