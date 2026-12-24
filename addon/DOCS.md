# Crossfit Concierge

Books your classes each week from your weekly classes the moment they open, and shows the class timetable and the WOD.

The app books for real: when a class that matches your weekly classes opens, it books it, or joins the waitlist when it is full. The only time it cancels a class is when you ask it to, for your away dates.

## Options

| Option | What it does |
|---|---|
| `public_url` | Address people use (the Cloudflare hostname). Used in calendar links. |
| `timezone` | Gym timezone. |

## Data

The database lives in the app's `/data`, so Home Assistant backups include it.

## Reaching it

The app listens on port 8099 inside Home Assistant. Expose it with a public hostname in the Cloudflare tunnel pointing at `http://<app-hostname>:8099` (the hostname is on the app's Info page).

## First start and members

Deciplus logins are **not** app options any more. Each member enters their own inside the app, where it is checked read-only and stored encrypted (key in `/data/secret.key`, back it up with the add-on).

1. Start the app and open its **Log** tab. The first start prints a line `FIRST SETUP: open https://…/#/invite/<code>`. Open that link (valid 1 hour) to create the admin account. Every start prints a new link and cancels the old one, so if it expired, restart the add-on.
2. In the app, Profile > Members and invites adds a friend: you get a one-time link (valid 7 days) to share by message.
3. Each member opens their link, picks a password, adds the app to their Home Screen, then connects their Deciplus account there.
4. If a member forgets their password, Profile > Members and invites > Reset password gives you a one-time link (valid 24 hours) to send them. Their classes and Deciplus login stay.
