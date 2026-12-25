# crossfit-concierge

Self-hosted app for a small group of friends at one CrossFit gym: weekly auto-booking on Deciplus, and the WOD (BTWB track 817657) on a phone. Runs as a Home Assistant add-on on a Yellow, behind a Cloudflare tunnel, as an installable PWA.

**Status: live booking.** When a class that matches a member's rules opens, the engine books it (or joins the waitlist when it is full) on that member's Deciplus account. It only cancels classes for a member's away dates, when the member asks. QA mode and the tests wire in no booker, so they can never book.

Plan and decisions: [`docs/plan-mobile-app-v2.md`](docs/plan-mobile-app-v2.md). Mobile mock-up: [`docs/mockup/index.html`](docs/mockup/index.html).

## Run it locally

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest                                   # fixtures only, no network, no credentials
cp .env.example .env                     # optional local settings (git-ignored)
uvicorn concierge.main:app_factory --factory --port 8099
```

To click through the whole app on fake data with seeded logins and a fixed clock, run `python -m concierge.qa` (see [`docs/QA.md`](docs/QA.md)).

Open http://localhost:8099/docs for the API. Data lives in `./data/concierge.db` (override with `CONCIERGE_DATA`). Without credentials the API still runs: `/api/health` reports the `login` state.

## API

| Endpoint | What it does |
|---|---|
| `GET/POST /api/rules`, `PATCH/DELETE /api/rules/{id}` | Weekly rules: class type + weekday + time, optional exact class name, enabled flag |
| `GET/PUT /api/pause`, `GET /api/pause/preview` | Away dates: first and last day, both included (`{from, to, cancel_bookings}`; `from`/`to` null removes them). Preview lists the classes already booked inside. Cancelling them on Deciplus only happens when `cancel_bookings` is set |
| `GET /api/week` | Next days, per rule: booked, would_book, waitlist, would_waitlist, skipped, closed, paused. Includes `stale` and `last_sync` |
| `GET /api/wod`, `GET /api/wod/{day}` | Main track only, by day and level, kg conversion, cached. `warmup` is null unless an admin wrote one (`PUT /api/wod/{day}/warmup`) |
| `GET /calendar/{token}.ics` | Per-user calendar feed; the random token is the credential. `GET /api/calendar`, `POST /api/calendar/rotate` |
| `GET /calendar/{token}/history.json` | Past booked classes (`id`, `starts_at`, `type`, `name`), same token |
| `GET /api/health` | Engine state: `ok`, `retrying`, `login`, `failed`, same wording as the mock-up |

Errors always look like `{"error": {"code", "title", "message", "field", "state"}}`.

## Architecture

One process, one SQLite file.

- `concierge/deciplus.py`: the only code that talks to Deciplus (login, get sessions, book, join the waitlist; raises `DeciplusAuthError`, `DeciplusRateLimited`, `DeciplusBookingRefused`, `DeciplusSessionFull`, `DeciplusError`). `deciplus_source.py` keeps one login per member for reads and bookings.
- `concierge/sync.py`: schedule sync (a read) into a snapshot table; records the engine state and failure count.
- `concierge/week.py` and `concierge/rules.py`: pure functions that turn rules + sessions into decisions (every weekly class, except ones that overlap in time, closed days skipped, away dates respected (first and last day included)). Shared by the API, the calendar and the engine.
- `concierge/engine.py` and `concierge/scheduler_jobs.py`: the booking tick and APScheduler jobs (a sync + booking pass every 10 min plus a one-shot at each future `bookable_at`, so a class is booked within seconds of opening). The jobs are rebuilt from SQLite at startup. Booking rules of the engine: one tick per member at a time; a booking request is never repeated blindly (after a timeout the schedule is re-read first, the booking may have gone through); a refusal that cannot change (no valid pass, quota) is recorded as "Not booked" and not asked again; unclear failures are retried on the next ticks, then given up; classes cancelled by hand are never booked again.
- `concierge/away.py`, `concierge/routes_away.py`, `concierge/deciplus_cancel.py`: the away period (first and last day included), its preview/save API, and the one Deciplus cancel call (only used for away dates).
- `concierge/wod.py`, `concierge/wod_service.py`: BTWB parser and the cached, per-level view.
- `concierge/db.py` and `concierge/migrations/*.sql`: plain SQL migrations applied at startup and recorded in `schema_migrations`.
- `concierge/routes_*.py`: thin FastAPI routers. `services.py` holds the wiring so tests can inject a fake clock and fake fetchers.

Multi-user, invite only. Sign-in is the app's own (email + scrypt-hashed password, 30-day cookie session stored hashed). The first start prints a one-time admin invite link in the log; admins invite others from Profile, and send a one-time link (24 h) to a member who forgot their password. Each member connects their own Deciplus login in the app: checked read-only, stored Fernet-encrypted (key in `data/secret.key` or `CONCIERGE_SECRET_KEY`). Rules, away dates, calendar feed and schedule snapshots are per user; the sync and engine loop run per user and one user's failure never affects another.

Members' Deciplus passwords live only encrypted in the database. They are never committed, logged or returned by the API.

## Frontend (PWA)

Svelte 5 + Vite + TypeScript in `frontend/`, built into `web/` (git-ignored), which FastAPI serves at `/`. The look comes from `docs/mockup/index.html`.

```bash
cd frontend && npm install
npm run dev      # http://localhost:5173, proxies /api to the backend on :8099
npm run check    # svelte-check (types)
npm run build    # writes ../web
npm run icons    # regenerate placeholder app icons
```

Three tabs: Today (next class, then today's workout), Schedule (two views: Upcoming, with booked, planned and not-booked classes and the away dates button; Every week, the weekly classes and a picker to add one), WOD (the week by day; closed days are marked but still show the workout when the gym posted one). Level and kg/lb can be changed on Today, WOD and in Profile; the calendar link, away dates and account settings are in Profile. Installable (manifest + service worker); the app opens offline on the last saved answers (the signed-in member is remembered on the phone until the session ends), says so, and disables edits. Account-specific answers (`/api/session`, `/api/admin/*`, `/api/me*`) are never cached, because one phone can hold several accounts. Not built yet: push notifications, a cancel button for single classes (cancelling only exists for away dates).
