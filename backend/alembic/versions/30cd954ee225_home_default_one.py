"""home default one

Revision ID: 30cd954ee225
Revises: 2209e1080a39
Create Date: 2026-12-08

"""

import uuid
from collections.abc import Sequence
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "30cd954ee225"
down_revision: str | Sequence[str] | None = "2209e1080a39"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A home default of 1 plate in every session without one (Phase 3, group 12).

    Removed sessions take no meals, so they get none. Keys are UUIDv7 made
    here, like the backend's.
    """
    connection = op.get_bind()
    missing = connection.execute(
        sa.text(
            "SELECT s.id, s.home_id FROM meal_session s "
            "WHERE s.removed_at IS NULL AND NOT EXISTS ("
            "SELECT 1 FROM meal_default d WHERE d.meal_session_id = s.id "
            "AND d.membership_id IS NULL)"
        )
    ).all()
    defaults = sa.table(
        "meal_default",
        sa.column("id", sa.Uuid()),
        sa.column("home_id", sa.Uuid()),
        sa.column("meal_session_id", sa.Uuid()),
        sa.column("own", sa.Numeric(3, 1)),
    )
    rows = [
        {
            "id": uuid.uuid7(),
            "home_id": home_id,
            "meal_session_id": session_id,
            "own": Decimal(1),
        }
        for session_id, home_id in missing
    ]
    if rows:
        op.bulk_insert(defaults, rows)


def downgrade() -> None:
    """Nothing to undo: a home default of 1 is valid data either way."""
