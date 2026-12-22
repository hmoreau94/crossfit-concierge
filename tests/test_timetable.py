import json
from pathlib import Path

from concierge.models import HIDDEN_BY_DEFAULT, Rule, Session
from concierge.rules import matches
from concierge.timetable import usual_slots

FIX = Path(__file__).parent / "fixtures"
SESSIONS = [Session.from_json(x) for x in json.loads((FIX / "sessions.json").read_text())]


def test_usual_slots_ignore_holiday_weeks():
    slots = usual_slots(SESSIONS)
    visible = [s for s in slots if s.type not in HIDDEN_BY_DEFAULT]
    assert 50 <= len(visible) <= 65  # about 54-57 usual classes once Open Gym and Intro are left out
    assert any(s.weekday == 1 and s.time == "07:00" and s.type == "CrossFit" for s in slots)
    # Christmas week (Dec 21 and 28) is partial, so it never drives the result
    assert all(s.weeks_seen >= 3 for s in slots)


def test_type_and_exact_rules():
    s = next(x for x in SESSIONS if x.type == "Spé" and x.start.weekday() == 3 and x.start.strftime("%H:%M") == "12:15")
    assert matches(Rule(3, "12:15", "Spé"), s)
    assert matches(Rule(3, "12:15", "Spé", exact_name=s.name), s)
    assert not matches(Rule(3, "12:15", "Spé", exact_name="Other"), s)
    assert not matches(Rule(3, "12:15", "Hyrox"), s)
