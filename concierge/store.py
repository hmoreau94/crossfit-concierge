"""Small query helpers over the SQLite connection. SQL stays here, not in routes."""
import json
import secrets
import sqlite3
from datetime import date, datetime, timezone

from .models import HIDDEN_BY_DEFAULT, Rule


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --- users -----------------------------------------------------------------

def ensure_user(db: sqlite3.Connection, email: str, name: str, is_admin: bool = True) -> sqlite3.Row:
    """Return the user with this email, creating it (with a calendar token) when missing."""
    row = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row is None:
        db.execute("INSERT INTO users (name, email, is_admin, calendar_token) VALUES (?, ?, ?, ?)",
                   (name, email, int(is_admin), secrets.token_urlsafe(24)))
        db.commit()
        row = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return row


def get_user(db: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def user_by_token(db: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    return db.execute("SELECT * FROM users WHERE calendar_token = ?", (token,)).fetchone()


def rotate_calendar_token(db: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(24)
    db.execute("UPDATE users SET calendar_token = ? WHERE id = ?", (token, user_id))
    db.commit()
    return token


def user_by_email(db: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def all_users(db: sqlite3.Connection) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM users ORDER BY id").fetchall()


def create_user(db: sqlite3.Connection, email: str, name: str, password_hash: str, is_admin: bool) -> sqlite3.Row:
    db.execute("INSERT INTO users (name, email, password_hash, is_admin, calendar_token) VALUES (?,?,?,?,?)",
               (name, email, password_hash, int(is_admin), secrets.token_urlsafe(24)))
    db.commit()
    return user_by_email(db, email)


def adopt_user(db: sqlite3.Connection, user_id: int, email: str, name: str, password_hash: str, is_admin: bool) -> sqlite3.Row:
    db.execute("UPDATE users SET email = ?, name = ?, password_hash = ?, is_admin = ? WHERE id = ?",
               (email, name, password_hash, int(is_admin), user_id))
    db.commit()
    return get_user(db, user_id)


def delete_user(db: sqlite3.Connection, user_id: int) -> None:
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))  # rules, bookings, sessions, snapshots cascade
    db.execute("DELETE FROM sync_state WHERE key LIKE ?", (f"u{user_id}:%",))
    db.commit()


def has_credentials(user) -> bool:
    return bool(user["deciplus_email"] and user["deciplus_secret"])


def set_deciplus(db: sqlite3.Connection, user_id: int, email: str, secret: bytes) -> None:
    db.execute("UPDATE users SET deciplus_email = ?, deciplus_secret = ? WHERE id = ?", (email, secret, user_id))
    db.commit()


def clear_deciplus(db: sqlite3.Connection, user_id: int) -> None:
    db.execute("UPDATE users SET deciplus_email = NULL, deciplus_secret = NULL WHERE id = ?", (user_id,))
    db.execute("DELETE FROM user_snapshots WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM sync_state WHERE key LIKE ?", (f"u{user_id}:%",))
    db.commit()


def set_away(db: sqlite3.Connection, user_id: int, first: str | None, last: str | None) -> None:
    """The away period, both days included. None, None removes it."""
    db.execute("UPDATE users SET away_from = ?, away_to = ? WHERE id = ?", (first, last, user_id))
    db.commit()


# --- rules -----------------------------------------------------------------

def list_rules(db: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM rules WHERE user_id = ? ORDER BY weekday, time, type", (user_id,)).fetchall()


def get_rule(db: sqlite3.Connection, user_id: int, rule_id: int) -> sqlite3.Row | None:
    return db.execute("SELECT * FROM rules WHERE id = ? AND user_id = ?", (rule_id, user_id)).fetchone()


def insert_rule(db: sqlite3.Connection, user_id: int, weekday: int, time: str, type_: str,
                exact_name: str | None, enabled: bool) -> int:
    cur = db.execute("INSERT INTO rules (user_id, weekday, time, type, exact_name, enabled) VALUES (?,?,?,?,?,?)",
                     (user_id, weekday, time, type_, exact_name, int(enabled)))
    db.commit()
    return cur.lastrowid


def update_rule(db: sqlite3.Connection, rule_id: int, **fields) -> None:
    cols = {"weekday", "time", "type", "exact_name", "enabled"}
    sets = {k: (int(v) if k == "enabled" else v) for k, v in fields.items() if k in cols}
    if sets:
        db.execute(f"UPDATE rules SET {', '.join(k + ' = ?' for k in sets)} WHERE id = ?", (*sets.values(), rule_id))
        db.commit()


def delete_rule(db: sqlite3.Connection, rule_id: int) -> None:
    db.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
    db.commit()


def enabled_rules(db: sqlite3.Connection, user_id: int) -> list[Rule]:
    return [Rule(r["weekday"], r["time"], r["type"], r["exact_name"])
            for r in list_rules(db, user_id) if r["enabled"]]


# --- bookings log ------------------------------------------------------------

AUTO_REASON = "booked by the app"  # marks a booking the engine made itself (see track_bookings)
RECENT_S = 180  # a booking the engine just made may not show in a schedule read that started before it


def upsert_booking(db: sqlite3.Connection, user_id: int, session_id: int, starts_at: str, name: str,
                   type_: str, status: str, wait_index: int | None = None, reason: str | None = None,
                   at: str | None = None) -> None:
    db.execute(
        "INSERT INTO bookings (user_id, session_id, starts_at, name, type, status, wait_index, reason, updated_at)"
        " VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id, session_id) DO UPDATE SET"
        " starts_at=excluded.starts_at, name=excluded.name, type=excluded.type, status=excluded.status,"
        " wait_index=excluded.wait_index, reason=excluded.reason, updated_at=excluded.updated_at",
        (user_id, session_id, starts_at, name, type_, status, wait_index, reason, at or now_iso()))
    db.commit()


def list_bookings(db: sqlite3.Connection, user_id: int, statuses: tuple[str, ...] | None = None) -> list[sqlite3.Row]:
    q, args = "SELECT * FROM bookings WHERE user_id = ?", [user_id]
    if statuses:
        q += f" AND status IN ({','.join('?' * len(statuses))})"
        args += list(statuses)
    return db.execute(q + " ORDER BY starts_at", args).fetchall()


def track_bookings(db: sqlite3.Connection, user_id: int, sessions: list, now: datetime | None = None) -> None:
    """Remember classes the user holds; a held class that is later free again was cancelled by hand.

    Only compares two schedule reads. The cancelled ones are never booked again by the engine. A booking the engine
    made in the last few minutes is not called cancelled: a read that started before it may land after it.
    """
    held = ("registered", "registered-waiting-list", "waiting-list-registered")
    known = {b["session_id"]: b for b in list_bookings(db, user_id)}
    for x in sessions:
        prev = known.get(x.id)
        if x.status in held:
            kind = "booked" if x.status == "registered" else "waitlist"
            # an away-cancel in flight keeps its mark, so a read taken just before the DELETE can't erase it
            keep = AWAY_REASON if prev is not None and prev["reason"] == AWAY_REASON and prev["status"] in ("booked", "waitlist") else None
            upsert_booking(db, user_id, x.id, x.start.isoformat(), x.name, x.type, kind, reason=keep)
        elif prev is not None and prev["status"] in ("booked", "waitlist"):
            if now is not None and prev["reason"] == AUTO_REASON and (now - datetime.fromisoformat(prev["updated_at"])).total_seconds() < RECENT_S:
                continue
            why = AWAY_REASON if prev["reason"] == AWAY_REASON else "cancelled by the member"
            upsert_booking(db, user_id, x.id, x.start.isoformat(), x.name, x.type, "cancelled", reason=why)


AWAY_REASON = "cancelled for your away dates"  # the app cancelled it: not the member's choice, so it may be booked again


FAILED_TTL_S = 3600  # a "Not booked" lasts this long, then the engine tries the class again (pass renewed, quota freed)


def failed_bookings(db: sqlite3.Connection, user_id: int, now: datetime | None = None) -> dict[int, str]:
    """Classes the engine tried and could not book recently, with a sentence for the member."""
    out = {}
    for b in list_bookings(db, user_id, ("failed",)):
        if now is not None and (now - datetime.fromisoformat(b["updated_at"])).total_seconds() >= FAILED_TTL_S:
            continue
        out[b["session_id"]] = b["reason"] or "Deciplus said no."
    return out


def attended_days(db: sqlite3.Connection, user_id: int, now: datetime) -> frozenset[date]:
    """Today, if a booked class has already started: Deciplus stops listing it, but it still is the class of the day."""
    starts = [datetime.fromisoformat(b["starts_at"]) for b in list_bookings(db, user_id, ("booked",)) if b["type"] not in HIDDEN_BY_DEFAULT]
    return frozenset(x.date() for x in starts if x <= now and x.date() == now.date())


def cancelled_session_ids(db: sqlite3.Connection, user_id: int) -> frozenset[int]:
    """Classes the member cancelled by hand: never booked again. Ones cancelled for the away dates do not count."""
    return frozenset(b["session_id"] for b in list_bookings(db, user_id, ("cancelled",)) if b["reason"] != AWAY_REASON)


# --- key/value sync state, snapshots, engine runs -----------------------------

def _k(key: str, user_id: int | None) -> str:
    return f"u{user_id}:{key}" if user_id is not None else key


def get_state(db: sqlite3.Connection, key: str, default: str | None = None, user_id: int | None = None) -> str | None:
    """Engine-wide value, or one belonging to a user when user_id is given."""
    row = db.execute("SELECT value FROM sync_state WHERE key = ?", (_k(key, user_id),)).fetchone()
    return row["value"] if row else default


def set_state(db: sqlite3.Connection, user_id: int | None = None, **kv: str | None) -> None:
    kv = {_k(k, user_id): v for k, v in kv.items()}
    for k, v in kv.items():
        if v is None:
            db.execute("DELETE FROM sync_state WHERE key = ?", (k,))
        else:
            db.execute("INSERT INTO sync_state VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (k, v))
    db.commit()


def save_snapshot(db: sqlite3.Connection, user_id: int, taken_on: str, raw_sessions: list[dict]) -> None:
    db.execute("DELETE FROM user_snapshots WHERE user_id = ? AND taken_on = ?", (user_id, taken_on))
    db.execute("INSERT INTO user_snapshots VALUES (?, ?, ?)", (user_id, taken_on, json.dumps(raw_sessions)))
    db.execute("DELETE FROM user_snapshots WHERE user_id = ? AND taken_on < date(?, '-60 days')", (user_id, taken_on))
    db.commit()


def latest_snapshot(db: sqlite3.Connection, user_id: int | None = None) -> list[dict] | None:
    """A user's last schedule; without user_id the newest of anyone (the gym's timetable is the same for all)."""
    if user_id is None:
        row = db.execute("SELECT json FROM user_snapshots ORDER BY taken_on DESC, rowid DESC LIMIT 1").fetchone()
    else:
        row = db.execute("SELECT json FROM user_snapshots WHERE user_id = ? ORDER BY taken_on DESC LIMIT 1", (user_id,)).fetchone()
    return json.loads(row["json"]) if row else None


def log_run(db: sqlite3.Connection, ok: bool, note: str) -> None:
    db.execute("INSERT INTO engine_runs (started_at, ok, note) VALUES (?,?,?)", (now_iso(), int(ok), note[:2000]))
    db.execute("DELETE FROM engine_runs WHERE id NOT IN (SELECT id FROM engine_runs ORDER BY id DESC LIMIT 500)")
    db.commit()


# --- WOD cache + manual warm-up -----------------------------------------------

def get_wod_cache(db: sqlite3.Connection, day: str) -> tuple[list[dict], str] | None:
    row = db.execute("SELECT json, fetched_at FROM wod_cache WHERE day = ?", (day,)).fetchone()
    return (json.loads(row["json"]), row["fetched_at"]) if row else None


def empty_wod_cache(db: sqlite3.Connection) -> list[tuple[str, str]]:
    """(day, fetched_at) of the rows that remember "not published yet"."""
    return [(r["day"], r["fetched_at"]) for r in db.execute("SELECT day, fetched_at FROM wod_cache WHERE json = '[]'")]


def delete_wod_cache(db: sqlite3.Connection, day: str) -> None:
    db.execute("DELETE FROM wod_cache WHERE day = ?", (day,))
    db.commit()


def put_wod_cache(db: sqlite3.Connection, day: str, entries: list[dict], fetched_at: str | None = None) -> None:
    db.execute("INSERT INTO wod_cache VALUES (?,?,?) ON CONFLICT(day) DO UPDATE SET json=excluded.json, fetched_at=excluded.fetched_at",
               (day, json.dumps(entries), fetched_at or now_iso()))
    db.commit()


def get_warmup(db: sqlite3.Connection, day: str) -> str | None:
    row = db.execute("SELECT warmup FROM wod_manual WHERE day = ?", (day,)).fetchone()
    return row["warmup"] if row else None


def set_warmup(db: sqlite3.Connection, day: str, text: str | None) -> None:
    if text:
        db.execute("INSERT INTO wod_manual VALUES (?,?,?) ON CONFLICT(day) DO UPDATE SET warmup=excluded.warmup, updated_at=excluded.updated_at",
                   (day, text, now_iso()))
    else:
        db.execute("DELETE FROM wod_manual WHERE day = ?", (day,))
    db.commit()
