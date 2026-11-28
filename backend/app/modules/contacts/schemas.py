import uuid
from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, StringConstraints, model_validator

from app.core.schemas import ShortText
from app.modules.accounts.contact import normalise_email, normalise_phone
from app.modules.contacts.constants import ACCOUNT_REF_MAX, LABEL_MAX, NOTE_MAX
from app.modules.contacts.models import HomeContactKind, MethodKind
from app.modules.files.schemas import DocumentOut

Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LABEL_MAX)
]
AccountRef = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=ACCOUNT_REF_MAX),
]
Note = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NOTE_MAX)
]


class ContactMethodIn(BaseModel):
    """A phone or an email of a contact, checked like a log-in's."""

    kind: MethodKind
    value: str
    label: Label | None = None
    is_primary: bool = False

    @model_validator(mode="after")
    def normalise(self) -> Self:
        """Put a phone in E.164 and an email in lower case.

        Returns:
            The method, its value normalised.

        Raises:
            ValueError: When the value isn't a phone or an email.
        """
        if self.kind == MethodKind.PHONE:
            self.value = normalise_phone(self.value)
        else:
            self.value = normalise_email(self.value)
        return self


def one_primary_each(methods: list[ContactMethodIn]) -> list[ContactMethodIn]:
    """Allow at most one primary phone and one primary email (FR-109).

    Args:
        methods: A contact's phones and emails.

    Returns:
        The same list.

    Raises:
        ValueError: When two of one kind are marked primary.
    """
    for kind in MethodKind:
        if sum(1 for each in methods if each.kind == kind and each.is_primary) > 1:
            raise ValueError(f"Only one {kind} can be primary.")
    return methods


# A contact's phones and emails: one primary of each kind at most.
Methods = Annotated[list[ContactMethodIn], AfterValidator(one_primary_each)]


class LandlordIn(BaseModel):
    """The home's landlord, edited on Home & landlord (owner only)."""

    name: ShortText
    methods: Methods = []


class ContactIn(BaseModel):
    """A new contact (FR-109); the landlord is added on Home & landlord."""

    kind: HomeContactKind
    name: ShortText
    started_on: date
    account_ref: AccountRef | None = None
    note: Note | None = None
    methods: Methods = []


class ContactPatch(BaseModel):
    """Changes to a contact; only the fields sent change.

    ``methods`` replaces all their phones and emails; ``account_ref: null`` or
    ``note: null`` clears them.
    """

    kind: HomeContactKind | None = None
    name: ShortText | None = None
    started_on: date | None = None
    account_ref: AccountRef | None = None
    note: Note | None = None
    methods: Methods | None = None


class ContactEndIn(BaseModel):
    """Mark a contact as left from a date (FR-110)."""

    ended_on: date


class ContactStatus(StrEnum):
    """Which contacts to list: current ones, or past ones (FR-110)."""

    CURRENT = "current"
    PAST = "past"


class ContactMethodOut(BaseModel):
    """A phone or email; ``shown`` is how to show it ("01711-234567")."""

    kind: MethodKind
    value: str
    shown: str
    label: str | None
    is_primary: bool


class ContactOut(BaseModel):
    """A contact, with everything the owner and managers may see (FR-109)."""

    id: uuid.UUID
    kind: HomeContactKind
    name: str
    account_ref: str | None
    note: str | None
    started_on: date
    ended_on: date | None
    methods: list[ContactMethodOut]
    # The names of the bills paid to them (FR-111), A to Z.
    bills: list[str]
    # A 5-minute link to their photo (Phase 2); None without one.
    photo_url: str | None
    # Their documents, oldest first (owner and managers only, FR-112).
    documents: list[DocumentOut]


class ContactPublicOut(BaseModel):
    """A contact as every member sees it: name, kind and phones (FR-112)."""

    id: uuid.UUID
    kind: HomeContactKind
    name: str
    phones: list[ContactMethodOut]
    # A 5-minute link to their photo (Phase 2); None without one.
    photo_url: str | None


class ContactBriefOut(BaseModel):
    """A contact as the sidebar card names it: "Cook Rahima"."""

    kind: HomeContactKind
    name: str


class ContactsSummaryOut(BaseModel):
    """The sidebar's Contacts card in one answer (B64).

    ``past_count`` is for the owner and managers; members get None.
    """

    current: list[ContactBriefOut]
    past_count: int | None
