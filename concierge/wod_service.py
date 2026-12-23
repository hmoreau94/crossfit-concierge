"""WOD for the app: cached BTWB main track, grouped by day and level, with metric and imperial text.

Past days are never refetched. Today and future days are refreshed when older than REFRESH_HOURS.
If BTWB is down the cached copy is served and flagged stale; no cache means "not published yet".
"""
import logging
from dataclasses import asdict
from datetime import date, datetime, timedelta

import requests

from . import store, wod
from .models import Session
from .services import Services

log = logging.getLogger("concierge.wod")
REFRESH_HOURS = 6
NOT_PUBLISHED_MINUTES = 15  # "not published yet" is remembered this long, so a week view doesn't ask BTWB again for each such day
RECHECK_MIN_SECONDS = 10  # pulling to refresh asks BTWB again about such a day, but not more often than this
LEVELS = wod.LEVELS


def _gym_closed(day: date, sessions: list[Session]) -> bool | None:
    """True when the schedule covers that day but has no real class; None when the schedule says nothing."""
    if not sessions:
        return None
    on_day = [s for s in sessions if s.start.date() == day]
    if any(s.type not in ("Open Gym", "Intro") for s in on_day):
        return False
    horizon = max(s.start.date() for s in sessions)
    return True if day <= horizon else None


def _forget_expired_empties(s: Services, now: datetime) -> None:
    """Rows that say "not published" and are past their memory are useless: drop them so browsing many dates can't grow the table."""
    for day, stamp in store.empty_wod_cache(s.db):
        if now - datetime.fromisoformat(stamp) >= timedelta(minutes=NOT_PUBLISHED_MINUTES):
            store.delete_wod_cache(s.db, day)


def _entries(s: Services, day: date, recheck: bool = False) -> tuple[list[dict] | None, str | None, bool]:
    """(raw entries or None when unpublished, fetched_at, stale).

    A cached empty list means BTWB said "not published yet" a moment ago. It is trusted for NOT_PUBLISHED_MINUTES,
    unless `recheck` (the person pulled to refresh) asks BTWB again: only for today and later, and at most every
    RECHECK_MIN_SECONDS, so repeated pulls (or a script) can't turn into a stream of BTWB requests.
    """
    key = day.isoformat()
    cached = store.get_wod_cache(s.db, key)
    now = s.now()
    if cached and not cached[0]:
        age = now - datetime.fromisoformat(cached[1])
        forced = recheck and day >= now.date() and age >= timedelta(seconds=RECHECK_MIN_SECONDS)
        if age < timedelta(minutes=NOT_PUBLISHED_MINUTES) and not forced:
            return None, None, False
        cached = None
    if cached:
        age = now - datetime.fromisoformat(cached[1])
        if day < now.date() or age < timedelta(hours=REFRESH_HOURS):
            return cached[0], cached[1], False
    fetch = s.fetch_wod or wod.fetch_raw
    try:
        raw = fetch(key)
    except (requests.RequestException, ValueError, KeyError) as e:
        log.warning("WOD fetch failed for %s: %s", key, e)
        return (cached[0], cached[1], True) if cached else (None, None, True)
    stamp = now.isoformat(timespec="seconds")
    if raw:
        store.put_wod_cache(s.db, key, raw, stamp)
        return raw, stamp, False
    if cached:  # BTWB now says nothing: keep the copy we have
        return cached[0], cached[1], False
    store.put_wod_cache(s.db, key, [], stamp)  # not published yet: remembered briefly (see above)
    _forget_expired_empties(s, now)
    return None, None, False


def _block(b: wod.Block) -> dict:
    d = asdict(b)
    d["levels"] = list(b.levels)
    d["text_metric"] = wod.to_metric(b.text)
    d["name_metric"] = wod.to_metric(b.name)
    d["text_imperial"] = wod.to_imperial(b.text)
    d["name_imperial"] = wod.to_imperial(b.name)
    return d


def day_view(s: Services, day: date, sessions: list[Session], recheck: bool = False) -> dict:
    raw, fetched_at, stale = _entries(s, day, recheck)
    blocks = [_block(b) for b in wod.parse_day(raw)] if raw else []
    by_level = {lv: [b for b in blocks if lv in b["levels"] or "all" in b["levels"]] for lv in LEVELS}
    by_level = {lv: bs for lv, bs in by_level.items() if bs}
    return {
        "date": day.isoformat(), "weekday": day.weekday(),
        "gym_closed": _gym_closed(day, sessions),
        "published": bool(blocks), "blocks": blocks, "by_level": by_level,
        "warmup": store.get_warmup(s.db, day.isoformat()),  # BTWB has none: manual, admin-filled, else null
        "fetched_at": fetched_at, "stale": stale,
    }


def week_view(s: Services, start: date, days: int = 7, recheck: bool = False) -> dict:
    raw = store.latest_snapshot(s.db)  # any user's copy: only used to tell whether the gym is open
    sessions = s.sessions_from(raw) if raw else []
    return {"track_id": wod.settings.BTWB_TRACK_ID, "units": "kg",
            "days": [day_view(s, start + timedelta(days=i), sessions, recheck) for i in range(days)]}
