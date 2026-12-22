from concierge import auth, engine, store
from concierge.scheduler_jobs import _tick_and_rebuild, build_scheduler


def two_users(services):
    a = store.create_user(services.db, "a@example.test", "A", auth.hash_password("x" * 12), False)
    b = store.create_user(services.db, "b@example.test", "B", auth.hash_password("x" * 12), False)
    for u in (a, b):
        store.set_deciplus(services.db, u["id"], "d@example.test", services.box.encrypt("pw"))
        store.insert_rule(services.db, u["id"], 1, "07:00", "CrossFit", None, True)
    return a, b


def test_one_broken_user_does_not_stop_the_others(services, caplog):
    a, b = two_users(services)

    def fetch(user):
        if user["id"] == a["id"]:
            raise ValueError("garbled answer")  # not a DeciplusError: used to abort the whole tick
        return services.fetch_sessions.__wrapped__(user) if hasattr(services.fetch_sessions, "__wrapped__") else RAW

    from conftest import RAW_SESSIONS as RAW
    services.fetch_sessions = fetch
    actions = engine.tick(services)
    assert {x["user_id"] for x in actions} == {b["id"]}
    assert "engine tick failed for user" in caplog.text


def test_failed_tick_still_rebuilds_openings(services, monkeypatch):
    sched = build_scheduler(services, start=False)
    calls = []
    monkeypatch.setattr("concierge.scheduler_jobs.engine.tick", lambda s: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr("concierge.scheduler_jobs.rebuild", lambda sc, s: calls.append(1))
    try:
        _tick_and_rebuild(sched, services)
    except RuntimeError:
        pass
    assert calls == [1]
