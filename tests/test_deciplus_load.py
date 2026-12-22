from datetime import timedelta

from conftest import RAW_SESSIONS

from concierge import deciplus_source, store, sync
from concierge.deciplus import DeciplusAuthError, DeciplusRateLimited


def user(services):
    return store.ensure_user(services.db, services.user_email, services.user_name)


def counting(services, exc=None):
    calls = []

    def fetch(u):
        calls.append(1)
        if exc:
            raise exc
        return RAW_SESSIONS

    services.fetch_sessions = fetch
    return calls


def test_opening_the_app_repeatedly_reads_deciplus_once(client, services, clock):
    calls = counting(services)
    for _ in range(5):
        assert client.get("/api/week").status_code == 200
    assert len(calls) == 1
    clock.value += timedelta(seconds=61)
    client.get("/api/week")
    assert len(calls) == 2


def test_a_429_backs_off_and_doubles(services, clock):
    u = user(services)
    calls = counting(services, DeciplusRateLimited("x"))
    assert sync.sync_schedule(services, u) == "retrying" and len(calls) == 1
    clock.value += timedelta(minutes=4)
    sync.sync_schedule(services, u)
    assert len(calls) == 1  # still inside the 5 minute wait
    clock.value += timedelta(minutes=2)
    sync.sync_schedule(services, u)
    assert len(calls) == 2
    clock.value += timedelta(minutes=9)  # second failure in a row: 10 minutes
    sync.sync_schedule(services, u)
    assert len(calls) == 2
    clock.value += timedelta(minutes=2)
    sync.sync_schedule(services, u)
    assert len(calls) == 3


def test_a_good_read_clears_the_back_off(services, clock):
    u = user(services)
    counting(services, DeciplusRateLimited("x"))
    sync.sync_schedule(services, u)
    clock.value += timedelta(minutes=6)
    calls = counting(services)
    assert sync.sync_schedule(services, u) == "ok" and store.get_state(services.db, "retry_after", None, u["id"]) is None
    assert len(calls) == 1


def test_new_credentials_are_checked_even_during_a_back_off(services, clock):
    u = user(services)
    counting(services, DeciplusRateLimited("x"))
    sync.sync_schedule(services, u)
    calls = counting(services)
    assert sync.sync_schedule(services, u, force=True) == "ok" and len(calls) == 1


def test_a_second_caller_waits_for_the_running_read_and_reuses_it(services):
    import threading
    import time

    u = user(services)
    calls = []

    def slow(user_row):
        calls.append(1)
        time.sleep(0.3)
        return RAW_SESSIONS

    services.fetch_sessions = slow
    results = []
    ts = [threading.Thread(target=lambda: results.append(sync.sync_schedule(services, u, max_age_s=60))) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(calls) == 1 and results == ["ok"] * 4
    assert store.latest_snapshot(services.db, u["id"])  # everyone saw the finished snapshot


def test_the_deciplus_token_is_reused_and_renewed_when_refused(services, monkeypatch):
    u = user(services)
    store.set_deciplus(services.db, u["id"], "d@example.test", services.box.encrypt("pw"))
    u = store.get_user(services.db, u["id"])
    logins, reads = [], []

    class Client:
        def __init__(self, n):
            self.n = n

        def sessions_raw(self, start, end):
            reads.append(self.n)
            if self.n == 1 and len(reads) > 2:
                raise DeciplusAuthError("token refused")
            return RAW_SESSIONS

    def login(email, password):
        logins.append(1)
        return Client(len(logins))

    monkeypatch.setattr(deciplus_source.DeciplusClient, "login", staticmethod(login))
    fetch = deciplus_source.make_fetcher(services.box)
    fetch(u), fetch(u)
    assert len(logins) == 1  # second read reused the token
    fetch(u)  # token refused once: log in again and get the real answer
    assert len(logins) == 2 and reads[-1] == 2
