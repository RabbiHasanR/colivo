"""session closing times

Revision ID: f19362aee933
Revises: 7c4e1a9d2b60
Create Date: 2026-12-07 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f19362aee933"
down_revision: str | Sequence[str] | None = "7c4e1a9d2b60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Weights above 0 up to 10 (Phase 3, group 6)."""
    op.drop_constraint(
        op.f("ck_meal_session_weight_weight"), "meal_session_weight", type_="check"
    )
    op.alter_column(
        "meal_session_weight",
        "weight",
        type_=sa.Numeric(precision=4, scale=2),
        existing_type=sa.Numeric(precision=2, scale=1),
        existing_nullable=False,
    )
    op.create_check_constraint(
        op.f("ck_meal_session_weight_weight"),
        "meal_session_weight",
        "weight > 0 AND weight <= 10",
    )


def downgrade() -> None:
    """Back to half a meal or 1; refused while another weight is kept."""
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM meal_session_weight "
        "WHERE weight NOT IN (0.5, 1)) THEN "
        "RAISE EXCEPTION 'A meal session counts as other than 0.5 or 1: "
        "change it before going back.'; "
        "END IF; END $$"
    )
    op.drop_constraint(
        op.f("ck_meal_session_weight_weight"), "meal_session_weight", type_="check"
    )
    op.alter_column(
        "meal_session_weight",
        "weight",
        type_=sa.Numeric(precision=2, scale=1),
        existing_type=sa.Numeric(precision=4, scale=2),
        existing_nullable=False,
    )
    op.create_check_constraint(
        op.f("ck_meal_session_weight_weight"),
        "meal_session_weight",
        "weight IN (0.5, 1)",
    )
