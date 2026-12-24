"""What the engine WOULD do over the coming days, for one user, from stored sessions and rules.

Pure functions over data (no I/O) so the route and the scheduler share one decision.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from . import settings
from .away import Away
from .models import HELD_STATUSES, Rule, Session
from .rules import matches

# Day entry statuses shown by the app.
BOOKED, WOULD_BOOK, WAITLIST, WOULD_WAITLIST, SKIPPED, CLOSED, PAUSED, PAST, FAILED = (
    "booked", "would_book", "waitlist", "would_waitlist", "skipped", "closed", "paused", "past", "failed")


@dataclass(frozen=True)
class Entry:
    day: date
    status: str
    rule: Rule | None = None
    session: Session | None = None
    reason: str | None = None
    note: str | None = None  # plain sentence for the UI
    opens_at: datetime | None = None  # when the class becomes bookable (would_* in the future)

    def as_dict(self) -> dict:
        s = self.session
        return {
            "status": self.status, "reason": self.reason, "note": self.note,
            "time": self.rule.time if self.rule else (s.start.strftime("%H:%M") if s else None),
            "type": self.rule.type if self.rule else (s.type if s else None),
            "name": s.name if s else None, "session_id": s.id if s else None,
            "capacity": s.capacity if s else None, "booked": s.booked if s else None,
            "opens_at": self.opens_at.isoformat() if self.opens_at else None,
        }


def _gym_has_classes(day: date, sessions: list[Session]) -> bool:
    return any(s.start.date() == day and s.type not in ("Open Gym", "Intro") for s in sessions)


def build_week(rules: list[Rule], sessions: list[Session], away: Away | None, today: date,
               days: int | None = None, now: datetime | None = None,
               cancelled: frozenset[int] = frozenset(), failed: dict[int, str] | None = None) -> list[dict]:
    """One dict per day from today: the entries the engine would produce."""
    days = days or settings.MAX_DAYS + 1
    out = []
    for i in range(days):
        day = today + timedelta(days=i)
        out.append({"date": day.isoformat(), "weekday": day.weekday(),
                    "entries": [e.as_dict() for e in day_entries(day, rules, sessions, away, now, cancelled, failed)]})
    return out


def day_entries(day: date, rules: list[Rule], sessions: list[Session], away: Away | None,
                now: datetime | None, cancelled: frozenset[int] = frozenset(), failed: dict[int, str] | None = None) -> list[Entry]:
    """The rules' entries for one day, plus every class the member holds that no rule accounts for (booked by hand).

    Those are only shown: a class booked by hand never stops the booking of a weekly class that day.
    """
    out = _rule_entries(day, rules, sessions, away, now, cancelled, failed)
    shown = {e.session.id for e in out if e.session}
    extra = [Entry(day, BOOKED if s.status == "registered" else WAITLIST, None, s,
                   note="Kept while you’re away." if away and away.covers(day) else None if s.status == "registered" else "You are on the waitlist.")
             for s in sessions if s.start.date() == day and s.status in HELD_STATUSES and s.id not in shown]
    if extra:
        out = [e for e in out if e.status not in (PAUSED, CLOSED)]  # "Away" or "Gym closed" would contradict the class held that day
    return sorted(out + extra, key=lambda e: e.rule.time if e.rule else e.session.start.strftime("%H:%M"))


def _span(s: Session) -> tuple[datetime, datetime]:
    return s.start, s.start + timedelta(seconds=s.duration)


def _rule_entries(day: date, rules: list[Rule], sessions: list[Session], away: Away | None, now: datetime | None,
                  cancelled: frozenset[int], failed: dict[int, str] | None) -> list[Entry]:
    day_rules = sorted((r for r in rules if r.weekday == day.weekday()), key=lambda r: r.time)
    if not day_rules:
        return []
    if not _gym_has_classes(day, sessions):
        # Deciplus only lists classes that have not started: once today's are over the day looks empty, which is
        # not a closed gym. Rules whose time has passed are simply done.
        if now and day == now.date():
            over = [r for r in day_rules if r.time <= now.strftime("%H:%M")]
            if over:
                return [Entry(day, PAST, r, reason="past", note="Already took place today.") for r in over]
        return [Entry(day, CLOSED, r, reason="gym_closed", note="Gym closed. Nothing booked.") for r in day_rules[:1]]
    if away and away.covers(day):  # first and last day included
        # A class the member chose to keep is still theirs: show it, so the week does not hide a real booking.
        todays = [s for s in sessions if s.start.date() == day]
        for r in day_rules:
            kept = next((x for x in todays if matches(r, x) and x.status in HELD_STATUSES), None)
            if kept:
                status = BOOKED if kept.status == "registered" else WAITLIST
                return [Entry(day, status, r, kept, note="Kept while you’re away.")]
        return [Entry(day, PAUSED, day_rules[0], reason="away", note=f"Away until {away.last:%a %d %b}.")]
    out = []
    todays = [s for s in sessions if s.start.date() == day]
    # Every weekly class is booked, even two on the same day, unless they overlap: then the one already held wins, or the earlier.
    busy = [_span(s) for r in day_rules for s in todays if s.status in HELD_STATUSES and matches(r, s)]
    for r in day_rules:
        s = next((x for x in sorted(todays, key=lambda x: x.status not in HELD_STATUSES) if matches(r, x)), None)  # the held one first
        if s is None and now and day == now.date() and r.time <= now.strftime("%H:%M"):
            out.append(Entry(day, PAST, r, reason="past", note="Already took place today."))  # started: Deciplus no longer lists it
            start = datetime.combine(day, time.fromisoformat(r.time), now.tzinfo)
            busy.append((start, start + timedelta(hours=1)))  # shortcut: its length is gone too, most classes last an hour
            continue
        if s is None:
            out.append(Entry(day, SKIPPED, r, reason="no_such_class", note=f"No {r.type} at {r.time} this day."))
            continue
        if s.id in cancelled and s.status not in ("registered", "registered-waiting-list", "waiting-list-registered"):
            out.append(Entry(day, SKIPPED, r, s, reason="cancelled", note="You cancelled this class: not booking it again."))
            continue
        if failed and s.id in failed and s.status not in ("registered", "registered-waiting-list", "waiting-list-registered"):
            # Tried and refused: shown once, never retried, and an overlapping class still gets its turn.
            out.append(Entry(day, FAILED, r, s, reason="failed", note=failed[s.id]))
            continue
        if s.status == "registered":
            out.append(Entry(day, BOOKED, r, s)); continue
        if s.status in ("registered-waiting-list", "waiting-list-registered"):
            out.append(Entry(day, WAITLIST, r, s, note="You are on the waitlist.")); continue
        if any(start < _span(s)[1] and s.start < end for start, end in busy):
            out.append(Entry(day, SKIPPED, r, s, reason="conflict", note="Overlaps another of your classes."))
            continue
        opens = s.bookable_at if (now and s.bookable_at > now) else None
        if s.status == "available" and s.booked < s.capacity:
            out.append(Entry(day, WOULD_BOOK, r, s, opens_at=opens))
        else:
            out.append(Entry(day, WOULD_WAITLIST, r, s, note="Class is full.", opens_at=opens))
        busy.append(_span(s))
    return out
