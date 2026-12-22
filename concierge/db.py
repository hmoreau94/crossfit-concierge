"""SQLite storage (lives in the add-on's /data, backed up by HA snapshots).

Schema changes are plain SQL files in concierge/migrations, applied in name order at startup
and recorded in schema_migrations, so an upgrade only runs the files it has not seen.
"""
import sqlite3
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
        db.executescript(f.read_text())
        db.execute("INSERT INTO schema_migrations VALUES (?, ?)", (f.name, datetime.now(timezone.utc).isoformat()))
        db.commit()
        applied.append(f.name)
    return applied


def connect(path: str | Path) -> sqlite3.Connection:
    """Open the database (creating its folder) and bring the schema up to date."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA journal_mode = WAL")
    migrate(db)
    return db
