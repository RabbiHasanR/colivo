"""entry items

Revision ID: 3a7e91c4d2b8
Revises: b8c2e8f05c40
Create Date: 2026-12-16 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3a7e91c4d2b8"
down_revision: str | Sequence[str] | None = "b8c2e8f05c40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Groceries as priced items (Phase 4, group 8).

    Saved entries keep their items in ``entry.note``; none gets items.
    """
    op.create_table(
        "entry_item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("entry_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint("price > 0", name=op.f("ck_entry_item_price")),
        sa.CheckConstraint("position >= 0", name=op.f("ck_entry_item_position")),
        sa.CheckConstraint(
            "char_length(btrim(name)) BETWEEN 1 AND 100",
            name=op.f("ck_entry_item_name"),
        ),
        sa.ForeignKeyConstraint(
            ["entry_id"], ["entry.id"], name=op.f("fk_entry_item_entry_id_entry")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entry_item")),
        sa.UniqueConstraint(
            "entry_id", "position", name=op.f("uq_entry_item_entry_id")
        ),
    )


def downgrade() -> None:
    """Back to items written out only.

    Groceries saved as priced items lose their items; their amounts stay.
    """
    op.drop_table("entry_item")
