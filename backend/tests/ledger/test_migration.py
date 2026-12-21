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


# The revision just before a member confirms money put in for them.
BEFORE_MEMBER_CONFIRMS = "9c4f2e7a1b35"


def test_migration_leaves_money_already_waiting_to_its_holder(engine: Engine) -> None:
    """
    GIVEN before members confirmed money put in for them: Hijam recorded
          Maruf's ৳1,000 that Rabbi got, waiting; Maruf recorded his own
          ৳200 that Rabbi got, waiting; and Rabbi gave Maruf ৳500, confirmed
    WHEN  the member confirms revision is applied
    THEN  the ৳1,000 counts as confirmed by Maruf when it was recorded, so
          it waits only for Rabbi; his own ৳200 and the give are unchanged
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = Config(str(ALEMBIC_INI))
            config.attributes["connection"] = connection
            command.downgrade(config, BEFORE_MEMBER_CONFIRMS)
            home, fund = uuid.uuid7(), uuid.uuid7()
            connection.execute(
                text(
                    "INSERT INTO home (id, code, name, first_month) "
                    "VALUES (:id, 'OL-0002', 'Old Home', '2026-10-01')"
                ),
                {"id": home},
            )
            connection.execute(
                text(
                    "INSERT INTO fund (id, home_id, kind) VALUES (:id, :h, 'grocery')"
                ),
                {"id": fund, "h": home},
            )
            people = {name: uuid.uuid7() for name in ("rabbi", "hijam", "maruf")}
            for number, (name, member) in enumerate(people.items()):
                person = uuid.uuid7()
                connection.execute(
                    text("INSERT INTO person (id, phone) VALUES (:id, :phone)"),
                    {"id": person, "phone": f"+88017110009{number:02}"},
                )
                connection.execute(
                    text(
                        "INSERT INTO membership "
                        "(id, home_id, person_id, name, role, status) "
                        "VALUES (:id, :h, :person, :name, 'member', 'active')"
                    ),
                    {"id": member, "h": home, "person": person, "name": name},
                )

            def add(kind: str, member: str, by: str, amount: int, status: str) -> None:
                receipt = uuid.uuid7() if kind == "fund_in" else None
                if receipt:
                    connection.execute(
                        text(
                            "INSERT INTO attachment (id, home_id, purpose, "
                            "content_type, size_bytes, filename, created_by) VALUES "
                            "(:id, :h, 'receipt', 'image/png', 9, 'r.png', :by)"
                        ),
                        {"id": receipt, "h": home, "by": people[by]},
                    )
                connection.execute(
                    text(
                        "INSERT INTO entry (id, home_id, kind, occurred_on, amount, "
                        "pocket_part, shared_from, fund_id, member_id, holder_id, "
                        "receipt_id, status, created_by, created_at) VALUES "
                        "(:id, :h, :kind, '2026-10-05', :amount, :pocket, :source, "
                        ":fund, :member, :holder, :receipt, :status, :by, "
                        "'2026-10-05 10:00+00')"
                    ),
                    {
                        "id": uuid.uuid7(),
                        "h": home,
                        "kind": kind,
                        "amount": amount,
                        "pocket": amount if kind == "fund_in" else 0,
                        "source": None if kind == "fund_in" else "held",
                        "fund": fund,
                        "member": people[member],
                        "holder": people["rabbi"],
                        "receipt": receipt,
                        "status": status,
                        "by": people[by],
                    },
                )

            add("fund_in", member="maruf", by="hijam", amount=1000, status="waiting")
            add("fund_in", member="maruf", by="maruf", amount=200, status="waiting")
            add("give", member="maruf", by="rabbi", amount=500, status="confirmed")

            command.upgrade(config, "head")

            rows = connection.execute(
                text(
                    "SELECT amount::int, status, member_confirmed_at = created_at "
                    "FROM entry WHERE home_id = :h ORDER BY amount DESC"
                ),
                {"h": home},
            ).all()
            assert [tuple(row) for row in rows] == [
                (1000, "waiting", True),
                (500, "confirmed", None),
                (200, "waiting", None),
            ]
        finally:
            # Leaves the test database as it was: schema and rows.
            transaction.rollback()
