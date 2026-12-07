"""own sessions

Revision ID: 2209e1080a39
Revises: 5f9314dc74e7
Create Date: 2026-12-07 21:34:40.648626

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2209e1080a39"
down_revision: str | Sequence[str] | None = "5f9314dc74e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Breakfast, Lunch and Dinner in the order of the day.
KINDS = "ARRAY['breakfast', 'lunch', 'dinner']"


def upgrade() -> None:
    """The home's own sessions: a name, an order and removing (Phase 3, group 11).

    Breakfast, Lunch and Dinner keep their names and their order of the day.
    """
    op.add_column("meal_session", sa.Column("name", sa.Text(), nullable=True))
    op.add_column(
        "meal_session", sa.Column("sort_order", sa.SmallInteger(), nullable=True)
    )
    op.add_column(
        "meal_session",
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE meal_session SET name = initcap(kind), "
        f"sort_order = array_position({KINDS}, kind)"
    )
    op.alter_column("meal_session", "name", nullable=False)
    op.alter_column("meal_session", "sort_order", nullable=False)
    op.drop_constraint(op.f("uq_meal_session_home_id"), "meal_session", type_="unique")
    op.drop_constraint(op.f("ck_meal_session_kind"), "meal_session", type_="check")
    op.drop_column("meal_session", "kind")
    op.create_check_constraint(
        op.f("ck_meal_session_name"),
        "meal_session",
        "char_length(btrim(name)) BETWEEN 1 AND 30",
    )
    op.create_check_constraint(
        op.f("ck_meal_session_sort_order"), "meal_session", "sort_order >= 1"
    )
    op.create_index(
        "uq_meal_session_active_name",
        "meal_session",
        ["home_id", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_where=sa.text("removed_at IS NULL"),
    )


def downgrade() -> None:
    """Back to Breakfast, Lunch and Dinner as fixed kinds.

    Refused while a home has a removed session or one with another name.
    """
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM meal_session WHERE removed_at IS NOT NULL "
        "OR lower(name) NOT IN ('breakfast', 'lunch', 'dinner')) THEN "
        "RAISE EXCEPTION 'A home has its own meal sessions: remove them "
        "before going back.'; "
        "END IF; END $$"
    )
    op.drop_index("uq_meal_session_active_name", table_name="meal_session")
    op.drop_constraint(
        op.f("ck_meal_session_sort_order"), "meal_session", type_="check"
    )
    op.drop_constraint(op.f("ck_meal_session_name"), "meal_session", type_="check")
    op.add_column("meal_session", sa.Column("kind", sa.Text(), nullable=True))
    op.execute("UPDATE meal_session SET kind = lower(name)")
    op.alter_column("meal_session", "kind", nullable=False)
    op.create_check_constraint(
        op.f("ck_meal_session_kind"),
        "meal_session",
        "kind IN ('breakfast', 'lunch', 'dinner')",
    )
    op.create_unique_constraint(
        op.f("uq_meal_session_home_id"), "meal_session", ["home_id", "kind"]
    )
    op.drop_column("meal_session", "removed_at")
    op.drop_column("meal_session", "sort_order")
    op.drop_column("meal_session", "name")
