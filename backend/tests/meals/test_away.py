import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlmodel import Session, col, select
from starlette.exceptions import HTTPException

from app.modules.accounts.models import Membership, MembershipPeriod
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from app.modules.meals import away, service
from app.modules.meals.models import Absence, AbsenceStatus, MealEntry
from app.modules.meals.schemas import (
    AwayChangeIn,
    AwayGuestsIn,
    AwayIn,
    SkippedOut,
    SkipReason,
)
from tests.conftest import MovableClock
from tests.meals.conftest import TODAY, Flat
from tests.meals.test_api import away_row, old_fort_session
from tests.meals.test_service import confirm, lunch_default, meals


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


def test_shortening_away_days_puts_the_days_taken_out_back(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf planned 1 lunch and 1 guest on 23 Nov,
          then added away days 21-24 Nov
    WHEN  he changes the last day to 22 Nov
    THEN  23 and 24 Nov are back to the usual meals: their entries are
          removed, but 23 Nov's lunch keeps its guest with own 0, unmarked
          (a later day counts only what was planned); 21-22 Nov stay away
    """
    lunch = flat.sessions["Lunch"].id
    service.put_entry(
        session,
        flat.maruf,
        flat.maruf,
        lunch,
        date(2026, 11, 23),
        own=Decimal(1),
        guests=Decimal(1),
        sure=True,
        now=clock(),
    )
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 24)),
        clock(),
    )

    away.change_away(
        session,
        flat.maruf,
        added.away.id,
        AwayChangeIn(last_day=date(2026, 11, 22)),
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
        (22, True, Decimal(0), Decimal(0), True),
        (23, True, Decimal(0), Decimal(1), False),
    ]
    assert session.get_one(Absence, added.away.id).last_day == date(2026, 11, 22)


def test_lengthening_away_days_writes_only_the_days_added(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf is away 21-22 Nov
    WHEN  he changes the last day to 24 Nov
    THEN  only 23 and 24 Nov's meals change: Not eating
    """
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 22)),
        clock(),
    )

    changed = away.change_away(
        session,
        flat.maruf,
        added.away.id,
        AwayChangeIn(last_day=date(2026, 11, 24)),
        clock(),
    )

    assert changed.month is not None
    assert sorted({(c.served_on.day, c.own, c.sure) for c in changed.month.cells}) == [
        (23, Decimal(0), True),
        (24, Decimal(0), True),
    ]


def test_changing_only_the_note_changes_no_meal(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf is away 21-22 Nov, "Visiting family"
    WHEN  he changes the note to "At my sister's", then sends the note null
    THEN  no meal changes; the note is "At my sister's", then none
    """
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 22), note="Visiting family"),
        clock(),
    )

    renamed = away.change_away(
        session, flat.maruf, added.away.id, AwayChangeIn(note="At my sister's"), clock()
    )
    cleared = away.change_away(
        session, flat.maruf, added.away.id, AwayChangeIn(note=None), clock()
    )

    assert (renamed.today, renamed.month, renamed.away.note) == (
        None,
        None,
        "At my sister's",
    )
    assert cleared.away.note is None


def test_cancelling_started_away_days_keeps_the_past_part(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch of 1; on 18 Nov Maruf added away days
          18-24 Nov; it is now 10:00 on 21 Nov
    WHEN  he cancels them
    THEN  they become 18-20 Nov, still approved, those days still Not
          eating; from today his meals are back: today's lunch default
          counts again
    """
    lunch_default(session, flat)
    clock.advance(timedelta(days=-3))
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 18), last_day=date(2026, 11, 24)),
        clock(),
    )
    clock.advance(timedelta(days=3))

    cancelled = away.cancel_away(session, flat.maruf, added.away.id, clock())

    assert (cancelled.away.last_day, cancelled.away.status) == (
        date(2026, 11, 20),
        AbsenceStatus.APPROVED,
    )
    lunch = flat.sessions["Lunch"].id
    past = service.entry_of(session, flat.maruf.id, lunch, date(2026, 11, 20))
    assert past is not None
    assert (past.own, past.sure_at is not None) == (Decimal(0), True)
    today = service.meal_on(session, flat.maruf, lunch, TODAY, TODAY)
    assert today is not None
    assert (today.own, today.is_default) == (Decimal(1), True)
    assert cancelled.away_until is None


def test_cancelling_away_days_not_started_sets_cancelled(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf is away 23-24 Nov
    WHEN  he cancels them
    THEN  they are cancelled and kept; 23 and 24 Nov's meals are removed
    """
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 23), last_day=date(2026, 11, 24)),
        clock(),
    )

    cancelled = away.cancel_away(session, flat.maruf, added.away.id, clock())

    kept = session.get_one(Absence, added.away.id)
    assert (kept.first_day, kept.last_day, kept.status) == (
        date(2026, 11, 23),
        date(2026, 11, 24),
        AbsenceStatus.CANCELLED,
    )
    assert cancelled.away.status == AbsenceStatus.CANCELLED
    assert (
        session.exec(
            select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
        ).all()
        == []
    )


@pytest.mark.parametrize(
    "change",
    [
        AwayChangeIn(first_day=date(2026, 11, 19)),
        AwayChangeIn(first_day=date(2026, 11, 22)),
        AwayChangeIn(last_day=date(2026, 11, 20)),
    ],
    ids=["earlier first day", "later first day", "last day before today"],
)
def test_a_member_cant_change_days_before_today(
    session: Session, flat: Flat, clock: MovableClock, change: AwayChangeIn
) -> None:
    """
    GIVEN on 18 Nov Maruf added away days 18-24 Nov; it is now 21 Nov
    WHEN  he moves the first day to 19 or 22 Nov, or the last day to 20 Nov
    THEN  it is refused with 400 "Days before today stay as they are."; the
          away days stay 18-24 Nov
    """
    clock.advance(timedelta(days=-3))
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 18), last_day=date(2026, 11, 24)),
        clock(),
    )
    clock.advance(timedelta(days=3))

    with pytest.raises(HTTPException) as refused:
        away.change_away(session, flat.maruf, added.away.id, change, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Days before today stay as they are.",
    )
    session.rollback()
    kept = session.get_one(Absence, added.away.id)
    assert (kept.first_day, kept.last_day) == (date(2026, 11, 18), date(2026, 11, 24))


@pytest.mark.parametrize(
    ("first", "last", "message"),
    [
        (
            TODAY,
            TODAY + timedelta(days=92),
            "Away days are at most 92 days. Deactivate a member who is leaving.",
        ),
        (
            date(2026, 11, 23),
            date(2026, 11, 26),
            "Maruf doesn't live in the home on 25 Nov 2026.",
        ),
    ],
    ids=["93 days", "outside the stay"],
)
def test_away_days_are_refused_and_nothing_saved(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    first: date,
    last: date,
    message: str,
) -> None:
    """
    GIVEN Maruf left the home on 25 Nov; it is 10:00 on 21 Nov
    WHEN  he adds away days for 93 days, or 23-26 Nov
    THEN  each is refused with 400 and why; no away days, meal or history
          is saved
    """
    stay = session.exec(
        select(MembershipPeriod).where(MembershipPeriod.membership_id == flat.maruf.id)
    ).one()
    stay.ends_on = date(2026, 11, 25)
    session.commit()

    with pytest.raises(HTTPException) as refused:
        away.add_away(
            session, flat.maruf, AwayIn(first_day=first, last_day=last), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (400, message)
    session.rollback()
    assert session.get_one(Membership, flat.maruf.id).name == "Maruf"
    assert session.exec(select(Absence)).all() == []
    assert session.exec(select(MealEntry)).all() == []
    assert (
        session.exec(
            select(ChangeLog).where(
                col(ChangeLog.entity).in_(
                    [ChangeEntity.ABSENCE, ChangeEntity.MEAL_ENTRY]
                )
            )
        ).all()
        == []
    )


def test_away_days_of_92_days_are_allowed(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 10:00 on 21 Nov
    WHEN  Maruf adds away days from today for 92 days, to 20 Feb 2027
    THEN  they are saved
    """
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2027, 2, 20)),
        clock(),
    )

    assert added.away.last_day == date(2027, 2, 20)


def test_overlapping_away_days_are_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf is away 21-23 Nov and 26-27 Nov
    WHEN  he adds 23-25 Nov, or moves 26-27 Nov to start on 23 Nov, or adds
          24-25 Nov (right after)
    THEN  the first two are refused with 409 "Maruf is already away 21–23
          Nov 2026."; 24-25 Nov is saved
    """
    away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 23)),
        clock(),
    )
    later = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 26), last_day=date(2026, 11, 27)),
        clock(),
    )

    with pytest.raises(HTTPException) as added:
        away.add_away(
            session,
            flat.maruf,
            AwayIn(first_day=date(2026, 11, 23), last_day=date(2026, 11, 25)),
            clock(),
        )
    session.rollback()
    with pytest.raises(HTTPException) as moved:
        away.change_away(
            session,
            flat.maruf,
            later.away.id,
            AwayChangeIn(first_day=date(2026, 11, 23)),
            clock(),
        )
    session.rollback()
    after = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 24), last_day=date(2026, 11, 25)),
        clock(),
    )

    for refused in (added, moved):
        assert (refused.value.status_code, refused.value.detail) == (
            409,
            "Maruf is already away 21–23 Nov 2026.",
        )
    assert after.away.first_day == date(2026, 11, 24)


def test_a_blank_note_is_saved_as_none(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 10:00 on 21 Nov
    WHEN  Maruf adds away days with a note of three spaces
    THEN  they are saved with no note
    """
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=TODAY, note="   "),
        clock(),
    )

    assert session.get_one(Absence, added.away.id).note is None


def test_away_days_history(session: Session, flat: Flat, clock: MovableClock) -> None:
    """
    GIVEN it is 10:00 on 21 Nov
    WHEN  Maruf adds away days 23-25 Nov, "Visiting family", ends them on
          24 Nov, then cancels them
    THEN  the history has each, by Maruf, with the days, note and status
          before and after; the cancelled away days are still there
    """
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(
            first_day=date(2026, 11, 23),
            last_day=date(2026, 11, 25),
            note="Visiting family",
        ),
        clock(),
    )
    away.change_away(
        session,
        flat.maruf,
        added.away.id,
        AwayChangeIn(last_day=date(2026, 11, 24)),
        clock(),
    )
    away.cancel_away(session, flat.maruf, added.away.id, clock())

    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.ABSENCE)
        .order_by(col(ChangeLog.created_at), col(ChangeLog.id))
    ).all()
    first = {
        "first_day": "2026-11-23",
        "last_day": "2026-11-25",
        "note": "Visiting family",
        "status": "approved",
    }
    shorter = first | {"last_day": "2026-11-24"}
    assert [
        (row.action, row.entity_id, row.changed_by, row.old_values, row.new_values)
        for row in rows
    ] == [
        (ChangeAction.CREATE, added.away.id, flat.maruf.id, None, first),
        (ChangeAction.UPDATE, added.away.id, flat.maruf.id, first, shorter),
        (
            ChangeAction.UPDATE,
            added.away.id,
            flat.maruf.id,
            shorter,
            shorter | {"status": "cancelled"},
        ),
    ]
    assert session.get_one(Absence, added.away.id).status == AbsenceStatus.CANCELLED


def test_meals_written_and_put_back_are_in_meal_history(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN it is 10:00 on 21 Nov; Lunch and Dinner are on
    WHEN  Maruf adds away days on 23 Nov, then cancels them
    THEN  the meal history has his Lunch and Dinner written, then removed,
          each by Maruf
    """
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 23), last_day=date(2026, 11, 23)),
        clock(),
    )
    away.cancel_away(session, flat.maruf, added.away.id, clock())

    rows = session.exec(
        select(ChangeLog)
        .where(ChangeLog.entity == ChangeEntity.MEAL_ENTRY)
        .order_by(col(ChangeLog.created_at), col(ChangeLog.id))
    ).all()
    assert [(row.action, row.changed_by) for row in rows] == [
        (ChangeAction.CREATE, flat.maruf.id),
        (ChangeAction.CREATE, flat.maruf.id),
        (ChangeAction.DELETE, flat.maruf.id),
        (ChangeAction.DELETE, flat.maruf.id),
    ]


def test_staff_away_days_write_past_and_confirmed_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, the home's default lunch of 1; Hijam confirmed
          18 Nov's Lunch, which wrote Maruf's 1
    WHEN  Rabbi (owner) adds Maruf's away days 18-19 Nov
    THEN  every Lunch and Dinner of 18-19 Nov is Maruf's own 0, marked Not
          eating, the confirmed lunch included; nothing is skipped
    """
    lunch_default(session, flat)
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", served_on=date(2026, 11, 18)),
        clock(),
    )

    changed = away.add_away(
        session,
        flat.rabbi,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 18),
            last_day=date(2026, 11, 19),
        ),
        clock(),
    )

    assert changed.skipped == []
    entries = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert {
        (entry.served_on, entry.meal_session_id): (entry.own, entry.sure_at is not None)
        for entry in entries
    } == {
        (day, flat.sessions[kind].id): (Decimal(0), True)
        for day in (date(2026, 11, 18), date(2026, 11, 19))
        for kind in ("Lunch", "Dinner")
    }


def test_staff_past_away_days_change_billable_meals_at_once(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch of 1; Hijam confirmed Lunch on 18 and
          19 Nov, so Maruf has 2 billable meals in November
    WHEN  Rabbi adds Maruf's away day 18 Nov
    THEN  Maruf has 1 billable meal in November
    """
    lunch_default(session, flat)
    for day in (18, 19):
        service.confirm_days(
            session,
            flat.hijam,
            confirm(flat, "Lunch", served_on=date(2026, 11, day)),
            clock(),
        )

    away.add_away(
        session,
        flat.rabbi,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 18),
            last_day=date(2026, 11, 18),
        ),
        clock(),
    )

    billable = service.billable_meals(session, flat.home_id, date(2026, 11, 1))
    assert billable[flat.maruf.id] == Decimal(1)


def test_a_manager_moves_away_days_into_the_past(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, the home's default lunch of 1; 18 Nov's Lunch
          is confirmed; Maruf added away days 21-23 Nov
    WHEN  Hijam (manager) changes them to start on 18 Nov
    THEN  every Lunch and Dinner of 18-20 Nov is Maruf's own 0, marked Not
          eating, the confirmed lunch included
    """
    lunch_default(session, flat)
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", served_on=date(2026, 11, 18)),
        clock(),
    )
    added = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=TODAY, last_day=date(2026, 11, 23)),
        clock(),
    )

    away.change_away(
        session,
        flat.hijam,
        added.away.id,
        AwayChangeIn(first_day=date(2026, 11, 18)),
        clock(),
    )

    written = {
        (day, flat.sessions[kind].id): service.entry_of(
            session, flat.maruf.id, flat.sessions[kind].id, day
        )
        for day in (date(2026, 11, 18), date(2026, 11, 19), date(2026, 11, 20))
        for kind in ("Lunch", "Dinner")
    }
    assert {
        key: (entry.own, entry.sure_at is not None)
        for key, entry in written.items()
        if entry is not None
    } == {key: (Decimal(0), True) for key in written}


def test_a_confirmed_day_taken_out_gets_the_default_written(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, the home's default lunch of 1; 18 Nov's Lunch
          is confirmed; Rabbi added Maruf's away days 18-19 Nov
    WHEN  Rabbi changes them to start on 19 Nov
    THEN  Maruf's confirmed 18 Nov lunch is his default, own 1 with no mark,
          as confirming wrote it
    """
    lunch_default(session, flat)
    lunch = flat.sessions["Lunch"].id
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", served_on=date(2026, 11, 18)),
        clock(),
    )
    added = away.add_away(
        session,
        flat.rabbi,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 18),
            last_day=date(2026, 11, 19),
        ),
        clock(),
    )

    away.change_away(
        session,
        flat.rabbi,
        added.away.id,
        AwayChangeIn(first_day=date(2026, 11, 19)),
        clock(),
    )

    entry = service.entry_of(session, flat.maruf.id, lunch, date(2026, 11, 18))
    assert entry is not None
    assert (entry.own, entry.sure_at) == (Decimal(1), None)


def test_an_unconfirmed_past_day_taken_out_counts_the_default_again(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, the home's default lunch of 1; nothing is
          confirmed; Rabbi added Maruf's away days 18-19 Nov
    WHEN  Rabbi changes them to start on 19 Nov
    THEN  Maruf's 18 Nov lunch has no entry, and his default of 1 counts
    """
    lunch_default(session, flat)
    lunch = flat.sessions["Lunch"].id
    added = away.add_away(
        session,
        flat.rabbi,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 18),
            last_day=date(2026, 11, 19),
        ),
        clock(),
    )

    away.change_away(
        session,
        flat.rabbi,
        added.away.id,
        AwayChangeIn(first_day=date(2026, 11, 19)),
        clock(),
    )

    assert service.entry_of(session, flat.maruf.id, lunch, date(2026, 11, 18)) is None
    meal = service.meal_on(session, flat.maruf, lunch, date(2026, 11, 18), TODAY)
    assert meal is not None
    assert meal.own == Decimal(1)


def test_staff_cancel_cancels_the_whole_away_days(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, the home's default lunch of 1; 18 Nov's Lunch
          is confirmed; Rabbi added Maruf's away days 18-23 Nov
    WHEN  Rabbi cancels them
    THEN  they are cancelled, still 18-23 Nov; the confirmed 18 Nov lunch is
          Maruf's default, own 1 with no mark; no other day keeps an entry
    """
    lunch_default(session, flat)
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", served_on=date(2026, 11, 18)),
        clock(),
    )
    added = away.add_away(
        session,
        flat.rabbi,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 18),
            last_day=date(2026, 11, 23),
        ),
        clock(),
    )

    away.cancel_away(session, flat.rabbi, added.away.id, clock())

    saved = session.get_one(Absence, added.away.id)
    assert (saved.status, saved.first_day, saved.last_day) == (
        AbsenceStatus.CANCELLED,
        date(2026, 11, 18),
        date(2026, 11, 23),
    )
    entries = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert [(e.served_on, e.own, e.sure_at) for e in entries] == [
        (date(2026, 11, 18), Decimal(1), None)
    ]


def test_a_members_past_days_are_a_request_with_nothing_written(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov
    WHEN  Maruf adds away days 18-23 Nov
    THEN  they wait for the owner or a manager; no meal is written, and the
          answer has no change to today or the grid, and nothing skipped
    """
    changed = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 18), last_day=date(2026, 11, 23)),
        clock(),
    )

    saved = session.exec(select(Absence)).one()
    assert saved.status == AbsenceStatus.PENDING
    assert session.exec(select(MealEntry)).all() == []
    assert (changed.today, changed.month, changed.skipped, changed.away_until) == (
        None,
        None,
        [],
        None,
    )


def test_a_request_blocks_overlapping_away_days(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's request for away days 18-19 Nov, waiting
    WHEN  he adds away days 19-22 Nov
    THEN  it is refused with 409 "Maruf is already away 18–19 Nov 2026."
    """
    away_row(session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.PENDING)

    with pytest.raises(HTTPException) as refused:
        away.add_away(
            session,
            flat.maruf,
            AwayIn(first_day=date(2026, 11, 19), last_day=date(2026, 11, 22)),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "Maruf is already away 18–19 Nov 2026.",
    )


def test_a_member_cancels_their_request(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch of 1; Maruf's request for away days
          18-23 Nov, waiting; it is 10:00 on 21 Nov
    WHEN  he cancels it
    THEN  it is cancelled whole, still 18-23 Nov; no meal is written
    """
    lunch_default(session, flat)
    asked = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-23", AbsenceStatus.PENDING
    )

    away.cancel_away(session, flat.maruf, asked.id, clock())

    saved = session.get_one(Absence, asked.id)
    assert (saved.status, saved.first_day, saved.last_day) == (
        AbsenceStatus.CANCELLED,
        date(2026, 11, 18),
        date(2026, 11, 23),
    )
    assert session.exec(select(MealEntry)).all() == []


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (
            AbsenceStatus.PENDING,
            "These away days wait for the owner or a manager. "
            "Cancel them and ask again.",
        ),
        (AbsenceStatus.DECLINED, "These away days were declined."),
    ],
    ids=["waiting", "declined"],
)
def test_waiting_or_declined_away_days_cant_be_changed(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    status: AbsenceStatus,
    message: str,
) -> None:
    """
    GIVEN Maruf's away days 18-19 Nov, waiting for an answer or declined
    WHEN  he changes their note
    THEN  it is refused with 409 and why
    """
    asked = away_row(session, flat.maruf, "2026-11-18", "2026-11-19", status)
    if status == AbsenceStatus.DECLINED:
        asked.decided_by, asked.decided_at = flat.rabbi.id, clock()
        session.flush()

    with pytest.raises(HTTPException) as refused:
        away.change_away(
            session, flat.maruf, asked.id, AwayChangeIn(note="Back later"), clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (409, message)


def test_a_request_doesnt_make_anyone_away(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch of 1; Maruf's request for away days
          20-22 Nov, waiting; it is 10:00 on 21 Nov
    WHEN  he sets 2 lunches today
    THEN  it is saved; before it, his default of 1 counted today
    """
    lunch_default(session, flat)
    lunch = flat.sessions["Lunch"].id
    away_row(session, flat.maruf, "2026-11-20", "2026-11-22", AbsenceStatus.PENDING)
    counted = service.meal_on(session, flat.maruf, lunch, TODAY, TODAY)

    saved = service.save_meal_entry(
        session, flat.maruf, meals(flat, flat.maruf, own="2"), clock()
    )

    assert counted is not None
    assert counted.own == Decimal(1)
    assert saved.own == Decimal(2)


def test_approving_writes_the_meals_in_the_same_save(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch of 1; Hijam confirmed 18 Nov's Lunch,
          which wrote Maruf's 1; Maruf's request for away days 18-19 Nov
    WHEN  Hijam (manager) approves it at 10:00 on 21 Nov
    THEN  it is approved, decided by Hijam at 10:00; every Lunch and Dinner
          of 18-19 Nov is Maruf's own 0, marked Not eating, the confirmed
          lunch included; nothing is skipped
    """
    lunch_default(session, flat)
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Lunch", served_on=date(2026, 11, 18)),
        clock(),
    )
    asked = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.PENDING
    )

    changed = away.approve_away(session, flat.hijam, asked.id, clock())

    saved = session.get_one(Absence, asked.id)
    assert (saved.status, saved.decided_by, saved.decided_at) == (
        AbsenceStatus.APPROVED,
        flat.hijam.id,
        clock(),
    )
    assert changed.skipped == []
    entries = session.exec(
        select(MealEntry).where(MealEntry.membership_id == flat.maruf.id)
    ).all()
    assert {
        (entry.served_on, entry.meal_session_id): (entry.own, entry.sure_at is not None)
        for entry in entries
    } == {
        (day, flat.sessions[kind].id): (Decimal(0), True)
        for day in (date(2026, 11, 18), date(2026, 11, 19))
        for kind in ("Lunch", "Dinner")
    }


def test_declining_keeps_the_request_and_writes_nothing(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN the home's default lunch of 1; Maruf's request for away days
          18-19 Nov
    WHEN  Hijam (manager) declines it at 10:00 on 21 Nov
    THEN  it is declined, still 18-19 Nov, decided by Hijam at 10:00; no
          meal is written
    """
    lunch_default(session, flat)
    asked = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.PENDING
    )

    away.decline_away(session, flat.hijam, asked.id, clock())

    saved = session.get_one(Absence, asked.id)
    assert (
        saved.status,
        saved.first_day,
        saved.last_day,
        saved.decided_by,
        saved.decided_at,
    ) == (
        AbsenceStatus.DECLINED,
        date(2026, 11, 18),
        date(2026, 11, 19),
        flat.hijam.id,
        clock(),
    )
    assert session.exec(select(MealEntry)).all() == []


@pytest.mark.parametrize(
    ("action", "status"),
    [("approve", "approved"), ("decline", "declined")],
    ids=["approve", "decline"],
)
def test_answers_are_kept_in_history(
    session: Session, flat: Flat, clock: MovableClock, action: str, status: str
) -> None:
    """
    GIVEN Maruf's request for away days 18-19 Nov, saved straight in the
          database
    WHEN  Hijam (manager) approves or declines it
    THEN  the history has the answer, by Hijam, with the status before and
          after
    """
    asked = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.PENDING
    )

    {"approve": away.approve_away, "decline": away.decline_away}[action](
        session, flat.hijam, asked.id, clock()
    )

    row = session.exec(
        select(ChangeLog).where(ChangeLog.entity == ChangeEntity.ABSENCE)
    ).one()
    before = {
        "first_day": "2026-11-18",
        "last_day": "2026-11-19",
        "note": None,
        "status": "pending",
    }
    after = before | {"status": status}
    assert (
        row.action,
        row.entity_id,
        row.changed_by,
        row.old_values,
        row.new_values,
    ) == (ChangeAction.UPDATE, asked.id, flat.hijam.id, before, after)


def test_a_member_asks_again_after_a_decline(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's request for away days 18-19 Nov, declined by Hijam
    WHEN  he asks for 18-19 Nov again
    THEN  the new request is saved, waiting
    """
    declined = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.DECLINED
    )
    declined.decided_by, declined.decided_at = flat.hijam.id, clock()
    session.flush()

    asked = away.add_away(
        session,
        flat.maruf,
        AwayIn(first_day=date(2026, 11, 18), last_day=date(2026, 11, 19)),
        clock(),
    )

    assert asked.away.status == AbsenceStatus.PENDING


@pytest.mark.parametrize("action", ["approve", "decline"])
@pytest.mark.parametrize(
    "status",
    [AbsenceStatus.APPROVED, AbsenceStatus.DECLINED, AbsenceStatus.CANCELLED],
    ids=["approved", "declined", "cancelled"],
)
def test_answering_a_request_no_longer_waiting_is_refused(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    action: str,
    status: AbsenceStatus,
) -> None:
    """
    GIVEN Maruf's away days 18-19 Nov, already approved, declined or
          cancelled
    WHEN  Hijam (manager) approves or declines them
    THEN  it is refused with 409 "This away request was already answered or
          cancelled."; they stay as they were, with nothing in the history
    """
    answered = away_row(session, flat.maruf, "2026-11-18", "2026-11-19", status)

    with pytest.raises(HTTPException) as refused:
        {"approve": away.approve_away, "decline": away.decline_away}[action](
            session, flat.hijam, answered.id, clock()
        )

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "This away request was already answered or cancelled.",
    )
    session.refresh(answered)
    assert (answered.status, answered.decided_by) == (status, None)
    assert session.exec(select(ChangeLog)).all() == []


def test_approving_a_request_that_now_overlaps_is_refused(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN Maruf's request for away days 18-19 Nov; approved away days of
          his on 19 Nov, saved straight in the database
    WHEN  Hijam (manager) approves the request
    THEN  it is refused with 409 "Maruf is already away 19 Nov 2026."; the
          request still waits, and no meal is written
    """
    asked = away_row(
        session, flat.maruf, "2026-11-18", "2026-11-19", AbsenceStatus.PENDING
    )
    away_row(session, flat.maruf, "2026-11-19", "2026-11-19")

    with pytest.raises(HTTPException) as refused:
        away.approve_away(session, flat.hijam, asked.id, clock())

    assert (refused.value.status_code, refused.value.detail) == (
        409,
        "Maruf is already away 19 Nov 2026.",
    )
    session.refresh(asked)
    assert asked.status == AbsenceStatus.PENDING
    assert session.exec(select(MealEntry)).all() == []


def test_away_days_set_guest_meals_on_every_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf saved 1 lunch and 2 guests today
    WHEN  Hijam (manager) adds Maruf away 20-22 Nov with 1 guest meal at
          dinner
    THEN  every dinner of 20-22 Nov is own 0, marked Not eating, with 1
          guest; today's lunch keeps its 2 guests
    """
    lunch, dinner = flat.sessions["Lunch"].id, flat.sessions["Dinner"].id
    service.put_entry(
        session,
        flat.maruf,
        flat.maruf,
        lunch,
        TODAY,
        own=Decimal(1),
        guests=Decimal(2),
        now=clock(),
    )

    away.add_away(
        session,
        flat.hijam,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 20),
            last_day=date(2026, 11, 22),
            guests=[AwayGuestsIn(meal_session_id=dinner, guests=Decimal(1))],
        ),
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
        (20, False, Decimal(0), Decimal(1), True),
        (20, True, Decimal(0), Decimal(0), True),
        (21, False, Decimal(0), Decimal(1), True),
        (21, True, Decimal(0), Decimal(2), True),
        (22, False, Decimal(0), Decimal(1), True),
        (22, True, Decimal(0), Decimal(0), True),
    ]


def test_a_change_sets_guest_meals_on_every_away_day(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf away 18-22 Nov; 18 Nov dinner is
          confirmed
    WHEN  Hijam (manager) changes only their guests: 1 at dinner
    THEN  every dinner of 18-22 Nov has 1 guest, own 0, the confirmed one
          and the past days included
    """
    dinner = flat.sessions["Dinner"].id
    service.confirm_days(
        session,
        flat.hijam,
        confirm(flat, "Dinner", served_on=date(2026, 11, 18)),
        clock(),
    )
    added = away.add_away(
        session,
        flat.hijam,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 18),
            last_day=date(2026, 11, 22),
        ),
        clock(),
    )

    away.change_away(
        session,
        flat.hijam,
        added.away.id,
        AwayChangeIn(guests=[AwayGuestsIn(meal_session_id=dinner, guests=Decimal(1))]),
        clock(),
    )

    dinners = session.exec(
        select(MealEntry).where(
            MealEntry.membership_id == flat.maruf.id,
            MealEntry.meal_session_id == dinner,
        )
    ).all()
    assert sorted((e.served_on.day, e.own, e.guests) for e in dinners) == [
        (day, Decimal(0), Decimal(1)) for day in range(18, 23)
    ]


def test_a_members_guest_meals_start_today(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Maruf away 19-23 Nov, added by Hijam
    WHEN  Maruf changes only their guests: 1 at dinner
    THEN  21-23 Nov dinners have 1 guest; 19-20 Nov keep none; nothing
          before today is listed as left as it was
    """
    dinner = flat.sessions["Dinner"].id
    added = away.add_away(
        session,
        flat.hijam,
        AwayIn(
            membership_id=flat.maruf.id,
            first_day=date(2026, 11, 19),
            last_day=date(2026, 11, 23),
        ),
        clock(),
    )

    changed = away.change_away(
        session,
        flat.maruf,
        added.away.id,
        AwayChangeIn(guests=[AwayGuestsIn(meal_session_id=dinner, guests=Decimal(1))]),
        clock(),
    )

    dinners = session.exec(
        select(MealEntry).where(
            MealEntry.membership_id == flat.maruf.id,
            MealEntry.meal_session_id == dinner,
        )
    ).all()
    assert sorted((e.served_on.day, e.guests) for e in dinners) == [
        (19, Decimal(0)),
        (20, Decimal(0)),
        (21, Decimal(1)),
        (22, Decimal(1)),
        (23, Decimal(1)),
    ]
    assert changed.skipped == []


def test_a_request_cant_set_guest_meals(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov
    WHEN  Maruf adds away days 18-19 Nov, which wait, with 1 guest at dinner
    THEN  400 "Guest meals can't be set on days that wait for the owner or
          a manager.", and nothing is saved
    """
    dinner = flat.sessions["Dinner"].id

    with pytest.raises(HTTPException) as refused:
        away.add_away(
            session,
            flat.maruf,
            AwayIn(
                first_day=date(2026, 11, 18),
                last_day=date(2026, 11, 19),
                guests=[AwayGuestsIn(meal_session_id=dinner, guests=Decimal(1))],
            ),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (
        400,
        "Guest meals can't be set on days that wait for the owner or a manager.",
    )
    assert session.exec(select(Absence)).all() == []


@pytest.mark.parametrize(
    ("which", "status", "message"),
    [
        ("off", 400, "Breakfast is off in this home."),
        ("another home's", 404, "Meal session not found."),
        ("unknown", 404, "Meal session not found."),
    ],
)
def test_guest_meals_in_an_off_or_unknown_session_are_refused(
    session: Session,
    flat: Flat,
    clock: MovableClock,
    which: str,
    status: int,
    message: str,
) -> None:
    """
    GIVEN "Our Flat" at 10:00 on 21 Nov, with Breakfast off
    WHEN  Hijam (manager) adds Maruf away 21-22 Nov with 1 guest in
          Breakfast, in Old Fort's dinner, or in a session that doesn't exist
    THEN  it is refused with the reason, and nothing is saved
    """
    session_id = {
        "off": lambda: flat.sessions["Breakfast"].id,
        "another home's": lambda: old_fort_session(session, "Dinner").id,
        "unknown": uuid.uuid7,
    }[which]()

    with pytest.raises(HTTPException) as refused:
        away.add_away(
            session,
            flat.hijam,
            AwayIn(
                membership_id=flat.maruf.id,
                first_day=TODAY,
                last_day=date(2026, 11, 22),
                guests=[AwayGuestsIn(meal_session_id=session_id, guests=Decimal(1))],
            ),
            clock(),
        )

    assert (refused.value.status_code, refused.value.detail) == (status, message)
    assert session.exec(select(Absence)).all() == []


def test_away_days_answer_my_planned_until(
    session: Session, flat: Flat, clock: MovableClock
) -> None:
    """
    GIVEN at 10:00 on 21 Nov, Rabbi answered eating at lunch on 26 Nov
    WHEN  he adds away days 25-27 Nov
    THEN  the answer has no last planned day: away days aren't planned
    """
    service.put_entry(
        session,
        flat.rabbi,
        flat.rabbi,
        flat.sessions["Lunch"].id,
        date(2026, 11, 26),
        own=Decimal(1),
        sure=True,
        now=clock(),
    )

    changed = away.add_away(
        session,
        flat.rabbi,
        AwayIn(first_day=date(2026, 11, 25), last_day=date(2026, 11, 27)),
        clock(),
    )

    assert changed.my_planned_until is None
