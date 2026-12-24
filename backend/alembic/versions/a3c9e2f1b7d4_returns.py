"""returns

Revision ID: a3c9e2f1b7d4
Revises: 6855d116d29c
Create Date: 2026-12-23 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3c9e2f1b7d4"
down_revision: str | Sequence[str] | None = "6855d116d29c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The return's own rules, new in this group.
NEW_CHECKS = {
    "return_reason": (
        "return_reason IN ('not_needed', 'wrong_item', 'damaged', 'other')"
    ),
    "original": "kind <> 'return' OR original_id IS NOT NULL",
    "return_fields": (
        "(kind = 'return') = (returned IS NOT NULL)"
        " AND (kind = 'return') = (taken IS NOT NULL)"
        " AND (kind = 'return') = (return_reason IS NOT NULL)"
    ),
    "returned": "returned > 0",
    "taken": "taken >= 0",
    "money_back": "amount = returned - taken",
    "taken_receipt": (
        "(kind = 'return' AND taken > 0) = (taken_receipt_id IS NOT NULL)"
    ),
}


def upgrade() -> None:
    """Returns and exchanges (Phase 5, group 6).

    Every saved entry is of another kind, with the new columns empty, so
    every new and widened CHECK holds.
    """
    op.add_column("entry", sa.Column("original_id", sa.Uuid(), nullable=True))
    op.add_column("entry", sa.Column("returned", sa.Numeric(12, 2), nullable=True))
    op.add_column("entry", sa.Column("taken", sa.Numeric(12, 2), nullable=True))
    op.add_column("entry", sa.Column("taken_receipt_id", sa.Uuid(), nullable=True))
    op.add_column("entry", sa.Column("return_reason", sa.Text(), nullable=True))
    op.create_foreign_key(
        op.f("fk_entry_original_id_entry"), "entry", "entry", ["original_id"], ["id"]
    )
    op.create_foreign_key(
        op.f("fk_entry_taken_receipt_id_attachment"),
        "entry",
        "attachment",
        ["taken_receipt_id"],
        ["id"],
    )
    op.create_unique_constraint(
        op.f("uq_entry_taken_receipt_id"), "entry", ["taken_receipt_id"]
    )
    op.create_index(
        "ix_entry_original_id",
        "entry",
        ["original_id"],
        unique=False,
        postgresql_where=sa.text("original_id IS NOT NULL"),
    )
    replace_check(
        "kind", "kind IN ('grocery', 'fund_in', 'give', 'handover', 'bill', 'return')"
    )
    replace_check("amount", "amount > 0 OR (kind = 'return' AND amount >= 0)")
    replace_check(
        "fund",
        "(kind IN ('grocery', 'bill', 'return')"
        " AND (fund_id IS NULL) = (shared_from IS NULL))"
        " OR (kind NOT IN ('grocery', 'bill', 'return') AND fund_id IS NOT NULL)",
    )
    replace_check(
        "holder", "(kind IN ('grocery', 'bill', 'return')) = (holder_id IS NULL)"
    )
    replace_check(
        "receipt",
        "kind NOT IN ('grocery', 'fund_in', 'bill', 'return')"
        " OR receipt_id IS NOT NULL",
    )
    for name, condition in NEW_CHECKS.items():
        op.create_check_constraint(op.f(f"ck_entry_{name}"), "entry", condition)


def downgrade() -> None:
    """Back to Phase 5 group 5: no returns.

    Returns, and their history, are deleted.
    """
    op.execute(
        "DELETE FROM change_log WHERE entity = 'entry'"
        " AND entity_id IN (SELECT id FROM entry WHERE kind = 'return')"
    )
    op.execute("DELETE FROM entry WHERE kind = 'return'")
    for name in NEW_CHECKS:
        op.drop_constraint(op.f(f"ck_entry_{name}"), "entry", type_="check")
    replace_check(
        "receipt",
        "kind NOT IN ('grocery', 'fund_in', 'bill') OR receipt_id IS NOT NULL",
    )
    replace_check("holder", "(kind IN ('grocery', 'bill')) = (holder_id IS NULL)")
    replace_check(
        "fund",
        "(kind IN ('grocery', 'bill')"
        " AND (fund_id IS NULL) = (shared_from IS NULL))"
        " OR (kind NOT IN ('grocery', 'bill') AND fund_id IS NOT NULL)",
    )
    replace_check("amount", "amount > 0")
    replace_check("kind", "kind IN ('grocery', 'fund_in', 'give', 'handover', 'bill')")
    op.drop_index(
        "ix_entry_original_id",
        table_name="entry",
        postgresql_where=sa.text("original_id IS NOT NULL"),
    )
    op.drop_constraint(op.f("uq_entry_taken_receipt_id"), "entry", type_="unique")
    op.drop_constraint(
        op.f("fk_entry_taken_receipt_id_attachment"), "entry", type_="foreignkey"
    )
    op.drop_constraint(op.f("fk_entry_original_id_entry"), "entry", type_="foreignkey")
    op.drop_column("entry", "return_reason")
    op.drop_column("entry", "taken_receipt_id")
    op.drop_column("entry", "taken")
    op.drop_column("entry", "returned")
    op.drop_column("entry", "original_id")


def replace_check(name: str, condition: str) -> None:
    """Swap entry's CHECK ck_entry_<name> for one with condition."""
    op.drop_constraint(op.f(f"ck_entry_{name}"), "entry", type_="check")
    op.create_check_constraint(op.f(f"ck_entry_{name}"), "entry", condition)
