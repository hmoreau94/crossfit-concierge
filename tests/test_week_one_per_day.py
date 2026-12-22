from dataclasses import replace
from datetime import date

from concierge.models import Rule
from concierge.week import day_entries
from test_week import SESSIONS


def test_later_registered_class_blocks_an_earlier_would_book_rule():
    """Wed 23 07:00 is registered. Pretend the user holds the 12:15 instead: the 07:00 rule must not book a second class."""
    sessions = [replace(s, status="registered") if (s.start.date() == date(2026, 12, 23) and s.start.strftime("%H:%M") == "12:15")
                else (replace(s, status="available", booked=0) if (s.start.date() == date(2026, 12, 23) and s.start.strftime("%H:%M") == "07:00") else s)
                for s in SESSIONS]
    out = day_entries(date(2026, 12, 23), [Rule(2, "07:00", "CrossFit"), Rule(2, "12:15", "CrossFit")], sessions, None, None)
    assert [e.status for e in out] == ["skipped", "booked"]
    assert out[0].reason == "conflict"
