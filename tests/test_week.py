import json
from datetime import date

from concierge import store
from concierge.away import Away
from concierge.deciplus import DeciplusAuthError, DeciplusError, DeciplusRateLimited
from concierge.models import Rule, Session
from concierge.week import build_week
from conftest import RAW_SESSIONS

SESSIONS = [Session.from_json(x) for x in RAW_SESSIONS]
TODAY = date(2026, 12, 22)


def entries(rules, paused=None, today=TODAY, days=10, sessions=SESSIONS):
    return {d["date"]: d["entries"] for d in build_week(rules, sessions, paused, today, days=days)}


def test_registered_class_is_booked_and_full_class_would_waitlist():
    w = entries([Rule(2, "07:00", "CrossFit"), Rule(2, "12:15", "CrossFit")])
    # Wed 23: registered at 07:00 -> booked; the 12:15 rule is a conflict with it
    assert [e["status"] for e in w["2026-12-23"]] == ["booked", "skipped"]
    assert w["2026-12-23"][1]["reason"] == "conflict"
    only = entries([Rule(2, "12:15", "CrossFit")], sessions=[s for s in SESSIONS if s.status != "registered"])
    assert only["2026-12-23"][0]["status"] == "would_waitlist"


def test_would_book_and_days_without_rules_are_empty():
    w = entries([Rule(1, "07:00", "CrossFit")])
    assert w["2026-12-29"][0]["status"] == "would_book" and w["2026-12-29"][0]["session_id"]
    assert w["2026-12-24"] == []


def test_closed_day_is_reported_not_booked():
    w = entries([Rule(4, "07:00", "CrossFit")])  # Fri 25 Dec: no classes in the schedule
    assert [e["status"] for e in w["2026-12-25"]] == ["closed"] and w["2026-12-25"][0]["reason"] == "gym_closed"


def test_away_covers_first_and_last_day_included():
    rule = [Rule(1, "07:00", "CrossFit")]  # Tuesdays: 22 (past start), 29
    w = entries(rule, paused=Away(date(2026, 12, 29), date(2026, 12, 29)), days=10)  # a one-day period
    assert w["2026-12-29"][0]["status"] == "paused" and w["2026-12-29"][0]["reason"] == "away"
    ends = entries(rule, paused=Away(date(2026, 12, 23), date(2026, 12, 29)), days=10)
    assert ends["2026-12-29"][0]["status"] == "paused"  # the last day is included
    after = entries(rule, paused=Away(date(2026, 12, 23), date(2026, 12, 28)), days=10)
    assert after["2026-12-29"][0]["status"] == "would_book"


def test_week_endpoint_ok(client, services):
    client.post("/api/rules", json={"weekday": 1, "time": "07:00", "type": "CrossFit"})
    r = client.get("/api/week").json()
    assert r["engine_state"] == "ok" and r["stale"] is False
    assert r["last_sync"].startswith("2026-12-22T09:00") and len(r["days"]) == 11
    day = next(d for d in r["days"] if d["date"] == "2026-12-29")
    assert day["entries"][0]["status"] == "would_book"


def test_failures_fall_back_to_snapshot_and_flag_stale(client, services, clock):
    client.post("/api/rules", json={"weekday": 1, "time": "07:00", "type": "CrossFit"})
    client.get("/api/week")  # good sync at 09:00
    def boom(user=None):
        raise DeciplusError("down")
    services.fetch_sessions = boom
    clock.value = clock.value.replace(hour=10)
    r = client.get("/api/week").json()
    assert r["engine_state"] == "retrying" and r["stale"] is True and r["age_minutes"] == 60
    assert r["last_sync"].startswith("2026-12-22T09:00") and r["days"], "last snapshot still served"


def test_no_data_yet_is_stale_and_empty(client, services):
    def boom(user=None):
        raise DeciplusAuthError("no")
    services.fetch_sessions = boom
    r = client.get("/api/week").json()
    assert r["engine_state"] == "login" and r["stale"] is True and r["days"] == [] and r["last_sync"] is None


def test_refresh_false_does_not_call_deciplus(client, services):
    def boom(user=None):
        raise AssertionError("must not be called")
    services.fetch_sessions = boom
    assert client.get("/api/week?refresh=false").status_code == 200
