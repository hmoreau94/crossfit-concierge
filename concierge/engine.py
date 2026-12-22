"""Dry-run booking engine: decide what WOULD be booked right now and log it. Never calls a booking endpoint.

Window rule (same as the old system): a class is considered when it is bookable (bookable_at has passed),
has not started, and starts between today+MIN_DAYS and today+MAX_DAYS. Days before the pause return date are skipped.
"""
import logging
from datetime import date, datetime

from . import settings, store, sync
from .models import Session
from .services import Services
from .week import day_entries, WOULD_BOOK, WOULD_WAITLIST

log = logging.getLogger("concierge.engine")


def in_window(s: Session, now: datetime) -> bool:
    today = now.date()
    delta = (s.start.date() - today).days
    return s.bookable_at <= now < s.start and settings.MIN_DAYS <= delta <= settings.MAX_DAYS


def would_do(s: Services, user, sessions: list[Session]) -> list[dict]:
    """Actions the engine would take now for one user (dry-run): book or waitlist, inside the window."""
    now = s.now()
    paused = date.fromisoformat(user["paused_until"]) if user["paused_until"] else None
    rules = store.enabled_rules(s.db, user["id"])
    todo = []
    days = sorted({x.start.date() for x in sessions if in_window(x, now)})
    for day in days:
        for e in day_entries(day, rules, sessions, paused, now, store.cancelled_session_ids(s.db, user["id"])):
            if e.status in (WOULD_BOOK, WOULD_WAITLIST) and e.session and in_window(e.session, now):
                todo.append({"user_id": user["id"], "session_id": e.session.id, "starts_at": e.session.start.isoformat(),
                             "name": e.session.name, "type": e.session.type,
                             "verb": "book" if e.status == WOULD_BOOK else "waitlist"})
    return todo


def tick(s: Services, max_age_s: float = 0) -> list[dict]:
    """One engine run: sync every connected user's schedule (read-only), then log what would be booked."""
    actions = []
    for user in store.all_users(s.db):
        if not s.has_credentials(user):
            continue  # not signed up yet, or no Deciplus login: nothing to read
        try:  # one user's bad data must not stop everybody else's sync
            state = sync.sync_schedule(s, user, max_age_s=max_age_s)
            raw = store.latest_snapshot(s.db, user["id"])
            if state != "ok" or not raw:
                continue
            actions += would_do(s, user, s.sessions_from(raw))
        except Exception:
            log.exception("engine tick failed for user %s; continuing with the others", user["id"])
            store.log_run(s.db, False, f"user {user['id']}: unexpected error, see the server log")
    mode = "DRY-RUN" if settings.DRY_RUN else "LIVE-DISABLED"  # live booking is not implemented in this branch
    for a in actions:
        line = f"{mode} would {a['verb']} {a['type']} '{a['name']}' at {a['starts_at']} (session {a['session_id']}, user {a['user_id']})"
        log.info(line)
        store.log_run(s.db, True, line)
    store.set_state(s.db, last_tick=s.now().isoformat(), last_tick_actions=str(len(actions)))
    return actions
