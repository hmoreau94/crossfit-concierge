"""GET /api/week: what the engine would do next, from live read-only Deciplus data (or the last snapshot)."""
from datetime import date

from fastapi import APIRouter, Depends

from . import store, sync
from .routes_rules import current_user, svc
from .week import build_week

router = APIRouter(prefix="/api")


@router.get("/week")
def week(refresh: bool = True, s=Depends(svc), user=Depends(current_user)):
    """Days from today with the dry-run decision per rule. A failed refresh falls back to the last snapshot."""
    state = sync.sync_schedule(s) if refresh else store.get_state(s.db, "engine_state", "failed")
    raw = store.latest_snapshot(s.db)
    fresh = sync.freshness(s)
    sessions = s.sessions_from(raw) if raw else []
    paused = date.fromisoformat(user["paused_until"]) if user["paused_until"] else None
    days = build_week(store.enabled_rules(s.db, user["id"]), sessions, paused, s.now().date(), now=s.now()) if raw else []
    return {"dry_run": True, "engine_state": state, "stale": fresh["stale"], "last_sync": fresh["last_sync"],
            "age_minutes": fresh["age_minutes"], "paused_until": user["paused_until"], "days": days}
