"""SQLite storage (lives in the add-on's /data, backed up by HA snapshots).

Schema changes are plain SQL files in concierge/migrations, applied in name order at startup
and recorded in schema_migrations, so an upgrade only runs the files it has not seen.
"""
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"


def migrate(db: sqlite3.Connection) -> list[str]:
    """Apply pending migrations; return the names applied this time."""
    db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    done = {r[0] for r in db.execute("SELECT name FROM schema_migrations")}
    applied = []
    for f in sorted(MIGRATIONS.glob("*.sql")):
        if f.name in done:
            continue
        # One transaction per file: the statements and the "applied" record land together or not at all, so a
        # migration that fails halfway can be fixed and re-run instead of leaving a half-changed schema.
        stamp = datetime.now(timezone.utc).isoformat()
        try:
            db.executescript(f"BEGIN;\n{f.read_text()}\n;INSERT INTO schema_migrations VALUES ('{f.name}', '{stamp}');\nCOMMIT;")
        except Exception:
            if db.in_transaction:
                db.rollback()
            raise
        applied.append(f.name)
    return applied


def _open(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA journal_mode = WAL")
    return db


class Database:
    """One SQLite connection per thread.

    The web server answers requests on a thread pool and the scheduler has its own thread. Sharing one
    connection between them mixed up rows between concurrent requests (wrong or empty answers, crashes),
    so every thread gets its own connection to the same file.
    """

    def __init__(self, path: str | Path):
        self._path = path
        self._local = threading.local()

    @property
    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = self._local.conn = _open(self._path)
        return conn

    def __getattr__(self, name):  # execute, executescript, commit, rollback, ...
        return getattr(self._conn, name)

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None


def connect(path: str | Path) -> Database:
    """Open the database (creating its folder) and bring the schema up to date."""
    if str(path) == ":memory:":
        raise ValueError("use a file: each thread has its own connection")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = Database(path)
    migrate(db)
    return db
