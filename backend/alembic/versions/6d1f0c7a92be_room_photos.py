"""room photos

Revision ID: 6d1f0c7a92be
Revises: 55f4a30f315e
Create Date: 2026-12-03 20:00:00.000000

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "6d1f0c7a92be"
down_revision: str | Sequence[str] | None = "55f4a30f315e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def move_photos(connection: sa.Connection) -> None:
    """Make each room's photo the first of its photos, removed rooms' too."""
    rooms = connection.execute(
        sa.text("SELECT id, home_id, photo_id FROM room WHERE photo_id IS NOT NULL")
    ).all()
    for room_id, home_id, photo_id in rooms:
        connection.execute(
            sa.text(
                "INSERT INTO room_photo (id, home_id, room_id, attachment_id) "
                "VALUES (:id, :home_id, :room_id, :photo_id)"
            ),
            {
                "id": uuid.uuid7(),
                "home_id": home_id,
                "room_id": room_id,
                "photo_id": photo_id,
            },
        )


def upgrade() -> None:
    """A room has several photos (B114)."""
    op.create_table(
        "room_photo",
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
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("attachment_id", sa.Uuid(), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["attachment_id"],
            ["attachment.id"],
            name=op.f("fk_room_photo_attachment_id_attachment"),
        ),
        sa.ForeignKeyConstraint(
            ["home_id"], ["home.id"], name=op.f("fk_room_photo_home_id_home")
        ),
        sa.ForeignKeyConstraint(
            ["room_id"], ["room.id"], name=op.f("fk_room_photo_room_id_room")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_room_photo")),
        sa.UniqueConstraint("attachment_id", name=op.f("uq_room_photo_attachment_id")),
    )
    op.create_index(
        "ix_room_photo_current",
        "room_photo",
        ["room_id"],
        unique=False,
        postgresql_where=sa.text("removed_at IS NULL"),
    )
    move_photos(op.get_bind())
    op.drop_constraint(op.f("fk_room_photo_id_attachment"), "room", type_="foreignkey")
    op.drop_column("room", "photo_id")


def downgrade() -> None:
    """Back to one photo per room: its oldest that wasn't removed."""
    op.add_column("room", sa.Column("photo_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_room_photo_id_attachment"), "room", "attachment", ["photo_id"], ["id"]
    )
    op.execute(
        "UPDATE room SET photo_id = (SELECT attachment_id FROM room_photo "
        "WHERE room_id = room.id AND removed_at IS NULL "
        "ORDER BY created_at, id LIMIT 1)"
    )
    op.drop_index(
        "ix_room_photo_current",
        table_name="room_photo",
        postgresql_where=sa.text("removed_at IS NULL"),
    )
    op.drop_table("room_photo")
