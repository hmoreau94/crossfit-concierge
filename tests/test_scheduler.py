import json
from pathlib import Path

from concierge.models import Rule, Session
from concierge.scheduler import decide

SESSIONS = [Session.from_json(x) for x in json.loads((Path(__file__).parent / "fixtures" / "sessions.json").read_text())]


def test_one_booking_per_day_and_conflicts_skipped():
    rules = [Rule(1, "07:00", "CrossFit"), Rule(1, "08:00", "CrossFit")]
    actions = decide(rules, SESSIONS, set())
    by_day = {}
    for a in actions:
        by_day.setdefault(a.session.start.date(), []).append(a.verb)
    assert all(v.count("book") + v.count("waitlist") <= 1 for v in by_day.values())
    assert any("skip-conflict" in v for v in by_day.values())
