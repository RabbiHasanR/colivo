from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

# A name or short label: trimmed, 1 to 80 characters. Matches the database's
# `CHECK` on names (specs/data-model.md → Tables).
SHORT_TEXT_MAX = 80
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=SHORT_TEXT_MAX),
]

# Money in ৳: never negative, to the paisa, and fits the database's
# numeric(12,2). Sent as a string ("7775.00"), never a float.
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class StandardResponse[T](BaseModel):
    """The envelope around every API response (specs/tech-stack.md).

    ``StandardResponse[HealthOut]`` is what an endpoint returning ``HealthOut``
    really sends; ``CoreRouter`` declares it in OpenAPI. Empty fields are left
    out when serialised (``exclude_none``).
    """

    success: bool
    message: str
    data: T | None = None
    errors: list[str] | None = None
