-- Initial schema: users, rules, bookings log, schedule snapshots, WOD cache, engine runs, invites.
CREATE TABLE users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  deciplus_secret BLOB,            -- AES-GCM encrypted password (not used yet: credentials come from the local .env)
  is_admin INTEGER NOT NULL DEFAULT 0, notify TEXT NOT NULL DEFAULT 'anomaly_only',
  default_level TEXT NOT NULL DEFAULT 'Rx', units TEXT NOT NULL DEFAULT 'kg',
  paused_until TEXT,               -- return date: no booking for classes before this day
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE rules (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  weekday INTEGER NOT NULL, time TEXT NOT NULL, type TEXT NOT NULL, exact_name TEXT,
  UNIQUE(user_id, weekday, time, type));
CREATE TABLE bookings (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  session_id INTEGER NOT NULL, starts_at TEXT NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL,
  status TEXT NOT NULL, wait_index INTEGER, reason TEXT, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(user_id, session_id));
CREATE TABLE schedule_snapshots (taken_on TEXT NOT NULL, json TEXT NOT NULL);
CREATE TABLE wod_cache (day TEXT PRIMARY KEY, json TEXT NOT NULL, fetched_at TEXT NOT NULL);
CREATE TABLE engine_runs (id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, ok INTEGER NOT NULL, note TEXT);
CREATE TABLE invites (code TEXT PRIMARY KEY, user_id INTEGER, expires_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0);
