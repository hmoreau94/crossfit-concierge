"""Pure decision step of the booking engine: which sessions to book, join on the waitlist, or skip."""
from dataclasses import dataclass

from .models import Rule, Session
from .rules import plan


@dataclass(frozen=True)
class Action:
    rule: Rule
    session: Session
    verb: str  # book | waitlist | skip-conflict | skip-full


def decide(rules: list[Rule], sessions: list[Session], already_booked_days: set) -> list[Action]:
    """Pure decision step: which sessions to book, join on waitlist, or skip. No I/O, easy to test."""
    actions, taken = [], set(already_booked_days)
    for rule, s in sorted(plan(rules, sessions), key=lambda p: p[1].start):
        day = s.start.date()
        if s.status in ("registered", "registered-waiting-list"):
            taken.add(day)
            continue
        if day in taken:
            actions.append(Action(rule, s, "skip-conflict"))
            continue
        verb = "book" if s.booked < s.capacity and s.status == "available" else "waitlist"
        actions.append(Action(rule, s, verb))
        taken.add(day)
    return actions
