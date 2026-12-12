"""away requests

Revision ID: d302aecf25f0
Revises: ef55b0af52de
Create Date: 2026-12-12 09:18:58.552562

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d302aecf25f0"
down_revision: str | Sequence[str] | None = "ef55b0af52de"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_STATUSES = "'approved', 'cancelled'"
NEW_STATUSES = f"{OLD_STATUSES}, 'pending', 'declined'"


def upgrade() -> None:
    """A member's away days for past days are a request (Phase 3c, group 4)."""
    op.drop_constraint(op.f("ck_absence_status"), "absence", type_="check")
    op.create_check_constraint(
        op.f("ck_absence_status"), "absence", f"status IN ({NEW_STATUSES})"
    )
    op.add_column("absence", sa.Column("decided_by", sa.Uuid(), nullable=True))
    op.add_column(
        "absence", sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_foreign_key(
        op.f("fk_absence_decided_by_membership"),
        "absence",
        "membership",
        ["decided_by"],
        ["id"],
    )
    # Who answered a request, and when, are set together; a request waiting
    # has neither.
    op.create_check_constraint(
        op.f("ck_absence_decided"),
        "absence",
        "(decided_by IS NULL) = (decided_at IS NULL)"
        " AND (status <> 'pending' OR decided_at IS NULL)",
    )
    # The away requests on Needs you and Change requests.
    op.create_index(
        "ix_absence_home_id_pending",
        "absence",
        ["home_id"],
        unique=False,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    """Drop away requests: waiting and declined ones go, with their history."""
    op.execute(
        "DELETE FROM change_log WHERE entity = 'absence' AND entity_id IN "
        "(SELECT id FROM absence WHERE status IN ('pending', 'declined'))"
    )
    op.execute("DELETE FROM absence WHERE status IN ('pending', 'declined')")
    op.drop_index(
        "ix_absence_home_id_pending",
        table_name="absence",
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.drop_constraint(op.f("ck_absence_decided"), "absence", type_="check")
    op.drop_constraint(
        op.f("fk_absence_decided_by_membership"), "absence", type_="foreignkey"
    )
    op.drop_column("absence", "decided_at")
    op.drop_column("absence", "decided_by")
    op.drop_constraint(op.f("ck_absence_status"), "absence", type_="check")
    op.create_check_constraint(
        op.f("ck_absence_status"), "absence", f"status IN ({OLD_STATUSES})"
    )
