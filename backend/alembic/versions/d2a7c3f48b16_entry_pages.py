"""entry pages

Revision ID: d2a7c3f48b16
Revises: c4d81f0a9e52
Create Date: 2026-12-28 12:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d2a7c3f48b16"
down_revision: str | Sequence[str] | None = "c4d81f0a9e52"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A month's entries in the order their pages come (Phase 5, group 14)."""
    op.create_index(
        "ix_entry_home_id_occurred_on",
        "entry",
        ["home_id", "occurred_on", "created_at", "id"],
    )


def downgrade() -> None:
    """Back to Phase 5 group 8."""
    op.drop_index("ix_entry_home_id_occurred_on", table_name="entry")
