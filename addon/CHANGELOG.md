# Changelog

## 0.6.11

- New: your private calendar link can now also list the past classes you had booked, for your own training log. Replace `.ics` with `/history.json` at the end of the link. Keep it private, like the calendar link.

## 0.6.10

- Better: when your next class is not today, the Today screen shows its day and date, like Schedule.

## 0.6.9

- Better: Connect Deciplus now tells you to use the login of the gym's Deciplus site, with a link to test it first. The Deciplus phone app can have a different password.

## 0.6.8

- Better: when Deciplus refuses a login, the add-on log now says why. Passwords are never written there.

## 0.6.7

- New: how to add the app to your Home Screen, shown when you join and in Profile.
- New: forgot your password? The person who invited you can send you a link to choose a new one. Your classes and Deciplus login stay.
- Better: invites come with a short message, and the join page says what the app does.
- Fix: opening an invite you've already used now lets you sign in.

## 0.6.6

- New: WOD can show the whole week in one list. Tap Whole week at the top.
- New: Share week sends the week's workouts to your friends as one message, for the level and units you chose.

## 0.6.5

- New: if you have two weekly classes on the same day, both are now booked. If their times overlap, only one is: the one you already have, or the earlier one.
- Fix: the app no longer books a weekly class that overlaps one you're already in.
- Fix: once the day is over, all your weekly classes of that day show as done, not only the first.

## 0.6.4

- New: classes you book yourself in Deciplus now show up in Today and Schedule. Your weekly classes are still booked as usual, even on the same day.
- Better: buttons respond as you press them, and each tab opens at the top. Tap the current tab to scroll back up.
- Better: adding or changing a weekly class shows that it's being saved, and a double tap no longer sends it twice.
- Fix: messages are no longer hidden behind an open panel.
- Fix: if the app stayed open overnight, it now shows today instead of yesterday.
- Fix: the workouts are saved on your phone right after you sign in, so you can read them without a connection.

## 0.6.3

- Better: when you're away, the app says it once per screen, on one short line with an Edit button.
- Better: on iPhone, the tab bar sits closer to the bottom of the screen.
- Better: tidier spacing on every screen, and fewer labels cut over two lines.
- Fix: workouts with reps per side ("5 L/5 R") now read correctly.
- Fix: the Schedule help opens at its start, and the setup screens are no longer cut off on small phones.
- Fix: without a connection, Schedule no longer says "Updated just now" about older data.

## 0.6.2

- Fix: the app now opens without a connection, on the schedule and workouts saved on your phone. It tells you when you're offline, and changes wait until you're back.
- Fix: no more blank screen the first time you open the app after an update. It can happen one last time with this one: close the app and open it again.
- Fix: "Update available" now shows up when there is a new version.
- Fix: when your session ends, your schedule is removed from the phone, as it is when you sign out.

## 0.6.1

- Better: on the WOD tab, days when the gym is closed now show the workout the gym posted, under a "Gym closed" note. You can see the whole week, even if you can't train that day.

## 0.6.0

- New: the app now has three tabs: Today, Schedule and WOD. Today shows your next class on one line, then today's workout, with your level and kg/lb right there.
- New: Schedule has two views. "Upcoming" shows what is booked or will be booked for the coming days, and your away dates. "Every week" is where you add, change or remove your weekly classes.
- Better: on the WOD tab, days when the gym is closed are marked, and today is highlighted.
- Better: your level (Rx, Scaled…) is now chosen on Today or in your profile, with a short explanation of each level.
- Better: your profile is grouped into Status, Workouts, Booking, Account and Admin. Away dates and "Add to calendar" are in there too.
- Better: classes you repeat each week are now called "weekly classes" everywhere, and the screens stay readable with large text sizes.
- Fix: signing out now clears the workouts and bookings saved on the phone, so the next person to sign in on it never sees yours.

## 0.5.0

- New: practice mode is gone. The app now always books your classes for real, and joins the waitlist when a class is full, as soon as booking opens. If you had Practice mode on, booking starts for real with this update.
- Better: the "Practice mode" switch is removed from the add-on Configuration tab, and the Practice mode banners are gone from the app.
- Better: when you pick away dates and choose to cancel the classes already booked in them, they are now really cancelled, with no practice-mode message.

## 0.4.3

- Better: the WOD and Today screens now open instantly when you switch tabs. The week's workouts are kept and refreshed quietly in the background, and pulling down to refresh retries a week that failed to load.
- Better: when the gym has not published a day's workout yet, the app now checks again at most every few minutes instead of on every visit, so those screens load faster.

## 0.4.2

- Fix: classes that start tomorrow or today are now booked too. Before, the app only booked classes at least 3 days ahead, so tomorrow's class showed "Will book" but was never booked.
- New: "Away dates" replace "Back on": pick a first and last day, both included, and no class is booked on either. If classes are already booked in that period, the app offers to cancel them, and booking resumes right away if you end your away period early. Classes you cancelled yourself stay cancelled.

## 0.4.1

- Better: the add-on Log tab now shows what the app does when booking opens: each class it books, puts on the waitlist, or cannot book (with the reason), and whether the app is in practice mode or live.

## 0.4.0

- New: the app can now really book your classes and join the waitlist when a class is full, at the minute booking opens. It stays in practice mode (nothing is booked) until you turn off Practice mode in the add-on Configuration tab.
- New: a class the gym refuses (for example your membership does not cover it) shows as "Not booked" with the reason, and the app tries again later.
- Better: if the booking system is slow or asks the app to slow down, the app checks what is really booked before trying again, so you are never booked twice.

## 0.3.7

- Fix: a class that already took place today now shows as done instead of "Gym closed".
- Better: if you cancel a booked class yourself, the app now leaves it alone and will not try to book it again.

## 0.3.6

- Fix: Holiday mode (and the class editor in My classes) no longer freezes. Before, the sheet opened but the switch did nothing and it could not be closed until you restarted the app.

## 0.3.5

- Better: the setup link for the first admin account now works for one hour only, and a fresh one is printed in the Log tab each time the add-on starts. If it has expired, restart the add-on.
- Better: the app now runs with fewer privileges inside its container, for extra safety.

## 0.3.4

- Better: opening the app or pulling to refresh several times in a row no longer asks the booking system for your schedule each time, so it stays fast and is less likely to get blocked.
- Better: if the booking system asks the app to slow down, it now waits a few minutes before trying again instead of retrying straight away.

## 0.3.3

- Fix: on a phone shared by two people, one account could briefly see the other's profile or data when offline. Account data is no longer saved for offline use, and signing in or out clears the old copy.
- Fix: if you already have a class booked later in the day, the app no longer suggests booking an earlier one on top of it.
- Fix: a problem with one member's account no longer stops everyone else's schedule from updating.
- Fix: an update that is interrupted halfway can no longer leave the app unable to start.

## 0.3.2

- Fix: the class options on My classes were too big since 0.3.1; they are back to their compact size.

## 0.3.1

- New: choose Metric or Imperial in your profile (tap your initial), with a short explanation. It replaces the kg/lb switch on the workout screens.
- Better: distances and heights are converted too. 50 ft shows as 15 m and 24 in as 60 cm. Weights are no longer shown twice.
- Better: the workout screen copes with more of what the gym posts: option A/B and numbered variants, rest lines, time caps, bracketed complexes, "max reps" lines, and level names written in different ways.
- Fix: a skill block that is really a strength set (like Back Squat 5-5-5-5-5) is labelled Strength.
- Fix: weekend workouts were hidden as "Gym closed" when the schedule only had Open Gym; a published workout is now always shown.
- Fix: the header fades under the iOS status bar and the tab bar (#16).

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
