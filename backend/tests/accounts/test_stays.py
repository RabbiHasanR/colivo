from datetime import date

from sqlmodel import Session, select

from app.modules.accounts import stays
from app.modules.accounts.models import Membership, MembershipPeriod
from tests.conftest import new_member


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
