import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from tests.conftest import ALEMBIC_INI

# The revision just before rent basis (b907ef5b7866), named so later
# revisions don't move it.
BEFORE_RENT_BASIS = "e2cfcde7282e"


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

            command.upgrade(config, "head")

            basis = connection.execute(
                text("SELECT rent_basis FROM home_rules_version WHERE home_id = :id"),
                {"id": home_id},
            ).scalar_one()
            assert basis == "by_room"
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()
