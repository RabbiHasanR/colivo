"""funds

Revision ID: 7227775558b6
Revises: 26ae41022968
Create Date: 2026-12-14 20:24:56.560781

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7227775558b6"
down_revision: str | Sequence[str] | None = "26ae41022968"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', 'meal_session', "
    "'meal_entry', 'meal_session_day', 'meal_change_request', 'meal_default', "
    "'absence', 'entry'"
)
NEW_ENTITIES = f"{OLD_ENTITIES}, 'fund_keeper'"


def upgrade() -> None:
    """Funds and their keepers (Phase 4, group 3)."""
    op.create_table(
        "fund",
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
        sa.Column("kind", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('grocery', 'home', 'custom')", name=op.f("ck_fund_kind")
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_fund_home_id_home")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fund")),
    )
    op.create_index(
        "uq_fund_home_id_kind",
        "fund",
        ["home_id", "kind"],
        unique=True,
        postgresql_where=sa.text("kind <> 'custom'"),
    )
    op.create_table(
        "fund_keeper",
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
        sa.Column("fund_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("started_on", sa.Date(), nullable=False),
        sa.Column("ended_on", sa.Date(), nullable=True),
        sa.CheckConstraint(
            "ended_on >= started_on", name=op.f("ck_fund_keeper_ended_on")
        ),
        sa.ForeignKeyConstraint(
            ["fund_id"], ["fund.id"], name=op.f("fk_fund_keeper_fund_id_fund")
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_fund_keeper_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_fund_keeper_membership_id_membership"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fund_keeper")),
    )
    op.create_index(
        "ix_fund_keeper_home_id_membership_id",
        "fund_keeper",
        ["home_id", "membership_id"],
        unique=False,
    )
    op.create_index(
        "uq_fund_keeper_current",
        "fund_keeper",
        ["fund_id", "membership_id"],
        unique=True,
        postgresql_where=sa.text("ended_on IS NULL"),
    )
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({NEW_ENTITIES})"
    )
    # Every home already there gets both funds, as sign-up gives new ones.
    # Keys are UUIDv7 made here, like the backend's.
    connection = op.get_bind()
    home_ids = connection.execute(sa.text("SELECT id FROM home")).scalars().all()
    funds = sa.table(
        "fund",
        sa.column("id", sa.Uuid()),
        sa.column("home_id", sa.Uuid()),
        sa.column("kind", sa.Text()),
    )
    rows = [
        {"id": uuid.uuid7(), "home_id": home_id, "kind": kind}
        for home_id in home_ids
        for kind in ("grocery", "home")
    ]
    if rows:
        op.bulk_insert(funds, rows)


def downgrade() -> None:
    """Drop funds: their keepers and the keepers' history go."""
    op.execute("DELETE FROM change_log WHERE entity = 'fund_keeper'")
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({OLD_ENTITIES})"
    )
    op.drop_table("fund_keeper")
    op.drop_table("fund")
