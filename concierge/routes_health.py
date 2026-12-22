"""GET /api/health: the engine's health, in the states the app shows (docs/mockup/index.html)."""
from datetime import datetime

from fastapi import APIRouter, Depends

from . import settings, store, sync
from .routes_rules import svc

router = APIRouter(prefix="/api")

# engine state -> (app banner level, headline). Mirrors eng() in the mock-up.
BANNERS = {
    "ok": ("ok", "Auto-booking is working", None),
    "retrying": ("warn", "Auto-booking needs attention", "Deciplus is slow or limiting requests. We’re trying again."),
    "login": ("bad", "Deciplus login needs fixing", "Your password may have changed. No classes will be booked until you fix it."),
    "failed": ("bad", "Can’t reach the booking system", "Bookings already made are safe. Auto-booking may be late."),
}


@router.get("/health")
def health(s=Depends(svc)):
    state = store.get_state(s.db, "engine_state", "failed" if not store.get_state(s.db, "last_sync_ok") else "ok")
    fresh = sync.freshness(s)
    never = fresh["last_sync"] is None
    if state == "ok" and fresh["stale"] and not never:
        state = "retrying"  # no failure recorded, but nothing has synced lately (scheduler stuck or paused)
    level, title, message = BANNERS[state]
    if never and state == "ok":
        level, title, message = "warn", "Auto-booking is starting", "No schedule has been read yet."
    sched = s.scheduler
    jobs = sched.get_jobs() if sched is not None else []
    runs = [t for t in (getattr(j, "next_run_time", None) for j in jobs) if t]  # unset until the scheduler starts
    return {
        "ok": state == "ok", "state": state, "level": level, "title": title, "message": message,
        "dry_run": settings.DRY_RUN, "stale": fresh["stale"], "last_sync": fresh["last_sync"],
        "last_tick": store.get_state(s.db, "last_tick"), "consecutive_failures": int(store.get_state(s.db, "consecutive_failures", "0")),
        "note": store.get_state(s.db, "engine_note") or None,
        "scheduler": {"running": bool(sched and sched.running), "jobs": len(jobs),
                      "next_run": min(runs).isoformat() if runs else None},
    }
