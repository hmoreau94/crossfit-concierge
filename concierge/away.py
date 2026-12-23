"""The member's away period: the days they don't want anything booked.

Both ends are included: a class on the first or on the last day is not booked. Pure functions over data, plus the
one place that decides what happens to classes the member already holds inside the period.
"""
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .models import HELD_STATUSES, Session

log = logging.getLogger("concierge.away")

MAX_DAYS = 366  # a longer period is almost certainly a typo


@dataclass(frozen=True)
class Away:
    first: date
    last: date  # included

    def covers(self, day: date) -> bool:
        return self.first <= day <= self.last

    @property
    def resumes(self) -> date:
        return self.last + timedelta(days=1)

    def state(self, today: date) -> str:
        """none (over) | upcoming | active."""
        if self.last < today:
            return "none"
        return "active" if self.first <= today else "upcoming"


def user_away(user) -> Away | None:
    """The stored period, or None. A period that is already over still comes back: callers ask state(today)."""
    if not user["away_from"] or not user["away_to"]:
        return None
    return Away(date.fromisoformat(user["away_from"]), date.fromisoformat(user["away_to"]))


def current_away(user, today: date) -> Away | None:
    """The period that still matters (upcoming or active); None when there is none or it is over."""
    a = user_away(user)
    return a if a and a.state(today) != "none" else None


def view(user, today: date) -> dict:
    a = current_away(user, today)
    return {"state": a.state(today) if a else "none", "from": a.first.isoformat() if a else None,
            "to": a.last.isoformat() if a else None}


def held_in(sessions: list[Session], away: Away, now: datetime) -> list[Session]:
    """Classes the member holds (booked or waitlisted) that have not started and fall inside the period."""
    return sorted((s for s in sessions if s.status in HELD_STATUSES and s.start > now and away.covers(s.start.date())),
                  key=lambda s: s.start)


def describe(s: Session) -> dict:
    return {"session_id": s.id, "date": s.start.date().isoformat(), "time": s.start.strftime("%H:%M"), "name": s.name,
            "type": s.type, "status": "booked" if s.status == "registered" else "waitlist"}
