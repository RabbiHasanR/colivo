"""paid to

Revision ID: e81b5c27d940
Revises: d2a7c3f48b16
Create Date: 2026-12-29 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e81b5c27d940"
down_revision: str | Sequence[str] | None = "d2a7c3f48b16"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Groceries say whom they were paid to, and a bill not paid yet whom it is
    owed to: until now its bill category's contact (Phase 5, group 16)."""
    op.drop_constraint(op.f("ck_entry_paid_to_kind"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_paid_to_kind"),
        "entry",
        "paid_to_contact_id IS NULL OR kind IN ('bill', 'grocery')",
    )
    op.add_column("bill", sa.Column("paid_to_contact_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_bill_paid_to_contact_id_contact"),
        "bill",
        "contact",
        ["paid_to_contact_id"],
        ["id"],
    )
    op.execute(
        "UPDATE bill SET paid_to_contact_id = bill_category.paid_to_contact_id "
        "FROM bill_category WHERE bill_category.id = bill.bill_category_id"
    )


def downgrade() -> None:
    """Only bills paid say whom they were paid to; groceries forget it."""
    op.drop_constraint(
        op.f("fk_bill_paid_to_contact_id_contact"), "bill", type_="foreignkey"
    )
    op.drop_column("bill", "paid_to_contact_id")
    op.execute("UPDATE entry SET paid_to_contact_id = NULL WHERE kind = 'grocery'")
    op.drop_constraint(op.f("ck_entry_paid_to_kind"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_paid_to_kind"),
        "entry",
        "paid_to_contact_id IS NULL OR kind = 'bill'",
    )
