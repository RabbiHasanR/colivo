"""fund cash

Revision ID: c925e91ce785
Revises: 7227775558b6
Create Date: 2026-12-14 22:22:08.810192

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c925e91ce785"
down_revision: str | Sequence[str] | None = "7227775558b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Money put in and spending from a fund (Phase 4, group 4).

    Every saved entry is groceries from the pocket: no shared part, no fund,
    no holder, so every new CHECK holds.
    """
    op.add_column("entry", sa.Column("shared_from", sa.Text(), nullable=True))
    op.add_column("entry", sa.Column("fund_id", sa.Uuid(), nullable=True))
    op.add_column("entry", sa.Column("holder_id", sa.Uuid(), nullable=True))
    op.create_index("ix_entry_home_id_fund_id", "entry", ["home_id", "fund_id"])
    op.create_foreign_key(
        op.f("fk_entry_holder_id_membership"),
        "entry",
        "membership",
        ["holder_id"],
        ["id"],
    )
    op.create_foreign_key(
        op.f("fk_entry_fund_id_fund"), "entry", "fund", ["fund_id"], ["id"]
    )
    op.drop_constraint(op.f("ck_entry_kind"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_kind"), "entry", "kind IN ('grocery', 'fund_in')"
    )
    op.drop_constraint(op.f("ck_entry_receipt"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_receipt"),
        "entry",
        "kind NOT IN ('grocery', 'fund_in') OR receipt_id IS NOT NULL",
    )
    op.create_check_constraint(
        op.f("ck_entry_shared_from"), "entry", "shared_from IN ('held')"
    )
    op.create_check_constraint(
        op.f("ck_entry_shared"),
        "entry",
        "(shared_from IS NULL) = (pocket_part = amount)",
    )
    op.create_check_constraint(
        op.f("ck_entry_fund"),
        "entry",
        "(kind = 'grocery' AND (fund_id IS NULL) = (shared_from IS NULL))"
        " OR (kind <> 'grocery' AND fund_id IS NOT NULL)",
    )
    op.create_check_constraint(
        op.f("ck_entry_holder"), "entry", "(kind = 'grocery') = (holder_id IS NULL)"
    )


def downgrade() -> None:
    """Back to groceries from the pocket only.

    Money put in, and its history, is deleted; groceries paid from a fund
    become all pocket, as group 2 knew them.
    """
    op.execute(
        "DELETE FROM change_log WHERE entity = 'entry' AND entity_id IN "
        "(SELECT id FROM entry WHERE kind = 'fund_in')"
    )
    op.execute("DELETE FROM entry WHERE kind = 'fund_in'")
    op.drop_constraint(op.f("ck_entry_holder"), "entry", type_="check")
    op.drop_constraint(op.f("ck_entry_fund"), "entry", type_="check")
    op.drop_constraint(op.f("ck_entry_shared"), "entry", type_="check")
    op.drop_constraint(op.f("ck_entry_shared_from"), "entry", type_="check")
    op.execute("UPDATE entry SET pocket_part = amount WHERE pocket_part <> amount")
    op.drop_constraint(op.f("ck_entry_receipt"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_receipt"), "entry", "kind <> 'grocery' OR receipt_id IS NOT NULL"
    )
    op.drop_constraint(op.f("ck_entry_kind"), "entry", type_="check")
    op.create_check_constraint(op.f("ck_entry_kind"), "entry", "kind IN ('grocery')")
    op.drop_constraint(op.f("fk_entry_fund_id_fund"), "entry", type_="foreignkey")
    op.drop_constraint(
        op.f("fk_entry_holder_id_membership"), "entry", type_="foreignkey"
    )
    op.drop_index("ix_entry_home_id_fund_id", table_name="entry")
    op.drop_column("entry", "holder_id")
    op.drop_column("entry", "fund_id")
    op.drop_column("entry", "shared_from")
