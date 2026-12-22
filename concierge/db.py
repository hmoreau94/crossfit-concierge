"""SQLite storage (lives in the add-on's /data, backed up by HA snapshots)."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  deciplus_secret BLOB,            -- AES-GCM encrypted password
  is_admin INTEGER NOT NULL DEFAULT 0, notify TEXT NOT NULL DEFAULT 'anomaly_only',
  default_level TEXT NOT NULL DEFAULT 'Rx', units TEXT NOT NULL DEFAULT 'kg',
  paused_until TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS rules (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  weekday INTEGER NOT NULL, time TEXT NOT NULL, type TEXT NOT NULL, exact_name TEXT,
  UNIQUE(user_id, weekday, time, type));
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  session_id INTEGER NOT NULL, starts_at TEXT NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL,
  status TEXT NOT NULL, wait_index INTEGER, reason TEXT, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(user_id, session_id));
CREATE TABLE IF NOT EXISTS schedule_snapshots (    -- daily copy of the Deciplus schedule, to learn the usual timetable
  taken_on TEXT NOT NULL, json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wod_cache (day TEXT PRIMARY KEY, json TEXT NOT NULL, fetched_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS engine_runs (          -- feeds the 'auto-booking is working' status
  id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, ok INTEGER NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS invites (code TEXT PRIMARY KEY, user_id INTEGER, expires_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0);
"""


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db
