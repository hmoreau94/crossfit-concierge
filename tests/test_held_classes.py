"""A class the member holds is always shown, and never doubled, whether or not it matches a weekly class."""
from dataclasses import replace
from datetime import date, timedelta

from concierge import engine, store
from concierge.away import Away
from concierge.models import Rule
from concierge.week import day_entries
from test_week import SESSIONS

WED = date(2026, 12, 23)  # the fixture holds the 07:00 CrossFit


def got(rules, sessions=SESSIONS, away=None, **kw):
    return [(e.as_dict()["time"], e.status, e.reason) for e in day_entries(WED, rules, sessions, away, None, **kw)]


def test_class_booked_by_hand_is_shown_without_any_weekly_class():
    assert got([]) == [("07:00", "booked", None)]


def test_class_booked_by_hand_blocks_the_weekly_class_that_day():
    assert got([Rule(2, "12:15", "CrossFit")]) == [("07:00", "booked", None), ("12:15", "skipped", "conflict")]


def test_a_waitlist_place_taken_by_hand_counts_too():
    s = [replace(x, status="registered-waiting-list") if x.status == "registered" else x for x in SESSIONS]
    assert got([Rule(2, "12:15", "CrossFit")], s) == [("07:00", "waitlist", None), ("12:15", "skipped", "conflict")]


def test_open_gym_is_shown_but_does_not_cost_the_weekly_class():
    s = [replace(x, activity_id=2) if x.status == "registered" else x for x in SESSIONS]
    assert got([Rule(2, "12:15", "CrossFit")], s) == [("07:00", "booked", None), ("12:15", "would_waitlist", None)]


def test_class_booked_by_hand_is_shown_while_away():
    assert got([Rule(2, "12:15", "CrossFit")], away=Away(WED, WED)) == [("07:00", "booked", None)]


def test_two_classes_at_the_same_time_show_the_one_held():
    held = next(x for x in SESSIONS if x.start.date() == WED and x.status == "registered")
    twin = replace(held, id=1, status="available", booked=0)
    e = day_entries(WED, [Rule(2, "07:00", "CrossFit")], [twin, *SESSIONS], None, None)
    assert [(x.status, x.session.id) for x in e] == [("booked", held.id)]


def test_engine_does_not_book_on_top_of_a_class_that_has_started(services):
    """Deciplus stops listing a class when it starts: the bookings log remembers it, so the evening class is not a second one."""
    now = services.now()
    user = store.ensure_user(services.db, services.user_email, services.user_name)
    evening = replace(SESSIONS[0], id=77, activity_id=1, status="available", booked=0, capacity=14,
                      start=now.replace(hour=18, minute=0), bookable_at=now - timedelta(days=1))
    store.insert_rule(services.db, user["id"], now.weekday(), "18:00", "CrossFit", None, True)
    assert [a["session_id"] for a in engine.would_do(services, user, [evening])] == [77]
    morning = now.replace(hour=7, minute=0).isoformat()
    store.upsert_booking(services.db, user["id"], 76, morning, "Open Gym", "Open Gym", "booked")
    store.upsert_booking(services.db, user["id"], 75, morning, "CrossFit", "CrossFit", "waitlist")
    assert engine.would_do(services, user, [evening]), "neither open gym nor a waitlist place that never came counts"
    store.upsert_booking(services.db, user["id"], 74, morning, "CrossFit", "CrossFit", "booked")
    assert engine.would_do(services, user, [evening]) == []
