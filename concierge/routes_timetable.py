"""GET /api/timetable: the gym's usual week, for the class picker. Read-only, from the last schedule snapshot."""
from fastapi import APIRouter, Depends

from . import store, sync
from .models import HIDDEN_BY_DEFAULT
from .routes_rules import current_user, svc
from .timetable import usual_slots

router = APIRouter(prefix="/api")


@router.get("/timetable")
def timetable(s=Depends(svc), user=Depends(current_user)):
    """Usual slots grouped by weekday (0 = Monday). Same-time classes of one type are merged, names listed."""
    raw = store.latest_snapshot(s.db, user["id"]) or store.latest_snapshot(s.db)  # the gym's usual week is the same for everyone
    if raw is None and s.has_credentials(user):
        sync.sync_schedule(s, user)
        raw = store.latest_snapshot(s.db, user["id"])
    slots = usual_slots(s.sessions_from(raw)) if raw else []
    days: dict[str, list[dict]] = {str(d): [] for d in range(7)}
    for sl in slots:
        rows = days[str(sl.weekday)]
        row = next((r for r in rows if r["time"] == sl.time), None)
        if row is None:
            row = {"time": sl.time, "classes": []}
            rows.append(row)
        row["classes"].append({"type": sl.type, "names": sl.names, "capacity": sl.capacity,
                               "hidden_by_default": sl.type in HIDDEN_BY_DEFAULT})
    return {"types": sorted({sl.type for sl in slots if sl.type not in HIDDEN_BY_DEFAULT}), "days": days}
