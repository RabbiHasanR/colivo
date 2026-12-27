import uuid
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from sqlmodel import Session
from starlette.exceptions import HTTPException

from app.modules.homes.constants import MONTH_NOT_OFFERED
from app.modules.homes.models import Home


def month_start(day: date) -> date:
    """Return the first day of ``day``'s month.

    Args:
        day: Any date.

    Returns:
        The 1st of that month.
    """
    return day.replace(day=1)


def next_month_start(day: date) -> date:
    """Return the first day of the month after ``day``'s.

    Args:
        day: Any date.

    Returns:
        The 1st of the next month.
    """
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def months_offered(first_month: date, today: date) -> list[date]:
    """The months a page offers: the home's first month to this month (B73).

    Args:
        first_month: The 1st of the home's first month.
        today: Today in the home.

    Returns:
        Each month's 1st, oldest first.
    """
    last = today.replace(day=1)
    months = [first_month]
    while months[-1] < last:
        months.append(next_month_start(months[-1]))
    return months


def check_month(first_month: date, today: date, month: date) -> list[date]:
    """Refuse a month a page doesn't offer (B73).

    Args:
        first_month: The 1st of the home's first month.
        today: Today in the home.
        month: The 1st of the month asked for.

    Returns:
        The months offered, oldest first.

    Raises:
        HTTPException: 400 for a month before the first or after this one.
    """
    months = months_offered(first_month, today)
    if month not in months:
        raise HTTPException(
            400,
            MONTH_NOT_OFFERED.format(
                first=month_text(months[0]), last=month_text(months[-1])
            ),
        )
    return months


def month_text(day: date) -> str:
    """Write a date's month as people read it: ``December 2026``.

    Args:
        day: Any date.

    Returns:
        The month's name and the year.
    """
    return f"{day:%B %Y}"


def day_text(day: date) -> str:
    """Write a date as people read it: ``31 Dec 2026``.

    Args:
        day: Any date.

    Returns:
        The day, the month's short name and the year.
    """
    return f"{day.day} {day:%b %Y}"


def time_text(clock: time) -> str:
    """Write a time of day as people read it: ``12:00 pm``, ``7:30 am``.

    Args:
        clock: A time of day.

    Returns:
        The hour on a 12-hour clock, the minutes, and am or pm.
    """
    hour = clock.hour % 12 or 12
    return f"{hour}:{clock.minute:02d} {'am' if clock.hour < 12 else 'pm'}"


def month_or_this(
    session: Session, home_id: uuid.UUID, month: date | None, now: datetime
) -> date:
    """The month a page is asked for, or the home's current one.

    Args:
        session: The database session.
        home_id: The home.
        month: The month asked for, if any.
        now: The current time.

    Returns:
        ``month``, or the 1st of this month where the home is.
    """
    return month or month_start(home_today(session, home_id, now))


def home_today(session: Session, home_id: uuid.UUID, now: datetime) -> date:
    """Today's date where the home is (NFR-10), not on the server.

    Args:
        session: The database session.
        home_id: The home.
        now: The current time.

    Returns:
        The date in the home's time zone.
    """
    home = session.get_one(Home, home_id)
    return now.astimezone(ZoneInfo(home.time_zone)).date()
