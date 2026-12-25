"""Per-user calendar feed at /calendar/<random token>.ics (the token is the only credential: keep the URL private)."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, Response

from . import away, ics, settings, store
from .errors import ApiError
from .routes_rules import current_user, svc
from .services import Services

router = APIRouter()


def events_for(s: Services, user) -> list[dict]:
    """Booked and waitlisted classes from the bookings log, plus what the engine would book (tentative)."""
    from .week import build_week

    out, seen = [], set()
    for b in store.list_bookings(s.db, user["id"], ("booked", "waitlist")):
        if b["starts_at"] >= s.now().isoformat()[:10]:
            seen.add(b["session_id"])
            tag = "" if b["status"] == "booked" else " (waitlist)"
            out.append({"uid": b["session_id"], "starts_at": b["starts_at"], "duration": 3600,
                        "summary": f"{b['type']}{tag}", "description": b["name"], "status": "CONFIRMED" if b["status"] == "booked" else "TENTATIVE"})
    raw = store.latest_snapshot(s.db, user["id"])
    if raw:
        sessions = s.sessions_from(raw)
        by_id = {x.id: x for x in sessions}
        period = away.current_away(user, s.now().date())
        for day in build_week(store.enabled_rules(s.db, user["id"]), sessions, period, s.now().date(), days=settings.MAX_DAYS + 1, now=s.now(),
                              cancelled=store.cancelled_session_ids(s.db, user["id"]),
                              failed=store.failed_bookings(s.db, user["id"], s.now())):
            for e in day["entries"]:
                sid = e["session_id"]
                if sid in seen or sid is None or e["status"] not in ("booked", "waitlist", "would_book", "would_waitlist"):
                    continue
                seen.add(sid)
                sure = e["status"] in ("booked", "waitlist")
                x = by_id[sid]
                label = {"booked": "", "waitlist": " (waitlist)", "would_book": " (planned)", "would_waitlist": " (planned, waitlist)"}[e["status"]]
                out.append({"uid": sid, "starts_at": x.start.isoformat(), "duration": x.duration, "summary": f"{x.type}{label}",
                            "description": x.name, "status": "CONFIRMED" if e["status"] == "booked" else "TENTATIVE"})
    return sorted(out, key=lambda e: e["starts_at"])


@router.get("/calendar/{token}.ics")
def feed(token: str, s=Depends(svc)):
    user = store.user_by_token(s.db, token)
    if user is None:
        return Response("Not found", status_code=404, media_type="text/plain")
    body = ics.build(f"CrossFit ({user['name']})", events_for(s, user), s.now())
    return Response(body, media_type="text/calendar; charset=utf-8", headers={"Cache-Control": "private, max-age=300"})


@router.get("/calendar/{token}/history.json")
def history(token: str, response: Response, s=Depends(svc)):
    """Past classes the member held a place in, oldest first. Same token as the feed. Booked, not proof of attendance."""
    user = store.user_by_token(s.db, token)
    if user is None:
        raise ApiError(404, "not_found", "Not found", "This calendar link is not valid any more.")
    response.headers["Cache-Control"] = "private, no-store"
    return {"classes": [{"id": b["session_id"], "starts_at": b["starts_at"], "type": b["type"], "name": b["name"]}
                        for b in store.list_bookings(s.db, user["id"], ("booked",))
                        if datetime.fromisoformat(b["starts_at"]) < s.now()]}


@router.get("/api/calendar")
def calendar_link(s=Depends(svc), user=Depends(current_user)):
    return {"url": f"{settings.PUBLIC_URL}/calendar/{user['calendar_token']}.ics"}


@router.post("/api/calendar/rotate")
def rotate(s=Depends(svc), user=Depends(current_user)):
    """New random URL; the old one stops working at once."""
    token = store.rotate_calendar_token(s.db, user["id"])
    return {"url": f"{settings.PUBLIC_URL}/calendar/{token}.ics"}
