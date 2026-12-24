"""A class the member holds is always shown. One booked by hand never stops the booking of a weekly class."""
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


def test_class_booked_by_hand_never_stops_the_weekly_class_that_day():
    assert got([Rule(2, "12:15", "CrossFit")]) == [("07:00", "booked", None), ("12:15", "would_waitlist", None)]


def test_a_waitlist_place_taken_by_hand_is_shown_too():
    s = [replace(x, status="registered-waiting-list") if x.status == "registered" else x for x in SESSIONS]
    assert got([Rule(2, "12:15", "CrossFit")], s) == [("07:00", "waitlist", None), ("12:15", "would_waitlist", None)]


def test_open_gym_held_on_a_day_without_classes_does_not_say_closed():
    s = [replace(x, activity_id=2) for x in SESSIONS if x.start.date() == WED and x.status == "registered"]
    assert got([Rule(2, "12:15", "CrossFit")], s) == [("07:00", "booked", None)]
    assert got([Rule(2, "07:00", "Open Gym")], s) == [("07:00", "booked", None)]


def test_class_booked_by_hand_is_shown_while_away():
    assert got([Rule(2, "12:15", "CrossFit")], away=Away(WED, WED)) == [("07:00", "booked", None)]


def test_two_classes_at_the_same_time_show_the_one_held():
    held = next(x for x in SESSIONS if x.start.date() == WED and x.status == "registered")
    twin = replace(held, id=1, status="available", booked=0)
    e = day_entries(WED, [Rule(2, "07:00", "CrossFit")], [twin, *SESSIONS], None, None)
    assert [(x.status, x.session.id) for x in e] == [("booked", held.id)]


def test_engine_books_the_weekly_class_on_a_day_with_a_class_booked_by_hand(services):
    now = services.now()
    user = store.ensure_user(services.db, services.user_email, services.user_name)
    evening = replace(SESSIONS[0], id=77, activity_id=1, status="available", booked=0, capacity=14,
                      start=now.replace(hour=18, minute=0), bookable_at=now - timedelta(days=1))
    by_hand = replace(evening, id=76, status="registered", start=now.replace(hour=12, minute=15))
    store.insert_rule(services.db, user["id"], now.weekday(), "18:00", "CrossFit", None, True)
    assert [a["session_id"] for a in engine.would_do(services, user, [by_hand, evening])] == [77]
