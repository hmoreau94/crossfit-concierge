"""The live booking path: what is sent to Deciplus, when, and what happens when it goes wrong. Fake Deciplus only."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from conftest import RAW_SESSIONS

from concierge import engine, settings, store, sync
from concierge.deciplus import (BookResult, DeciplusAuthError, DeciplusBookingRefused, DeciplusClient, DeciplusError,
                                DeciplusRateLimited, DeciplusSessionFull)

PARIS = ZoneInfo("Europe/Paris")
PRE_HELD = {x["id"] for x in RAW_SESSIONS if x["status"]["status"] == "registered"}  # the fixture's own registered classes


def session_id(day: str, hhmm: str, type_: str = "CrossFit") -> int:
    from concierge.models import Session

    return next(s.id for s in map(Session.from_json, RAW_SESSIONS) if s.start.isoformat().startswith(f"{day}T{hhmm}") and s.type == type_)


@pytest.fixture
def live(services, clock, monkeypatch):
    """A member with a Tue 07:00 rule, a booker that records calls, live mode on, and 4 days before Tue 29 Dec."""
    monkeypatch.setattr(settings, "DRY_RUN", False)
    u = store.ensure_user(services.db, services.user_email, services.user_name)
    store.insert_rule(services.db, u["id"], 1, "07:00", "CrossFit", None, True)
    clock.value = datetime(2026, 12, 25, 9, 0, tzinfo=PARIS)
    services.sleep = lambda s: None
    calls = []

    def book(user, sid, waitlist):
        calls.append((sid, waitlist))
        return BookResult("waitlist" if waitlist else "booked", 3 if waitlist else None)

    services.book_session = book
    services.calls = calls
    return u


def bookings(services, uid=1, *statuses):
    """What the app recorded, apart from the classes the fixture schedule already shows as registered."""
    return [(b["session_id"], b["status"]) for b in store.list_bookings(services.db, uid, statuses or None) if b["session_id"] not in PRE_HELD]


def test_live_tick_books_the_matching_class_once(services, live):
    sid = session_id("2026-12-29", "07:00")
    acts = engine.tick(services)
    assert services.calls == [(sid, False)] and [a["outcome"] for a in acts] == ["booked"]
    assert bookings(services, 1, "booked") == [(sid, "booked")]
    engine.tick(services)  # the fixture schedule does not change, but the booking is remembered
    assert services.calls == [(sid, False)]


def test_dry_run_never_calls_the_booker(services, live, monkeypatch):
    monkeypatch.setattr(settings, "DRY_RUN", True)
    acts = engine.tick(services)
    assert acts and services.calls == [] and bookings(services) == []


def test_no_booker_wired_never_books(services, live):
    services.book_session = None
    assert engine.tick(services) and bookings(services) == []


def test_full_class_joins_the_waitlist(services, live, clock):
    from concierge.models import Session

    full = next(Session.from_json(x) for x in RAW_SESSIONS if x["status"]["status"] == "waiting-list" and x["activityId"] == 1)
    store.insert_rule(services.db, live["id"], full.start.weekday(), full.start.strftime("%H:%M"), "CrossFit", None, True)
    clock.value = full.start.replace(hour=9, minute=0) - timedelta(days=4)
    acts = [a for a in engine.tick(services) if a["session_id"] == full.id]
    assert acts and acts[0]["outcome"] == "waitlist" and (full.id, True) in services.calls


def test_last_place_taken_meanwhile_falls_back_to_the_waitlist(services, live):
    sid = session_id("2026-12-29", "07:00")
    seen = []

    def book(user, s, waitlist):
        seen.append(waitlist)
        if not waitlist:
            raise DeciplusSessionFull("BOOKING_COMPLETE", "complete")
        return BookResult("waitlist", 2)

    services.book_session = book
    assert engine.tick(services)[0]["outcome"] == "waitlist" and seen == [False, True]
    assert bookings(services, 1, "waitlist") == [(sid, "waitlist")]


def test_permanent_refusal_is_recorded_once_and_not_asked_again(services, live):
    calls = []

    def book(user, s, waitlist):
        calls.append(s)
        raise DeciplusBookingRefused("MEMBER_DONT_HAVE_VALID_PRODUCT", "no pass")

    services.book_session = book
    assert engine.tick(services)[0]["outcome"] == "failed" and len(calls) == 1
    assert engine.tick(services) == [] and len(calls) == 1  # a recorded failure is not tried again
    assert store.failed_bookings(services.db, 1)


def test_unclear_refusals_are_retried_then_given_up(services, live, clock):
    calls = []

    def book(user, s, waitlist):
        calls.append(s)
        raise DeciplusBookingRefused("SOMETHING_NEW", "who knows")

    services.book_session = book
    outcomes = []
    for _ in range(3):
        outcomes.append(engine.tick(services)[0]["outcome"])
        clock.value += timedelta(minutes=6)  # tries count only when spaced out (see test_ticks_close_together_count_once)
    assert outcomes == ["retry", "retry", "failed"] and len(calls) == 3 * engine.TRIES_PER_TICK
    assert engine.tick(services) == []


def test_a_timeout_that_actually_booked_is_noticed_not_repeated(services, live, clock):
    sid = session_id("2026-12-29", "07:00")
    calls = []

    def book(user, s, waitlist):
        calls.append(s)
        raise DeciplusError("timed out")

    services.book_session = book
    real = services.fetch_sessions

    def after_timeout(user):  # Deciplus did take the booking: the next read shows it as registered
        raw = [dict(x) for x in real(user)]
        for x in raw:
            if x["id"] == sid and calls:
                x["status"] = {"status": "registered", "numberOfReservedPlaces": 1}
        return raw

    services.fetch_sessions = after_timeout
    assert engine.tick(services)[0]["outcome"] == "booked" and len(calls) == 1
    assert bookings(services, 1, "booked") == [(sid, "booked")]


def test_refused_login_stops_the_member_and_flags_login(services, live):
    def book(user, s, waitlist):
        raise DeciplusAuthError("no")

    services.book_session = book
    assert engine.tick(services)[0]["outcome"] == "login"
    assert store.get_state(services.db, "engine_state", None, 1) == "login"


def test_rate_limit_backs_off_like_the_sync_and_stops_all_booking(services, live, clock):
    calls = []

    def book(user, s, waitlist):
        calls.append(s)
        raise DeciplusRateLimited("429")

    services.book_session = book
    assert engine.tick(services)[0]["outcome"] == "retry" and len(calls) == 1  # one request, no hammering
    clock.value += timedelta(minutes=4)
    engine.tick(services)
    assert len(calls) == 1  # still inside the 5 minute wait: nothing is sent, not even a read
    clock.value += timedelta(minutes=2)
    engine.tick(services)
    assert len(calls) == 2  # wait over: one more try


def test_away_or_cancelled_classes_are_not_booked(services, live):
    store.set_away(services.db, live["id"], "2026-12-22", "2027-01-29")
    assert engine.tick(services) == [] and services.calls == []
    store.set_away(services.db, live["id"], None, None)
    sid = session_id("2026-12-29", "07:00")
    store.upsert_booking(services.db, live["id"], sid, "2026-12-29T07:00:00+01:00", "CrossFit", "CrossFit", "cancelled")
    assert engine.tick(services) == [] and services.calls == []


def test_a_class_the_member_holds_is_not_booked_again_and_one_per_day(services, live):
    store.insert_rule(services.db, live["id"], 1, "12:15", "CrossFit", None, True)  # same day, later
    acts = engine.tick(services)
    assert len(acts) == 1  # one class per day: the second rule is a conflict
    assert len(services.calls) == 1


def test_recent_auto_booking_is_not_mistaken_for_a_cancel(services, live, clock):
    sid = session_id("2026-12-29", "07:00")
    engine.tick(services)
    # a schedule read that predates the booking (Deciplus lag) says "available" again
    store.track_bookings(services.db, 1, services.sessions_from(RAW_SESSIONS), clock.value + timedelta(seconds=30))
    assert bookings(services, 1, "booked") == [(sid, "booked")]
    store.track_bookings(services.db, 1, services.sessions_from(RAW_SESSIONS), clock.value + timedelta(minutes=10))
    assert bookings(services, 1, "cancelled") == [(sid, "cancelled")]


def test_two_ticks_at_once_book_once(services, live):
    import threading
    import time

    def slow(user, s, waitlist):
        services.calls.append((s, waitlist))
        time.sleep(0.2)
        return BookResult("booked")

    services.book_session = slow
    ts = [threading.Thread(target=engine.tick, args=(services,)) for _ in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(services.calls) == 1


def test_one_members_failure_does_not_block_the_next(services, live):
    other = store.create_user(services.db, "b@example.test", "B", "x", False)
    store.insert_rule(services.db, other["id"], 1, "07:00", "CrossFit", None, True)

    def book(user, s, waitlist):
        if user["id"] == live["id"]:
            raise RuntimeError("bug")
        return BookResult("booked")

    services.book_session = book
    acts = engine.tick(services)
    assert [a["user_id"] for a in acts] == [other["id"]]


def test_week_shows_a_failed_booking(client, services, live):
    def book(user, s, waitlist):
        raise DeciplusBookingRefused("MEMBER_DONT_HAVE_VALID_PRODUCT", "no pass")

    services.book_session = book
    engine.tick(services)
    day = next(d for d in client.get("/api/week").json()["days"] if d["date"] == "2026-12-29")
    e = day["entries"][0]
    assert e["status"] == "failed" and "membership" in e["note"]


# --- the HTTP client ---------------------------------------------------------------------------------------------

class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body

    @property
    def ok(self):
        return self.status_code < 400

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class Http:
    def __init__(self, resp):
        self.resp, self.posts = resp, []
        self.headers = {}

    def post(self, url, **kw):
        self.posts.append((url, kw))
        if isinstance(self.resp, Exception):
            raise self.resp
        return self.resp


def client_with(resp) -> tuple[DeciplusClient, Http]:
    h = Http(resp)
    return DeciplusClient("tok", h), h  # type: ignore[arg-type]


def test_client_posts_add_member_once():
    c, h = client_with(Resp(200, {"booking": {}}))
    assert c.book(42407).status == "booked"
    assert [u for u, _ in h.posts] == ["https://api.deciplus.pro/members/v1/booking/42407/addMember"]


def test_client_waitlist_reads_the_position():
    c, h = client_with(Resp(200, {"booking": {"awaitingMembers": [1, 2, 3]}}))
    r = c.join_waitlist(42362)
    assert (r.status, r.wait_index) == ("waitlist", 3) and h.posts[0][0].endswith("/booking/42362/addMemberInQueue")


def test_client_error_mapping():
    rule = lambda code: {"data": {"rules": [{"code": code, "message": "m"}]}}  # noqa: E731
    with pytest.raises(DeciplusSessionFull):
        client_with(Resp(400, rule("BOOKING_COMPLETE")))[0].book(1)
    with pytest.raises(DeciplusBookingRefused) as e:
        client_with(Resp(400, rule("MEMBER_DONT_HAVE_VALID_PRODUCT")))[0].book(1)
    assert e.value.code == "MEMBER_DONT_HAVE_VALID_PRODUCT"
    with pytest.raises(DeciplusRateLimited):
        client_with(Resp(429))[0].book(1)
    with pytest.raises(DeciplusAuthError):
        client_with(Resp(401))[0].book(1)
    with pytest.raises(DeciplusError) as e2:
        client_with(Resp(502))[0].book(1)
    assert not isinstance(e2.value, DeciplusBookingRefused)


def test_client_never_repeats_a_booking_post_after_a_timeout():
    import requests

    c, h = client_with(requests.Timeout("slow"))
    with pytest.raises(DeciplusError, match="may or may not"):
        c.book(1)
    assert len(h.posts) == 1


# --- the real client + engine against a fake Deciplus server on localhost ----------------------------------------

def test_engine_and_real_client_against_a_local_fake_deciplus(services, live, monkeypatch):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from concierge import deciplus, deciplus_source

    seen, sid = [], session_id("2026-12-29", "07:00")

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            seen.append(("POST", self.path, self.headers.get("x-access-token")))
            if self.path.endswith("/authenticate"):
                return self._send(200, {"tokens": {"clubs": {settings.DECIPLUS_DOMAIN: [{"token": "T0K"}]}}})
            self._send(200, {"booking": {}})

        def do_GET(self):
            seen.append(("GET", self.path.split("?")[0], self.headers.get("x-access-token")))
            self._send(200, RAW_SESSIONS)

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(deciplus, "BASE", f"http://127.0.0.1:{srv.server_port}")
    import socket

    # the suite blocks name lookups; a literal loopback address needs none, so only that one is let through
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, port, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]
                        if host == "127.0.0.1" else (_ for _ in ()).throw(RuntimeError("network access is not allowed in tests")))
    try:
        store.set_deciplus(services.db, live["id"], "d@example.test", services.box.encrypt("pw"))
        source = deciplus_source.make_source(services.box)
        services.fetch_sessions, services.book_session = source.fetch, source.book
        services.has_credentials = store.has_credentials
        acts = engine.tick(services)
    finally:
        srv.shutdown()
    assert [a["outcome"] for a in acts] == ["booked"]
    posts = [p for p in seen if p[0] == "POST"]
    assert [p[1].rsplit("/", 2)[-2:] for p in posts[1:]] == [[str(sid), "addMember"]]  # exactly one booking call
    assert all(p[2] == "T0K" for p in seen if "/authenticate" not in p[1])  # the logged-in token is what is sent
    assert len([p for p in posts if p[1].endswith("/authenticate")]) == 1  # one login for reads and booking


# --- fixes from the code review ---------------------------------------------------------------------------------

def test_dry_run_setting_fails_closed(monkeypatch):
    import importlib

    for value, expected in (("0", False), ("1", True), ("true", True), ("yes", True), ("", True), ("off", True), (" 0 ", False)):
        monkeypatch.setenv("CONCIERGE_DRY_RUN", value)
        monkeypatch.setenv("CONCIERGE_OPTIONS_FILE", "/nonexistent")
        monkeypatch.setenv("CONCIERGE_ENV_FILE", "/nonexistent")
        assert importlib.reload(settings).DRY_RUN is expected, value
    monkeypatch.delenv("CONCIERGE_DRY_RUN")
    assert importlib.reload(settings).DRY_RUN is True
    importlib.reload(settings)


def test_a_403_without_a_rule_is_a_refusal_not_a_login_problem():
    with pytest.raises(DeciplusBookingRefused):
        client_with(Resp(403, {}))[0].book(1)


def test_a_refused_class_is_tried_again_after_an_hour(services, live, clock):
    ok = {"n": 0}

    def book(user, s, waitlist):
        ok["n"] += 1
        raise DeciplusBookingRefused("MEMBER_DONT_HAVE_VALID_PRODUCT", "no pass")

    services.book_session = book
    engine.tick(services)
    clock.value += timedelta(minutes=30)
    assert engine.tick(services) == [] and ok["n"] == 1
    clock.value += timedelta(minutes=40)  # pass renewed meanwhile
    services.book_session = lambda user, s, waitlist: BookResult("booked")
    assert engine.tick(services)[0]["outcome"] == "booked"


def test_ticks_close_together_count_once(services, live, clock):
    """Several classes opening in the same minute each run a tick: that is one failed try, not three."""
    def book(user, s, waitlist):
        raise DeciplusBookingRefused("SOMETHING_NEW", "who knows")

    services.book_session = book
    for _ in range(5):
        assert engine.tick(services)[0]["outcome"] == "retry"
        clock.value += timedelta(seconds=20)


def test_away_dates_saved_while_waiting_are_respected(services, live):
    """The user row used by the tick is read fresh, and again before each class."""
    sid = session_id("2026-12-29", "07:00")
    flipped = []

    def book(user, s, waitlist):
        flipped.append(s)
        return BookResult("booked")

    services.book_session = book
    other = store.insert_rule(services.db, live["id"], 2, "07:00", "CrossFit", None, True)  # Wed 30 Dec
    real_sleep = services.sleep

    def pause_during_wait(sec):  # the member saves away dates between the two classes
        store.set_away(services.db, live["id"], "2026-12-22", "2027-01-29")
        real_sleep(sec)

    services.sleep = pause_during_wait
    acts = engine.tick(services)
    assert flipped == [sid] and [a["session_id"] for a in acts] == [sid]


def test_a_timeout_with_a_failed_reread_is_not_posted_again(services, live):
    calls = []

    def book(user, s, waitlist):
        calls.append(s)
        raise DeciplusError("timed out")

    services.book_session = book
    real = services.fetch_sessions
    state = {"first": True}

    def fetch(user):
        if state["first"]:  # the tick's own sync works, the re-read after the timeout does not
            state["first"] = False
            return real(user)
        raise DeciplusError("down")

    services.fetch_sessions = fetch
    assert engine.tick(services)[0]["outcome"] == "retry" and len(calls) == 1


def test_a_calendar_feed_skips_failed_classes(client, services, live):
    services.book_session = lambda user, s, waitlist: (_ for _ in ()).throw(DeciplusBookingRefused("MEMBER_DONT_HAVE_VALID_PRODUCT", "x"))
    engine.tick(services)
    token = client.get("/api/calendar").json()["url"].rsplit("/", 1)[-1]
    ics = client.get(f"/calendar/{token}").text
    assert "20261229T0" not in ics.replace("-", "").replace(":", "")  # the refused Tue 29 Dec class is not in the feed
