import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, StringConstraints, model_validator

from app.core.notifier import Channel
from app.core.schemas import ShortText
from app.modules.accounts.constants import ID_NUMBER_MAX
from app.modules.accounts.contact import ContactIn, EmailIn, PhoneIn
from app.modules.accounts.models import IdDocType, MembershipStatus, Role
from app.modules.files.schemas import PhotoIn
from app.modules.homes.schemas import Address, RoomRefOut
from app.modules.meals.schemas import GuestMeals, OwnMeals

# Shared with every record that has a photo (Phase 2).
__all__ = ["PhotoIn"]


class CodeErrorReason(StrEnum):
    """Why a one-time code, or a new one, was refused (FR-94)."""

    WRONG = "wrong"
    EXPIRED = "expired"
    LOCKED = "locked"
    HOURLY_LIMIT = "hourly_limit"


class CodeErrorOut(BaseModel):
    """The ``data`` of a refused code: why, and what the person can do next."""

    reason: CodeErrorReason
    tries_left: int | None = None
    retry_in_seconds: int | None = None


class CodeRequestIn(BaseModel):
    """Ask for a one-time code for a phone or email."""

    contact: ContactIn


class CodeSentOut(BaseModel):
    """How the code was sent and how long it works; the same for any contact."""

    channel: Channel
    expires_in_seconds: int


class LogInIn(BaseModel):
    """Log in with a phone or email and the code sent to it."""

    contact: ContactIn
    code: str


class ContactKind(StrEnum):
    """Which way to log in a change is about: the phone or the email."""

    PHONE = "phone"
    EMAIL = "email"


class ContactChangeIn(BaseModel):
    """A new phone or email to log in with, and the code sent to it (Phase 1c)."""

    contact: ContactIn
    code: str


class SignUpIn(BaseModel):
    """The owner's sign-up: who they are, their code and their new home."""

    contact: ContactIn
    code: str
    name: ShortText
    home_name: ShortText
    address: Address | None = None
    first_month: date
    lives_here: bool


IdNumber = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=ID_NUMBER_MAX),
]


class IdDocumentIn(BaseModel):
    """A member's ID: its type and number, and the uploaded front and back.

    The back may be left out for a passport only.
    """

    doc_type: IdDocType
    number: IdNumber
    front_id: uuid.UUID
    back_id: uuid.UUID | None = None


class IdDocumentOut(BaseModel):
    """A member's current ID document, with 5-minute links to its images."""

    id: uuid.UUID
    doc_type: IdDocType
    number: str
    front_url: str
    # None for a passport, which needs no back.
    back_url: str | None
    # When it was saved ("uploaded").
    created_at: datetime


class MemberIn(BaseModel):
    """Add a member: who, how to reach them, from when, and their role."""

    name: ShortText
    contact: ContactIn
    joined_on: date
    role: Literal[Role.MEMBER, Role.MANAGER] = Role.MEMBER
    # The room they live in from their first month, or this one when they
    # joined before it (B123); none if unset.
    room_id: uuid.UUID | None = None
    # Their ID, if the owner or manager has it now (FR-60, optional).
    id_document: IdDocumentIn | None = None


class MemberUpdateIn(BaseModel):
    """Change a member's details; leave out what stays the same.

    A phone or an email sent as null is removed (B133).
    """

    name: ShortText | None = None
    joined_on: date | None = None
    phone: PhoneIn | None = None
    email: EmailIn | None = None


class MeUpdateIn(BaseModel):
    """Fix your own name; sending it also finishes the first log-in check."""

    name: ShortText


class RoleIn(BaseModel):
    """Give or take away the Manager role; the owner's role never changes."""

    role: Literal[Role.MEMBER, Role.MANAGER]


class DeactivateIn(BaseModel):
    """Deactivate a member from a date: today or earlier (FR-92)."""

    on: date
    reason: str | None = None


class ReactivateIn(BaseModel):
    """Reactivate a member from the date charges start again (FR-92)."""

    on: date


class MemberOut(BaseModel):
    """A member of the home, for the owner and managers' members list."""

    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    role: Role
    status: MembershipStatus
    joined_on: date | None
    # The room they live in now (Phase 2); None for none.
    room: RoomRefOut | None
    # The room they have a plan to live in from next month (B124); None: none.
    coming_room: RoomRefOut | None
    # The first month (its 1st) their room may change from (B123); None: they
    # don't live here.
    move_from: date | None
    # With no room: whether the owner included them in the rent (B128).
    shares_rent: bool
    # Whether the owner or manager reading it may change their phone or email
    # (Phase 1c); never says why, so no other home is revealed.
    contact_editable: bool
    # Their current ID's type (Phase 2); None: "ID missing".
    id_document_type: IdDocType | None
    # A 5-minute link to their profile photo (Phase 2); None: initials.
    photo_url: str | None
    # Their last away day when away today (Phase 3c, B19); None: not away.
    away_until: date | None
    # The money they still have of the funds (Phase 4, B32): until it is ৳0
    # they can't be deactivated or lose the Manager role.
    still_holds: Decimal


class MemberPublicOut(BaseModel):
    """A member as every member sees them: no ID document or status (B80).

    Phase 3b: their phone and email too, for the current members.
    """

    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    role: Role
    joined_on: date | None
    room: RoomRefOut | None
    photo_url: str | None
    # Their last away day when away today (Phase 3c, B19); None: not away.
    away_until: date | None


class MePersonOut(BaseModel):
    """The logged-in person's log-in identity: their phone and email."""

    phone: str | None
    email: str | None


class MeMembershipOut(BaseModel):
    """The logged-in person's membership of their home."""

    id: uuid.UUID
    name: str
    role: Role
    status: MembershipStatus
    joined_on: date | None = None
    # Who added them ("Added by Rabbi Hasan"); None for the owner.
    added_by_name: str | None = None
    # Whether the first log-in check is done (FR-86).
    details_checked: bool = False
    # The room they live in now (Phase 2), for My profile and the first check.
    room: RoomRefOut | None = None
    # Their current ID's type (B94); None: "ID missing".
    id_document_type: IdDocType | None = None
    # A 5-minute link to their profile photo (Phase 2); None: initials.
    photo_url: str | None = None


class MeHomeOut(BaseModel):
    """The logged-in person's home."""

    id: uuid.UUID
    code: str
    name: str
    address: str | None
    first_month: date
    # Every setup step done: Home stops asking for the checklist (B65).
    setup_done: bool


class HomeChoiceOut(BaseModel):
    """One of the person's active homes, for choosing or switching homes."""

    id: uuid.UUID
    name: str
    address: str | None
    # The person's role in that home.
    role: Role


class MeOut(BaseModel):
    """Who is logged in, and in which home, and the homes to switch to."""

    person: MePersonOut
    membership: MeMembershipOut
    home: MeHomeOut
    # Their other active homes; empty for someone in one home (B96).
    other_homes: list[HomeChoiceOut]


class LogInOut(BaseModel):
    """The answer to a log-in: ``me`` for one home, or the homes to choose from.

    The other one is None: nothing is sent twice (B96).
    """

    me: MeOut | None = None
    homes: list[HomeChoiceOut] | None = None


class HomeRefusalReason(StrEnum):
    """Why a request was refused for the home it named (Phase 1b)."""

    # The person is in several homes and the request named none.
    CHOOSE_HOME = "choose_home"
    # The named home isn't one the person is active in now.
    NOT_IN_HOME = "not_in_home"


class HomeRefusalOut(BaseModel):
    """The ``data`` of a 409 "Choose a home" or 403 "no longer a member"."""

    reason: HomeRefusalReason


class StayOut(BaseModel):
    """A stay: from ``starts_on`` to the day they left, or open (Phase 3b)."""

    id: uuid.UUID
    starts_on: date
    ends_on: date | None


class StaysOut(BaseModel):
    """A member's stays, latest first, and whether the viewer may change them."""

    editable: bool
    stays: list[StayOut]


class StayMealIn(BaseModel):
    """A member's own and guest meals on a day a stay correction adds."""

    served_on: date
    meal_session_id: uuid.UUID
    own: OwnMeals = Decimal(0)
    guests: GuestMeals = Decimal(0)


class StayMealsIn(BaseModel):
    """The meals of the days that come back; any day or session left out is 0.

    Required, so whoever undoes a leaving says what was eaten, if only
    "nothing" (an empty list).
    """

    meals: list[StayMealIn]


class StayChangeIn(BaseModel):
    """A stay's new start, or the new day they left; at least one (Phase 3b)."""

    starts_on: date | None = None
    ends_on: date | None = None
    # What they ate on the days it adds; any day or session left out is 0.
    meals: list[StayMealIn] = []

    @model_validator(mode="after")
    def check_a_date(self) -> Self:
        """Refuse a change with no date in it (B14)."""
        if self.starts_on is None and self.ends_on is None:
            raise ValueError("Give the new start, or the day they left.")
        return self


class StaysChange(StaysOut):
    """A member's stays after a correction, with what happened to their meals."""

    # Meals in total, own and guests.
    meals_written: Decimal
    meals_removed: Decimal


class StaysChangedOut(StaysChange):
    """A stay correction's answer: also the member, as the members list has them.

    Their join date, status and room can follow their stays, so the page
    updates them from here, with no second read.
    """

    member: MemberOut
