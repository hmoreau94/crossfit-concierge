"""Match weekly rules to concrete sessions."""
from .models import Rule, Session


def matches(rule: Rule, s: Session) -> bool:
    """A rule matches a session on weekday, local start time and type (and name if exact)."""
    if s.start.weekday() != rule.weekday or s.start.strftime("%H:%M") != rule.time or s.type != rule.type:
        return False
    return rule.exact_name is None or s.name == rule.exact_name
