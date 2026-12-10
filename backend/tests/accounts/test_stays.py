from datetime import date

from sqlmodel import Session, select

from app.modules.accounts import stays
from app.modules.accounts.models import Membership, MembershipPeriod
from app.modules.accounts.schemas import StayChangeIn
from app.modules.history.models import ChangeAction, ChangeEntity, ChangeLog
from tests.conftest import MovableClock, new_member


def stays_of(session: Session, member: Membership) -> list[MembershipPeriod]:
    """A member's stays, earliest first."""
    return list(
        session.exec(
            select(MembershipPeriod)
            .where(MembershipPeriod.membership_id == member.id)
            .order_by(MembershipPeriod.starts_on)  # type: ignore[arg-type]
        )
    )


def left_and_came_back(
    session: Session, member: Membership, left_on: date, back_on: date
) -> None:
    """End the member's stay on ``left_on`` and open a new one from ``back_on``."""
    [stay] = stays_of(session, member)
    stay.ends_on = left_on
    session.add(
        MembershipPeriod(
            home_id=member.home_id, membership_id=member.id, starts_on=back_on
        )
    )
    session.flush()


def test_stays_are_listed_latest_first(session: Session, owner: Membership) -> None:
    """
    GIVEN "Our Flat": Maruf lived there from 1 Nov, left on 12 Nov and came
          back on 13 Nov; the owner doesn't live there (no stay)
    WHEN  the owner lists Maruf's stays, and their own
    THEN  Maruf's open stay comes first, then the one that ended; the owner
          has none
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    left_and_came_back(session, maruf, date(2026, 11, 12), date(2026, 11, 13))
    for stay in stays_of(session, owner):
        session.delete(stay)
    session.flush()

    listed = stays.list_stays(session, owner, maruf.id)
    none = stays.list_stays(session, owner, owner.id)

    assert [(each.starts_on, each.ends_on) for each in listed.stays] == [
        (date(2026, 11, 13), None),
        (date(2026, 11, 1), date(2026, 11, 12)),
    ]
    assert none.stays == []


def test_owner_changes_a_stays_dates_and_history_keeps_both(
    session: Session, owner: Membership, clock: MovableClock
) -> None:
    """
    GIVEN Maruf lived in "Our Flat" from 1 Nov 2026, left on 12 Nov and came
          back on 13 Nov
    WHEN  the owner changes his first stay to run from 3 Nov to 10 Nov
    THEN  the answer and the stay have the new dates, and one history row
          keeps the old and the new
    """
    maruf = new_member(session, owner.home_id, "Maruf", "+8801812345678")
    left_and_came_back(session, maruf, date(2026, 11, 12), date(2026, 11, 13))
    first = stays_of(session, maruf)[0]
    change = StayChangeIn(starts_on=date(2026, 11, 3), ends_on=date(2026, 11, 10))

    answer = stays.change_stay(session, owner, maruf.id, first.id, change, clock())

    assert [(each.starts_on, each.ends_on) for each in answer.stays] == [
        (date(2026, 11, 13), None),
        (date(2026, 11, 3), date(2026, 11, 10)),
    ]
    [row] = session.exec(
        select(ChangeLog).where(
            ChangeLog.entity == ChangeEntity.MEMBERSHIP_PERIOD,
            ChangeLog.entity_id == first.id,
        )
    ).all()
    assert (row.action, row.changed_by) == (ChangeAction.UPDATE, owner.id)
    assert row.old_values == {"starts_on": "2026-11-01", "ends_on": "2026-11-12"}
    assert row.new_values == {"starts_on": "2026-11-03", "ends_on": "2026-11-10"}
