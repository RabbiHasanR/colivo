"""away days

Revision ID: ef55b0af52de
Revises: 4d733c08d8b1
Create Date: 2026-12-11 19:57:45.336372

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "ef55b0af52de"
down_revision: str | Sequence[str] | None = "4d733c08d8b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', "
    "'meal_session', 'meal_entry', 'meal_session_day', 'meal_change_request', "
    "'meal_default'"
)
NEW_ENTITIES = f"{OLD_ENTITIES}, 'absence'"


def upgrade() -> None:
    """A member's away days (Phase 3c, group 2)."""
    op.create_table(
        "absence",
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
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("first_day", sa.Date(), nullable=False),
        sa.Column("last_day", sa.Date(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="approved", nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('approved', 'cancelled')", name=op.f("ck_absence_status")
        ),
        sa.CheckConstraint("last_day >= first_day", name=op.f("ck_absence_days")),
        sa.CheckConstraint(
            "note IS NULL OR char_length(btrim(note)) BETWEEN 1 AND 200",
            name=op.f("ck_absence_note"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["membership.id"],
            name=op.f("fk_absence_created_by_membership"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_absence_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_absence_membership_id_membership"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_absence")),
    )
    # Home's "Away today" and the guard on defaults read approved ones.
    op.create_index(
        "ix_absence_home_id_last_day",
        "absence",
        ["home_id", "last_day"],
        unique=False,
        postgresql_where=sa.text("status = 'approved'"),
    )
    # The overlap check under the member's lock; a member's own list.
    op.create_index(
        "ix_absence_membership_id_first_day",
        "absence",
        ["membership_id", "first_day"],
        unique=False,
    )
    # The history can now name away days.
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({NEW_ENTITIES})"
    )


def downgrade() -> None:
    """Drop away days; their history goes too. Meals they wrote stay."""
    op.execute(f"DELETE FROM change_log WHERE entity NOT IN ({OLD_ENTITIES})")
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({OLD_ENTITIES})"
    )
    op.drop_index("ix_absence_membership_id_first_day", table_name="absence")
    op.drop_index(
        "ix_absence_home_id_last_day",
        table_name="absence",
        postgresql_where=sa.text("status = 'approved'"),
    )
    op.drop_table("absence")
