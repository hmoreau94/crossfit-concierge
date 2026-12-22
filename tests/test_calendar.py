import re

from concierge import ics, store
from datetime import datetime, timezone


def feed_url(client):
    return client.get("/api/calendar").json()["url"].replace("http://localhost:8099", "")


def test_feed_requires_the_random_token(client):
    url = feed_url(client)
    assert re.fullmatch(r"/calendar/[\w-]{32}\.ics", url)  # 24 random bytes -> 32 url-safe chars
    assert client.get("/calendar/guess.ics").status_code == 404
    r = client.get(url)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")


def test_feed_has_planned_and_booked_events(client, services):
    client.post("/api/rules", json={"weekday": 1, "time": "07:00", "type": "CrossFit"})
    client.get("/api/week")
    body = client.get(feed_url(client)).text
    assert body.startswith("BEGIN:VCALENDAR\r\n") and body.endswith("END:VCALENDAR\r\n")
    assert body.count("BEGIN:VEVENT") == body.count("END:VEVENT") >= 1
    assert "SUMMARY:CrossFit (planned)" in body and "STATUS:TENTATIVE" in body
    assert "DTSTART:20261229T060000Z" in body  # Tue 29 Dec 07:00 Paris = 06:00 UTC


def test_registered_class_is_confirmed_and_no_duplicates(client, services):
    client.post("/api/rules", json={"weekday": 2, "time": "07:00", "type": "CrossFit"})
    client.get("/api/week")
    body = client.get(feed_url(client)).text
    assert "SUMMARY:CrossFit\r\n" in body and "STATUS:CONFIRMED" in body  # Wed 23 Dec, already registered
    uids = re.findall(r"UID:(\S+)", body)
    assert len(uids) == len(set(uids))


def test_rotate_invalidates_old_url(client):
    old = feed_url(client)
    new = client.post("/api/calendar/rotate").json()["url"].replace("http://localhost:8099", "")
    assert new != old and client.get(old).status_code == 404 and client.get(new).status_code == 200


def test_ics_escaping_and_folding():
    out = ics.build("A,B", [{"uid": 1, "starts_at": "2026-12-23T07:00:00+01:00", "duration": 3600,
                             "summary": "x; y", "description": "é" * 100}], datetime(2026, 12, 22, tzinfo=timezone.utc))
    assert "X-WR-CALNAME:A\\,B" in out and "SUMMARY:x\\; y" in out
    assert all(len(l.encode()) <= 75 for l in out.split("\r\n"))
