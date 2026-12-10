"""own meals

Revision ID: 7cf1b0626e3e
Revises: f19362aee933
Create Date: 2026-12-07 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7cf1b0626e3e"
down_revision: str | Sequence[str] | None = "f19362aee933"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Own meals up to 10, in half steps (Phase 3, group 7)."""
    op.drop_constraint(op.f("ck_meal_entry_own"), "meal_entry", type_="check")
    op.alter_column(
        "meal_entry",
        "own",
        type_=sa.Numeric(precision=3, scale=1),
        existing_type=sa.Numeric(precision=2, scale=1),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
    )
    op.create_check_constraint(
        op.f("ck_meal_entry_own"),
        "meal_entry",
        "own >= 0 AND own <= 10 AND own * 2 = floor(own * 2)",
    )


def downgrade() -> None:
    """Back to 0, 0.5 or 1; refused while someone has more own meals."""
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM meal_entry WHERE own > 1) THEN "
        "RAISE EXCEPTION 'Someone has more than 1 own meal in a session: "
        "change it before going back.'; "
        "END IF; END $$"
    )
    op.drop_constraint(op.f("ck_meal_entry_own"), "meal_entry", type_="check")
    op.alter_column(
        "meal_entry",
        "own",
        type_=sa.Numeric(precision=2, scale=1),
        existing_type=sa.Numeric(precision=3, scale=1),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
    )
    op.create_check_constraint(
        op.f("ck_meal_entry_own"), "meal_entry", "own IN (0, 0.5, 1)"
    )
