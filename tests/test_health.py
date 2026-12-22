from datetime import timedelta

import pytest

from concierge import engine, store
from concierge.deciplus import DeciplusAuthError, DeciplusError, DeciplusRateLimited
from concierge.scheduler_jobs import build_scheduler


def failing(exc):
    def f():
        raise exc
    return f


def test_before_first_sync(client):
    h = client.get("/api/health").json()
    assert h["dry_run"] is True and h["state"] == "failed" and h["last_sync"] is None and h["stale"] is True


def test_ok_after_sync(client, services):
    engine.tick(services)
    h = client.get("/api/health").json()
    assert h["ok"] and h["state"] == "ok" and h["level"] == "ok" and h["title"] == "Auto-booking is working"
    assert h["stale"] is False and h["consecutive_failures"] == 0


@pytest.mark.parametrize("exc,state,level,title", [
    (DeciplusAuthError("x"), "login", "bad", "Deciplus login needs fixing"),
    (DeciplusRateLimited("x"), "retrying", "warn", "Auto-booking needs attention"),
    (DeciplusError("x"), "retrying", "warn", "Auto-booking needs attention"),
])
def test_first_failures_map_to_mockup_states(client, services, exc, state, level, title):
    services.fetch_sessions = failing(exc)
    engine.tick(services)
    h = client.get("/api/health").json()
    assert (h["state"], h["level"], h["title"], h["ok"]) == (state, level, title, False)
    assert h["consecutive_failures"] == 1 and h["message"]


def test_repeated_failures_become_failed_then_recover(client, services):
    services.fetch_sessions = failing(DeciplusError("down"))
    for _ in range(3):
        engine.tick(services)
    h = client.get("/api/health").json()
    assert h["state"] == "failed" and h["level"] == "bad" and h["title"] == "Can’t reach the booking system"
    assert "down" in h["note"]
    services.fetch_sessions = lambda: __import__("conftest").RAW_SESSIONS
    engine.tick(services)
    assert client.get("/api/health").json()["state"] == "ok"


def test_ok_but_old_data_reads_as_retrying(client, services, clock):
    engine.tick(services)
    clock.value += timedelta(hours=2)
    h = client.get("/api/health").json()
    assert h["state"] == "retrying" and h["stale"] is True


def test_no_secret_or_credential_in_health(client, services, monkeypatch):
    from concierge import settings
    monkeypatch.setattr(settings, "OWNER_PASSWORD", "hunter2-secret")
    services.fetch_sessions = failing(DeciplusError("boom"))
    engine.tick(services)
    assert "hunter2" not in client.get("/api/health").text


def test_scheduler_reported(client, services):
    sched = build_scheduler(services, start=False)
    h = client.get("/api/health").json()
    assert h["scheduler"]["jobs"] >= 1 and h["scheduler"]["running"] is False
    sched.get_jobs()
