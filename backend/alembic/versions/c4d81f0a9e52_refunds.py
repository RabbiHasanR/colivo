"""refunds

Revision ID: c4d81f0a9e52
Revises: 7110b2665a71
Create Date: 2026-12-24 18:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4d81f0a9e52"
down_revision: str | Sequence[str] | None = "7110b2665a71"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = "'grocery', 'fund_in', 'give', 'handover', 'bill', 'return'"


def upgrade() -> None:
    """Refunds (Phase 5, group 8): a method, a receipt and two people."""
    replace_check("kind", f"kind IN ({KINDS}, 'refund')")
    replace_check("method_kind", "method IS NULL OR kind IN ('fund_in', 'refund')")
    replace_check(
        "receipt",
        "kind NOT IN ('grocery', 'fund_in', 'bill', 'return', 'refund')"
        " OR receipt_id IS NOT NULL",
    )
    replace_check(
        "two_people",
        "kind NOT IN ('give', 'handover', 'refund') OR holder_id <> member_id"
        " OR to_fund_id IS NOT NULL",
    )


def downgrade() -> None:
    """Back to Phase 5 group 7: refunds, and their history, are deleted."""
    op.execute(
        "DELETE FROM change_log WHERE entity = 'entry' AND entity_id IN"
        " (SELECT id FROM entry WHERE kind = 'refund')"
    )
    op.execute("DELETE FROM entry WHERE kind = 'refund'")
    replace_check(
        "two_people",
        "kind NOT IN ('give', 'handover') OR holder_id <> member_id"
        " OR to_fund_id IS NOT NULL",
    )
    replace_check(
        "receipt",
        "kind NOT IN ('grocery', 'fund_in', 'bill', 'return')"
        " OR receipt_id IS NOT NULL",
    )
    replace_check("method_kind", "method IS NULL OR kind = 'fund_in'")
    replace_check("kind", f"kind IN ({KINDS})")


def replace_check(name: str, condition: str) -> None:
    """Swap entry's CHECK ck_entry_<name> for one with condition."""
    op.drop_constraint(op.f(f"ck_entry_{name}"), "entry", type_="check")
    op.create_check_constraint(op.f(f"ck_entry_{name}"), "entry", condition)
