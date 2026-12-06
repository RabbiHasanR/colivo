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


# When each session's meals lock (B34), as sign-up gives a new home.
STARTING_CLOSING_TIMES = {"breakfast": "07:00", "lunch": "12:00", "dinner": "18:00"}


def upgrade() -> None:
    """Closing times, and weights above 0 up to 10 (Phase 3, group 6)."""
    op.add_column("meal_session", sa.Column("closes_at", sa.Time(), nullable=True))
    for kind, closes_at in STARTING_CLOSING_TIMES.items():
        op.execute(
            sa.text(
                "UPDATE meal_session SET closes_at = CAST(:closes_at AS time) "
                "WHERE kind = :kind"
            ).bindparams(closes_at=closes_at, kind=kind)
        )
    op.alter_column("meal_session", "closes_at", nullable=False)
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
    """No closing times, and back to half a meal or 1.

    Refused while a session counts as another weight.
    """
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
    op.drop_column("meal_session", "closes_at")
