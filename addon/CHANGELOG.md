# Changelog

## 0.3.0

- New: Today is the home screen. It shows your next class with a countdown, then today's workout for your level, then what's coming up.
- New: first-run setup for new members: connect Deciplus, pick your level and kg or lb, then add your first classes.
- New: a ? button in the header explains the current screen, and Today has a one-time tip.
- New: loading placeholders and clearer empty screens (no rules, no workout yet, gym closed).
- Better: the workout is easier to read, with a denser layout on every screen, kind icons and level and unit chips.
- Better: the class picker has even spacing, and the week strip fits the screen.
- Better: accessibility (focus in sheets, screen reader labels, contrast) and an "Update available" banner when a new version is ready.
- Fix: the Today list shows the date, with the time under the class name.

## 0.2.3

- New: pull down from the top of any screen to refresh.

## 0.2.2

- Fix: This week sometimes showed "Nothing planned" (or an error) when the app loaded several screens at once. Each request now has its own database connection.

## 0.2.1

- Fix: the class picker no longer hides Saturday (and Sunday) classes when one week in the schedule is closed that day.

## 0.2.0

- Multi-user with invites: the app has its own sign-in; admins invite friends from Profile.
- Each member connects their own Deciplus login in the app (checked read-only, stored encrypted).
- The `deciplus_email` / `deciplus_password` options are gone. After updating, the add-on log prints a one-time admin setup link on first start; your existing rules are kept and attach to the admin account.

## 0.1.0
- First version: practice mode, weekly rules, timetable, WOD, calendar link.
