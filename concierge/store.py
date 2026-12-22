"""Small query helpers over the SQLite connection. SQL stays here, not in routes."""
import json
import secrets
import sqlite3
from datetime import datetime, timezone

from .models import Rule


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


def set_pause(db: sqlite3.Connection, user_id: int, until: str | None) -> None:
    db.execute("UPDATE users SET paused_until = ? WHERE id = ?", (until, user_id))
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

def upsert_booking(db: sqlite3.Connection, user_id: int, session_id: int, starts_at: str, name: str,
                   type_: str, status: str, wait_index: int | None = None, reason: str | None = None) -> None:
    db.execute(
        "INSERT INTO bookings (user_id, session_id, starts_at, name, type, status, wait_index, reason, updated_at)"
        " VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id, session_id) DO UPDATE SET"
        " starts_at=excluded.starts_at, name=excluded.name, type=excluded.type, status=excluded.status,"
        " wait_index=excluded.wait_index, reason=excluded.reason, updated_at=excluded.updated_at",
        (user_id, session_id, starts_at, name, type_, status, wait_index, reason, now_iso()))
    db.commit()


def list_bookings(db: sqlite3.Connection, user_id: int, statuses: tuple[str, ...] | None = None) -> list[sqlite3.Row]:
    q, args = "SELECT * FROM bookings WHERE user_id = ?", [user_id]
    if statuses:
        q += f" AND status IN ({','.join('?' * len(statuses))})"
        args += list(statuses)
    return db.execute(q + " ORDER BY starts_at", args).fetchall()


# --- key/value sync state, snapshots, engine runs -----------------------------

def get_state(db: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = db.execute("SELECT value FROM sync_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_state(db: sqlite3.Connection, **kv: str | None) -> None:
    for k, v in kv.items():
        if v is None:
            db.execute("DELETE FROM sync_state WHERE key = ?", (k,))
        else:
            db.execute("INSERT INTO sync_state VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (k, v))
    db.commit()


def save_snapshot(db: sqlite3.Connection, taken_on: str, raw_sessions: list[dict]) -> None:
    db.execute("DELETE FROM schedule_snapshots WHERE taken_on = ?", (taken_on,))
    db.execute("INSERT INTO schedule_snapshots VALUES (?, ?)", (taken_on, json.dumps(raw_sessions)))
    db.execute("DELETE FROM schedule_snapshots WHERE taken_on < date(?, '-60 days')", (taken_on,))
    db.commit()


def latest_snapshot(db: sqlite3.Connection) -> list[dict] | None:
    row = db.execute("SELECT json FROM schedule_snapshots ORDER BY taken_on DESC LIMIT 1").fetchone()
    return json.loads(row["json"]) if row else None


def log_run(db: sqlite3.Connection, ok: bool, note: str) -> None:
    db.execute("INSERT INTO engine_runs (started_at, ok, note) VALUES (?,?,?)", (now_iso(), int(ok), note[:2000]))
    db.execute("DELETE FROM engine_runs WHERE id NOT IN (SELECT id FROM engine_runs ORDER BY id DESC LIMIT 500)")
    db.commit()


# --- WOD cache + manual warm-up -----------------------------------------------

def get_wod_cache(db: sqlite3.Connection, day: str) -> tuple[list[dict], str] | None:
    row = db.execute("SELECT json, fetched_at FROM wod_cache WHERE day = ?", (day,)).fetchone()
    return (json.loads(row["json"]), row["fetched_at"]) if row else None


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
