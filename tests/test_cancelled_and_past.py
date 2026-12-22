from datetime import date, datetime
from zoneinfo import ZoneInfo

from concierge import store
from concierge.models import Rule, Session
from concierge.week import day_entries
from conftest import RAW_SESSIONS

SESSIONS = [Session.from_json(x) for x in RAW_SESSIONS]
PARIS = ZoneInfo("Europe/Paris")


def test_today_after_class_is_past_not_closed():
    now = datetime(2026, 12, 22, 20, 51, tzinfo=PARIS)
    sessions = [s for s in SESSIONS if s.start.date() != date(2026, 12, 22)]  # Deciplus hides started classes
    (e,) = day_entries(date(2026, 12, 22), [Rule(1, "07:00", "CrossFit")], sessions, None, now)
    assert e.status == "past"


def test_future_empty_day_is_still_closed():
    now = datetime(2026, 12, 22, 20, 51, tzinfo=PARIS)
    (e,) = day_entries(date(2026, 12, 25), [Rule(4, "07:00", "CrossFit")], SESSIONS, None, now)
    assert e.status == "closed"


def test_manually_cancelled_class_is_skipped(services):
    db = services.db
    u = store.ensure_user(db, "a@b.c", "A")
    mon = next(s for s in SESSIONS if s.start.date() == date(2026, 12, 29) and s.type == "CrossFit" and s.start.hour == 7)
    held = Session(**{**mon.__dict__, "status": "registered"})
    store.track_bookings(db, u["id"], [held])
    store.track_bookings(db, u["id"], [mon])  # free again: the member cancelled
    cancelled = store.cancelled_session_ids(db, u["id"])
    assert mon.id in cancelled
    (e,) = day_entries(date(2026, 12, 29), [Rule(1, "07:00", "CrossFit")], SESSIONS, None, None, cancelled)
    assert e.status == "skipped" and e.reason == "cancelled"


def test_started_morning_class_is_past_when_an_evening_class_remains():
    now = datetime(2026, 12, 22, 10, 0, tzinfo=PARIS)
    sessions = [s for s in SESSIONS if not (s.start.date() == date(2026, 12, 22) and s.start.hour < 10)]
    sessions.append(Session(**{**SESSIONS[0].__dict__, "id": 999001, "start": datetime(2026, 12, 22, 18, 0, tzinfo=PARIS),
                               "bookable_at": datetime(2026, 12, 20, 18, 0, tzinfo=PARIS), "activity_id": 1, "status": "available"}))
    (e,) = day_entries(date(2026, 12, 22), [Rule(1, "07:00", "CrossFit")], sessions, None, now)
    assert e.status == "past"
