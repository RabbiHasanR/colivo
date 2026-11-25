"""rent basis

Revision ID: b907ef5b7866
Revises: e2cfcde7282e
Create Date: 2026-11-25 23:25:00.018894

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b907ef5b7866"
down_revision: str | Sequence[str] | None = "e2cfcde7282e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add how rent is shared; rules saved before it keep By room (B49)."""
    op.add_column(
        "home_rules_version",
        sa.Column("rent_basis", sa.Text(), nullable=False, server_default="by_room"),
    )
    # The default only fills existing rows; new ones always choose (no default).
    op.alter_column("home_rules_version", "rent_basis", server_default=None)
    op.create_check_constraint(
        op.f("ck_home_rules_version_rent_basis"),
        "home_rules_version",
        "rent_basis IN ('by_room', 'equal')",
    )


def downgrade() -> None:
    """Drop how rent is shared."""
    op.drop_constraint(
        op.f("ck_home_rules_version_rent_basis"), "home_rules_version", type_="check"
    )
    op.drop_column("home_rules_version", "rent_basis")
