# Plan v2 — Mobile-first app for auto-booking (new repo, self-hosted)

> Mock-up: `docs/mockup/index.html` (single self-contained HTML file, ~390px mobile design). It contains real Deciplus timetable data but no credentials.

Fresh start. The old repo keeps running untouched until the new one has proven itself.

## Decisions taken
- Users: Hugo + 3-5 friends (3 iPhones, 1 Android), admin approves each person.
- Hosting: free, runs on Hugo's Home Assistant Yellow, minimal maintenance.
- Remote access: Cloudflare Tunnel + own domain, **already set up** on the Yellow (verified via the HA MCP, see 'Verified on the Yellow').
- Delivery: installable PWA. Since 3 of 4 users are on iPhone, iOS is the reference platform: Web Push only works once installed to the home screen (iOS 16.4+), so onboarding makes the install step mandatory.
- Admin accepts being able to technically read users' Deciplus passwords (stated on screen).
- New repo; the current GitHub Actions + Telegram version stays live in parallel.

## Architecture: one container, one process
- **Home Assistant add-on** (Docker image built by CI, installed by adding a repo URL, updates in one click).
- **Backend: Python / FastAPI**. Reuses the proven engine (DeciplusClient, Session models, WOD fetcher/parser, metric conversion, conflict detection) as a library.
- **SQLite** in the add-on's /data (backed up by HA snapshots). Replaces users.yaml, artifacts/*.json, .program_sent markers: no more commits from CI.
- **Built-in scheduler** (APScheduler): books at the exact bookable_at time, fetches WODs on Sunday/Monday, no cron, no GitHub minutes.
- **Frontend**: small Svelte (or React) PWA, served by the same FastAPI. No separate deploy.
- **Remote access**: existing Cloudflare Tunnel on own domain. Friends only need a URL. Put Cloudflare Access (or the app's own login) in front of admin routes.
- **Notifications**: Web Push (works on iOS 16.4+ once installed to home screen). Telegram optional, off by default.

## Screens (3 tabs)
1. **This week**: bookings (booked / waitlist / skipped with reason), tap to cancel. A "next auto-booking" line says exactly what will happen and when.
2. **My classes**: weekly grid from the real Deciplus schedule; tap a slot to toggle. Pause with a switch + optional date.
3. **WOD**: swipe by day, Skill then RX, kg/cm. Cached, readable offline. Week selector.
Profile sheet: notifications, calendar link (.ics), Deciplus login status, sign out.

## Onboarding (no technical step for friends)
1. Admin taps "Invite", gets a link + 6-digit code.
2. Friend opens link, installs to home screen (guided screen with the iOS/Android steps).
3. In the installed app, enters the code (avoids iOS Safari/PWA cookie isolation).
4. Enters Deciplus email + password: verified instantly against the API.
5. Picks classes in the grid. Done; booking starts.

Admin setup: install add-on, open it, create admin account, paste Cloudflare tunnel token. Nothing else.

## Security
- Deciplus passwords encrypted at rest (AES-GCM), key generated on first run and stored outside the DB. Admin can technically read them: say so on screen.
- Sessions via httpOnly cookie after code login; invites single-use and expiring.
- No secrets in git; no user data in git.

## Calendar
Per-user .ics subscription URL (no Apple app password). Optional CalDAV kept as an advanced option.

## Phases
| # | Deliver | Effort |
|---|---|---|
| 0 | Skeleton: new repo, engine extracted as a library, arm64 add-on builds and starts on the Yellow (no IP risk: same home connection as today's manual bookings) | 1 d |
| 1 | New repo, engine extracted as library, SQLite schema, scheduler in dry-run (shadow) next to old system | 3 d |
| 2 | API + PWA: classes grid, this week, WOD | 4 d |
| 3 | Invite/onboarding, Web Push, .ics, HA add-on packaging, tunnel | 3 d |
| 4 | Shadow 1-2 weeks, then cut over and archive old repo | calendar time |

## Migration without breaking anything
- Import users.yaml desires and bookings.json into SQLite on first run.
- Shadow mode: new app computes what it would book and compares with the old system's result; only one system is live at a time per user (flag per user).

## Risks / open questions
- iOS push only works from an installed PWA; onboarding must insist on install.
- Yellow uptime / home internet outage = missed bookings. Mitigation: alert if the scheduler misses a heartbeat; old GitHub workflow can stay as a manual fallback.
- Deciplus API is undocumented; keep the client isolated and add a live-response contract check.
- Tunnel hostname/port to confirm on the Yellow.

## Always-latest deployment (no manual deploy)
- CI on merge to main: run checks, build multi-arch image (arm64 for the Yellow) to GHCR, bump the add-on version and tag.
- Home Assistant sees the new version in the add-on repo; **auto-update enabled** on the add-on.
- Updates restart the add-on: scheduler rebuilds pending bookings from SQLite at startup; avoid releasing during booking windows (CI can delay the tag, or the add-on defers shutdown while a booking run is active).
- Rejected: git-pull-at-boot container (not reproducible, no rollback).

## WOD data model (improved decoding of BTWB)
Sampled 14 days live (2026-12-21 to 2027-01-03, track 817657, sections=all):
- Every entry has wod_section = MAIN (62/62), so the field adds nothing; real structure is in wod_title.
- wod_links and wod_instructions were always empty in the sample; keep parsing them, expect them rarely.
- Titles are not only levels. Seen: Rx'd, Intermediate, Beginner, Masters 55+, At-Home, Skill Work, combined ("Rx'd / Intermediate / At-Home"), plus block names: "Strength I/II/III", "Workout 2 - Strength II - Option 2", "Skill I", "Stamina I", and special events ("12 Days of CrossFit Le Rouge").
- Current fetcher normalises only the known level names and duplicates combined entries once per level; unknown titles pass through as-is. The Telegram formatter then looks at skill work and RX/At-Home, so block-style days like 2026-12-28 (Strength I..III, Skill I, Stamina I) are likely under-displayed. To verify by running the formatter on that day.
- Proposed model: Day -> Block { kind: level | skill | strength | stamina | event, title, levels: [..], name, text_original, text_metric, benchmark: bool }. Combined titles stay one block with a levels list; the UI shows "Everyone" or a level picker, user keeps a default level in Profile.
- Store raw JSON per date; refetch only today and future; app reads from cache (offline OK). Gym key/track in config, not code.
- Tests: golden files from this sampled fortnight (normal day, combined titles, strength blocks, event day).

## Feature parity checklist (every item needs a test before cutover)
| Today | New app |
|---|---|
| /add, /remove, /list | Tap-to-toggle class grid from real schedule |
| /pause [until], /resume | Pause switch + "until" date picker |
| One-time "resumed" ping per pause cycle | Same, as push |
| Wake up early so first post-pause class is booked on time (window = MAX_DAYS 10) | Scheduler keeps same rule |
| Matrix skips users fully paused beyond window | Scheduler skips them |
| /notify verbose / anomaly_only | Profile setting |
| /preview (dry-run 7 days) | Live "what will be booked" |
| /cancel <id> | Cancel button on booking |
| /status | Account + Deciplus login health |
| /admin add / remove / verify | Admin screen: invite, remove, test login |
| Skip manually cancelled classes | Same rule + undo |
| Conflict detection per day | Engine reused unchanged |
| Waitlist handling | Status shown + push |
| iCloud CalDAV | .ics link; CalDAV optional |
| Weekly WOD broadcast, "next week available" | Push when next week published |
| MIN/MAX days ahead (3-10), Europe/Paris | Admin settings |

## Verified on the Yellow (read-only checks via HA MCP, 2026-12-22)
- Home Assistant OS 18.5, Core 2026.12.3, Supervisor 2026.12.4, board "yellow", healthy and supported, 0 repairs.
- 4 CPUs, ~8 GB RAM (Music Assistant is the heaviest at ~0.9 GB), disk 15 of 469 GB used, disk wear 1%: plenty of room for the add-on.
- Arch aarch64: CI must publish an arm64 image.
- Installed apps include Cloudflared (store repo 9074a9fa, v7.1.0, auto boot), Google Drive Backup (covers the add-on's /data in snapshots), Studio Code Server, Advanced SSH.
- Cloudflared runs with a **tunnel_token** (remotely managed tunnel) and an empty additional_hosts list. So public hostnames are managed in the Cloudflare Zero Trust dashboard, not in the add-on options. Exposing the new app = add a public hostname there pointing at the add-on's internal address (http://<addon-hostname>:<port>), no change on the Yellow's network.
- Public hostname for HA is homeassistant.moreau.my. The new app should get its own subdomain (**crossfit.moreau.my**, chosen by Hugo). The existing HA webhook URL is not reused.
- Auto-update for apps is off by default (the two pending updates are HACS cards); it is a per-app switch we will turn on for the new add-on.
- Not checked yet: whether the Cloudflare dashboard already has a spare public hostname, and the exact Cloudflare Access policy.

## Exposing crossfit.moreau.my (to do, Cloudflare Zero Trust dashboard)
1. Networks > Tunnels > the existing HA tunnel > Public hostname > add crossfit.moreau.my -> HTTP, http://<addon-hostname>:<port> (hostname shown on the add-on page once it exists).
2. Cloudflare Access: protect /admin/* and /api/admin/* only; friends use the app's own invite login.
3. Do not reuse the HA webhook URL; rotate it since it was pasted in a chat.
