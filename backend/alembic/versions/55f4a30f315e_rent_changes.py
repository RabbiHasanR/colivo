"""rent changes

Revision ID: 55f4a30f315e
Revises: b907ef5b7866
Create Date: 2026-12-02 23:10:00.000000

"""

import uuid
from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "55f4a30f315e"
down_revision: str | Sequence[str] | None = "b907ef5b7866"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def applies_from(starts_on: date, *, first: bool) -> date:
    """The month a rules version's way of sharing applied from, as it was.

    A home's first rules applied at once, in their own month; a later version
    was in force on a month's 1st, so from the next month unless saved on one.
    """
    month = starts_on.replace(day=1)
    if first or starts_on == month:
        return month
    if month.month == 12:
        return date(month.year + 1, 1, 1)
    return date(month.year, month.month + 1, 1)


def move_rent_basis_to_months(connection: sa.Connection) -> None:
    """Give each home its ways of sharing by month; the last save of one wins."""
    versions = connection.execute(
        sa.text(
            "SELECT home_id, starts_on, rent_basis FROM home_rules_version "
            "ORDER BY home_id, starts_on"
        )
    )
    ways: dict[tuple[uuid.UUID, date], str] = {}
    seen: set[uuid.UUID] = set()
    for home_id, starts_on, rent_basis in versions:
        month = applies_from(starts_on, first=home_id not in seen)
        seen.add(home_id)
        ways[home_id, month] = rent_basis
    for (home_id, month), rent_basis in ways.items():
        connection.execute(
            sa.text(
                "INSERT INTO home_rent_basis (id, home_id, starts_on, rent_basis) "
                "VALUES (:id, :home_id, :month, :rent_basis)"
            ),
            {
                "id": uuid.uuid7(),
                "home_id": home_id,
                "month": month,
                "rent_basis": rent_basis,
            },
        )


def move_rent_basis_back(connection: sa.Connection) -> None:
    """Give each rules version the way its month used."""
    versions = connection.execute(
        sa.text(
            "SELECT id, home_id, starts_on FROM home_rules_version "
            "ORDER BY home_id, starts_on"
        )
    ).all()
    seen: set[uuid.UUID] = set()
    for version_id, home_id, starts_on in versions:
        month = applies_from(starts_on, first=home_id not in seen)
        seen.add(home_id)
        connection.execute(
            sa.text(
                "UPDATE home_rules_version SET rent_basis = ("
                "SELECT rent_basis FROM home_rent_basis "
                "WHERE home_id = :home_id AND starts_on <= :month "
                "ORDER BY starts_on DESC LIMIT 1) "
                "WHERE id = :id AND EXISTS (SELECT 1 FROM home_rent_basis "
                "WHERE home_id = :home_id AND starts_on <= :month)"
            ),
            {"id": version_id, "home_id": home_id, "month": month},
        )


def upgrade() -> None:
    """Rent changes say why, sharing rent has its own months, one address."""
    op.add_column("home_rent", sa.Column("reason", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_home_rent_reason"),
        "home_rent",
        "reason IS NULL OR char_length(btrim(reason)) BETWEEN 1 AND 200",
    )
    op.create_table(
        "home_rent_basis",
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
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("rent_basis", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "rent_basis IN ('by_room', 'equal')",
            name=op.f("ck_home_rent_basis_rent_basis"),
        ),
        sa.CheckConstraint(
            "extract(day FROM starts_on) = 1",
            name=op.f("ck_home_rent_basis_starts_on"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_home_rent_basis_home_id_home")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_home_rent_basis")),
        sa.UniqueConstraint(
            "home_id", "starts_on", name=op.f("uq_home_rent_basis_home_id")
        ),
    )
    move_rent_basis_to_months(op.get_bind())
    op.drop_constraint(
        op.f("ck_home_rules_version_rent_basis"), "home_rules_version", type_="check"
    )
    op.drop_column("home_rules_version", "rent_basis")
    # One address: an area was only asked for at sign-up (B90).
    op.execute("UPDATE home SET address = area WHERE address IS NULL")
    op.drop_constraint(op.f("ck_home_area"), "home", type_="check")
    op.drop_column("home", "area")


def downgrade() -> None:
    """Put the old columns back; an area's text stays in the address."""
    op.add_column("home", sa.Column("area", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_home_area"),
        "home",
        "area IS NULL OR char_length(btrim(area)) BETWEEN 1 AND 80",
    )
    op.add_column(
        "home_rules_version",
        sa.Column("rent_basis", sa.Text(), nullable=False, server_default="by_room"),
    )
    op.alter_column("home_rules_version", "rent_basis", server_default=None)
    op.create_check_constraint(
        op.f("ck_home_rules_version_rent_basis"),
        "home_rules_version",
        "rent_basis IN ('by_room', 'equal')",
    )
    move_rent_basis_back(op.get_bind())
    op.drop_table("home_rent_basis")
    op.drop_constraint(op.f("ck_home_rent_reason"), "home_rent", type_="check")
    op.drop_column("home_rent", "reason")
