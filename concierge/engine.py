"""Booking engine: decide what to book now and, unless in dry-run, book it.

Window rule (same as the old system): a class is considered when it is bookable (bookable_at has passed),
has not started, and starts between today+MIN_DAYS and today+MAX_DAYS. Days inside the member's away period (first and last day included) are skipped.

Safety rules of the live path:
  - nothing is booked in dry-run (CONCIERGE_DRY_RUN=1, the default in code) or when this build has no booker;
  - one tick at a time per member, so the sync job and an "opening" job never book the same class twice;
  - a class is asked for at most once per try; after a timeout we read the schedule again before trying again,
    because the booking may have gone through;
  - a refusal that will not change (no valid pass, quota reached) is recorded and not asked again for FAILED_TTL_S
    (a renewed pass or a freed quota then works without anyone doing anything);
  - a 429 stops all booking for that member until the same back-off as the sync has run out;
  - classes the member cancelled by hand are never booked again (see week.py).
"""
import logging
import threading
from datetime import date, datetime

from . import away, settings, store, sync
from .deciplus import DeciplusAuthError, DeciplusBookingRefused, DeciplusError, DeciplusRateLimited, DeciplusSessionFull
from .models import Session
from .services import Services
from .week import day_entries, WOULD_BOOK, WOULD_WAITLIST

log = logging.getLogger("concierge.engine")

TRIES_PER_TICK = 3  # immediate tries for one class (it just opened: seconds matter), then the next tick tries again
TICKS_PER_CLASS = 3  # failed ticks, at least ATTEMPT_GAP_S apart, before the class is given up for a while
ATTEMPT_GAP_S = 300  # several classes opening together run several ticks within a minute: they count as one failed try
FAILED_TTL_S = store.FAILED_TTL_S  # a "Not booked" is final only for this long, then the class is tried again
RETRY_PAUSE_S = 2
BETWEEN_CLASSES_S = 1  # be gentle with Deciplus

# Deciplus refusals that asking again will not change, with the sentence the member sees.
PERMANENT = {
    "MEMBER_DONT_HAVE_VALID_PRODUCT": "Your membership doesn’t cover this class.",
    "MEMBER_MAX_BOOKING_QUOTA_REACHED": "You’ve reached your booking quota.",
}

_LOCKS: dict[int, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _user_lock(uid: int) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(uid, threading.Lock())


def in_window(s: Session, now: datetime) -> bool:
    today = now.date()
    delta = (s.start.date() - today).days
    return s.bookable_at <= now < s.start and settings.MIN_DAYS <= delta <= settings.MAX_DAYS


def _stop_reason(s: Services, uid: int) -> str | None:
    """Why this member must not be booked right now, read fresh (the tick may have waited a while for its turn)."""
    user = store.get_user(s.db, uid)
    if user is None or not s.has_credentials(user):
        return "account gone or disconnected"
    if sync.backing_off(s, uid):
        return "Deciplus is limiting requests"
    return None


def would_do(s: Services, user, sessions: list[Session]) -> list[dict]:
    """Actions the engine takes now for one user: book or waitlist, inside the window."""
    now = s.now()
    period = away.current_away(user, now.date())
    rules = store.enabled_rules(s.db, user["id"])
    cancelled, failed = store.cancelled_session_ids(s.db, user["id"]), store.failed_bookings(s.db, user["id"], now)
    todo = []
    days = sorted({x.start.date() for x in sessions if in_window(x, now)})
    for day in days:
        for e in day_entries(day, rules, sessions, period, now, cancelled, failed):
            if e.status in (WOULD_BOOK, WOULD_WAITLIST) and e.session and in_window(e.session, now):
                todo.append({"user_id": user["id"], "session_id": e.session.id, "starts_at": e.session.start.isoformat(),
                             "name": e.session.name, "type": e.session.type, "session_status": e.session.status,
                             "verb": "book" if e.status == WOULD_BOOK else "waitlist"})
    return todo


def _held_now(s: Services, user, session_id: int) -> tuple[bool, str | None]:
    """(read worked, status of this class in the freshest schedule: 'booked', 'waitlist' or None). Reads Deciplus (forced)."""
    if sync.sync_schedule(s, user, force=True) != "ok":
        return False, None
    raw = store.latest_snapshot(s.db, user["id"]) or []
    x = next((x for x in s.sessions_from(raw) if x.id == session_id), None)
    if x is None:
        return True, None
    return True, {"registered": "booked", "registered-waiting-list": "waitlist", "waiting-list-registered": "waitlist"}.get(x.status)


def _record(s: Services, a: dict, status: str, wait_index: int | None = None, reason: str | None = None) -> None:
    store.upsert_booking(s.db, a["user_id"], a["session_id"], a["starts_at"], a["name"], a["type"], status, wait_index, reason,
                         at=s.now().isoformat())
    store.set_state(s.db, a["user_id"], **{f"attempts:{a['session_id']}": None, f"attempt_at:{a['session_id']}": None})
    log.info("%s %s '%s' at %s (session %s, user %s)%s", status.upper(), a["type"], a["name"], a["starts_at"], a["session_id"], a["user_id"],
             f": {reason}" if status == "failed" and reason else "")


def _retry_later(s: Services, a: dict, last: str) -> str:
    """The class could not be booked this tick and nobody said no for good: count it, give up after a few spaced tries."""
    uid, sid = a["user_id"], a["session_id"]
    n = int(store.get_state(s.db, f"attempts:{sid}", "0", uid))
    at = store.get_state(s.db, f"attempt_at:{sid}", None, uid)
    if not at or (s.now() - datetime.fromisoformat(at)).total_seconds() >= ATTEMPT_GAP_S:
        n += 1
        store.set_state(s.db, uid, **{f"attempts:{sid}": str(n), f"attempt_at:{sid}": s.now().isoformat()})
    if n >= TICKS_PER_CLASS:
        _record(s, a, "failed", reason=f"Couldn’t book after {n} tries ({last.rstrip('.')}).")
        return "failed"
    return "retry"


def _book_one(s: Services, user, a: dict) -> str:
    """Try to book one class. Returns booked | waitlist | failed | retry | login | stop. Never raises Deciplus errors."""
    uid, sid = user["id"], a["session_id"]
    wait = a["verb"] == "waitlist"  # a full class (status "waiting-list") goes straight to the queue
    last = ""
    for attempt in range(1, TRIES_PER_TICK + 1):
        try:
            try:
                res = s.book_session(user, sid, wait)
            except DeciplusSessionFull:
                if wait:
                    raise
                res = s.book_session(user, sid, True)  # the last place went while we were asking: take a waitlist spot
        except DeciplusAuthError:
            store.set_state(s.db, uid, engine_state="login", engine_note="Deciplus refused the login")
            return "login"
        except DeciplusBookingRefused as e:
            if e.code in PERMANENT:
                _record(s, a, "failed", reason=PERMANENT[e.code])
                return "failed"
            last = e.message or e.code
            log.warning("booking %s for user %s refused (%s), try %s", sid, uid, e, attempt)
        except DeciplusRateLimited:
            log.warning("booking %s for user %s: rate limited, backing off", sid, uid)
            sync.start_backoff(s, uid)  # same wait as after a 429 on a read; no more tries for this member until it ends
            return "retry"
        except DeciplusError as e:
            last = "Deciplus didn’t answer"
            log.warning("booking %s for user %s: %s, try %s", sid, uid, e, attempt)
            read_ok, held = _held_now(s, user, sid)  # the booking may have gone through before the answer got lost
            if held:
                _record(s, a, held, reason=store.AUTO_REASON)
                return held
            if not read_ok:
                return _retry_later(s, a, last)  # cannot tell whether it went through: never post again blindly
        else:
            kind = "booked" if res.status == "booked" else "waitlist"
            _record(s, a, kind, getattr(res, "wait_index", None), store.AUTO_REASON)
            return kind
        if attempt < TRIES_PER_TICK:
            s.sleep(RETRY_PAUSE_S)
    return _retry_later(s, a, last)


def book_for(s: Services, user, actions: list[dict]) -> list[dict]:
    """Book the actions of one member, in order. Returns one result line per action."""
    results, uid = [], user["id"]
    held = {b["session_id"]: b for b in store.list_bookings(s.db, uid, ("booked", "waitlist"))}
    touched = False
    for i, a in enumerate(actions):
        if a["session_status"] not in ("available", "waiting-list", "full"):
            continue  # a state we do not understand: never guess with someone's account
        prev = held.get(a["session_id"])
        if prev is not None and prev["reason"] == store.AUTO_REASON:
            continue  # we booked it a moment ago and the schedule read has not caught up yet
        if i and touched:
            s.sleep(BETWEEN_CLASSES_S)
        if _stop_reason(s, uid):  # holiday mode switched on, account removed or rate limited while we were busy
            break
        user = store.get_user(s.db, uid)
        period = away.current_away(user, s.now().date())
        if period and period.covers(date.fromisoformat(a["starts_at"][:10])):
            continue
        outcome = _book_one(s, user, a)
        touched = True
        results.append({**a, "outcome": outcome})
        if outcome == "login":
            break  # nothing else will work with this login
    if any(r["outcome"] in ("booked", "waitlist") for r in results):
        sync.sync_schedule(s, user, force=True)  # the app shows what Deciplus now says
    return results


def tick(s: Services, max_age_s: float = 0) -> list[dict]:
    """One engine run: sync every connected user's schedule, then book (or, in dry-run, log) what the rules ask for."""
    actions = []
    live = not settings.DRY_RUN and s.book_session is not None
    for user in store.all_users(s.db):
        if not s.has_credentials(user):
            continue  # not signed up yet, or no Deciplus login: nothing to read
        try:  # one user's bad data must not stop everybody else's sync
            with _user_lock(user["id"]):
                user = store.get_user(s.db, user["id"])  # fresh: the row from the loop start may be a while old
                if user is None:
                    continue
                state = sync.sync_schedule(s, user, max_age_s=max_age_s)
                user = store.get_user(s.db, user["id"])
                raw = store.latest_snapshot(s.db, user["id"])
                if state != "ok" or not raw:
                    continue
                todo = would_do(s, user, s.sessions_from(raw))
                if live and todo:
                    log.info("user %s: %s class(es) to book now", user["id"], len(todo))
                    for r in book_for(s, user, todo):
                        line = f"LIVE {r['verb']} {r['type']} '{r['name']}' at {r['starts_at']} -> {r['outcome']} (session {r['session_id']}, user {r['user_id']})"
                        log.info(line)
                        store.log_run(s.db, r["outcome"] in ("booked", "waitlist", "retry"), line)
                        actions.append(r)
                elif not live:
                    actions += todo
        except Exception:
            log.exception("engine tick failed for user %s; continuing with the others", user["id"])
            store.log_run(s.db, False, f"user {user['id']}: unexpected error, see the server log")
    if not live:
        mode = "DRY-RUN" if settings.DRY_RUN else "LIVE-DISABLED"  # no booker wired in (tests, QA): never books
        for a in actions:
            line = f"{mode} would {a['verb']} {a['type']} '{a['name']}' at {a['starts_at']} (session {a['session_id']}, user {a['user_id']})"
            log.info(line)
            store.log_run(s.db, True, line)
    store.set_state(s.db, last_tick=s.now().isoformat(), last_tick_actions=str(len(actions)))
    return actions
