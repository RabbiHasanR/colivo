"""stay corrections

Revision ID: 4d733c08d8b1
Revises: 30cd954ee225
Create Date: 2026-12-10

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4d733c08d8b1"
down_revision: str | Sequence[str] | None = "30cd954ee225"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX = "ix_membership_period_home_id_membership_id_starts_on"


def upgrade() -> None:
    """A member's stays in date order: the Stays card (Phase 3b, group 3)."""
    op.create_index(
        INDEX, "membership_period", ["home_id", "membership_id", "starts_on"]
    )


def downgrade() -> None:
    """Drop the stays index."""
    op.drop_index(INDEX, table_name="membership_period")
