-- Holiday mode becomes an away period with a first and a last day, both included.
-- paused_until (the return date) is no longer read; the column stays so the migration works on any SQLite version.
-- A pause still running becomes "away from today to the day before the return date".
ALTER TABLE users ADD COLUMN away_from TEXT;
ALTER TABLE users ADD COLUMN away_to TEXT;
UPDATE users SET away_from = date('now'), away_to = date(paused_until, '-1 day')
 WHERE paused_until IS NOT NULL AND date(paused_until, '-1 day') >= date('now');
