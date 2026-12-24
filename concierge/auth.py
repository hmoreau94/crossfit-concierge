"""Own login: scrypt password hashes, random session tokens (only their hash is stored), invites, rate limit."""
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

COOKIE = "cc_session"
SESSION_DAYS = 30
INVITE_DAYS = 7
RESET_HOURS = 24
MIN_PASSWORD = 10
_DUMMY = None


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    """Constant work whether or not the account exists, so timing does not reveal who has one."""
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = hash_password("dummy-password")
    try:
        _, salt, expected = (stored or _DUMMY).split("$")
        h = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(h.hex(), expected) and stored is not None
    except ValueError:
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = _now()
    db.execute("INSERT INTO sessions VALUES (?,?,?,?)",
               (_hash(token), user_id, now.isoformat(), (now + timedelta(days=SESSION_DAYS)).isoformat()))
    db.execute("DELETE FROM sessions WHERE expires_at < ?", (now.isoformat(),))
    db.commit()
    return token


def user_for_token(db, token: str):
    row = db.execute("SELECT u.*, s.expires_at AS _exp FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
                     (_hash(token),)).fetchone()
    if row is None or row["_exp"] < _now().isoformat():
        return None
    return row


def end_session(db, token: str) -> None:
    db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(token),))
    db.commit()


def end_all_sessions(db, user_id: int) -> None:
    db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    db.commit()


# --- invites ------------------------------------------------------------------

BOOTSTRAP_HOURS = 1


def create_invite(db, email: str | None, name: str | None, is_admin: bool = False, user_id: int | None = None,
                  days: int = INVITE_DAYS, hours: int = 0) -> str:
    code = secrets.token_urlsafe(18)
    now = _now()
    db.execute("INSERT INTO invites (code, user_id, expires_at, used, email, name, is_admin, created_at) VALUES (?,?,?,0,?,?,?,?)",
               (code, user_id, (now + timedelta(days=days, hours=hours)).isoformat(), email, name, int(is_admin), now.isoformat()))
    db.commit()
    return code


def create_reset(db, user) -> str:
    """A one-time link to choose a new password: an invite tied to an account that already has one. It replaces any earlier link."""
    db.execute("DELETE FROM invites WHERE user_id = ? AND used = 0", (user["id"],))
    return create_invite(db, user["email"], user["name"], user_id=user["id"], days=0, hours=RESET_HOURS)


def set_password(db, user_id: int, password_hash: str) -> None:
    """Every device is signed out, and a reset link still waiting stops working."""
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
    db.execute("DELETE FROM invites WHERE user_id = ? AND used = 0", (user_id,))
    end_all_sessions(db, user_id)


def get_invite(db, code: str):
    row = db.execute("SELECT * FROM invites WHERE code = ? AND used = 0", (code,)).fetchone()
    return row if row and row["expires_at"] >= _now().isoformat() else None


def pending_invites(db) -> list:
    return db.execute("SELECT * FROM invites WHERE used = 0 AND email IS NOT NULL AND user_id IS NULL AND expires_at >= ? ORDER BY created_at",
                      (_now().isoformat(),)).fetchall()


def bootstrap_invite(db) -> str | None:
    """First start (nobody has a password yet): a one-time admin invite whose link goes to the add-on log only."""
    if db.execute("SELECT 1 FROM users WHERE password_hash IS NOT NULL").fetchone():
        return None
    # Every start revokes the earlier unused link and prints a new one: a link that leaked from an old log line is dead,
    # and the window to take over an account nobody has claimed yet is one hour.
    db.execute("DELETE FROM invites WHERE used = 0 AND email IS NULL AND is_admin = 1")
    db.commit()
    legacy = db.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()  # adopt the single-owner account and its rules
    return create_invite(db, None, None, True, legacy["id"] if legacy else None, days=0, hours=BOOTSTRAP_HOURS)


# --- login rate limit (in memory: a restart resets it, which is fine for this) ---------------

_FAILS: dict[str, deque] = defaultdict(deque)
MAX_FAILS, WINDOW = 8, 15 * 60


def too_many_failures(key: str, limit: int = MAX_FAILS) -> bool:
    q = _FAILS[key]
    while q and q[0] < time.monotonic() - WINDOW:
        q.popleft()
    return len(q) >= limit


def note_failure(key: str) -> None:
    _FAILS[key].append(time.monotonic())


def clear_failures(key: str) -> None:
    _FAILS.pop(key, None)
