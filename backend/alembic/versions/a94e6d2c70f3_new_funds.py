"""new funds

Revision ID: a94e6d2c70f3
Revises: e81b5c27d940
Create Date: 2026-12-30 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a94e6d2c70f3"
down_revision: str | Sequence[str] | None = "e81b5c27d940"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', "
    "'meal_session', 'meal_entry', 'meal_session_day', 'meal_change_request', "
    "'meal_default', 'absence', 'entry', 'fund_keeper', 'bill'"
)


def upgrade() -> None:
    """Funds the owner and managers name and close (Phase 5, group 21)."""
    op.add_column("fund", sa.Column("name", sa.Text(), nullable=True))
    op.add_column(
        "fund", sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_fund_name"),
        "fund",
        "name IS NULL OR char_length(btrim(name)) BETWEEN 1 AND 40",
    )
    op.create_check_constraint(
        op.f("ck_fund_named"), "fund", "(kind = 'custom') = (name IS NOT NULL)"
    )
    op.create_check_constraint(
        op.f("ck_fund_closed_at"), "fund", "closed_at IS NULL OR kind = 'custom'"
    )
    op.create_index(
        "uq_fund_open_name",
        "fund",
        ["home_id", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_where=sa.text("closed_at IS NULL AND name IS NOT NULL"),
    )
    replace_entities(f"{ENTITIES}, 'fund'")


def downgrade() -> None:
    """Back to two funds: new ones, their entries and history are deleted."""
    new_funds = "(SELECT id FROM fund WHERE kind = 'custom')"
    entries = (
        f"(SELECT id FROM entry WHERE fund_id IN {new_funds}"
        f" OR to_fund_id IN {new_funds})"
    )
    keepers = f"(SELECT id FROM fund_keeper WHERE fund_id IN {new_funds})"
    op.execute(
        "DELETE FROM change_log WHERE entity = 'fund'"
        f" OR (entity = 'entry' AND entity_id IN {entries})"
        f" OR (entity = 'fund_keeper' AND entity_id IN {keepers})"
    )
    op.execute(
        f"DELETE FROM entry WHERE fund_id IN {new_funds} OR to_fund_id IN {new_funds}"
    )
    op.execute(f"DELETE FROM fund_keeper WHERE fund_id IN {new_funds}")
    op.execute("DELETE FROM fund WHERE kind = 'custom'")
    replace_entities(ENTITIES)
    op.drop_index("uq_fund_open_name", table_name="fund")
    for name in ("closed_at", "named", "name"):
        op.drop_constraint(op.f(f"ck_fund_{name}"), "fund", type_="check")
    op.drop_column("fund", "closed_at")
    op.drop_column("fund", "name")


def replace_entities(entities: str) -> None:
    """Swap change_log's CHECK on what changed for one with ``entities``."""
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({entities})"
    )
