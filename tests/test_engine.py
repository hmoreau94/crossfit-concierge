from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from concierge import engine, settings, store
from concierge.deciplus import DeciplusError
from concierge.scheduler_jobs import build_scheduler, pending_openings, rebuild

PARIS = ZoneInfo("Europe/Paris")


def seed(services, **rule):
    u = store.ensure_user(services.db, services.user_email, services.user_name)
    r = {"weekday": 1, "time": "07:00", "type": "CrossFit", "exact_name": None, "enabled": True, **rule}
    store.insert_rule(services.db, u["id"], r["weekday"], r["time"], r["type"], r["exact_name"], r["enabled"])
    return u


def test_tick_logs_would_book_inside_window_only(services, clock, caplog):
    seed(services)
    clock.value = datetime(2026, 12, 25, 9, 0, tzinfo=PARIS)  # Tue 29 Dec is 4 days away, bookable since 22 Dec
    with caplog.at_level("INFO", logger="concierge.engine"):
        acts = engine.tick(services)
    assert [a["verb"] for a in acts] == ["book"] and acts[0]["starts_at"].startswith("2026-12-29T07:00")
    assert "NO-BOOKER would book" in caplog.text


def test_outside_window_and_not_yet_bookable_are_ignored(services, clock):
    seed(services)
    clock.value = datetime(2026, 12, 22, 9, 0, tzinfo=PARIS)
    # Tue 29 is 7 days away (inside MAX) and bookable_at is 22 Dec 07:00 -> ok; Tue 5 Jan is 14 days away
    starts = [a["starts_at"][:10] for a in engine.tick(services)]
    assert "2026-12-29" in starts and "2027-01-05" not in starts
    clock.value = datetime(2026, 12, 27, 9, 0, tzinfo=PARIS)  # Tue 29 is only 2 days away: still booked (no minimum)
    assert "2026-12-29" in [a["starts_at"][:10] for a in engine.tick(services)]
    clock.value = datetime(2026, 12, 28, 9, 0, tzinfo=PARIS)  # tomorrow: still booked
    assert "2026-12-29" in [a["starts_at"][:10] for a in engine.tick(services)]
    clock.value = datetime(2026, 12, 29, 8, 0, tzinfo=PARIS)  # started at 07:00: too late
    assert "2026-12-29" not in [a["starts_at"][:10] for a in engine.tick(services)]


def test_away_blocks_both_end_days_then_booking_resumes(services, clock):
    u = seed(services)
    clock.value = datetime(2026, 12, 25, 9, 0, tzinfo=PARIS)  # the rule's class is Tue 29 Dec
    store.set_away(services.db, u["id"], "2026-12-25", "2026-12-29")  # last day included: Tue 29 is away
    assert engine.tick(services) == []
    store.set_away(services.db, u["id"], "2026-12-29", "2026-12-29")  # first day included too
    assert engine.tick(services) == []
    store.set_away(services.db, u["id"], "2026-12-25", "2026-12-28")  # back on the 29th
    assert len(engine.tick(services)) == 1
    store.set_away(services.db, u["id"], None, None)
    assert len(engine.tick(services)) == 1


def test_failed_sync_does_nothing(services, clock):
    seed(services)
    def boom(user=None):
        raise DeciplusError("down")
    services.fetch_sessions = boom
    assert engine.tick(services) == []
    assert store.get_state(services.db, "engine_state", None, 1) == "retrying"
    engine.tick(services), engine.tick(services)
    assert store.get_state(services.db, "engine_state", None, 1) == "failed"


def test_scheduler_rebuilds_pending_jobs_from_db_at_startup(services, clock):
    seed(services)
    engine.tick(services)  # stores a snapshot
    clock.value = datetime(2026, 12, 22, 9, 0, tzinfo=PARIS)
    ids = {x.id for x in pending_openings(services)}
    assert ids  # future matching openings exist (Tue 5 Jan opens 29 Dec etc.)
    sched = build_scheduler(services, start=False)  # a "restart": nothing in memory, all from SQLite
    jobs = {j.id for j in sched.get_jobs()}
    assert {"sync"} | {f"open-{i}" for i in ids} == jobs
    assert rebuild(sched, services) == len(ids)  # idempotent
    for j in sched.get_jobs():
        if j.id.startswith("open-"):
            assert j.trigger.run_date > clock.value


def test_disabled_rule_schedules_nothing(services, clock):
    seed(services, enabled=False)
    engine.tick(services)
    assert pending_openings(services) == []
