-- Multi-user: own login, per-user Deciplus credentials, per-user schedule snapshots and sync state, invites.
ALTER TABLE users ADD COLUMN password_hash TEXT;
ALTER TABLE users ADD COLUMN deciplus_email TEXT;
CREATE TABLE sessions (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE user_snapshots (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, taken_on TEXT NOT NULL, json TEXT NOT NULL,
  PRIMARY KEY (user_id, taken_on));
-- the single-owner data belongs to the first user (if any)
INSERT INTO user_snapshots SELECT u.id, s.taken_on, s.json FROM schedule_snapshots s, (SELECT id FROM users ORDER BY id LIMIT 1) u;
DROP TABLE schedule_snapshots;
UPDATE sync_state SET key = 'u' || (SELECT id FROM users ORDER BY id LIMIT 1) || ':' || key
 WHERE EXISTS (SELECT 1 FROM users) AND key IN ('engine_state','engine_note','consecutive_failures','last_sync_ok','last_attempt');
ALTER TABLE invites ADD COLUMN email TEXT;
ALTER TABLE invites ADD COLUMN name TEXT;
ALTER TABLE invites ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0;
ALTER TABLE invites ADD COLUMN created_at TEXT;
