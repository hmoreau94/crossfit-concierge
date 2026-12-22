# Changelog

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
