"""meal defaults

Revision ID: 5f9314dc74e7
Revises: 4698c40276c5
Create Date: 2026-12-07 18:47:53.588498

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5f9314dc74e7"
down_revision: str | Sequence[str] | None = "4698c40276c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', "
    "'meal_session', 'meal_entry', 'meal_session_day', 'meal_change_request'"
)
NEW_ENTITIES = f"{OLD_ENTITIES}, 'meal_default'"


def upgrade() -> None:
    """Default meals for the home and each member (Phase 3, group 10)."""
    op.create_table(
        "meal_default",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("home_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=True),
        sa.Column("meal_session_id", sa.Uuid(), nullable=False),
        sa.Column("own", sa.Numeric(precision=3, scale=1), nullable=False),
        sa.CheckConstraint(
            "own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)",
            name=op.f("ck_meal_default_own"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_meal_default_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["meal_session_id"],
            ["meal_session.id"],
            name=op.f("fk_meal_default_meal_session_id_meal_session"),
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_meal_default_membership_id_membership"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_meal_default")),
        # One home default (no member) and one per member for each session.
        sa.UniqueConstraint(
            "home_id",
            "membership_id",
            "meal_session_id",
            name=op.f("uq_meal_default_home_id"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    # Everyone uses the home's default until they turn it off.
    op.add_column(
        "membership",
        sa.Column(
            "uses_home_meal_default",
            sa.Boolean(),
            server_default="true",
            nullable=False,
        ),
    )
    # The history can now name a default.
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({NEW_ENTITIES})"
    )


def downgrade() -> None:
    """Drop default meals and the opt-out; their history goes too."""
    op.execute(f"DELETE FROM change_log WHERE entity NOT IN ({OLD_ENTITIES})")
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({OLD_ENTITIES})"
    )
    op.drop_column("membership", "uses_home_meal_default")
    op.drop_table("meal_default")
