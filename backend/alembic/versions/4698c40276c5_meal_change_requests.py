"""meal change requests

Revision ID: 4698c40276c5
Revises: 7cf1b0626e3e
Create Date: 2026-12-07 15:02:27.253733

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4698c40276c5"
down_revision: str | Sequence[str] | None = "7cf1b0626e3e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', "
    "'meal_session', 'meal_entry', 'meal_session_day'"
)
NEW_ENTITIES = f"{OLD_ENTITIES}, 'meal_change_request'"


def upgrade() -> None:
    """Change requests after the lock and "✓ I'm eating" (Phase 3, group 9)."""
    op.create_table(
        "meal_change_request",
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
        sa.Column("meal_session_id", sa.Uuid(), nullable=False),
        sa.Column("served_on", sa.Date(), nullable=False),
        sa.Column("own", sa.Numeric(precision=3, scale=1), nullable=False),
        sa.Column("guests", sa.Numeric(precision=4, scale=1), nullable=False),
        sa.Column("status", sa.Text(), server_default="pending", nullable=False),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(decided_by IS NULL) = (decided_at IS NULL)"
            " AND (status = 'pending') = (decided_at IS NULL)",
            name=op.f("ck_meal_change_request_decided"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'declined')",
            name=op.f("ck_meal_change_request_status"),
        ),
        sa.CheckConstraint(
            "guests >= 0 AND guests * 2 = floor(guests * 2)",
            name=op.f("ck_meal_change_request_guests"),
        ),
        sa.CheckConstraint(
            "own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)",
            name=op.f("ck_meal_change_request_own"),
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["membership.id"],
            name=op.f("fk_meal_change_request_decided_by_membership"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_meal_change_request_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["meal_session_id"],
            ["meal_session.id"],
            name=op.f("fk_meal_change_request_meal_session_id_meal_session"),
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_meal_change_request_membership_id_membership"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_meal_change_request")),
    )
    op.create_index(
        "ix_meal_change_request_home_id_status",
        "meal_change_request",
        ["home_id", "status"],
        unique=False,
    )
    op.create_index(
        "uq_meal_change_request_pending",
        "meal_change_request",
        ["membership_id", "meal_session_id", "served_on"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.add_column(
        "meal_entry", sa.Column("sure_at", sa.DateTime(timezone=True), nullable=True)
    )
    # The history can now name a change request.
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({NEW_ENTITIES})"
    )


def downgrade() -> None:
    """Drop change requests and ticks; their history goes too."""
    op.execute(f"DELETE FROM change_log WHERE entity NOT IN ({OLD_ENTITIES})")
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({OLD_ENTITIES})"
    )
    op.drop_column("meal_entry", "sure_at")
    op.drop_index(
        "uq_meal_change_request_pending",
        table_name="meal_change_request",
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.drop_index(
        "ix_meal_change_request_home_id_status", table_name="meal_change_request"
    )
    op.drop_table("meal_change_request")
