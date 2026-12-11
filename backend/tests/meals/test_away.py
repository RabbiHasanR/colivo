from datetime import date

from sqlmodel import Session, select

from app.modules.meals import away
from app.modules.meals.models import Absence, AbsenceStatus
from app.modules.meals.schemas import AwayIn
from tests.conftest import MovableClock
from tests.meals.conftest import TODAY, Flat


def test_a_member_adds_away_days_from_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov
    WHEN  Maruf adds away days from today to 24 Nov, "Visiting family"
    THEN  they are saved approved, added by Maruf, and the answer has the
          dates and the note
    """
    changed = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 24), note="Visiting family"),
        clock(),
    )

    saved = session.exec(select(Absence)).one()
    assert (saved.membership_id, saved.created_by, saved.status) == (
        flat.maruf.id,
        flat.maruf.id,
        AbsenceStatus.APPROVED,
    )
    assert (
        changed.away.first_day,
        changed.away.last_day,
        changed.away.note,
        changed.away.added_by,
    ) == (TODAY, date(2026, 11, 24), "Visiting family", "Maruf")
