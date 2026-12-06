import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from tests.conftest import ALEMBIC_INI

# The revision just before bill categories (245a408a5cf7), named so later
# revisions don't move it.
BEFORE_BILLS = "c596cd206ce3"


def test_migration_gives_existing_homes_the_two_starting_bills(engine: Engine) -> None:
    """
    GIVEN a home made before bills existed (the database before that revision)
    WHEN  the bill categories revision is applied
    THEN  that home has Household and Landlord rent, marked as starting bills
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_BILLS)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )

            command.upgrade(config, "head")

            bills = connection.execute(
                text(
                    "SELECT name, bill_class, starting FROM bill_category "
                    "WHERE home_id = :id ORDER BY name"
                ),
                {"id": home_id},
            ).all()
            assert [tuple(row) for row in bills] == [
                ("Household", "other", "household"),
                ("Landlord rent", "rent", "landlord_rent"),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()
