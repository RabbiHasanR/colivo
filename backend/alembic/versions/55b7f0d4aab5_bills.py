"""bills

Revision ID: 55b7f0d4aab5
Revises: f281df520585
Create Date: 2026-12-22 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "55b7f0d4aab5"
down_revision: str | Sequence[str] | None = "f281df520585"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ENTITIES = (
    "'membership', 'membership_period', 'room', 'room_assignment', "
    "'home_rules_version', 'home', 'contact', 'bill_category', 'meal_session', "
    "'meal_entry', 'meal_session_day', 'meal_change_request', 'meal_default', "
    "'absence', 'entry', 'fund_keeper'"
)
NEW_ENTITIES = f"{OLD_ENTITIES}, 'bill'"


def upgrade() -> None:
    """Bills the home owes, and bills paid (Phase 5, group 3).

    Every saved entry is groceries, money put in, given or handed over, with
    the new columns empty, so every new and widened CHECK holds.
    """
    op.create_table(
        "bill",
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
        sa.Column("bill_category_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("amount > 0", name=op.f("ck_bill_amount")),
        sa.CheckConstraint("EXTRACT(DAY FROM month) = 1", name=op.f("ck_bill_month")),
        sa.CheckConstraint(
            "note IS NULL OR char_length(btrim(note)) BETWEEN 1 AND 200",
            name=op.f("ck_bill_note"),
        ),
        sa.ForeignKeyConstraint(
            ["bill_category_id"],
            ["bill_category.id"],
            name=op.f("fk_bill_bill_category_id_bill_category"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["membership.id"],
            name=op.f("fk_bill_created_by_membership"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_bill_home_id_home")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill")),
    )
    op.create_index(
        "ix_bill_home_id_month",
        "bill",
        ["home_id", "month"],
        unique=False,
        postgresql_where=sa.text("removed_at IS NULL"),
    )
    op.add_column("entry", sa.Column("bill_category_id", sa.Uuid(), nullable=True))
    op.add_column("entry", sa.Column("bill_id", sa.Uuid(), nullable=True))
    op.add_column("entry", sa.Column("paid_to_contact_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_entry_bill_category_id_bill_category"),
        "entry",
        "bill_category",
        ["bill_category_id"],
        ["id"],
    )
    op.create_foreign_key(
        op.f("fk_entry_bill_id_bill"), "entry", "bill", ["bill_id"], ["id"]
    )
    op.create_foreign_key(
        op.f("fk_entry_paid_to_contact_id_contact"),
        "entry",
        "contact",
        ["paid_to_contact_id"],
        ["id"],
    )
    op.create_index(
        "ix_entry_bill_id",
        "entry",
        ["bill_id"],
        unique=False,
        postgresql_where=sa.text("bill_id IS NOT NULL"),
    )
    replace_check("kind", "kind IN ('grocery', 'fund_in', 'give', 'handover', 'bill')")
    replace_check(
        "fund",
        "(kind IN ('grocery', 'bill')"
        " AND (fund_id IS NULL) = (shared_from IS NULL))"
        " OR (kind NOT IN ('grocery', 'bill') AND fund_id IS NOT NULL)",
    )
    replace_check("holder", "(kind IN ('grocery', 'bill')) = (holder_id IS NULL)")
    replace_check(
        "receipt",
        "kind NOT IN ('grocery', 'fund_in', 'bill') OR receipt_id IS NOT NULL",
    )
    op.create_check_constraint(
        op.f("ck_entry_bill_category"),
        "entry",
        "(kind = 'bill') = (bill_category_id IS NOT NULL)",
    )
    op.create_check_constraint(
        op.f("ck_entry_bill_kind"), "entry", "bill_id IS NULL OR kind = 'bill'"
    )
    op.create_check_constraint(
        op.f("ck_entry_paid_to_kind"),
        "entry",
        "paid_to_contact_id IS NULL OR kind = 'bill'",
    )
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({NEW_ENTITIES})"
    )


def downgrade() -> None:
    """Back to Phase 5 group 2: no bills.

    Bills paid and bills owed, and their history, are deleted.
    """
    op.execute(
        "DELETE FROM change_log WHERE entity = 'bill' OR (entity = 'entry'"
        " AND entity_id IN (SELECT id FROM entry WHERE kind = 'bill'))"
    )
    op.execute("DELETE FROM entry WHERE kind = 'bill'")
    op.drop_constraint(op.f("ck_change_log_entity"), "change_log", type_="check")
    op.create_check_constraint(
        op.f("ck_change_log_entity"), "change_log", f"entity IN ({OLD_ENTITIES})"
    )
    for name in ("paid_to_kind", "bill_kind", "bill_category"):
        op.drop_constraint(op.f(f"ck_entry_{name}"), "entry", type_="check")
    replace_check(
        "receipt", "kind NOT IN ('grocery', 'fund_in') OR receipt_id IS NOT NULL"
    )
    replace_check("holder", "(kind = 'grocery') = (holder_id IS NULL)")
    replace_check(
        "fund",
        "(kind = 'grocery' AND (fund_id IS NULL) = (shared_from IS NULL))"
        " OR (kind <> 'grocery' AND fund_id IS NOT NULL)",
    )
    replace_check("kind", "kind IN ('grocery', 'fund_in', 'give', 'handover')")
    op.drop_index(
        "ix_entry_bill_id",
        table_name="entry",
        postgresql_where=sa.text("bill_id IS NOT NULL"),
    )
    op.drop_constraint(
        op.f("fk_entry_paid_to_contact_id_contact"), "entry", type_="foreignkey"
    )
    op.drop_constraint(op.f("fk_entry_bill_id_bill"), "entry", type_="foreignkey")
    op.drop_constraint(
        op.f("fk_entry_bill_category_id_bill_category"), "entry", type_="foreignkey"
    )
    op.drop_column("entry", "paid_to_contact_id")
    op.drop_column("entry", "bill_id")
    op.drop_column("entry", "bill_category_id")
    op.drop_index(
        "ix_bill_home_id_month",
        table_name="bill",
        postgresql_where=sa.text("removed_at IS NULL"),
    )
    op.drop_table("bill")


def replace_check(name: str, condition: str) -> None:
    """Swap entry's CHECK ck_entry_<name> for one with condition."""
    op.drop_constraint(op.f(f"ck_entry_{name}"), "entry", type_="check")
    op.create_check_constraint(op.f(f"ck_entry_{name}"), "entry", condition)
