"""rent changes

Revision ID: 55f4a30f315e
Revises: b907ef5b7866
Create Date: 2026-12-02 23:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "55f4a30f315e"
down_revision: str | Sequence[str] | None = "b907ef5b7866"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Say why the landlord's rent changed (B83)."""
    op.add_column("home_rent", sa.Column("reason", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_home_rent_reason"),
        "home_rent",
        "reason IS NULL OR char_length(btrim(reason)) BETWEEN 1 AND 200",
    )


def downgrade() -> None:
    """Drop the reasons."""
    op.drop_constraint(op.f("ck_home_rent_reason"), "home_rent", type_="check")
    op.drop_column("home_rent", "reason")
