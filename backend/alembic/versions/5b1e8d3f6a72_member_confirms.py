"""member confirms

Revision ID: 5b1e8d3f6a72
Revises: 9c4f2e7a1b35
Create Date: 2026-12-21 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5b1e8d3f6a72"
down_revision: str | Sequence[str] | None = "9c4f2e7a1b35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A member confirms money put in for them, before its holder (group 15).

    Money someone else recorded that already waits counts as confirmed by
    its member when it was recorded, so it goes on waiting for its holder.
    """
    op.add_column(
        "entry",
        sa.Column("member_confirmed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_entry_member_confirmed"),
        "entry",
        "member_confirmed_at IS NULL OR kind = 'fund_in'",
    )
    op.execute(
        "UPDATE entry SET member_confirmed_at = created_at "
        "WHERE kind = 'fund_in' AND status = 'waiting' "
        "AND created_by <> member_id AND created_by <> holder_id "
        "AND member_id <> holder_id"
    )


def downgrade() -> None:
    """Back to one confirmation, and money given that nobody confirms.

    Money given still waiting becomes confirmed, as it was saved before.
    """
    op.execute(
        "UPDATE entry SET status = 'confirmed' "
        "WHERE kind = 'give' AND status = 'waiting'"
    )
    op.drop_constraint(op.f("ck_entry_member_confirmed"), "entry", type_="check")
    op.drop_column("entry", "member_confirmed_at")
