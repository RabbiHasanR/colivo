"""corrections

Revision ID: 7110b2665a71
Revises: a3c9e2f1b7d4
Create Date: 2026-12-24 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7110b2665a71"
down_revision: str | Sequence[str] | None = "a3c9e2f1b7d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A correction may keep its version's receipt; first entries and returns
# never share one.
RECEIPT_ONCE = "original_id IS NULL OR kind = 'return'"
COUNTING = "kind <> 'return' AND status = 'confirmed'"
WAITING_CORRECTION = "kind <> 'return' AND status = 'waiting'"
STATUSES = "'waiting', 'confirmed', 'rejected', 'withdrawn', 'deleted'"


def upgrade() -> None:
    """Corrections (Phase 5, group 7).

    Every saved entry with an original is a return, so each receipt is
    still on one entry and the partial unique holds.
    """
    replace_check("status", f"status IN ({STATUSES}, 'replaced')")
    op.drop_constraint(op.f("uq_entry_receipt_id"), "entry", type_="unique")
    op.create_index(
        "uq_entry_receipt_id",
        "entry",
        ["receipt_id"],
        unique=True,
        postgresql_where=sa.text(RECEIPT_ONCE),
    )
    op.create_index(
        "uq_entry_counting_version",
        "entry",
        [sa.text("COALESCE(original_id, id)")],
        unique=True,
        postgresql_where=sa.text(COUNTING),
    )
    op.create_index(
        "uq_entry_waiting_correction",
        "entry",
        ["original_id"],
        unique=True,
        postgresql_where=sa.text(WAITING_CORRECTION),
    )


def downgrade() -> None:
    """Back to Phase 5 group 6: no corrections.

    Corrections, and their history, are deleted; their entries count again.
    """
    op.drop_index(
        "uq_entry_waiting_correction",
        table_name="entry",
        postgresql_where=sa.text(WAITING_CORRECTION),
    )
    op.drop_index(
        "uq_entry_counting_version",
        table_name="entry",
        postgresql_where=sa.text(COUNTING),
    )
    op.execute(
        "DELETE FROM change_log WHERE entity = 'entry' AND entity_id IN"
        " (SELECT id FROM entry WHERE original_id IS NOT NULL AND kind <> 'return')"
    )
    op.execute(
        "DELETE FROM entry_item WHERE entry_id IN (SELECT id FROM entry"
        " WHERE original_id IS NOT NULL AND kind <> 'return')"
    )
    op.execute("DELETE FROM entry WHERE original_id IS NOT NULL AND kind <> 'return'")
    op.execute(
        "DELETE FROM change_log WHERE entity = 'entry'"
        " AND new_values ->> 'status' = 'replaced'"
    )
    op.execute("UPDATE entry SET status = 'confirmed' WHERE status = 'replaced'")
    replace_check("status", f"status IN ({STATUSES})")
    op.drop_index(
        "uq_entry_receipt_id",
        table_name="entry",
        postgresql_where=sa.text(RECEIPT_ONCE),
    )
    op.create_unique_constraint(op.f("uq_entry_receipt_id"), "entry", ["receipt_id"])


def replace_check(name: str, condition: str) -> None:
    """Swap entry's CHECK ck_entry_<name> for one with condition."""
    op.drop_constraint(op.f(f"ck_entry_{name}"), "entry", type_="check")
    op.create_check_constraint(op.f(f"ck_entry_{name}"), "entry", condition)
