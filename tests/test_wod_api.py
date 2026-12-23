import json
from datetime import timedelta

import requests

from concierge import store, wod_service
from conftest import FIX

DAYS = json.loads((FIX / "btwb_main_week.json").read_text())


def raw_for(day):
    """Fixture entries back in the shape the BTWB API sends them."""
    return [{"wod_title": e["title"], "workout": {"workout_name": e["name"], "workout_description": e["desc"]}}
            for e in DAYS.get(day, [])]


def wire(services, calls=None):
    def fetch(day):
        if calls is not None:
            calls.append(day)
        return raw_for(day)
    services.fetch_wod = fetch


def test_day_grouped_by_level_with_kg_and_null_warmup(client, services):
    wire(services)
    d = client.get("/api/wod/2026-12-21").json()
    assert d["published"] and d["warmup"] is None and d["stale"] is False
    rx = d["by_level"]["Rx"]
    assert {b["kind"] for b in rx} == {"wod", "skill"}  # skill block applies to everyone
    wod_rx = next(b for b in rx if b["kind"] == "wod")
    assert "23/16 kg" in wod_rx["text_metric"] and "50/35 lbs" in wod_rx["text"]
    assert "Masters 55+" in d["by_level"] and "Beginner" in d["by_level"]
    beginner = next(b for b in d["by_level"]["Beginner"] if b["kind"] == "wod")
    assert "Bodyweight" in beginner["name"]


def test_gym_closed_and_unpublished_days(client, services):
    wire(services)
    client.get("/api/week")  # stores the schedule snapshot
    xmas = client.get("/api/wod/2026-12-25").json()
    assert xmas["gym_closed"] is True and xmas["published"] is True  # closed, but a WOD/event is posted
    assert client.get("/api/wod/2026-12-23").json()["gym_closed"] is False
    far = client.get("/api/wod/2026-12-29").json()  # fixture has no WOD that day
    assert far["published"] is False and far["blocks"] == [] and far["by_level"] == {} and far["gym_closed"] is False


def test_cache_used_then_refreshed_and_past_days_frozen(client, services, clock):
    calls = []
    wire(services, calls)
    client.get("/api/wod/2026-12-23")
    client.get("/api/wod/2026-12-23")
    assert calls == ["2026-12-23"]
    clock.value = clock.value.replace(hour=16)  # > 6 h later
    client.get("/api/wod/2026-12-23")
    assert calls == ["2026-12-23"] * 2
    clock.value = clock.value.replace(day=24)  # now in the past: frozen
    client.get("/api/wod/2026-12-23")
    assert calls == ["2026-12-23"] * 2


def test_btwb_down_serves_cache_flagged_stale(client, services, clock):
    wire(services)
    client.get("/api/wod/2026-12-23")
    def down(day):
        raise requests.ConnectionError("x")
    services.fetch_wod = down
    clock.value = clock.value.replace(hour=20)
    d = client.get("/api/wod/2026-12-23").json()
    assert d["published"] and d["stale"] is True
    nothing = client.get("/api/wod/2026-12-24").json()
    assert nothing["published"] is False and nothing["stale"] is True


def test_week_endpoint_and_validation(client, services):
    wire(services)
    w = client.get("/api/wod?start=2026-12-21&days=7").json()
    assert w["track_id"] == 817657 and len(w["days"]) == 7 and w["days"][0]["date"] == "2026-12-21"
    assert client.get("/api/wod?days=30").json()["error"]["field"] == "days"


def test_manual_warmup(client, services):
    wire(services)
    client.put("/api/wod/2026-12-23/warmup", json={"text": " 3 min row, banded squats "})
    assert client.get("/api/wod/2026-12-23").json()["warmup"] == "3 min row, banded squats"
    client.put("/api/wod/2026-12-23/warmup", json={"text": ""})
    assert client.get("/api/wod/2026-12-23").json()["warmup"] is None
    assert client.put("/api/wod/2026-12-23/warmup", json={"text": "x" * 3000}).status_code == 422


def test_not_published_is_remembered_briefly_and_recheck_bypasses(client, services, clock):
    calls = []
    def empty(day):
        calls.append(day)
        return []
    services.fetch_wod = empty
    assert client.get("/api/wod/2026-12-24").json()["published"] is False
    assert client.get("/api/wod/2026-12-24").json()["published"] is False
    assert calls == ["2026-12-24"]  # second visit did not ask BTWB
    clock.value = clock.value + timedelta(seconds=wod_service.RECHECK_MIN_SECONDS + 1)
    client.get("/api/wod?start=2026-12-24&days=1&recheck=true")
    assert calls == ["2026-12-24"] * 2  # pull to refresh asks again
    clock.value = clock.value + timedelta(minutes=20)
    client.get("/api/wod/2026-12-24")
    assert calls == ["2026-12-24"] * 3  # the memory expired


def test_published_after_not_published_shows_up_once_memory_expires(client, services, clock):
    services.fetch_wod = lambda day: []
    assert client.get("/api/wod/2026-12-23").json()["published"] is False
    wire(services)
    assert client.get("/api/wod/2026-12-23").json()["published"] is False
    clock.value = clock.value + timedelta(minutes=16)
    assert client.get("/api/wod/2026-12-23").json()["published"] is True


def test_recheck_is_throttled_and_only_for_today_and_later(client, services, clock):
    calls = []
    def empty(day):
        calls.append(day)
        return []
    services.fetch_wod = empty
    client.get("/api/wod?start=2026-12-23&days=2")  # today and tomorrow: both remembered as not published
    assert calls == ["2026-12-23", "2026-12-24"]
    client.get("/api/wod?start=2026-12-23&days=2&recheck=true")
    assert len(calls) == 2  # pulled again straight away: nothing new asked
    clock.value = clock.value + timedelta(seconds=wod_service.RECHECK_MIN_SECONDS + 1)
    client.get("/api/wod?start=2026-12-23&days=2&recheck=true")
    assert len(calls) == 4  # a pull after the minimum interval asks again


def test_recheck_does_not_reask_about_past_days(client, services, clock):
    calls = []
    def empty(day):
        calls.append(day)
        return []
    services.fetch_wod = empty
    client.get("/api/wod/2026-12-21")  # yesterday, not published: remembered
    clock.value = clock.value + timedelta(seconds=wod_service.RECHECK_MIN_SECONDS + 1)
    client.get("/api/wod?start=2026-12-21&days=1&recheck=true")
    assert calls == ["2026-12-21"]  # a past day is never worth a forced check


def test_expired_not_published_rows_are_dropped_so_the_table_does_not_grow(client, services, clock):
    services.fetch_wod = lambda day: []
    for d in ("2026-12-24", "2030-01-01", "2001-01-01"):
        client.get("/api/wod/" + d)
    assert len(store.empty_wod_cache(services.db)) == 3  # all remembered for now, wherever they are
    clock.value = clock.value + timedelta(minutes=20)
    client.get("/api/wod/2026-12-30")  # the next "not published" answer cleans up the expired ones
    assert [d for d, _ in store.empty_wod_cache(services.db)] == ["2026-12-30"]


def test_expired_not_published_and_btwb_down_is_flagged_stale_and_kept(client, services, clock):
    services.fetch_wod = lambda day: []
    client.get("/api/wod/2026-12-24")
    clock.value = clock.value + timedelta(minutes=20)  # the memory has expired
    def down(day):
        raise requests.ConnectionError("x")
    services.fetch_wod = down
    d = client.get("/api/wod/2026-12-24").json()
    assert d["published"] is False and d["stale"] is True
    assert store.get_wod_cache(services.db, "2026-12-24") is not None  # the row is not lost
    wire(services)  # BTWB is back and the day is published now
    assert client.get("/api/wod/2026-12-24").json()["published"] is True
