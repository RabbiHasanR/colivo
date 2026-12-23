"""bill money

Revision ID: 6855d116d29c
Revises: 55b7f0d4aab5
Create Date: 2026-12-23 12:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "6855d116d29c"
down_revision: str | Sequence[str] | None = "55b7f0d4aab5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Money given from the home fund names the bill it is for (Phase 5, group 4)."""
    op.drop_constraint(op.f("ck_entry_bill_kind"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_bill_kind"),
        "entry",
        "bill_id IS NULL OR kind IN ('bill', 'give')",
    )


def downgrade() -> None:
    """Only bills paid name a bill again; money given forgets its bill."""
    op.execute("UPDATE entry SET bill_id = NULL WHERE kind = 'give'")
    op.drop_constraint(op.f("ck_entry_bill_kind"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_bill_kind"), "entry", "bill_id IS NULL OR kind = 'bill'"
    )
