"""handovers

Revision ID: b8c2e8f05c40
Revises: d050f41166c7
Create Date: 2026-12-16 10:03:03.503267

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b8c2e8f05c40"
down_revision: str | Sequence[str] | None = "d050f41166c7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Hand cash between holders and between the two funds (Phase 4, group 6).

    No saved entry has another fund, so every new CHECK holds.
    """
    op.add_column("entry", sa.Column("to_fund_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_entry_to_fund_id_fund"), "entry", "fund", ["to_fund_id"], ["id"]
    )
    op.create_check_constraint(
        op.f("ck_entry_to_fund"),
        "entry",
        "to_fund_id IS NULL OR (kind = 'handover' AND to_fund_id <> fund_id)",
    )
    op.drop_constraint(op.f("ck_entry_two_people"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_two_people"),
        "entry",
        "kind NOT IN ('give', 'handover') OR holder_id <> member_id"
        " OR to_fund_id IS NOT NULL",
    )


def downgrade() -> None:
    """Back to handovers within one fund.

    Moves between the funds, and their history, are deleted.
    """
    op.execute(
        "DELETE FROM change_log WHERE entity = 'entry' AND entity_id IN "
        "(SELECT id FROM entry WHERE to_fund_id IS NOT NULL)"
    )
    op.execute("DELETE FROM entry WHERE to_fund_id IS NOT NULL")
    op.drop_constraint(op.f("ck_entry_two_people"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_two_people"),
        "entry",
        "kind NOT IN ('give', 'handover') OR holder_id <> member_id",
    )
    op.drop_constraint(op.f("ck_entry_to_fund"), "entry", type_="check")
    op.drop_constraint(op.f("fk_entry_to_fund_id_fund"), "entry", type_="foreignkey")
    op.drop_column("entry", "to_fund_id")
