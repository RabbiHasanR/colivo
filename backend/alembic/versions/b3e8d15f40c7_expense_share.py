"""expense share

Revision ID: b3e8d15f40c7
Revises: 6d1f0c7a92be
Create Date: 2026-12-03 23:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b3e8d15f40c7"
down_revision: str | Sequence[str] | None = "6d1f0c7a92be"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A member with no room may share a bill, from a month (B128)."""
    op.create_table(
        "expense_share",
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
        sa.Column("bill_category_id", sa.Uuid(), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.CheckConstraint(
            "ends_on IS NULL OR ends_on >= starts_on",
            name=op.f("ck_expense_share_ends_on"),
        ),
        sa.CheckConstraint(
            "extract(day FROM starts_on) = 1", name=op.f("ck_expense_share_starts_on")
        ),
        sa.ForeignKeyConstraint(
            ["bill_category_id"],
            ["bill_category.id"],
            name=op.f("fk_expense_share_bill_category_id_bill_category"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_expense_share_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_expense_share_membership_id_membership"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_expense_share")),
    )
    op.create_index(
        "uq_expense_share_open",
        "expense_share",
        ["membership_id", "bill_category_id"],
        unique=True,
        postgresql_where=sa.text("ends_on IS NULL"),
    )


def downgrade() -> None:
    """Nobody without a room shares anything again."""
    op.drop_table("expense_share")
