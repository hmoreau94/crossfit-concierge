"""Read-only schedule sync, per user: fetch their Deciplus schedule, remember it, remember how it went.

Never books or cancels. On failure the last good snapshot stays available, flagged stale.
"""
import logging
from datetime import datetime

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


def sync_schedule(s: Services, user) -> str:
    """Fetch and store one user's schedule; return the resulting engine state."""
    now, uid = s.now(), user["id"]
    try:
        raw = s.fetch_sessions(user)
    except DeciplusAuthError:
        state, note = "login", "Deciplus refused the login"
    except DeciplusRateLimited:
        state, note = "retrying", "Deciplus rate limit, backing off"
    except DeciplusError as e:
        state, note = "retrying", f"Deciplus error: {e}"[:300]  # one hiccup is a retry; 3 in a row is "failed"
    else:
        store.save_snapshot(s.db, uid, now.date().isoformat(), raw)
        store.set_state(s.db, uid, last_sync_ok=now.isoformat(), engine_state="ok", engine_note="", consecutive_failures="0")
        store.log_run(s.db, True, f"synced {len(raw)} sessions for user {uid}")
        return "ok"
    n = int(store.get_state(s.db, "consecutive_failures", "0", uid)) + 1
    # a failure that keeps happening is no longer "retrying": it needs attention
    if state in ("retrying", "failed") and n >= 3:
        state = "failed"
    store.set_state(s.db, uid, engine_state=state, engine_note=note, consecutive_failures=str(n), last_attempt=now.isoformat())
    store.log_run(s.db, False, f"user {uid}: {note}")
    log.warning("schedule sync failed for user %s (%s): %s", uid, state, note)
    return state


def freshness(s: Services, user) -> dict:
    """Last successful sync time and whether the data is older than the stale threshold."""
    last = store.get_state(s.db, "last_sync_ok", None, user["id"])
    if not last:
        return {"last_sync": None, "age_minutes": None, "stale": True}
    age = (s.now() - datetime.fromisoformat(last)).total_seconds() / 60
    return {"last_sync": last, "age_minutes": int(age), "stale": age > settings.STALE_AFTER_MIN}
