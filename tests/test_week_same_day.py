"""Every weekly class is booked, even two on the same day. Only classes that overlap in time exclude each other."""
from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from concierge.models import Rule
from concierge.week import day_entries
from test_week import SESSIONS

DAY = date(2026, 12, 29)  # a Tuesday
BASE = next(s for s in SESSIONS if s.start.date() == DAY)
MORNING, EVENING = Rule(1, "07:00", "CrossFit"), Rule(1, "18:00", "CrossFit")


def cls(id, time, status="available", activity_id=1, minutes=60):
    start = datetime.fromisoformat(f"{DAY}T{time}").replace(tzinfo=ZoneInfo("Europe/Paris"))
    return replace(BASE, id=id, activity_id=activity_id, start=start, bookable_at=start - timedelta(days=7), duration=minutes * 60,
                   status=status, booked=0, capacity=14)


def got(rules, sessions, now=None):
    return [(e.session.id if e.session else None, e.status, e.reason) for e in day_entries(DAY, rules, sessions, None, now)]


def test_two_weekly_classes_the_same_day_are_both_booked():
    assert got([MORNING, EVENING], [cls(1, "07:00"), cls(2, "18:00")]) == [(1, "would_book", None), (2, "would_book", None)]


def test_a_weekly_class_already_held_does_not_stop_the_other():
    assert got([MORNING, EVENING], [cls(1, "07:00", "registered"), cls(2, "18:00")]) == [(1, "booked", None), (2, "would_book", None)]
    assert got([MORNING, EVENING], [cls(1, "07:00"), cls(2, "18:00", "registered")]) == [(1, "would_book", None), (2, "booked", None)]


def test_the_answer_is_the_same_once_the_first_class_has_started():
    now = datetime(2026, 12, 29, 9, 0, tzinfo=ZoneInfo("Europe/Paris"))
    assert got([MORNING, EVENING], [cls(2, "18:00")], now) == [(None, "past", "past"), (2, "would_book", None)]


def test_overlapping_classes_are_never_both_booked():
    hyrox = Rule(1, "18:30", "Hyrox")
    assert got([EVENING, hyrox], [cls(1, "18:00"), cls(2, "18:30", activity_id=19)]) == [(1, "would_book", None), (2, "skipped", "conflict")]
    # the one already held wins, even when it is the later one
    assert got([EVENING, hyrox], [cls(1, "18:00"), cls(2, "18:30", "registered", 19)]) == [(1, "skipped", "conflict"), (2, "booked", None)]


def test_a_class_under_way_still_excludes_the_one_it_overlaps():
    now = datetime(2026, 12, 29, 18, 5, tzinfo=ZoneInfo("Europe/Paris"))  # the 18:00 is no longer listed
    rules = [EVENING, Rule(1, "18:30", "Hyrox"), Rule(1, "20:15", "CrossFit")]
    assert got(rules, [cls(2, "18:30", activity_id=19), cls(3, "20:15")], now) == [
        (None, "past", "past"), (2, "skipped", "conflict"), (3, "would_book", None)]


def test_both_classes_are_done_once_the_day_is_over():
    now = datetime(2026, 12, 29, 21, 0, tzinfo=ZoneInfo("Europe/Paris"))
    assert [(e.rule.time, e.status) for e in day_entries(DAY, [MORNING, EVENING], [], None, now)] == [("07:00", "past"), ("18:00", "past")]


def test_back_to_back_classes_do_not_overlap():
    assert got([EVENING, Rule(1, "19:00", "Hyrox")], [cls(1, "18:00"), cls(2, "19:00", activity_id=19)]) == [(1, "would_book", None), (2, "would_book", None)]
