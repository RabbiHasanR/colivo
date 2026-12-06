import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.schemas import Money, ShortText
from app.modules.contacts.schemas import ContactOut
from app.modules.files.schemas import AttachmentIds, PhotoOut
from app.modules.homes.constants import (
    ADDRESS_MAX,
    RENT_REASON_MAX,
    ROOM_BEDS_MAX,
    ROOM_NAME_MAX,
    RULE_MONTHS_MAX,
)
from app.modules.homes.models import RentBasis, RentGapPolicy, RentSplit

RoomName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=ROOM_NAME_MAX),
]
Beds = Annotated[int, Field(ge=1, le=ROOM_BEDS_MAX)]
Address = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=ADDRESS_MAX),
]
RentReason = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=RENT_REASON_MAX),
]
RuleMonths = Annotated[int, Field(ge=0, le=RULE_MONTHS_MAX)]


class SetupStep(BaseModel):
    """One step of the new-home checklist (FR-95)."""

    key: str
    done: bool


class SetupOut(BaseModel):
    """The new-home checklist, in order."""

    steps: list[SetupStep]


class RoomPersonIn(BaseModel):
    """Someone living in the home to put in a room, from a month (B119, B123)."""

    membership_id: uuid.UUID
    starts_on: date


class RoomIn(BaseModel):
    """A new room: its name, total rent and beds (FR-02).

    Rent may be left out when the home shares rent equally: it is ৳0 (B53).
    Its photos (finished uploads) and people are saved with it (B116, B121).
    """

    name: RoomName
    rent: Money = Decimal("0.00")
    beds: Beds
    photo_ids: AttachmentIds = []
    people: list[RoomPersonIn] = []


class RoomPatch(BaseModel):
    """Changes to a room; a rent change corrects its current rent."""

    name: RoomName | None = None
    rent: Money | None = None
    beds: Beds | None = None


class RoomAssignIn(BaseModel):
    """Put a member in a room from a month's 1st; no room takes them out (B123)."""

    room_id: uuid.UUID | None
    starts_on: date


class RoomLeaveIn(BaseModel):
    """Remove someone from a room, from a month's 1st (B126).

    Only the owner may let them go on sharing the rent with no room (B128).
    """

    starts_on: date
    shares_rent: bool = False


class RentShareIn(BaseModel):
    """Whether a member with no room shares the rent, from this month (B128)."""

    shares_rent: bool


class RoomRefOut(BaseModel):
    """A member's room: since when, and when they leave it, if that is planned."""

    id: uuid.UUID
    name: str
    since: date
    # The first day they no longer live there; None: no end planned.
    leaves_on: date | None


class RoomPersonOut(BaseModel):
    """Someone in a room: since or from when, and when they leave, if planned."""

    membership_id: uuid.UUID
    name: str
    since: date
    leaves_on: date | None
    # A 5-minute link to their profile photo; None: initials.
    photo_url: str | None


class RoomOut(BaseModel):
    """A room, who is in it, and what each of them pays (FR-03)."""

    id: uuid.UUID
    name: str
    rent: Decimal
    beds: int
    people: list[RoomPersonOut]
    # Who has a plan to live in it, from the next month (B124).
    coming: list[RoomPersonOut]
    # Rent ÷ people in it, to the paisa; None while nobody is in it.
    each_pays: Decimal | None
    # The room's photos, oldest first (B114), each with a 5-minute link.
    photos: list[PhotoOut]


class RentBasisChangeOut(BaseModel):
    """A new way of sharing rent, waiting for its month (from the next 1st)."""

    rent_basis: RentBasis
    starts_on: date


class RoomsOut(BaseModel):
    """The home's rooms, A to Z, and the All rooms row."""

    rooms: list[RoomOut]
    people: int
    rent_total: Decimal
    # The landlord's rent and rooms' total - it (negative: members pay less);
    # None until the landlord's rent is set (US-C5).
    landlord_rent: Decimal | None
    rent_gap: Decimal | None
    # How this month's rent is shared (BR-3) and a new way from the next
    # 1st; the members who share it; and under Equal what each pays: the
    # landlord's rent ÷ them (None without that rent, or with nobody).
    rent_basis: RentBasis
    rent_basis_change: RentBasisChangeOut | None
    members: int
    share: Decimal | None
    # Of them, under Equal, those with no room, by name (B128).
    sharers_without_room: list[str]
    # The months (their 1st) a room may be joined or left from (B123).
    room_months: list[date]
    # The most photos a room can have (B114).
    room_photos_max: int


class HomeRules(BaseModel):
    """The home's rules (FR-28, FR-55): deposit, notice and rent changes."""

    deposit_months: RuleMonths
    notice_months: RuleMonths
    # The way of sharing rent, as last chosen: it may start next month.
    rent_basis: RentBasis
    rent_split: RentSplit
    rent_gap_policy: RentGapPolicy


class RentBasisFrom(StrEnum):
    """When a way of sharing rent starts (B86)."""

    THIS_MONTH = "this_month"
    NEXT_MONTH = "next_month"


class HomeRulesIn(HomeRules):
    """The rules to save, and when the way of sharing rent starts.

    Left out, the way already chosen stays as it is, with its month (B87);
    another way starts this month.
    """

    rent_basis_from: RentBasisFrom | None = None


class HomeRulesOut(HomeRules):
    """The home's rules, the day they apply from, and a waiting way of sharing."""

    starts_on: date
    rent_basis_change: RentBasisChangeOut | None


class HomeDetailsPatch(BaseModel):
    """Changes to the home on Home & landlord; only the fields sent change.

    ``address: null`` clears the address. A rent change corrects the
    landlord's current rent (dated changes come in Phase 6).
    """

    name: ShortText | None = None
    address: Address | None = None
    lease_started_on: date | None = None
    rent: Money | None = None


class HomePhotosIn(BaseModel):
    """Photos to add to the home, saved together: finished uploads (B108)."""

    attachment_ids: Annotated[AttachmentIds, Field(min_length=1)]


class RoomPhotosIn(BaseModel):
    """Photos to add to a room, saved together: finished uploads (B114)."""

    attachment_ids: Annotated[AttachmentIds, Field(min_length=1)]


class RentChangeIn(BaseModel):
    """The landlord's new monthly rent, from a month's 1st, and why (FR-48)."""

    amount: Money
    starts_on: date
    reason: RentReason


class RentOut(BaseModel):
    """One of the landlord's rents, for the rent history (B84)."""

    starts_on: date
    amount: Decimal
    # Against the rent before it; None for the first.
    difference: Decimal | None
    reason: str | None
    # A change that hasn't started yet.
    coming: bool


class HomeDetailsOut(BaseModel):
    """The home on Home & landlord (FR-28, FR-88)."""

    name: str
    code: str
    address: str | None
    lease_started_on: date | None
    # The landlord's current monthly rent; None until it is set.
    rent: Decimal | None
    rooms_total: Decimal
    rent_gap: Decimal | None
    # Every landlord's rent, newest first, and the months (their 1st) a
    # change may start in; none until the rent is set (B83, B84).
    rents: list[RentOut]
    rent_change_months: list[date]
    landlord: ContactOut | None
    # The home's photos, oldest first (FR-58), each with a 5-minute link.
    photos: list[PhotoOut]
    # The most photos a home can have (B109).
    photos_max: int


class HomeDetailsPublicOut(BaseModel):
    """The home as every member sees it (B81): the landlord by name only."""

    name: str
    code: str
    address: str | None
    lease_started_on: date | None
    rent: Decimal | None
    rents: list[RentOut]
    landlord_name: str | None
    photos: list[PhotoOut]
