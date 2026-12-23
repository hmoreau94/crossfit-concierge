"""/api/pause: the away period (first and last day, both included) and what happens to classes already booked in it."""
from datetime import date

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from . import away, engine, scheduler_jobs, settings, store, sync
from .deciplus import DeciplusAuthError, DeciplusError, DeciplusRateLimited
from .deciplus_cancel import DeciplusCancelUnsure
from .errors import ApiError
from .routes_rules import current_user, svc
from .schemas import AwayIn

router = APIRouter(prefix="/api")
log = logging.getLogger("concierge.away")


def _can_cancel(s) -> bool:
    """Cancelling for real needs a build that can do it and live mode. Otherwise the app only says what it would do."""
    return not settings.DRY_RUN and getattr(s, "cancel_session", None) is not None


def _held(s, user, period: away.Away) -> list:
    """Classes held inside the period, from a fresh read of the schedule when we can (last snapshot otherwise)."""
    if s.has_credentials(user):
        sync.sync_schedule(s, user, max_age_s=settings.MIN_SYNC_GAP_S)
    raw = store.latest_snapshot(s.db, user["id"])
    return away.held_in(s.sessions_from(raw), period, s.now()) if raw else []


def _period(first: date, last: date, today: date) -> away.Away:
    if last < first:
        raise ApiError(422, "invalid", "Check your dates", "Your last day can’t be before your first day.", "to")
    if last < today:
        raise ApiError(422, "invalid", "Pick a later day", "Your last day has already passed.", "to")
    if (last - first).days + 1 > away.MAX_DAYS:
        raise ApiError(422, "invalid", "That’s too long", "Away dates can last up to a year.", "to")
    return away.Away(first, last)


@router.get("/pause")
def get_pause(s=Depends(svc), user=Depends(current_user)):
    return away.view(user, s.now().date())


@router.get("/pause/preview")
def preview(from_: date = Query(alias="from"), to: date = Query(), s=Depends(svc), user=Depends(current_user)):
    """Classes the member already holds inside these dates, so the app can offer to cancel them."""
    period = _period(from_, to, s.now().date())
    return {"classes": [away.describe(x) for x in _held(s, user, period)], "dry_run": not _can_cancel(s)}


def _catch_up(s) -> None:
    """The period changed: plan the "class opens" jobs again and book what is already open and was blocked by it."""
    try:
        if s.scheduler is not None:
            scheduler_jobs.rebuild(s.scheduler, s)
        engine.tick(s, max_age_s=settings.MIN_SYNC_GAP_S)
    except Exception:
        log.exception("could not catch up after the away dates changed")  # the regular sync tick will do it within minutes


@router.put("/pause")
def put_pause(body: AwayIn, tasks: BackgroundTasks, s=Depends(svc), user=Depends(current_user)):
    """Save the period, then (only when asked) cancel the classes held inside it. from=to=null removes the period.

    Removing or shortening it is how a member comes back early: the classes their rules ask for are booked right
    away (those already open) or when they open (the others), not at the next 10-minute sync.
    """
    today = s.now().date()
    out = {"cancelled": [], "failed": [], "would_cancel": [], "dry_run": not _can_cancel(s)}
    if body.first is None:
        store.set_away(s.db, user["id"], None, None)
        tasks.add_task(_catch_up, s)
        return {"state": "none", "from": None, "to": None, **out}
    period = _period(body.first, body.last, today)
    with engine._user_lock(user["id"]):  # same order as engine.tick: a booking in flight finishes before we read what is held
        store.set_away(s.db, user["id"], period.first.isoformat(), period.last.isoformat())  # saved first: nothing gets booked meanwhile
        out |= {"state": period.state(today), "from": period.first.isoformat(), "to": period.last.isoformat()}
        if body.cancel_bookings:
            held = _held(s, user, period)
            if not _can_cancel(s):
                out["would_cancel"] = [away.describe(x) for x in held]
            else:
                _cancel(s, user, held, out)
    tasks.add_task(_catch_up, s)
    return out


def _cancel(s, user, held: list, out: dict) -> None:
    uid = user["id"]
    assert not settings.DRY_RUN and s.cancel_session is not None, "never cancel in dry-run"
    if sync.backing_off(s, uid):  # a 429 is still being waited out: same rule as reads and bookings
        out["failed"] += [{**away.describe(x), "reason": "Deciplus asked us to slow down. Try again in a few minutes."} for x in held]
        return
    with sync._lock(uid):  # no schedule read can land between our DELETE and the mark that says it was ours
        for i, x in enumerate(held):
            if i:
                s.sleep(engine.BETWEEN_CLASSES_S)  # be gentle with Deciplus
            info = away.describe(x)
            # marked as ours first, not "cancelled by the member": it must be booked again if the member comes back early
            store.upsert_booking(s.db, uid, x.id, x.start.isoformat(), x.name, x.type, info["status"], reason=store.AWAY_REASON)
            reason, stop = None, False
            try:
                s.cancel_session(user, x.id)
            except DeciplusAuthError:
                reason, stop = "Deciplus refused the login.", True  # nothing else will work with this login
            except DeciplusRateLimited:
                sync.start_backoff(s, uid)  # the engine and the sync wait too
                reason, stop = "Deciplus asked us to slow down. Try again in a few minutes.", True
            except DeciplusCancelUnsure as e:
                log.warning("cancel of session %s unsure: %s", x.id, e)
                out["failed"].append({**info, "reason": "No answer from Deciplus: check the class in the Deciplus app."})
                continue  # the mark stays: if it did go through, it is still ours
            except Exception as e:  # keep what already happened: the period is saved and earlier classes are cancelled
                log.warning("cancel of session %s failed: %s", x.id, type(e).__name__)
                reason, stop = "Deciplus didn’t let us cancel it.", True
            if reason is not None:
                store.upsert_booking(s.db, uid, x.id, x.start.isoformat(), x.name, x.type, info["status"])  # still booked, not ours
                out["failed"].append({**info, "reason": reason})
                if stop:
                    done = {c["session_id"] for c in out["cancelled"]} | {c["session_id"] for c in out["failed"]}
                    out["failed"] += [{**away.describe(y), "reason": reason} for y in held if y.id not in done]
                    break
                continue
            store.upsert_booking(s.db, uid, x.id, x.start.isoformat(), x.name, x.type, "cancelled", reason=store.AWAY_REASON)
            out["cancelled"].append(info)
    if out["cancelled"]:
        sync.sync_schedule(s, user, force=True)  # the app shows what Deciplus now says
