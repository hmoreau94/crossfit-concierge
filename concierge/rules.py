"""Match weekly rules to concrete sessions."""
from .models import Rule, Session


def matches(rule: Rule, s: Session) -> bool:
    """A rule matches a session on weekday, local start time and type (and name if exact)."""
    if s.start.weekday() != rule.weekday or s.start.strftime("%H:%M") != rule.time or s.type != rule.type:
        return False
    return rule.exact_name is None or s.name == rule.exact_name


def plan(rules: list[Rule], sessions: list[Session]) -> list[tuple[Rule, Session | None]]:
    """For each rule and each matching date in the schedule, the session to book.

    A rule with no session on a given date (gym closed) simply yields nothing for that date.
    One booking per calendar day at most is enforced by the caller (conflict detection).
    """
    return [(r, s) for r in rules for s in sessions if matches(r, s)]
