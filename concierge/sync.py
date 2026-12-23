"""Read-only schedule sync, per user: fetch their Deciplus schedule, remember it, remember how it went.

Never books or cancels. On failure the last good snapshot stays available, flagged stale.
"""
import logging
import threading
from datetime import datetime, timedelta

from . import settings, store
from .deciplus import DeciplusAuthError, DeciplusError, DeciplusRateLimited
from .services import Services

log = logging.getLogger("concierge.sync")

# Engine states the UI knows (see docs/mockup/index.html):
#   ok        Auto-booking is working
#   retrying  Deciplus slow or rate limited, trying again (data may be stale)
#   login     Deciplus login needs fixing (needs login)
#   failed    Deciplus unreachable / unexpected answer
STATES = ("ok", "retrying", "login", "failed")


_LOCKS: dict[int, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock(uid: int) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(uid, threading.Lock())


def sync_schedule(s: Services, user, max_age_s: float = 0, force: bool = False) -> str:
    """Fetch and store one user's schedule; return the resulting engine state.

    Be gentle with Deciplus (an undocumented API with a rate limit): skip the read when the last good one is
    younger than max_age_s, while a 429 back-off is running, or while another request is already reading for
    this user (it waits for that read and reuses it). In those cases the stored state is returned. force=True skips the
    first two (new credentials).
    """
    now, uid = s.now(), user["id"]

    def stored() -> str:
        return store.get_state(s.db, "engine_state", "ok", uid)

    def throttled() -> bool:
        if force:
            return False
        last = store.get_state(s.db, "last_sync_ok", None, uid)
        if max_age_s and last and (now - datetime.fromisoformat(last)).total_seconds() < max_age_s:
            return True
        until = store.get_state(s.db, "retry_after", None, uid)
        return bool(until and now < datetime.fromisoformat(until))

    if throttled():
        return stored()
    # One read per user at a time. A second caller waits for the first and then reuses its result (checked again
    # below), so it never answers from a snapshot that is about to be replaced.
    with _lock(uid):
        if not force and throttled_after_wait(s, uid, now, max_age_s):
            return stored()
        return _sync(s, user, now)


def throttled_after_wait(s: Services, uid: int, now: datetime, max_age_s: float) -> bool:
    """True when another caller finished a good read (or started a back-off) while we waited for the lock."""
    last = store.get_state(s.db, "last_sync_ok", None, uid)
    until = store.get_state(s.db, "retry_after", None, uid)
    if until and now < datetime.fromisoformat(until):
        return True
    return bool(max_age_s and last and (s.now() - datetime.fromisoformat(last)).total_seconds() < max_age_s)


def _sync(s: Services, user, now: datetime) -> str:
    uid = user["id"]
    backoff = False
    try:
        raw = s.fetch_sessions(user)
    except DeciplusAuthError:
        state, note = "login", "Deciplus refused the login"
    except DeciplusRateLimited:
        state, note, backoff = "retrying", "Deciplus rate limit, backing off", True
    except DeciplusError as e:
        state, note = "retrying", f"Deciplus error: {e}"[:300]  # one hiccup is a retry; 3 in a row is "failed"
    else:
        store.save_snapshot(s.db, uid, now.date().isoformat(), raw)
        store.track_bookings(s.db, uid, s.sessions_from(raw), now)
        store.set_state(s.db, uid, last_sync_ok=now.isoformat(), engine_state="ok", engine_note="", consecutive_failures="0", retry_after=None)
        store.log_run(s.db, True, f"synced {len(raw)} sessions for user {uid}")
        return "ok"
    n = int(store.get_state(s.db, "consecutive_failures", "0", uid)) + 1
    # a failure that keeps happening is no longer "retrying": it needs attention
    if state in ("retrying", "failed") and n >= 3:
        state = "failed"
    wait = min(settings.RATE_LIMIT_BACKOFF_MIN * 2 ** (n - 1), settings.RATE_LIMIT_BACKOFF_MAX_MIN) if backoff else 0
    store.set_state(s.db, uid, engine_state=state, engine_note=note, consecutive_failures=str(n), last_attempt=now.isoformat(),
                    retry_after=(now + timedelta(minutes=wait)).isoformat() if backoff else None)
    store.log_run(s.db, False, f"user {uid}: {note}")
    log.warning("schedule sync failed for user %s (%s): %s", uid, state, note)
    return state


def backing_off(s: Services, uid: int) -> bool:
    """True while a 429 back-off is running for this user: no Deciplus call (read or booking) until it ends."""
    until = store.get_state(s.db, "retry_after", None, uid)
    return bool(until and s.now() < datetime.fromisoformat(until))


def start_backoff(s: Services, uid: int) -> None:
    """A booking got a 429: wait like the sync does after one (5 min, doubling per failure in a row)."""
    n = int(store.get_state(s.db, "consecutive_failures", "0", uid)) + 1
    wait = min(settings.RATE_LIMIT_BACKOFF_MIN * 2 ** (n - 1), settings.RATE_LIMIT_BACKOFF_MAX_MIN)
    store.set_state(s.db, uid, consecutive_failures=str(n), retry_after=(s.now() + timedelta(minutes=wait)).isoformat())


def freshness(s: Services, user) -> dict:
    """Last successful sync time and whether the data is older than the stale threshold."""
    last = store.get_state(s.db, "last_sync_ok", None, user["id"])
    if not last:
        return {"last_sync": None, "age_minutes": None, "stale": True}
    age = (s.now() - datetime.fromisoformat(last)).total_seconds() / 60
    return {"last_sync": last, "age_minutes": int(age), "stale": age > settings.STALE_AFTER_MIN}
