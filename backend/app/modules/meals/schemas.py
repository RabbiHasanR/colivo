import uuid
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    model_validator,
)

from app.modules.ledger.schemas import PaidOut
from app.modules.meals.models import (
    AWAY_NOTE_MAX,
    SESSION_NAME_MAX,
    AbsenceStatus,
    RequestStatus,
)

# Meals are counted in half-meal steps (FR-08). 0.5 is exact in binary, and
# Pydantic checks the step on the Decimal value.
HALF_STEP = 0.5
# Own meals: 0 or more in half steps, up to 10 (B35).
OwnMeals = Annotated[Decimal, Field(ge=0, le=10, multiple_of=HALF_STEP)]
# Guest meals: 0 or more, in half steps.
GuestMeals = Annotated[Decimal, Field(ge=0, multiple_of=HALF_STEP)]


class MealEntryIn(BaseModel):
    """A member's own and guest meals for one date and session (FR-08)."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    own: OwnMeals
    guests: GuestMeals = Decimal(0)
    # "✓ I'm eating" (B43); none keeps it as it is.
    sure: bool | None = None


class MealEntryOut(BaseModel):
    """A saved meal entry, with the totals of its day the screens show."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    own: Decimal
    guests: Decimal
    # "✓ I'm eating" (B43).
    sure: bool
    # Nothing set for this date: a default counts (after an undo, B57).
    is_default: bool
    # The member's meals that day: own + guests, every session that is on.
    member_total: Decimal
    # Plates to cook for the session that day (BR-24), and for the whole day.
    cook_for: Decimal
    cook_for_total: Decimal
    # The grid's day total (every session, off ones too), its Month row for
    # this member and session, and the month's total.
    day_total: Decimal
    column_total: Decimal
    month_total: Decimal
    # The member's billable meals that month, and the home's (BR-2).
    billable: Decimal
    billable_meals: Decimal


class MealCountOut(BaseModel):
    """A member's own and guest meals in one session."""

    meal_session_id: uuid.UUID
    own: Decimal
    guests: Decimal
    # "✓ I'm eating" (B43).
    sure: bool
    # Not set for this date: a default counts (B44).
    is_default: bool


class TodaySessionOut(BaseModel):
    """A session served today, and how many plates to cook for it (BR-24)."""

    id: uuid.UUID
    name: str
    # A member's meals for it lock at this time today (B34).
    closes_at: time
    # Guests of the whole home (FR-107), counted in Cook for.
    home_guests: int
    cook_for: Decimal
    # Who confirmed it and when, in the home's time zone; none while waiting.
    confirmed_by: str | None
    confirmed_at: datetime | None
    # True once confirmed, for a member: only staff change it then (B21).
    locked: bool
    # The owner or a manager may undo its confirmation: before it closes (B38).
    can_undo: bool
    # The viewer's latest change request for it today, if any (B40, B41).
    my_request: RequestStatus | None


class TodayMemberOut(BaseModel):
    """Someone who lives in the home today, with their meals per session."""

    membership_id: uuid.UUID
    name: str
    meals: list[MealCountOut]
    total: Decimal
    # Their last away day when away today; None when not away (B4).
    away_until: date | None = None


class TodayAwayOut(BaseModel):
    """Someone's approved away days from today to the end of this month (B21)."""

    id: uuid.UUID
    membership_id: uuid.UUID
    first_day: date
    last_day: date


class TodaysMealsOut(BaseModel):
    """Today's meals on Home: who eats what, and Cook for (B9)."""

    date: date
    # The last day meals can be set or planned: the end of this month (B74).
    last_day: date
    # The sessions that are on, in the order of the day.
    sessions: list[TodaySessionOut]
    cook_for_total: Decimal
    home_guests_total: int
    # Everyone who lives in the home today, A to Z.
    members: list[TodayMemberOut]
    # The one asking, when they live there today: their own row.
    my_membership_id: uuid.UUID | None
    # Away days touching today to the end of this month, earliest first (B21).
    away: list[TodayAwayOut]
    # My last day after today, this month, with a meal I answered, away days
    # not counted; None when there is none (B23).
    my_planned_until: date | None


class GridSessionOut(BaseModel):
    """A column group of the meal grid: a session on, or with meals."""

    id: uuid.UUID
    name: str
    is_on: bool
    # It has closed today for the one asking: a member's meals lock (B76).
    closed_today: bool


class GridAwayOut(BaseModel):
    """A member's approved away days on the grid, shaded (Phase 3c, B20)."""

    id: uuid.UUID
    first_day: date
    last_day: date


class GridMemberOut(BaseModel):
    """Someone who lived in the home in the grid's month."""

    membership_id: uuid.UUID
    name: str
    # The days of the month they lived in the home (B13).
    lived_days: list[date]
    # Of those, the days whose meals the one asking may change (B15, B16).
    open_days: list[date]
    # Their billable meals that month: confirmed sessions only (BR-2).
    billable: Decimal
    # What those meals cost, to the paisa (BR-10); none before groceries.
    cost: Decimal | None
    # Their approved away days touching the month (Phase 3c, B20).
    away: list[GridAwayOut]


class GridEntryOut(BaseModel):
    """One cell of the grid: a member's meals for a date and session."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    own: Decimal
    guests: Decimal
    # Its member said they are eating (own above 0) or not (own 0) (B58).
    sure: bool
    # Not set for this date: a default counts (B44).
    is_default: bool


class DayTotalOut(BaseModel):
    """A date's meals in the grid: own + guests, without weights."""

    served_on: date
    total: Decimal


class ColumnTotalOut(BaseModel):
    """The Month row: a member's meals in one session over the month."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    total: Decimal


class SessionDayOut(BaseModel):
    """One session on one date: its home guests and confirmation (FR-107, FR-108)."""

    meal_session_id: uuid.UUID
    served_on: date
    home_guests: int
    # Who confirmed it and when, in the home's time zone; none while waiting.
    confirmed_by: str | None
    confirmed_at: datetime | None
    # The one asking can no longer change their meals in it (B21).
    locked: bool


class MealMonthOut(BaseModel):
    """The meal grid for a month (B12): logged meals, without weights."""

    month: date
    # The months the choice offers: the home's first month to this month.
    months: list[date]
    today: date
    sessions: list[GridSessionOut]
    members: list[GridMemberOut]
    entries: list[GridEntryOut]
    day_totals: list[DayTotalOut]
    column_totals: list[ColumnTotalOut]
    total: Decimal
    # The month's session days with home guests or a confirmation (FR-107,
    # FR-108), and its home guests in all.
    days: list[SessionDayOut]
    home_guests_total: int
    # The home's billable meals that month (BR-2).
    billable_meals: Decimal
    # The month's confirmed groceries, every source (Phase 4, B5).
    groceries: Decimal
    # Groceries ÷ billable meals, shown to the paisa (BR-10); none until the
    # month has confirmed groceries (B25). Costs use it in full precision.
    cost_per_meal: Decimal | None
    # The members' meal costs added up; none before groceries.
    cost_total: Decimal | None


class FundHolderOut(BaseModel):
    """Someone who holds the home fund, for its card on Home (B58)."""

    name: str
    cash: Decimal


class HomeFundOut(BaseModel):
    """The home fund's cash now, and who holds it (B58)."""

    total: Decimal
    holders: list[FundHolderOut]


class HomeSummaryOut(BaseModel):
    """The numbers on Home's cards: this month's, and the home fund's now (B58)."""

    home_fund: HomeFundOut
    # As the month's grid has them (B5); no cost before confirmed groceries.
    cost_per_meal: Decimal | None
    billable_meals: Decimal
    groceries: Decimal
    # What the one asking paid.
    i_paid: PaidOut
    # What the home still owes this month, earlier months' bills included
    # (Phase 5, B13).
    bills_to_pay: Decimal


class HomeGuestsSessionIn(BaseModel):
    """Home guests for one session of the day (FR-107)."""

    meal_session_id: uuid.UUID
    # Whole guests of the home, 0 or more.
    home_guests: int = Field(ge=0)


def each_home_guests_once(
    sessions: list[HomeGuestsSessionIn],
) -> list[HomeGuestsSessionIn]:
    """Check no session's home guests are sent twice (B71).

    Args:
        sessions: The sessions sent.

    Returns:
        The same list.

    Raises:
        ValueError: When a session is sent twice.
    """
    each_once([each.meal_session_id for each in sessions])
    return sessions


class HomeGuestsIn(BaseModel):
    """A day's home guests in one or more sessions, saved together (B71)."""

    served_on: date
    sessions: Annotated[
        list[HomeGuestsSessionIn],
        Field(min_length=1),
        AfterValidator(each_home_guests_once),
    ]


class MealDayKeyIn(BaseModel):
    """One session on one date, to undo its confirmation (B38)."""

    meal_session_id: uuid.UUID
    served_on: date


class MealDayOut(SessionDayOut):
    """A saved session day, with the totals the screens show."""

    # Plates to cook for the session that day and for the whole day (BR-24).
    cook_for: Decimal
    cook_for_total: Decimal
    # The day's home guests in all sessions, for Today's meals on Home.
    day_home_guests: int
    # The month's home guests, for the grid's Month row.
    home_guests_total: int
    # The owner or a manager may undo its confirmation: before it closes (B38).
    can_undo: bool


class ConfirmIn(BaseModel):
    """Sessions to confirm on one date or a range of dates (FR-108, B37).

    With no sessions named, every session that is on is confirmed.
    """

    served_on: date
    # The last date of a range, in the same month; none for one date.
    until: date | None = None
    meal_session_ids: list[uuid.UUID] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def one_month(self) -> Self:
        """Check a range runs forward within one month (B37).

        Returns:
            The same request.

        Raises:
            ValueError: When ``until`` is before ``served_on`` or in another
                month.
        """
        until = self.until or self.served_on
        same_month = (until.year, until.month) == (
            self.served_on.year,
            self.served_on.month,
        )
        if until < self.served_on or not same_month:
            raise ValueError("Choose dates in one month, from the first to the last.")
        return self


class BillableOut(BaseModel):
    """A member's billable meals in a month (BR-2)."""

    membership_id: uuid.UUID
    billable: Decimal


class WrittenMealOut(BaseModel):
    """A default saved as a member's meals as its session was confirmed (B48)."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date


class ConfirmedOut(BaseModel):
    """The confirmed session days, and the month's billable meals after."""

    days: list[MealDayOut]
    # The defaults this confirm wrote, so they show as set (B68).
    written: list[WrittenMealOut]
    # Members with billable meals that month, and the home's in all (BR-2).
    billable: list[BillableOut]
    billable_meals: Decimal


# A session's name, trimmed: "Evening snack" (B50).
SessionName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=SESSION_NAME_MAX),
]
# How many meals one serving counts as: above 0, up to 10 (B33).
SessionWeight = Annotated[Decimal, Field(gt=0, le=10, decimal_places=2)]


class NewMealSessionIn(BaseModel):
    """A session the owner or a manager adds on Home rules (B50)."""

    name: SessionName
    weight: SessionWeight
    # When a member's meals for it lock on its date (B34).
    closes_at: time


class MealSessionIn(BaseModel):
    """One meal session as the owner or a manager sets it on Home rules (FR-106).

    Its place in the list is its place in the day (B51).
    """

    id: uuid.UUID
    name: SessionName
    is_on: bool
    weight: SessionWeight
    # When a member's meals for it lock on its date (B34).
    closes_at: time


def each_id_once(sessions: list[MealSessionIn]) -> list[MealSessionIn]:
    """Check no session is sent twice (B29).

    Args:
        sessions: The meal sessions sent.

    Returns:
        The same list.

    Raises:
        ValueError: When a session is sent twice.
    """
    if len({each.id for each in sessions}) != len(sessions):
        raise ValueError("Send each meal session once.")
    return sessions


# The home's meal sessions on Home rules, each once.
MealSessionsIn = Annotated[list[MealSessionIn], AfterValidator(each_id_once)]


class MealSessionOut(BaseModel):
    """A meal session, with its weight this month and its closing time."""

    id: uuid.UUID
    name: str
    is_on: bool
    weight: Decimal
    closes_at: time


class ChangeRequestIn(BaseModel):
    """A member's ask to change their own meals after the lock (B40)."""

    meal_session_id: uuid.UUID
    served_on: date
    # As in MealEntryIn.
    own: Decimal = Field(ge=0, le=10, multiple_of=HALF_STEP)
    guests: Decimal = Field(default=Decimal(0), ge=0, multiple_of=HALF_STEP)


class ChangeRequestOut(BaseModel):
    """A change request, with the counts the member has now (B40, B41)."""

    id: uuid.UUID
    membership_id: uuid.UUID
    name: str
    meal_session_id: uuid.UUID
    session_name: str
    served_on: date
    # What they ask for.
    own: Decimal
    guests: Decimal
    # What they have now.
    was_own: Decimal
    was_guests: Decimal
    status: RequestStatus
    requested_at: datetime


class RequestDecidedOut(BaseModel):
    """A decided request; an approval also answers the meal's new totals (B41)."""

    request: ChangeRequestOut
    entry: MealEntryOut | None


class MealDefaultIn(BaseModel):
    """A default count of own meals in one session (B44, B45)."""

    meal_session_id: uuid.UUID
    # 0 or more in half steps, up to 10, as own meals (B35).
    own: Decimal = Field(ge=0, le=10, multiple_of=HALF_STEP)


def each_session_once(defaults: list[MealDefaultIn]) -> list[MealDefaultIn]:
    """Check no session is sent twice.

    Args:
        defaults: The defaults sent.

    Returns:
        The same list.

    Raises:
        ValueError: When a session is sent twice.
    """
    ids = [each.meal_session_id for each in defaults]
    if len(set(ids)) != len(ids):
        raise ValueError("Send each meal session once.")
    return defaults


# Default meals to save: each session at most once.
MealDefaultsIn = Annotated[list[MealDefaultIn], AfterValidator(each_session_once)]


class MyDefaultsIn(BaseModel):
    """A member's own defaults, all of them, and whether the home's count (B46)."""

    uses_home_default: bool
    # Sessions left out have no own default.
    defaults: MealDefaultsIn


class SessionDefaultOut(BaseModel):
    """A session's default meals: the home's, and the viewer's own (B44, B45)."""

    meal_session_id: uuid.UUID
    name: str
    is_on: bool
    # 0 when the home has none.
    home: Decimal
    # None when the viewer has no own default.
    mine: Decimal | None


class MealDefaultsOut(BaseModel):
    """Each session's default meals, and whether the home's count for the viewer."""

    uses_home_default: bool
    sessions: list[SessionDefaultOut]


class PlanSessionIn(BaseModel):
    """A session to plan, and how many own meals when eating (B55)."""

    meal_session_id: uuid.UUID
    # Eating: above 0, up to 10, in half steps; none takes my default, else 1.
    own: Decimal | None = Field(default=None, gt=0, le=10, multiple_of=HALF_STEP)


def each_planned_once(sessions: list[PlanSessionIn]) -> list[PlanSessionIn]:
    """Check no session is planned twice.

    Args:
        sessions: The sessions sent.

    Returns:
        The same list.

    Raises:
        ValueError: When a session is sent twice.
    """
    each_once([each.meal_session_id for each in sessions])
    return sessions


def each_once(ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Check no meal session is sent twice.

    Args:
        ids: The meal session ids sent.

    Returns:
        The same list.

    Raises:
        ValueError: When a session is sent twice.
    """
    if len(set(ids)) != len(ids):
        raise ValueError("Send each meal session once.")
    return ids


def each_member_once(ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Check no member is named twice (B79).

    Args:
        ids: The membership ids sent.

    Returns:
        The same list.

    Raises:
        ValueError: When a member is named twice.
    """
    if len(set(ids)) != len(ids):
        raise ValueError("Name each member once.")
    return ids


def check_until(served_on: date, until: date | None) -> None:
    """Check a range's last date isn't before its first (B61, B63).

    Args:
        served_on: The first date.
        until: The last date; none for one date.

    Raises:
        ValueError: When ``until`` is before ``served_on``.
    """
    if until and until < served_on:
        raise ValueError("The last date can't be before the first.")


class MealPlanIn(BaseModel):
    """Own meals, eating or not, in some sessions from a date (B55, B56, B78)."""

    served_on: date
    # The last date; none for one date.
    until: date | None = None
    eating: bool
    sessions: Annotated[
        list[PlanSessionIn], Field(min_length=1), AfterValidator(each_planned_once)
    ]
    # Whose meals; none is mine. The owner and managers name anyone (B78).
    membership_ids: (
        Annotated[
            list[uuid.UUID], Field(min_length=1), AfterValidator(each_member_once)
        ]
        | None
    ) = None

    @model_validator(mode="after")
    def no_count_when_not_eating(self) -> Self:
        """Check a count comes only with eating (B56).

        Returns:
            The same request.

        Raises:
            ValueError: When a session has a count while not eating.
        """
        if not self.eating and any(each.own is not None for each in self.sessions):
            raise ValueError("Not eating takes no count.")
        return self

    @model_validator(mode="after")
    def until_not_before_served_on(self) -> Self:
        """Check the last date isn't before the first (B61).

        Returns:
            The same request.

        Raises:
            ValueError: When ``until`` is before ``served_on``.
        """
        check_until(self.served_on, self.until)
        return self


class MealUndoIn(BaseModel):
    """Own meals to put back to the default, from a date (B57, B63, B84)."""

    served_on: date
    # The last date; none for one date.
    until: date | None = None
    meal_session_ids: Annotated[
        list[uuid.UUID], Field(min_length=1), AfterValidator(each_once)
    ]
    # Whose meals; none is mine. The owner and managers name anyone (B84).
    membership_ids: (
        Annotated[
            list[uuid.UUID], Field(min_length=1), AfterValidator(each_member_once)
        ]
        | None
    ) = None

    @model_validator(mode="after")
    def until_not_before_served_on(self) -> Self:
        """Check the last date isn't before the first (B63).

        Returns:
            The same request.

        Raises:
            ValueError: When ``until`` is before ``served_on``.
        """
        check_until(self.served_on, self.until)
        return self


class SkipReason(StrEnum):
    """Why a planned meal was left as it is (B56, B78)."""

    # Closed for the one planning.
    LOCKED = "locked"
    # Confirmed: no plan changes it, whoever plans.
    CONFIRMED = "confirmed"
    OFF = "off"
    OUTSIDE_STAY = "outside_stay"
    # The member is away that day (Phase 3c, B6).
    AWAY = "away"


class SkippedOut(BaseModel):
    """A planned meal left as it is, whose, and why (B56, B78)."""

    membership_id: uuid.UUID
    meal_session_id: uuid.UUID
    served_on: date
    reason: SkipReason


class CookForOut(BaseModel):
    """A session's plates to cook today (BR-24)."""

    id: uuid.UUID
    cook_for: Decimal


class MemberChangeOut(BaseModel):
    """A member's meals that a plan or an undo changed today (B62, B78)."""

    membership_id: uuid.UUID
    # Their meals in the sessions that changed, in the order of the day.
    meals: list[MealCountOut]
    member_total: Decimal


class TodayChangeOut(BaseModel):
    """What a plan or an undo changed today, for Home (B62, B78)."""

    # Each member whose meals changed today, in the order planned.
    members: list[MemberChangeOut]
    # Those sessions' Cook for, and the whole day's.
    sessions: list[CookForOut]
    cook_for_total: Decimal


class MonthChangeOut(BaseModel):
    """What a plan or an undo changed in a month's grid (B82)."""

    month: date
    # Each changed cell as it now counts; one with nothing to count is 0.
    cells: list[GridEntryOut]
    # Only the changed days and columns; the month's total in all.
    day_totals: list[DayTotalOut]
    column_totals: list[ColumnTotalOut]
    total: Decimal


class MealPlanOut(BaseModel):
    """What a plan saved and skipped, and what changed (B55, B56, B62, B82)."""

    saved: int
    skipped: list[SkippedOut]
    # None when no meal of today changed.
    today: TodayChangeOut | None
    # The grid change; None when nothing was saved.
    month: MonthChangeOut | None
    # My last planned day after the change, for Home's Plan days (B23).
    my_planned_until: date | None


class PlannedSessionOut(BaseModel):
    """A session of a planned run, and my own meals in it (B65)."""

    meal_session_id: uuid.UUID
    own: Decimal


class PlannedOut(BaseModel):
    """A member's consecutive days answered the same way (B65, B83)."""

    # The member, the first day and the answer:
    # "<membership id>:2026-11-27:not-eating".
    id: str
    membership_id: uuid.UUID
    served_on: date
    until: date
    eating: bool
    # In the order of the day.
    sessions: list[PlannedSessionOut]


def blank_to_none(value: object) -> object:
    """Read a blank note as no note (B8).

    Args:
        value: The note as sent.

    Returns:
        None for a string of only spaces; else the value as sent.
    """
    if isinstance(value, str) and not value.strip():
        return None
    return value


# An away days note: trimmed, 1 to 200 characters; blank is none (B8).
AwayNote = Annotated[
    Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=AWAY_NOTE_MAX
        ),
    ]
    | None,
    BeforeValidator(blank_to_none),
]


class AwayGuestsIn(BaseModel):
    """Guest meals for one session on every away day (Phase 3c, B18)."""

    meal_session_id: uuid.UUID
    guests: GuestMeals


def each_guest_session_once(guests: list[AwayGuestsIn]) -> list[AwayGuestsIn]:
    """Check no session's guest meals are sent twice (B18).

    Args:
        guests: The guest meals sent.

    Returns:
        The same list.
    """
    each_once([each.meal_session_id for each in guests])
    return guests


# Guest meals per session on every away day; none keeps the saved ones.
AwayGuests = (
    Annotated[list[AwayGuestsIn], AfterValidator(each_guest_session_once)] | None
)


class AwayIn(BaseModel):
    """Away days to add: from a day to a day, both counted (Phase 3c, B1)."""

    # Whose; none is mine.
    membership_id: uuid.UUID | None = None
    first_day: date
    last_day: date
    note: AwayNote = None
    guests: AwayGuests = None

    @model_validator(mode="after")
    def last_not_before_first(self) -> Self:
        """Check the last day isn't before the first (B7).

        Returns:
            The same request.

        Raises:
            ValueError: When ``last_day`` is before ``first_day``.
        """
        check_until(self.first_day, self.last_day)
        return self


class AwayChangeIn(BaseModel):
    """New dates or note for away days; only the fields sent change (B5).

    ``note: null`` clears the note.
    """

    first_day: date | None = None
    last_day: date | None = None
    note: AwayNote = None
    guests: AwayGuests = None


class AwayOut(BaseModel):
    """A member's away days, as their list and the answers show them (B1)."""

    id: uuid.UUID
    membership_id: uuid.UUID
    first_day: date
    last_day: date
    note: str | None
    status: AbsenceStatus
    # The name of who added them.
    added_by: str


class AwayChangedOut(BaseModel):
    """Away days after a change, with the meals it changed (B1, B2, B5)."""

    away: AwayOut
    # Meals left as they were, with why.
    skipped: list[SkippedOut]
    # None when no meal of today changed.
    today: TodayChangeOut | None
    # This month's grid change; None when nothing changed in it.
    month: MonthChangeOut | None
    # The member's last away day when away today, after the change; else None.
    away_until: date | None
    # My last planned day after the change, for Home's Plan days (B23).
    my_planned_until: date | None
