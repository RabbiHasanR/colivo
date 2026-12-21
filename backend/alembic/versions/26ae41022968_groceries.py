"""groceries

Revision ID: 26ae41022968
Revises: d302aecf25f0
Create Date: 2026-12-14 17:57:29.057185

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "26ae41022968"
down_revision: str | Sequence[str] | None = "d302aecf25f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_PURPOSES = (
    "'profile_photo', 'id_document', 'contact_photo', 'contact_document', "
    "'home_photo', 'room_photo'"
)
NEW_PURPOSES = f"{OLD_PURPOSES}, 'receipt'"
OLD_ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', 'meal_session', "
    "'meal_entry', 'meal_session_day', 'meal_change_request', 'meal_default', "
    "'absence'"
)
NEW_ENTITIES = f"{OLD_ENTITIES}, 'entry'"
REJECT_REASONS = (
    "'amount_mismatch', 'receipt_unclear', 'not_received', 'wrong_purpose', 'other'"
)


def upgrade() -> None:
    """Groceries from your own pocket: the ledger's first entries (Phase 4, group 2)."""
    op.create_table(
        "entry",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("home_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("pocket_part", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("receipt_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("reject_note", sa.Text(), nullable=True),
        sa.CheckConstraint("kind IN ('grocery')", name=op.f("ck_entry_kind")),
        sa.CheckConstraint(
            "status IN ('waiting', 'confirmed', 'rejected', 'withdrawn')",
            name=op.f("ck_entry_status"),
        ),
        sa.CheckConstraint(
            f"reject_reason IN ({REJECT_REASONS})",
            name=op.f("ck_entry_reject_reason"),
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_entry_amount")),
        sa.CheckConstraint(
            "pocket_part >= 0 AND pocket_part <= amount",
            name=op.f("ck_entry_pocket_part"),
        ),
        sa.CheckConstraint(
            "note IS NULL OR char_length(btrim(note)) BETWEEN 1 AND 200",
            name=op.f("ck_entry_note"),
        ),
        sa.CheckConstraint(
            "reject_note IS NULL OR char_length(btrim(reject_note)) BETWEEN 1 AND 200",
            name=op.f("ck_entry_reject_note"),
        ),
        # Groceries always have a receipt (FR-74).
        sa.CheckConstraint(
            "kind <> 'grocery' OR receipt_id IS NOT NULL",
            name=op.f("ck_entry_receipt"),
        ),
        sa.CheckConstraint(
            "(decided_by IS NULL) = (decided_at IS NULL)",
            name=op.f("ck_entry_decided"),
        ),
        sa.CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)",
            name=op.f("ck_entry_rejected"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["membership.id"],
            name=op.f("fk_entry_created_by_membership"),
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["membership.id"],
            name=op.f("fk_entry_decided_by_membership"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_entry_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["membership.id"],
            name=op.f("fk_entry_member_id_membership"),
        ),
        sa.ForeignKeyConstraint(
            ["receipt_id"],
            ["attachment.id"],
            name=op.f("fk_entry_receipt_id_attachment"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entry")),
        # One receipt, one entry.
        sa.UniqueConstraint("receipt_id", name=op.f("uq_entry_receipt_id")),
    )
    # The cost per meal and the Expenses total: a month's confirmed groceries.
    op.create_index(
        "ix_entry_confirmed",
        "entry",
        ["home_id", "kind", "occurred_on"],
        unique=False,
        postgresql_where=sa.text("status = 'confirmed'"),
    )
    # Needs you and the Waiting rows.
    op.create_index(
        "ix_entry_waiting",
        "entry",
        ["home_id"],
        unique=False,
        postgresql_where=sa.text("status = 'waiting'"),
    )
    # A member's own entries.
    op.create_index(
        "ix_entry_home_id_member_id_occurred_on",
        "entry",
        ["home_id", "member_id", "occurred_on"],
        unique=False,
    )
    op.drop_constraint(op.f("ck_attachment_purpose"), "attachment", type_="check")
    op.create_check_constraint(
        op.f("ck_attachment_purpose"), "attachment", f"purpose IN ({NEW_PURPOSES})"
    )
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({NEW_ENTITIES})"
    )


def downgrade() -> None:
    """Drop groceries: entries, their history and their receipts' rows go.

    The receipts' files stay in the bucket; nothing points to them any more.
    """
    op.execute("DELETE FROM change_log WHERE entity = 'entry'")
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({OLD_ENTITIES})"
    )
    op.drop_table("entry")
    op.execute("DELETE FROM attachment WHERE purpose = 'receipt'")
    op.drop_constraint(op.f("ck_attachment_purpose"), "attachment", type_="check")
    op.create_check_constraint(
        op.f("ck_attachment_purpose"), "attachment", f"purpose IN ({OLD_PURPOSES})"
    )
