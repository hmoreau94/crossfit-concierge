"""APScheduler wiring. State is rebuilt from SQLite at startup, so a restart loses nothing.

Jobs:
  sync  every SYNC_EVERY_MIN minutes: engine tick (sync, then book what the rules ask for)
  open-<session id>  one-shot at each upcoming bookable_at that matches a rule, so the booking happens on the minute
"""
import logging
from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from . import away, engine, settings, store
from .services import Services
from .week import day_entries, WOULD_BOOK, WOULD_WAITLIST

log = logging.getLogger("concierge.scheduler")


def pending_openings(s: Services) -> list:
    """Sessions that match an enabled rule and open for booking in the future, inside the MAX_DAYS horizon."""
    now = s.now()
    found = {}
    for u in store.all_users(s.db):
        try:
            raw = store.latest_snapshot(s.db, u["id"])
            if not raw:
                continue
            sessions = s.sessions_from(raw)
            rules = store.enabled_rules(s.db, u["id"])
            period = away.current_away(u, now.date())
            cancelled = store.cancelled_session_ids(s.db, u["id"])
            failed = store.failed_bookings(s.db, u["id"], now)
            attended = store.attended_days(s.db, u["id"], now)
            for day in sorted({x.start.date() for x in sessions}):
                if (day - now.date()).days > settings.MAX_DAYS + 7:
                    continue
                for e in day_entries(day, rules, sessions, period, now, cancelled, failed, attended):
                    if e.status in (WOULD_BOOK, WOULD_WAITLIST) and e.session and e.session.bookable_at > now:
                        found[(u["id"], e.session.id)] = e.session
        except Exception:
            log.exception("could not plan openings for user %s; continuing with the others", u["id"])
    return sorted(found.values(), key=lambda x: (x.bookable_at, x.id))


def rebuild(sched: BackgroundScheduler, s: Services) -> int:
    """Drop and recreate the one-shot jobs from the database. Returns how many were scheduled."""
    for job in sched.get_jobs():
        if job.id.startswith("open-"):
            try:
                job.remove()
            except Exception:  # another rebuild removed it first
                pass
    sessions = pending_openings(s)
    for x in {x.id: x for x in sessions}.values():
        sched.add_job(engine.tick, DateTrigger(run_date=x.bookable_at + timedelta(seconds=1)), args=[s, settings.OPEN_TICK_GAP_S],
                      id=f"open-{x.id}", replace_existing=True, misfire_grace_time=300, name=f"{x.type} {x.start:%a %d %H:%M}")
    return len({x.id for x in sessions})


def _tick_and_rebuild(sched: BackgroundScheduler, s: Services) -> None:
    """A failing tick must not skip the rebuild: the one-shot openings still need to exist."""
    try:
        engine.tick(s)
    finally:
        rebuild(sched, s)


def build_scheduler(s: Services, start: bool = True) -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone=settings.TIMEZONE)
    sched.add_job(lambda: _tick_and_rebuild(sched, s), IntervalTrigger(minutes=settings.SYNC_EVERY_MIN),
                  id="sync", replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=120)
    n = rebuild(sched, s)  # state from the last snapshot, before the first sync even runs
    log.info("scheduler ready: %s booking opening(s) planned, sync every %s min", n, settings.SYNC_EVERY_MIN)
    if start:
        sched.start()
        sched.add_job(lambda: _tick_and_rebuild(sched, s), id="startup", misfire_grace_time=60)
    s.scheduler = sched
    return sched
