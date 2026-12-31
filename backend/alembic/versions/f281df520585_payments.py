"""payments

Revision ID: f281df520585
Revises: 5b1e8d3f6a72
Create Date: 2026-12-22 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f281df520585"
down_revision: str | Sequence[str] | None = "5b1e8d3f6a72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Payments into the home fund: a purpose, a method and a transaction ID
    (Phase 5, group 2).

    Phase 4's entries keep all three empty, so every new CHECK holds.
    """
    op.add_column("entry", sa.Column("paid_for", sa.Text(), nullable=True))
    op.add_column("entry", sa.Column("method", sa.Text(), nullable=True))
    op.add_column("entry", sa.Column("transaction_ref", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_entry_paid_for"),
        "entry",
        "paid_for IN ('rent', 'prepaid', 'postpaid', 'general')",
    )
    op.create_check_constraint(
        op.f("ck_entry_method"),
        "entry",
        "method IN ('cash', 'bkash', 'nagad', 'bank')",
    )
    op.create_check_constraint(
        op.f("ck_entry_transaction_ref"),
        "entry",
        "transaction_ref IS NULL "
        "OR char_length(btrim(transaction_ref)) BETWEEN 1 AND 40",
    )
    op.create_check_constraint(
        op.f("ck_entry_paid_for_kind"),
        "entry",
        "paid_for IS NULL OR kind = 'fund_in'",
    )
    op.create_check_constraint(
        op.f("ck_entry_method_kind"),
        "entry",
        "method IS NULL OR kind = 'fund_in'",
    )
    op.create_check_constraint(
        op.f("ck_entry_transaction_method"),
        "entry",
        "transaction_ref IS NULL OR method IS NOT NULL",
    )


def downgrade() -> None:
    """Back to money put in with no purpose or method.

    Payments into the home fund stay as money put in, losing their purpose,
    method and transaction ID.
    """
    for name in (
        "transaction_method",
        "method_kind",
        "paid_for_kind",
        "transaction_ref",
        "method",
        "paid_for",
    ):
        op.drop_constraint(op.f(f"ck_entry_{name}"), "entry", type_="check")
    op.drop_column("entry", "transaction_ref")
    op.drop_column("entry", "method")
    op.drop_column("entry", "paid_for")
