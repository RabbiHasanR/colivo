import uuid
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from sqlmodel import Session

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
