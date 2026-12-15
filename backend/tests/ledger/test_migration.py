import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from tests.conftest import ALEMBIC_INI

# The revision just before funds (7227775558b6), named so later revisions
# don't move it.
BEFORE_FUNDS = "26ae41022968"


def test_migration_gives_existing_homes_a_grocery_fund_and_a_home_fund(
    engine: Engine,
) -> None:
    """
    GIVEN a home made before funds existed (the database before that revision)
    WHEN  the funds revision is applied
    THEN  that home has one grocery fund and one home fund
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_FUNDS)
            home_id = uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0001', 'Old Home', '2026-10-01')"
                ),
                {"id": home_id},
            )

            command.upgrade(config, "head")

            kinds = connection.execute(
                text("SELECT kind FROM fund WHERE home_id = :id ORDER BY kind"),
                {"id": home_id},
            ).scalars()
            assert list(kinds) == ["grocery", "home"]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()
