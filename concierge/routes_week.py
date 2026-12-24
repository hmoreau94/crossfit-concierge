"""GET /api/week: what the engine would do next, from live read-only Deciplus data (or the last snapshot)."""
from fastapi import APIRouter, Depends

from . import away, settings, store, sync
from .routes_rules import current_user, svc
from .week import build_week

router = APIRouter(prefix="/api")


@router.get("/week")
def week(refresh: bool = True, s=Depends(svc), user=Depends(current_user)):
    """Days from today with what the engine does per rule. A failed refresh falls back to the last snapshot."""
    uid = user["id"]
    if refresh and s.has_credentials(user):
        state = sync.sync_schedule(s, user, max_age_s=settings.MIN_SYNC_GAP_S)
    else:
        state = store.get_state(s.db, "engine_state", "login" if not s.has_credentials(user) else "failed", uid)
    raw = store.latest_snapshot(s.db, uid)
    fresh = sync.freshness(s, user)
    sessions = s.sessions_from(raw) if raw else []
    period = away.current_away(user, s.now().date())
    days = build_week(store.enabled_rules(s.db, user["id"]), sessions, period, s.now().date(), now=s.now(),
                      cancelled=store.cancelled_session_ids(s.db, uid), failed=store.failed_bookings(s.db, uid, s.now()),
                      attended=store.attended_days(s.db, uid, s.now())) if raw else []
    return {"engine_state": state, "stale": fresh["stale"], "last_sync": fresh["last_sync"],
            "age_minutes": fresh["age_minutes"], "away": away.view(user, s.now().date()), "days": days}
