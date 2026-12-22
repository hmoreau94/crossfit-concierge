import sqlite3

import pytest

from concierge import db as dbmod, store


@pytest.fixture
def db(tmp_path):
    return dbmod.connect(tmp_path / "data" / "c.db")


def test_migrations_apply_once_and_are_recorded(tmp_path):
    path = tmp_path / "c.db"
    first = dbmod.connect(path)
    names = [r[0] for r in first.execute("SELECT name FROM schema_migrations ORDER BY name")]
    assert names == sorted(f.name for f in dbmod.MIGRATIONS.glob("*.sql")) and len(names) >= 2
    assert dbmod.migrate(first) == []  # nothing pending the second time
    first.close()
    assert dbmod.migrate(dbmod.connect(path)) == []  # nor after a restart


def test_upgrade_from_first_migration_keeps_data(tmp_path):
    raw = sqlite3.connect(tmp_path / "old.db")
    raw.executescript((dbmod.MIGRATIONS / "0001_init.sql").read_text())
    raw.execute("CREATE TABLE schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    raw.execute("INSERT INTO schema_migrations VALUES ('0001_init.sql', 'x')")
    raw.execute("INSERT INTO users (name, email) VALUES ('Hugo', 'h@x')")
    raw.execute("INSERT INTO rules (user_id, weekday, time, type) VALUES (1, 1, '07:00', 'CrossFit')")
    raw.commit()
    raw.close()
    db = dbmod.connect(tmp_path / "old.db")
    assert db.execute("SELECT enabled FROM rules").fetchone()[0] == 1  # new column defaults on


def test_user_rules_and_cascade(db):
    u = store.ensure_user(db, "h@x", "Hugo")
    assert store.ensure_user(db, "h@x", "Hugo")["id"] == u["id"] and u["calendar_token"]
    rid = store.insert_rule(db, u["id"], 1, "07:00", "CrossFit", None, True)
    store.update_rule(db, rid, enabled=False, exact_name="WOD")
    assert store.enabled_rules(db, u["id"]) == []
    assert store.get_rule(db, u["id"], rid)["exact_name"] == "WOD"
    db.execute("DELETE FROM users WHERE id = ?", (u["id"],))
    assert store.list_rules(db, u["id"]) == []


def test_bookings_upsert_state_and_wod_cache(db):
    u = store.ensure_user(db, "h@x", "Hugo")
    store.upsert_booking(db, u["id"], 5, "2026-12-23T07:00:00+01:00", "WOD", "CrossFit", "booked")
    store.upsert_booking(db, u["id"], 5, "2026-12-23T07:00:00+01:00", "WOD", "CrossFit", "waitlist", 2)
    (b,) = store.list_bookings(db, u["id"])
    assert b["status"] == "waitlist" and b["wait_index"] == 2
    store.set_state(db, a="1")
    store.set_state(db, a=None)
    assert store.get_state(db, "a", "none") == "none"
    store.put_wod_cache(db, "2026-12-23", [{"x": 1}])
    assert store.get_wod_cache(db, "2026-12-23")[0] == [{"x": 1}]
    store.set_warmup(db, "2026-12-23", "5 min row")
    assert store.get_warmup(db, "2026-12-23") == "5 min row"
    store.set_warmup(db, "2026-12-23", None)
    assert store.get_warmup(db, "2026-12-23") is None
