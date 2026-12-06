import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlmodel import Field

from app.core.models import TableBase, check_in, short_text_check
from app.modules.contacts.constants import (
    ACCOUNT_REF_MAX,
    CONTACT_NAME_MAX,
    LABEL_MAX,
    NOTE_MAX,
)


class HomeContactKind(StrEnum):
    """Who a contact is to the home (FR-109)."""

    LANDLORD = "landlord"
    COOK = "cook"
    INTERNET = "internet"
    ELECTRICITY = "electricity"
    GAS = "gas"
    CARETAKER = "caretaker"
    OTHER = "other"


class MethodKind(StrEnum):
    """How a contact is reached."""

    PHONE = "phone"
    EMAIL = "email"


class Contact(TableBase, table=True):
    """Someone the home deals with: landlord, cook, providers (FR-109).

    Never deleted: one who stops working with the home gets ``ended_on``
    and moves to Past contacts (FR-110).
    """

    __table_args__ = (
        check_in("kind", HomeContactKind),
        short_text_check("name", max_length=CONTACT_NAME_MAX),
        short_text_check("account_ref", optional=True, max_length=ACCOUNT_REF_MAX),
        short_text_check("note", optional=True, max_length=NOTE_MAX),
        CheckConstraint("ended_on IS NULL OR ended_on >= started_on", name="ended_on"),
        # One active landlord per home (FR-109).
        Index(
            "uq_contact_active_landlord",
            "home_id",
            unique=True,
            postgresql_where=text("kind = 'landlord' AND ended_on IS NULL"),
        ),
        # Current and Past contacts.
        Index("ix_contact_home_id_ended_on", "home_id", "ended_on"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    kind: HomeContactKind = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    name: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    # "Account or customer ID"; not `account_id`, which would read as a key.
    account_ref: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    note: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    started_on: date
    ended_on: date | None = None
    # Their photo (FR-109); members see it, except the landlord's.
    photo_id: uuid.UUID | None = Field(default=None, foreign_key="attachment.id")


class ContactMethod(TableBase, table=True):
    """One phone or email of a contact; one primary of each kind."""

    __table_args__ = (
        check_in("kind", MethodKind),
        # Checked like log-ins: phones in E.164, emails in lower case.
        CheckConstraint(
            r"(kind = 'phone' AND value ~ '^\+[1-9][0-9]{7,14}$') "
            "OR (kind = 'email' AND value = lower(value))",
            name="value",
        ),
        short_text_check("label", optional=True, max_length=LABEL_MAX),
        # One primary phone and one primary email per contact (FR-109).
        Index(
            "uq_contact_method_primary",
            "contact_id",
            "kind",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        Index("ix_contact_method_contact_id", "contact_id"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    contact_id: uuid.UUID = Field(foreign_key="contact.id")
    kind: MethodKind = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    value: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    label: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    is_primary: bool = Field(
        default=False,
        sa_type=Boolean,  # pyright: ignore[reportArgumentType]
        sa_column_kwargs={"server_default": false()},
    )


class ContactDocument(TableBase, table=True):
    """A contact's document (FR-109, FR-112): the owner and managers see it.

    Removing one sets ``removed_at``; the row and the file stay (B47).
    """

    __table_args__ = (
        # A file belongs to one record.
        UniqueConstraint("attachment_id"),
        Index(
            "ix_contact_document_current",
            "contact_id",
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    contact_id: uuid.UUID = Field(foreign_key="contact.id")
    attachment_id: uuid.UUID = Field(foreign_key="attachment.id")
    removed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
