-- Rule on/off switch, per-user calendar token, manual warm-up text, sync state.
ALTER TABLE rules ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1;
ALTER TABLE users ADD COLUMN calendar_token TEXT;
CREATE UNIQUE INDEX users_calendar_token ON users(calendar_token) WHERE calendar_token IS NOT NULL;
CREATE TABLE wod_manual (day TEXT PRIMARY KEY, warmup TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE sync_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE INDEX engine_runs_started ON engine_runs(started_at);
