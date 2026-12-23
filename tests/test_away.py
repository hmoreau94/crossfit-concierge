"""The away period: both days included, classes already booked, coming back early."""
from dataclasses import replace
from datetime import datetime

import pytest

from concierge import engine, store
from concierge.away import Away
from concierge.deciplus import DeciplusError, DeciplusRateLimited
from concierge.deciplus_cancel import DeciplusCancelUnsure
from concierge.models import Session
from conftest import NOW, RAW_SESSIONS, sign_in


def put(client, first, last, cancel=False):
    return client.put("/api/pause", json={"from": first, "to": last, "cancel_bookings": cancel})


def test_away_period_state_and_defaults(client):
    assert client.get("/api/pause").json() == {"state": "none", "from": None, "to": None}
    up = put(client, "2026-12-28", "2027-01-03").json()
    assert (up["state"], up["from"], up["to"]) == ("upcoming", "2026-12-28", "2027-01-03")
    assert put(client, "2026-12-22", "2026-12-22").json()["state"] == "active"  # a one-day period starting today
    assert client.get("/api/pause").json()["state"] == "active"
    gone = client.put("/api/pause", json={"from": None, "to": None}).json()
    assert gone["state"] == "none" and client.get("/api/pause").json()["state"] == "none"


@pytest.mark.parametrize("first,last,field", [("2026-12-30", "2026-12-29", "to"), ("2026-12-01", "2026-12-21", "to"),
                                              ("2026-12-22", "2028-01-30", "to")])
def test_away_period_is_validated(client, first, last, field):
    r = put(client, first, last)
    assert r.status_code == 422 and r.json()["error"]["field"] == field
    assert client.get("/api/pause").json()["state"] == "none"
    assert client.put("/api/pause", json={"from": "2026-12-30"}).status_code == 422  # half a period


def test_preview_lists_held_classes_inside_both_end_days(client, services):
    # fixture: registered Wed 23 Dec 07:00 and Mon 28 Dec 07:00 (Wed 23 12:15 is a full class, not a held spot)
    only_end = client.get("/api/pause/preview", params={"from": "2026-12-24", "to": "2026-12-28"}).json()
    assert [(c["date"], c["time"], c["status"]) for c in only_end["classes"]] == [("2026-12-28", "07:00", "booked")]
    only_start = client.get("/api/pause/preview", params={"from": "2026-12-28", "to": "2026-12-30"}).json()
    assert [c["date"] for c in only_start["classes"]] == ["2026-12-28"]
    both = client.get("/api/pause/preview", params={"from": "2026-12-22", "to": "2026-12-28"}).json()
    assert [(c["date"], c["status"]) for c in both["classes"]] == [("2026-12-23", "booked"), ("2026-12-28", "booked")]
    assert client.get("/api/pause/preview", params={"from": "2026-12-29", "to": "2026-12-30"}).json()["classes"] == []


def test_dry_run_cancel_changes_nothing(client, services):
    services.cancel_session = lambda user, sid: pytest.fail("must not cancel in practice mode")
    out = put(client, "2026-12-24", "2026-12-28", cancel=True).json()
    assert out["dry_run"] is True and out["cancelled"] == [] and [c["date"] for c in out["would_cancel"]] == ["2026-12-28"]
    assert client.get("/api/pause").json()["state"] == "upcoming"  # the period itself is saved


@pytest.fixture
def live(monkeypatch, services):
    monkeypatch.setattr("concierge.settings.DRY_RUN", False)
    done = []
    services.cancel_session = lambda user, sid: done.append(sid)
    # like Deciplus: a cancelled class is free again on the next read
    services.fetch_sessions = lambda user: [{**x, "status": {"status": "available"}} if x["id"] in done else x for x in RAW_SESSIONS]
    return done


def test_live_cancel_marks_classes_as_ours_not_the_members(client, services, live):
    out = put(client, "2026-12-22", "2026-12-28", cancel=True).json()
    assert out["dry_run"] is False and len(out["cancelled"]) == 2 and out["failed"] == []
    assert len(live) == 2
    user = store.user_by_email(services.db, "me@example.test")
    rows = store.list_bookings(services.db, user["id"], ("cancelled",))
    assert len(rows) == 2 and {r["reason"] for r in rows} == {store.AWAY_REASON}
    assert store.cancelled_session_ids(services.db, user["id"]) == frozenset()  # not "cancelled by hand": rebooked on return


def test_live_cancel_reports_partial_failure(client, services, live):
    def flaky(user, sid):
        if sid == live_first[0]:
            raise DeciplusError("boom")
        live.append(sid)
    live_first = [next(x["id"] for x in RAW_SESSIONS if x["startDate"].startswith("2026-12-28T07:00") and x["activityId"] == 1)]
    services.cancel_session = flaky
    out = put(client, "2026-12-24", "2026-12-28", cancel=True).json()
    assert len(out["failed"]) == 1 and out["cancelled"] == [] and out["failed"][0]["reason"]
    assert client.get("/api/pause").json()["state"] == "upcoming"  # still saved


def test_rate_limit_stops_the_loop_and_unsure_keeps_the_mark(client, services, live):
    seen = []

    def limited(user, sid):
        seen.append(sid)
        raise DeciplusRateLimited("slow down")
    services.cancel_session = limited
    out = put(client, "2026-12-22", "2026-12-28", cancel=True).json()
    assert len(seen) == 1 and len(out["failed"]) == 1 and "slow down" in out["failed"][0]["reason"]  # one try, not one per class
    assert client.get("/api/pause").json()["state"] == "active"

    def unsure(user, sid):
        raise DeciplusCancelUnsure("timeout")
    services.cancel_session = unsure
    out = put(client, "2026-12-22", "2026-12-28", cancel=True).json()
    assert len(out["failed"]) == 2  # it went on to the next class
    user = store.user_by_email(services.db, "me@example.test")
    assert {b["reason"] for b in store.list_bookings(services.db, user["id"])} == {store.AWAY_REASON}  # mark kept: may have gone through


def test_a_sync_cannot_erase_the_away_mark(services):
    user = store.create_user(services.db, "z@example.test", "Z", "h", False)
    s = Session(id=7, activity_id=1, name="CrossFit", start=datetime.fromisoformat("2026-12-29T07:00:00+01:00"),
                duration=3600, capacity=10, booked=1, bookable_at=NOW, status="registered")
    store.upsert_booking(services.db, user["id"], 7, s.start.isoformat(), "CrossFit", "CrossFit", "booked", reason=store.AWAY_REASON)
    store.track_bookings(services.db, user["id"], [s])  # a read that started before our DELETE still says registered
    store.track_bookings(services.db, user["id"], [replace(s, status="available")])
    assert store.cancelled_session_ids(services.db, user["id"]) == frozenset()


def test_keeping_classes_does_not_cancel(client, services, live):
    out = put(client, "2026-12-24", "2026-12-28", cancel=False).json()
    assert out["cancelled"] == [] and live == []


def test_kept_class_still_shows_as_booked_in_the_week(client):
    client.post("/api/rules", json={"weekday": 0, "time": "07:00", "type": "CrossFit"})
    put(client, "2026-12-24", "2026-12-28")
    day = next(d for d in client.get("/api/week").json()["days"] if d["date"] == "2026-12-28")
    assert day["entries"][0]["status"] == "booked" and "away" in day["entries"][0]["note"]


def test_coming_back_early_books_what_the_rules_ask_for(client, services, clock):
    """Away until 2027-01-10, then the member ends it: the next tick books the classes that are open."""
    user = store.user_by_email(services.db, "me@example.test")
    store.insert_rule(services.db, user["id"], 1, "07:00", "CrossFit", None, True)  # Tue 29 Dec is in the window
    put(client, "2026-12-22", "2027-01-10")
    assert engine.tick(services) == []
    out = client.put("/api/pause", json={"from": None, "to": None})
    assert out.status_code == 200
    assert "2026-12-29" in [a["starts_at"][:10] for a in engine.tick(services)]


def test_shortening_the_period_frees_the_later_days(services, clock):
    user = store.create_user(services.db, "x@example.test", "X", "h", False)
    store.insert_rule(services.db, user["id"], 1, "07:00", "CrossFit", None, True)
    store.set_away(services.db, user["id"], "2026-12-22", "2027-01-10")
    assert engine.tick(services) == []
    store.set_away(services.db, user["id"], "2026-12-22", "2026-12-24")  # back early
    assert len(engine.tick(services)) == 1


def test_away_cancelled_class_is_not_kept_out_by_the_manual_cancel_rule(services, clock):
    """A class we cancelled for the away dates is bookable again; one the member cancelled by hand is not."""
    user = store.create_user(services.db, "y@example.test", "Y", "h", False)
    store.insert_rule(services.db, user["id"], 1, "07:00", "CrossFit", None, True)
    sid = next(x["id"] for x in RAW_SESSIONS if x["startDate"].startswith("2026-12-29T07:00") and x["activityId"] == 1)
    store.upsert_booking(services.db, user["id"], sid, "2026-12-29T07:00:00+01:00", "CrossFit", "CrossFit", "cancelled", reason="cancelled by the member")
    assert engine.tick(services) == []
    store.upsert_booking(services.db, user["id"], sid, "2026-12-29T07:00:00+01:00", "CrossFit", "CrossFit", "cancelled", reason=store.AWAY_REASON)
    assert len(engine.tick(services)) == 1


def test_away_helpers():
    a = Away(__import__("datetime").date(2026, 12, 28), __import__("datetime").date(2026, 12, 30))
    d = __import__("datetime").date
    assert a.covers(d(2026, 12, 28)) and a.covers(d(2026, 12, 30)) and not a.covers(d(2026, 12, 31)) and not a.covers(d(2026, 12, 27))
    assert a.resumes == d(2026, 12, 31) and a.state(d(2026, 12, 31)) == "none" and a.state(d(2026, 12, 30)) == "active"
