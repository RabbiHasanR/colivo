import uuid
from datetime import date
from typing import Annotated, Self

from pydantic import BaseModel, StringConstraints, model_validator

from app.core.schemas import ShortText
from app.modules.accounts.contact import normalise_email, normalise_phone
from app.modules.contacts.constants import LABEL_MAX
from app.modules.contacts.models import MethodKind

Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LABEL_MAX)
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


class LandlordIn(BaseModel):
    """The home's landlord, edited on Home & landlord (owner only)."""

    name: ShortText
    methods: list[ContactMethodIn] = []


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
    kind: str
    name: str
    account_ref: str | None
    note: str | None
    started_on: date
    ended_on: date | None
    methods: list[ContactMethodOut]
