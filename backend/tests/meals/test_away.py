from datetime import date, timedelta
from decimal import Decimal

from sqlmodel import Session, select

from app.modules.meals import away, service
from app.modules.meals.models import Absence, AbsenceStatus, MealEntry
from app.modules.meals.schemas import AwayIn, SkippedOut, SkipReason
from tests.conftest import MovableClock
from tests.meals.conftest import TODAY, Flat
from tests.meals.test_service import confirm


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


def test_away_days_write_own_0_with_the_mark_and_keep_guest_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Lunch and Dinner on and Breakfast off; Maruf
          planned 1 lunch and 1 guest on 22 Nov
    WHEN  he adds away days from today to 23 Nov
    THEN  every Lunch and Dinner of 21-23 Nov is own 0, marked Not eating;
          22 Nov's lunch keeps its guest; nothing is written for Breakfast
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    service.put_entry(
        session,
        flat.maruf,
        flat.maruf,
        lunch,
        date(2026, 11, 22),
        own=Decimal(1),
        guests=Decimal(1),
        sure=True,
        now=clock(),
    )

    away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 23)),
        clock(),
    )

    entries = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert sorted(
        (
            e.served_on.day,
            e.meal_session_id == lunch,
            e.own,
            e.guests,
            e.sure_at is not None,
        )
        for e in entries
    ) == [
        (21, False, Decimal(0), Decimal(0), True),
        (21, True, Decimal(0), Decimal(0), True),
        (22, False, Decimal(0), Decimal(0), True),
        (22, True, Decimal(0), Decimal(1), True),
        (23, False, Decimal(0), Decimal(0), True),
        (23, True, Decimal(0), Decimal(0), True),
    ]
    assert {e.meal_session_id for e in entries} == {lunch, dinner}


def test_away_days_skip_todays_closed_and_confirmed_sessions(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 1 pm on 21 Nov, Lunch has closed; Maruf saved 1 dinner and
          Hijam confirmed Dinner
    WHEN  Maruf adds away days from today to 22 Nov
    THEN  today's Lunch and Dinner are left as they were and listed as
          locked and confirmed; 22 Nov's are Not eating
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    service.put_entry(
        session, flat.maruf, flat.maruf, dinner, TODAY, own=Decimal(1), now=clock()
    )
    service.confirm_days(session, flat.hijam, confirm(flat, "Dinner"), clock())
    clock.advance(timedelta(hours=3))

    changed = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 22)),
        clock(),
    )

    assert changed.skipped == [
        SkippedOut(
            membership_id=flat.maruf.id,
            meal_session_id=lunch,
            served_on=TODAY,
            reason=SkipReason.LOCKED,
        ),
        SkippedOut(
            membership_id=flat.maruf.id,
            meal_session_id=dinner,
            served_on=TODAY,
            reason=SkipReason.CONFIRMED,
        ),
    ]
    assert service.entry_of(session, flat.maruf.id, lunch, TODAY) is None
    written = service.entry_of(session, flat.maruf.id, dinner, TODAY)
    assert written is not None
    assert (written.own, written.sure_at) == (Decimal(1), None)
    tomorrow = service.entry_of(session, flat.maruf.id, lunch, date(2026, 11, 22))
    assert tomorrow is not None
    assert tomorrow.own == Decimal(0)


def test_away_days_answer_todays_and_this_months_change(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf set nothing
    WHEN  he adds away days from today to 2 Dec
    THEN  the answer has his meals today (Lunch and Dinner 0, marked), the
          November grid's cells of 21-30 Nov only, and he is away until 2 Dec
    """
    changed = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 12, 2)),
        clock(),
    )

    assert changed.today is not None
    [maruf] = changed.today.members
    assert maruf.membership_id == flat.maruf.id
    assert [(meal.own, meal.sure) for meal in maruf.meals] == [
        (Decimal(0), True),
        (Decimal(0), True),
    ]
    assert changed.month is not None
    assert changed.month.month == date(2026, 11, 1)
    assert sorted({cell.served_on.day for cell in changed.month.cells}) == list(
        range(21, 31)
    )
    assert changed.away_until == date(2026, 12, 2)
