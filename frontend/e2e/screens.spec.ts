import { expect, test, type Page } from "@playwright/test";
import { ADMIN, nav, signIn, tab } from "./helpers";

/** The pull-down gesture on the main area. */
const pull = (page: Page) =>
  page.locator("main").evaluate(async (el) => {
    const touch = (type: string, y: number) =>
      el.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: type === "touchend" ? [] : [new Touch({ identifier: 1, target: el, clientX: 150, clientY: y })] }));
    touch("touchstart", 100);
    touch("touchmove", 400);
    touch("touchend", 400);
  });

// One pass over every screen of the admin account in QA mode (fixed clock: Tue 22 Dec 2026, 09:00).
// Text comes from tests/fixtures; if the fixture or the wording changes, update it here.

test.beforeEach(async ({ page }) => {
  // The app asks the WOD for the browser's date: pin it to the QA server's clock or the test only passes on 22 Dec 2026.
  await page.clock.setFixedTime(new Date("2026-12-22T09:00:00+01:00"));
  await signIn(page);
});

const on = /(^|\s)on(\s|$)/;

test("tab bar switches screens and marks the current one", async ({ page }) => {
  for (const [name, heading] of [["Today", "Today"], ["Schedule", "Schedule"], ["WOD", "WOD"]]) {
    await tab(page, name);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await expect(nav(page).getByRole("button", { name })).toHaveAttribute("aria-current", "page");
    await expect(nav(page).locator("[aria-current]")).toHaveCount(1);
  }
});

test("Today: next class, level filter and the way to tomorrow's workout", async ({ page }) => {
  await tab(page, "Today");
  await expect(page.locator(".nextbar")).toContainText(/07:00.*Booked/); // held in Deciplus, not one of the weekly classes
  await expect(page.getByText("Shoulder Press")).toBeVisible();
  const beginner = page.getByRole("button", { name: "Beginner" });
  await beginner.tap();
  await expect(beginner).toHaveAttribute("aria-pressed", "true");
  await expect(beginner).toHaveClass(on);
  await page.getByRole("button", { name: "Rx", exact: true }).tap(); // back to the default level
  await page.getByRole("button", { name: "Tomorrow and the week" }).tap();
  await expect(page.getByRole("heading", { level: 1, name: "WOD" })).toBeVisible();
  await expect(page.getByRole("button", { name: /^Wed 23/ })).toHaveAttribute("aria-pressed", "true");
});

test("Schedule: Upcoming shows the days ahead, away dates sit here", async ({ page }) => {
  await tab(page, "Schedule");
  await expect(page.getByRole("tab", { name: "Upcoming" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText("Auto-booking is on")).toBeVisible();
  await expect(page.getByText(/^\d\d:\d\d\s·\s/).first()).toBeVisible();
  await expect(page.locator(".row.up", { hasText: "Gym closed" }).first()).toContainText(/\d\d:\d\d\s·\s/); // a closed day says so and keeps the class time
  await expect(page.getByRole("button", { name: /Set away dates|Edit away dates/ })).toBeVisible();
  await page.getByRole("tab", { name: "Every week" }).tap();
  await expect(page.getByText("Your weekly classes (3)")).toBeVisible();
  await page.getByRole("tab", { name: "Every week" }).press("ArrowLeft"); // arrow keys move between the two views
  await expect(page.getByRole("tab", { name: "Upcoming" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Upcoming" })).toBeFocused(); // focus follows the arrow
  await expect(page.getByRole("tabpanel")).toBeVisible();
});

test("Every week: add a weekly class from the picker, then remove it", async ({ page }) => {
  await tab(page, "Schedule");
  await page.getByRole("tab", { name: "Every week" }).tap();
  await expect(page.getByText("Your weekly classes (3)")).toBeVisible();
  await page.getByRole("button", { name: "Add a weekly class" }).tap();
  await expect(page.getByRole("heading", { name: "Add a weekly class" })).toBeFocused();

  // All types start selected; a tap switches one off, a second tap back on, and the chip's look follows its state.
  const hyrox = page.getByRole("button", { name: "Hyrox", exact: true });
  await expect(hyrox).toHaveAttribute("aria-pressed", "true");
  await hyrox.tap();
  await expect(hyrox).toHaveAttribute("aria-pressed", "false");
  await expect(hyrox).not.toHaveClass(on);
  await hyrox.tap();
  await expect(hyrox).toHaveAttribute("aria-pressed", "true");
  await expect(hyrox).toHaveClass(on);

  const tuesday = page.getByRole("button", { name: /^Tuesday, 0 weekly classes/ });
  await tuesday.tap();
  await expect(tuesday).toHaveAttribute("aria-pressed", "true");
  await expect(tuesday).toHaveClass(on);

  const slot = page.locator("main .opt").first();
  await expect(slot).toHaveAttribute("aria-pressed", "false");
  await slot.tap();
  await page.getByRole("button", { name: "Add to my weekly classes" }).tap();
  await expect(slot).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("button", { name: /^Tuesday, 1 weekly class$/ })).toBeVisible(); // the day strip counts it
  await slot.tap();
  await page.getByRole("button", { name: "Remove weekly class" }).tap();
  await expect(slot).toHaveAttribute("aria-pressed", "false");
  await page.keyboard.press("Escape"); // leaves the picker, focus goes back to the button that opened it
  await expect(page.getByText("Your weekly classes (3)")).toBeVisible();
  await expect(page.getByRole("button", { name: "Add a weekly class" })).toBeFocused();
});

test("WOD: days, week arrows and level", async ({ page }) => {
  await tab(page, "WOD");
  const wed = page.getByRole("button", { name: "WED 23" });
  await wed.tap();
  await expect(wed).toHaveAttribute("aria-pressed", "true");
  await expect(wed).toHaveClass(on);
  await expect(page.getByRole("button", { name: "TUE 22" })).toHaveAttribute("aria-pressed", "false");

  await page.getByRole("button", { name: "Next week" }).tap();
  await expect(page.getByText("Week of 28")).toBeVisible(); // the fixture has no WOD past 27 Dec: the screen must say so, not break
  await expect(page.getByText(/not published/i).first()).toBeVisible();
  await page.getByRole("button", { name: "Previous week" }).tap();
  await expect(page.getByText("Week of 21")).toBeVisible();

  const masters = page.getByRole("button", { name: "Masters 55+" });
  await masters.tap();
  await expect(masters).toHaveClass(on);
  await expect(page.getByRole("group", { name: "Level" })).toHaveClass(/scrolled/); // faded on the left too
  await page.getByRole("button", { name: "Rx", exact: true }).tap();
});

test("WOD: reps per side stay together as one quantity", async ({ page }) => {
  await tab(page, "WOD");
  await page.getByRole("button", { name: "THU 24" }).tap();
  const row = page.locator(".mv", { hasText: "Single Arm Dumbbell Hang Clean & Jerks" }).first();
  await expect(row.locator("b")).toHaveText("5 L/5 R");
});

test("WOD: a closed day says so, and still shows the workout the gym posted", async ({ page }) => {
  await tab(page, "WOD");
  await page.getByRole("button", { name: /Fri 25, gym closed/i }).tap();
  await expect(page.getByText("Gym closed", { exact: true })).toBeVisible();
  await expect(page.locator("section.board").first()).toBeVisible(); // the posted programme is shown, not hidden behind a toggle
  await expect(page.getByText("Not published")).toHaveCount(0);
});

test("left open overnight, Today and WOD follow the date", async ({ page }) => {
  const reopen = () => page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await page.clock.setFixedTime(new Date("2026-12-23T07:30:00+01:00"));
  await reopen();
  await expect(page.locator("header")).toContainText("Wednesday 23 December");
  await expect(page.getByText("Shuttle Runs")).toBeVisible(); // Wednesday's workout
  await tab(page, "WOD");
  await expect(page.getByRole("heading", { level: 2, name: /Today · Wed 23/ })).toBeVisible();
  await page.clock.setFixedTime(new Date("2026-12-24T07:30:00+01:00"));
  await reopen();
  await expect(page.getByRole("heading", { level: 2, name: /Today · Thu 24/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /Thu 24/i })).toHaveClass(on);
});

test("each tab opens at its top, tapping the current one goes back up, and a press shows", async ({ page }) => {
  const main = page.locator("main");
  const top = () => main.evaluate((el) => el.scrollTop);
  const down = () => main.evaluate((el) => (el.scrollTop = 1e4, el.scrollTop));
  await page.setViewportSize({ width: 375, height: 500 });
  await tab(page, "WOD");
  await expect(page.locator(".board").first()).toBeVisible();
  expect(await down()).toBeGreaterThan(0);
  await tab(page, "Schedule");
  expect(await top()).toBe(0);
  expect(await down()).toBeGreaterThan(0);
  await tab(page, "Schedule");
  await expect.poll(top).toBe(0);

  const help = page.getByRole("button", { name: "Help for this screen" });
  await help.hover();
  await page.mouse.down();
  await expect(help).toHaveCSS("scale", "0.97");
  await page.mouse.up();
});

test("pull to refresh asks the server again", async ({ page }) => {
  await tab(page, "Schedule");
  const refetch = page.waitForRequest((r) => r.url().includes("/api/week"));
  await page.locator("main").evaluate(async (el) => {
    const touch = (type: string, y: number) =>
      el.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: type === "touchend" ? [] : [new Touch({ identifier: 1, target: el, clientX: 150, clientY: y })] }));
    touch("touchstart", 100);
    touch("touchmove", 400);
    touch("touchend", 400);
  });
  await refetch;
});

test("WOD is kept between tab visits and pull to refresh asks about unpublished days again", async ({ page }) => {
  const wodCalls: string[] = [];
  page.on("request", (r) => { if (r.url().includes("/api/wod")) wodCalls.push(r.url()); });
  await tab(page, "WOD");
  await expect(page.getByRole("button", { name: "WED 23" })).toBeVisible();
  const before = wodCalls.length; // sign-in already loaded the week in the background
  await tab(page, "Schedule");
  await tab(page, "WOD");
  await expect(page.getByRole("button", { name: "WED 23" })).toBeVisible(); // there at once, no skeleton
  await tab(page, "Today");
  await tab(page, "WOD");
  expect(wodCalls.length).toBe(before); // the copy in memory is recent: nothing asked again
  expect(wodCalls.some((u) => u.includes("recheck"))).toBe(false); // only a pull asks about unpublished days again

  const recheck = page.waitForRequest((r) => r.url().includes("/api/wod") && r.url().includes("recheck=true"));
  await page.locator("main").evaluate(async (el) => {
    const touch = (type: string, y: number) =>
      el.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: type === "touchend" ? [] : [new Touch({ identifier: 1, target: el, clientX: 150, clientY: y })] }));
    touch("touchstart", 100);
    touch("touchmove", 400);
    touch("touchend", 400);
  });
  await recheck;
});

test("a week that failed to load is tried again by pull to refresh", async ({ page }) => {
  await tab(page, "WOD");
  let down = true;
  await page.route("**/api/wod?*", (route) => (down ? route.abort() : route.continue()));
  await page.getByRole("button", { name: "Next week" }).tap();
  await expect(page.getByText("Week of 28")).toBeVisible();
  await expect(page.getByText("You’re offline").first()).toBeVisible(); // the load failed: nothing to show for that week
  await expect(page.getByText("This week isn’t saved on your phone")).toBeVisible();
  down = false;
  const retry = page.waitForRequest((r) => r.url().includes("start=2026-12-28") && r.url().includes("recheck=true"));
  await pull(page);
  await retry;
  await expect(page.getByText(/not published/i).first()).toBeVisible();
});

test("a slow answer does not overwrite a newer one for the same week", async ({ page }) => {
  await tab(page, "WOD");
  // The first request for the previous week is held; the answer it gets when released is another week's workouts.
  let release!: () => void;
  const gate = new Promise<void>((r) => (release = r));
  let held = false;
  await page.route("**/api/wod?*", async (route) => {
    const url = route.request().url();
    if (url.includes("start=2026-12-14") && !url.includes("recheck") && !held) {
      held = true;
      await gate;
      const other = await route.fetch({ url: url.replace("start=2026-12-14", "start=2026-12-21") });
      await route.fulfill({ response: other });
    } else await route.continue();
  });
  await page.getByRole("button", { name: "Previous week" }).tap();
  await expect(page.getByText("Week of 14")).toBeVisible();
  const newer = page.waitForResponse((r) => r.url().includes("start=2026-12-14") && r.url().includes("recheck=true"));
  await pull(page);
  await newer;
  await expect(page.getByRole("button", { name: "MON 14" })).toBeVisible();
  const late = page.waitForResponse((r) => r.url().includes("start=2026-12-14") && !r.url().includes("recheck"));
  release();
  await late;
  await page.waitForFunction(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)))); // let the page handle it
  await expect(page.getByRole("button", { name: "MON 14" })).toBeVisible();
  await expect(page.getByRole("button", { name: "MON 21" })).toHaveCount(0);
});

test("a good answer arriving late is kept when the newer request failed", async ({ page }) => {
  await tab(page, "WOD");
  let release!: () => void;
  const gate = new Promise<void>((r) => (release = r));
  let held = false;
  await page.route("**/api/wod?*", async (route) => {
    const url = route.request().url();
    if (!url.includes("start=2026-12-14")) return route.continue();
    if (url.includes("recheck")) return route.abort();  // the newer request fails
    if (!held) { held = true; await gate; }
    await route.continue();  // the first request answers well, but late
  });
  await page.getByRole("button", { name: "Previous week" }).tap();
  await expect(page.getByText("Week of 14")).toBeVisible();
  const failed = page.waitForEvent("requestfailed", (r) => r.url().includes("recheck=true"));
  await pull(page);
  await failed;
  await expect(page.getByRole("button", { name: "MON 14" })).toHaveCount(0);
  release();
  await expect(page.getByRole("button", { name: "MON 14" })).toBeVisible();
});

test("signing out forgets the workouts: the next person starts from the placeholder", async ({ page }) => {
  await tab(page, "WOD");
  await expect(page.getByRole("button", { name: "WED 23" })).toBeVisible();
  await page.getByRole("button", { name: "Profile and status" }).tap();
  await page.locator(".sheet").getByRole("button", { name: "Sign out" }).tap();
  await expect(page.getByLabel("Email")).toBeVisible();
  await page.route("**/api/wod?*", () => {}); // never answered: whatever shows now comes from memory
  await page.getByLabel("Email").fill(ADMIN.email);
  await page.getByLabel("Password").fill(ADMIN.password);
  await page.locator("form").getByRole("button", { name: "Sign in" }).tap();
  await expect(page.getByRole("button", { name: "Profile and status" })).toBeVisible();
  const gotIt = page.getByRole("button", { name: "Got it" });
  if (await gotIt.isVisible().catch(() => false)) await gotIt.tap();
  await tab(page, "WOD");
  await expect(page.getByRole("button", { name: "WED 23" })).toHaveCount(0);
  await expect(page.getByText("Loading")).toBeVisible();
});

test("while away, each screen says it once", async ({ page }) => {
  await page.route("**/api/pause", (r) => r.fulfill({ json: { state: "active", from: "2026-12-20", to: "2026-12-31" } }));
  await page.route("**/api/week", async (r) => { const res = await r.fetch(); await r.fulfill({ response: res, json: { ...(await res.json()), days: [] } }); });
  await page.reload();
  for (const name of ["Today", "Schedule", "WOD"]) {
    await tab(page, name);
    await expect(page.getByText(/You’re away/)).toHaveCount(1);
    await expect(page.getByRole("button", { name: "Edit away dates" })).toHaveCount(1);
  }
  await tab(page, "Today");
  await expect(page.getByText("Nothing booked")).toHaveCount(0);
});

test("before going away, each screen gives the dates once", async ({ page }) => {
  await page.route("**/api/pause", (r) => r.fulfill({ json: { state: "upcoming", from: "2026-12-24", to: "2027-01-03" } }));
  await page.reload();
  for (const name of ["Today", "Schedule", "WOD"]) {
    await tab(page, name);
    await expect(page.getByText(/Away from/)).toHaveCount(1);
    await expect(page.getByRole("button", { name: /away dates/ })).toHaveCount(1);
  }
});

test("the long help sheet opens at its title", async ({ page }) => {
  await tab(page, "Schedule");
  await page.getByRole("button", { name: "Help for this screen" }).tap();
  await expect(page.getByRole("dialog").getByRole("heading", { name: "Schedule" })).toBeInViewport();
});

test("installed on iOS with a short viewport, the tab bar sits at the bottom of the page", async ({ page }) => {
  // WebKit bug 313800: the page is shorter than the screen by the top inset, and the home indicator is outside it.
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setSafeAreaInsetsOverride", { insets: { top: 59, topMax: 59, bottom: 34, bottomMax: 34 } });
  const gap = () => nav(page).evaluate((el) => Math.round(innerHeight - el.getBoundingClientRect().bottom));
  expect(await gap()).toBe(24); // full-height page: clear of the home indicator
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "standalone", { value: true });
    Object.defineProperty(screen, "height", { value: innerHeight + 59 });
  });
  await page.reload();
  await expect(nav(page)).toBeVisible();
  expect(await gap()).toBe(6);
});

test("Today: the next class shows its date unless it is today", async ({ page }) => {
  let date = "";
  await page.route("**/api/week", async (r) => {
    const res = await r.fetch();
    const week = await res.json();
    const e = week.days.flatMap((d: { entries: object[] }) => d.entries)[0];
    await r.fulfill({ response: res, json: { ...week, days: [{ ...week.days[0], date, entries: [{ ...e, time: "18:30", name: "CrossFit", status: "would_book", note: null, capacity: 14, booked: 0 }] }] } });
  });
  const card = page.locator(".nextbar");
  for (const [day, block, time, sub] of [
    ["2027-01-04", "Mon4Jan", null, "14/14 spots"],
    ["2026-12-23", "Wed23Dec", null, "Tomorrow · 14/14 spots"],
    ["2026-12-22", null, "18:30", "In 9 h 30 · 14/14 spots"],
  ]) {
    date = day!;
    await page.reload();
    await expect(card.locator(".s")).toHaveText(sub!);
    await expect(card.locator(".t")).toHaveText(time ? "CrossFit" : /^18:30\s·\sCrossFit$/);
    if (block) await expect(card.locator(".date")).toHaveText(block);
    else await expect(card.locator(".date")).toHaveCount(0);
    await expect(card.locator(".nb-time")).toHaveCount(time ? 1 : 0);
  }
  // Narrow phone: the name moves to its own line, never cut in the middle of a word.
  date = "2027-01-04";
  await page.setViewportSize({ width: 320, height: 568 });
  await page.reload();
  expect(await card.locator(".t").evaluate((el) => {
    const r = document.createRange(), text = [...el.childNodes].filter((n) => n.textContent!.includes("CrossFit"))[0];
    const at = text.textContent!.indexOf("CrossFit");
    r.setStart(text, at); r.setEnd(text, at + 8);
    return r.getClientRects().length;
  })).toBe(1);
});
