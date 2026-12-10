import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlmodel import Field

from app.core.models import TableBase, check_in, short_text_check
from app.modules.accounts.constants import ID_NUMBER_MAX


class Role(StrEnum):
    """A member's role in their home (specs/data-model.md → Roles)."""

    OWNER = "owner"
    MANAGER = "manager"
    MEMBER = "member"


# The owner and managers: they run the home and see its private details.
STAFF = (Role.OWNER, Role.MANAGER)


class MembershipStatus(StrEnum):
    """Whether a member may log in now."""

    ACTIVE = "active"
    INACTIVE = "inactive"


class Person(TableBase, table=True):
    """A log-in identity, shared across homes; nothing about life in a home."""

    __table_args__ = (
        UniqueConstraint("phone"),
        UniqueConstraint("email"),
        CheckConstraint("phone IS NOT NULL OR email IS NOT NULL", name="contact"),
        CheckConstraint(r"phone ~ '^\+[1-9][0-9]{7,14}$'", name="phone"),
        CheckConstraint("email = lower(email)", name="email"),
    )

    phone: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]
    email: str | None = Field(default=None, sa_type=Text)  # pyright: ignore[reportArgumentType]


class Membership(TableBase, table=True):
    """A person in one home. Everything in a home points here, not to person."""

    __table_args__ = (
        short_text_check("name"),
        check_in("role", Role),
        check_in("status", MembershipStatus),
        # The owner is always active (FR-63).
        CheckConstraint("role <> 'owner' OR status = 'active'", name="owner_active"),
        # One membership per person per home: a returning member is reactivated.
        UniqueConstraint("home_id", "person_id"),
        # Names unique among a home's active members, any letter case (FR-04).
        Index(
            "uq_membership_active_name",
            "home_id",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        # Exactly one owner per home (FR-63).
        Index(
            "uq_membership_one_owner",
            "home_id",
            unique=True,
            postgresql_where=text("role = 'owner'"),
        ),
        # A person's memberships, any status: their active homes (Phase 1b),
        # and whether they are in another home at all (Phase 1c).
        Index("ix_membership_person_id", "person_id"),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    person_id: uuid.UUID = Field(foreign_key="person.id")
    name: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    role: Role = Field(default=Role.MEMBER, sa_type=Text)  # pyright: ignore[reportArgumentType]
    status: MembershipStatus = Field(
        default=MembershipStatus.ACTIVE,
        sa_type=Text,  # pyright: ignore[reportArgumentType]
    )
    # Who added them ("Added by Rabbi Hasan"); None for the owner.
    created_by: uuid.UUID | None = Field(default=None, foreign_key="membership.id")
    # The first log-in check (FR-86) is shown until this is set.
    details_checked_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
    # Their profile photo in this home (FR-59, FR-86); initials without one.
    photo_id: uuid.UUID | None = Field(default=None, foreign_key="attachment.id")
    # False when they turn the home's default meals off for themselves (B46).
    uses_home_meal_default: bool = Field(
        default=True, sa_column_kwargs={"server_default": "true"}
    )


class MembershipPeriod(TableBase, table=True):
    """A stay: when a member lives in the home and is charged (FR-92)."""

    __table_args__ = (
        CheckConstraint("ends_on IS NULL OR ends_on >= starts_on", name="ends_on"),
        # At most one open stay per member.
        Index(
            "uq_membership_period_open",
            "membership_id",
            unique=True,
            postgresql_where=text("ends_on IS NULL"),
        ),
        # A member's stays, in date order (Phase 3b's Stays card).
        Index(
            "ix_membership_period_home_id_membership_id_starts_on",
            "home_id",
            "membership_id",
            "starts_on",
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    starts_on: date
    ends_on: date | None = None


class IdDocType(StrEnum):
    """The kinds of ID a member can give (FR-60)."""

    NID = "nid"
    PASSPORT = "passport"
    DRIVING_LICENCE = "driving_licence"
    BIRTH_CERTIFICATE = "birth_certificate"
    STUDENT_ID = "student_id"


class IdDocument(TableBase, table=True):
    """A member's ID (FR-60, FR-61); replacing one keeps the old, replaced.

    Seen only by the owner, managers and the member themselves.
    """

    __table_args__ = (
        check_in("doc_type", IdDocType),
        short_text_check("number", max_length=ID_NUMBER_MAX),
        # A passport has one photo page; every other ID has a back.
        CheckConstraint("back_id IS NOT NULL OR doc_type = 'passport'", name="back"),
        # One current ID per member; "ID missing" when there is none.
        Index(
            "uq_id_document_current",
            "membership_id",
            unique=True,
            postgresql_where=text("replaced_at IS NULL"),
        ),
    )

    home_id: uuid.UUID = Field(foreign_key="home.id")
    membership_id: uuid.UUID = Field(foreign_key="membership.id")
    doc_type: IdDocType = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    number: str = Field(sa_type=Text)  # pyright: ignore[reportArgumentType]
    front_id: uuid.UUID = Field(foreign_key="attachment.id")
    back_id: uuid.UUID | None = Field(default=None, foreign_key="attachment.id")
    replaced_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # pyright: ignore[reportArgumentType]
    )
