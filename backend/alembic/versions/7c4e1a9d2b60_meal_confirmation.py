"""meal confirmation

Revision ID: 7c4e1a9d2b60
Revises: 02f87232b295
Create Date: 2026-12-06 20:00:00.000000

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7c4e1a9d2b60"
down_revision: str | Sequence[str] | None = "02f87232b295"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', "
    "'meal_session', 'meal_entry'"
)
NEW_ENTITIES = f"{OLD_ENTITIES}, 'meal_session_day'"
# How many meals one serving counts as (FR-106), as sign-up gives a new home.
STARTING_WEIGHTS = {"breakfast": "0.5", "lunch": "1", "dinner": "1"}


def timestamps() -> list[sa.Column[object]]:
    """``created_at`` and ``updated_at``, as every table has them."""
    return [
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
    ]


def upgrade() -> None:
    """Meal weights by month, home guests and confirmation (Phase 3, group 4)."""
    op.create_table(
        "meal_session_weight",
        sa.Column("id", sa.Uuid(), nullable=False),
        *timestamps(),
        sa.Column("home_id", sa.Uuid(), nullable=False),
        sa.Column("meal_session_id", sa.Uuid(), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("weight", sa.Numeric(precision=2, scale=1), nullable=False),
        sa.CheckConstraint(
            "EXTRACT(DAY FROM starts_on) = 1",
            name=op.f("ck_meal_session_weight_starts_on"),
        ),
        sa.CheckConstraint(
            "weight IN (0.5, 1)", name=op.f("ck_meal_session_weight_weight")
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_meal_session_weight_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["meal_session_id"],
            ["meal_session.id"],
            name=op.f("fk_meal_session_weight_meal_session_id_meal_session"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_meal_session_weight")),
        sa.UniqueConstraint(
            "meal_session_id",
            "starts_on",
            name=op.f("uq_meal_session_weight_meal_session_id"),
        ),
    )
    op.create_index(
        "ix_meal_session_weight_home_id", "meal_session_weight", ["home_id"]
    )
    op.create_table(
        "meal_session_day",
        sa.Column("id", sa.Uuid(), nullable=False),
        *timestamps(),
        sa.Column("home_id", sa.Uuid(), nullable=False),
        sa.Column("meal_session_id", sa.Uuid(), nullable=False),
        sa.Column("served_on", sa.Date(), nullable=False),
        sa.Column("home_guests", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("confirmed_by", sa.Uuid(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(confirmed_by IS NULL) = (confirmed_at IS NULL)",
            name=op.f("ck_meal_session_day_confirmed"),
        ),
        sa.CheckConstraint(
            "home_guests >= 0", name=op.f("ck_meal_session_day_home_guests")
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["membership.id"],
            name=op.f("fk_meal_session_day_confirmed_by_membership"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_meal_session_day_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["meal_session_id"],
            ["meal_session.id"],
            name=op.f("fk_meal_session_day_meal_session_id_meal_session"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_meal_session_day")),
        sa.UniqueConstraint(
            "meal_session_id",
            "served_on",
            name=op.f("uq_meal_session_day_meal_session_id"),
        ),
    )
    op.create_index(
        "ix_meal_session_day_home_id_served_on",
        "meal_session_day",
        ["home_id", "served_on"],
    )
    # Every session already there counts from its home's first month. Keys
    # are UUIDv7 made here, like the backend's.
    connection = op.get_bind()
    sessions = connection.execute(
        sa.text(
            "SELECT s.id, s.home_id, s.kind, h.first_month FROM meal_session s "
            "JOIN home h ON h.id = s.home_id"
        )
    ).all()
    weights = sa.table(
        "meal_session_weight",
        sa.column("id", sa.Uuid()),
        sa.column("home_id", sa.Uuid()),
        sa.column("meal_session_id", sa.Uuid()),
        sa.column("starts_on", sa.Date()),
        sa.column("weight", sa.Numeric(2, 1)),
    )
    rows = [
        {
            "id": uuid.uuid7(),
            "home_id": home_id,
            "meal_session_id": session_id,
            "starts_on": first_month,
            "weight": STARTING_WEIGHTS[kind],
        }
        for session_id, home_id, kind, first_month in sessions
    ]
    if rows:
        op.bulk_insert(weights, rows)
    # The history can now name a session's day.
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({NEW_ENTITIES})"
    )


def downgrade() -> None:
    """Drop weights, home guests and confirmations; their history goes too."""
    op.execute(f"DELETE FROM change_log WHERE entity NOT IN ({OLD_ENTITIES})")
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({OLD_ENTITIES})"
    )
    op.drop_index(
        "ix_meal_session_day_home_id_served_on", table_name="meal_session_day"
    )
    op.drop_table("meal_session_day")
    op.drop_index("ix_meal_session_weight_home_id", table_name="meal_session_weight")
    op.drop_table("meal_session_weight")
