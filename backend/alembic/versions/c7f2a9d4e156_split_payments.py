"""split payments

Revision ID: c7f2a9d4e156
Revises: a94e6d2c70f3
Create Date: 2026-12-31 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7f2a9d4e156"
down_revision: str | Sequence[str] | None = "a94e6d2c70f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RECEIPT_ONCE = "original_id IS NULL OR kind = 'return'"


def upgrade() -> None:
    """An expense paid by several people (Phase 5, group 25)."""
    op.add_column("entry", sa.Column("split_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_entry_split_id_entry"), "entry", "entry", ["split_id"], ["id"]
    )
    op.create_check_constraint(
        op.f("ck_entry_split_kind"),
        "entry",
        "split_id IS NULL OR kind IN ('grocery', 'bill')",
    )
    op.create_index(
        "ix_entry_split_id",
        "entry",
        ["split_id"],
        postgresql_where=sa.text("split_id IS NOT NULL"),
    )
    replace_receipt_index(f"({RECEIPT_ONCE}) AND (split_id IS NULL OR split_id = id)")


def downgrade() -> None:
    """Back to one payer: expenses in parts and their history are deleted."""
    parts = "(SELECT id FROM entry WHERE split_id IS NOT NULL)"
    entries = f"(SELECT id FROM entry WHERE id IN {parts} OR original_id IN {parts})"
    op.execute(
        f"DELETE FROM change_log WHERE entity = 'entry' AND entity_id IN {entries}"
    )
    op.execute(f"DELETE FROM entry_item WHERE entry_id IN {entries}")
    op.execute(f"DELETE FROM entry WHERE id IN {entries}")
    replace_receipt_index(RECEIPT_ONCE)
    op.drop_index("ix_entry_split_id", table_name="entry")
    op.drop_constraint(op.f("ck_entry_split_kind"), "entry", type_="check")
    op.drop_constraint(op.f("fk_entry_split_id_entry"), "entry", type_="foreignkey")
    op.drop_column("entry", "split_id")


def replace_receipt_index(where: str) -> None:
    """Swap the index that uses each receipt once for one with this condition."""
    op.drop_index("uq_entry_receipt_id", table_name="entry")
    op.create_index(
        "uq_entry_receipt_id",
        "entry",
        ["receipt_id"],
        unique=True,
        postgresql_where=sa.text(where),
    )
