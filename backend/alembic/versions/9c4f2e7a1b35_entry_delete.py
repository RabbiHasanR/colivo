"""entry delete

Revision ID: 9c4f2e7a1b35
Revises: 3a7e91c4d2b8
Create Date: 2026-12-16 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9c4f2e7a1b35"
down_revision: str | Sequence[str] | None = "3a7e91c4d2b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Deleting groceries with a reason (Phase 4, group 9).

    No saved entry is deleted, so every new CHECK holds.
    """
    op.drop_constraint(op.f("ck_entry_status"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_status"),
        "entry",
        "status IN ('waiting', 'confirmed', 'rejected', 'withdrawn', 'deleted')",
    )
    op.add_column("entry", sa.Column("delete_reason", sa.Text(), nullable=True))
    op.add_column("entry", sa.Column("delete_note", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_entry_delete_reason"),
        "entry",
        "delete_reason IN ('entered_twice', 'wrong_amount', 'wrong_date', 'other')",
    )
    op.create_check_constraint(
        op.f("ck_entry_delete_note"),
        "entry",
        "delete_note IS NULL OR char_length(btrim(delete_note)) BETWEEN 1 AND 200",
    )
    op.create_check_constraint(
        op.f("ck_entry_deleted"),
        "entry",
        "(status = 'deleted') = (delete_reason IS NOT NULL)",
    )


def downgrade() -> None:
    """Back to entries that are never deleted.

    Deleted entries become withdrawn (counted nowhere, as before); their
    reason and note are dropped.
    """
    op.drop_constraint(op.f("ck_entry_deleted"), "entry", type_="check")
    op.drop_constraint(op.f("ck_entry_delete_note"), "entry", type_="check")
    op.drop_constraint(op.f("ck_entry_delete_reason"), "entry", type_="check")
    op.drop_column("entry", "delete_note")
    op.drop_column("entry", "delete_reason")
    op.execute("UPDATE entry SET status = 'withdrawn' WHERE status = 'deleted'")
    op.drop_constraint(op.f("ck_entry_status"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_status"),
        "entry",
        "status IN ('waiting', 'confirmed', 'rejected', 'withdrawn')",
    )
