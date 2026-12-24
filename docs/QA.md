# QA mode

Run the whole app on fake data so a person or an agent can click through it at any time. No network, no real
Deciplus or BTWB, no production data.

```
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
cd frontend && npm ci && npm run build && cd ..      # QA serves the built PWA from web/
python -m concierge.qa                                # http://127.0.0.1:8100
```

Options: `--port`, `--host`, `--data <dir>`, `--now <ISO time with offset>`. Every start wipes and reseeds the data
directory (default `$TMPDIR/crossfit-concierge-qa`). It refuses any directory that has files but no
`.concierge-qa-data` marker, so it cannot be pointed at real data.

## What the tester sees

| Thing | Value |
|---|---|
| Schedule | `tests/fixtures/sessions.json` (recorded Deciplus, 22 Dec 2026 to 31 Jan 2027) |
| WOD | `tests/fixtures/btwb_main_week.json` (21-27 Dec 2026 only; other days show "not published") |
| Clock | fixed at Tue 2026-12-22 09:00 Europe/Paris (`--now` to change it) |
| Scheduler | off. `GET /api/week` re-reads the fixture, nothing runs in the background |
| Booking | none: QA has no booker wired in, so nothing is booked, and cancelling away-date classes is a fake that changes nothing |
| Warm-up | empty until an admin writes one |

## Logins (throwaway, only exist in the QA data dir)

| Account | Password | State |
|---|---|---|
| `qa-admin@example.test` | `qa-password-123` | Admin, fake Deciplus connected, rules Mon 18:00, Wed 12:15, Fri 18:00 (CrossFit) |
| `qa-member@example.test` | `qa-password-123` | Member, no Deciplus connected: use it to test onboarding and the "login" state |
| invite for `qa-invited@example.test` | open from Profile (admin) | Pending invite: use it to test the accept flow |

Any Deciplus email and password "works" when connecting (verification is faked).

## Agent checklist

Drive it with the browser tool at an iPhone viewport (390x844), screenshots to `.n8n-werk/qa/`.

1. Sign in as admin: Schedule > Upcoming shows decisions per weekly class; set away dates (first day today, last day required; with a booked class inside, the popup offers to keep or cancel it) and remove them; Profile > Add to calendar.
2. Schedule > Every week: tap a weekly class to edit or remove it; Add a weekly class opens the picker, tap a slot to add one; try an invalid time.
3. WOD: levels, kg/lb, a day with no WOD (after 27 Dec), a closed day (24-25 Dec).
4. Profile: add a warm-up (admin), invite someone, reset a member's password (open the link in another browser), change password, Add to your Home Screen (hidden once installed).
5. Sign out, sign in as member: onboarding, then connect Deciplus.
6. Offline: turn the network off after loading, check the banner and that edits are disabled.
7. Safe areas, dark mode, focus in sheets, text sizes.

Report what is broken, with screenshots, and do not change code unless asked.

## Automated smoke tests

`frontend/e2e/` holds Playwright specs that start this QA mode themselves (port 8100, so stop a manual one first) and
drive it at iPhone size with real taps: sign in, every tab (Today, Schedule, WOD), every sheet, pull to refresh, the member onboarding screen and sign out. Shared helpers are in `helpers.ts`. Run them with
`cd frontend && npm run build && npm run e2e` (once: `npx playwright install chromium`; set `E2E_PYTHON` to the venv
python if `python` is not it). CI runs them as the `e2e` job. Traces of a failed run are in `frontend/test-results/`.
