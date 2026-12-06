import uuid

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
