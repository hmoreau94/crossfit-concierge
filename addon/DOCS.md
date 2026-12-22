# Crossfit Concierge

Shows what would be booked each week from your rules, the class timetable and the WOD.

**Practice mode:** the app only reads the schedule. It never books, cancels or joins a waitlist.

## Options

| Option | What it does |
|---|---|
| `deciplus_email` / `deciplus_password` | Your Deciplus login, used to read the timetable. Stored by Home Assistant with the app's options. |
| `dry_run` | Keep on. Live booking is not implemented yet, so turning it off changes nothing. |
| `public_url` | Address people use (the Cloudflare hostname). Used in calendar links. |
| `timezone` | Gym timezone. |

## Data

The database lives in the app's `/data`, so Home Assistant backups include it.

## Reaching it

The app listens on port 8099 inside Home Assistant. Expose it with a public hostname in the Cloudflare tunnel pointing at `http://<app-hostname>:8099` (the hostname is on the app's Info page).
