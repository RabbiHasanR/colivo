"""given money

Revision ID: d050f41166c7
Revises: c925e91ce785
Create Date: 2026-12-15 21:37:36.305087

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d050f41166c7"
down_revision: str | Sequence[str] | None = "c925e91ce785"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Give money for groceries and hand the leftover back (Phase 4, group 5).

    Every saved entry is groceries or money put in, so every new CHECK holds.
    """
    op.drop_constraint(op.f("ck_entry_kind"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_kind"),
        "entry",
        "kind IN ('grocery', 'fund_in', 'give', 'handover')",
    )
    op.drop_constraint(op.f("ck_entry_shared_from"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_shared_from"), "entry", "shared_from IN ('held', 'given')"
    )
    op.create_check_constraint(
        op.f("ck_entry_two_people"),
        "entry",
        "kind NOT IN ('give', 'handover') OR holder_id <> member_id",
    )


def downgrade() -> None:
    """Back to groceries and money put in only.

    Gives and handovers, and their history, are deleted; groceries paid from
    money given become all pocket.
    """
    op.execute(
        "DELETE FROM change_log WHERE entity = 'entry' AND entity_id IN "
        "(SELECT id FROM entry WHERE kind IN ('give', 'handover'))"
    )
    op.execute("DELETE FROM entry WHERE kind IN ('give', 'handover')")
    op.drop_constraint(op.f("ck_entry_two_people"), "entry", type_="check")
    op.execute(
        "UPDATE entry SET pocket_part = amount, shared_from = NULL, fund_id = NULL"
        " WHERE shared_from = 'given'"
    )
    op.drop_constraint(op.f("ck_entry_shared_from"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_shared_from"), "entry", "shared_from IN ('held')"
    )
    op.drop_constraint(op.f("ck_entry_kind"), "entry", type_="check")
    op.create_check_constraint(
        op.f("ck_entry_kind"), "entry", "kind IN ('grocery', 'fund_in')"
    )
