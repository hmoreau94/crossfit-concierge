import { expect, test, type Page } from "@playwright/test";
import { signIn, tab } from "./helpers";

// The whole week in WOD, and sharing it. The phone's share sheet is replaced by a stand-in.
async function openWeek(page: Page, how: "share" | "none" | "cancel") {
  await page.clock.setFixedTime(new Date("2026-12-22T09:00:00+01:00"));
  await page.addInitScript((how) => {
    const w = window as unknown as { sent: string[] };
    w.sent = [];
    const set = (k: string, value: unknown) => Object.defineProperty(navigator, k, { value, configurable: true });
    set("share", how === "none" ? undefined : async (d: ShareData) => {
      if (how === "cancel") throw new DOMException("closed", "AbortError");
      w.sent.push(d.text ?? "");
    });
    set("clipboard", { writeText: async (t: string) => { w.sent.push(t); } });
  }, how);
  await signIn(page);
  await tab(page, "WOD");
  await page.getByRole("tab", { name: "Whole week" }).tap();
}
const sent = (page: Page) => page.evaluate(() => (window as unknown as { sent: string[] }).sent);
const share = (page: Page) => page.getByRole("button", { name: "Share week" });

test("WOD: the whole week is one list and follows the level", async ({ page }) => {
  await openWeek(page, "share");
  await expect(page.getByRole("heading", { name: "21 – 27 Dec" })).toBeVisible();
  await expect(page.locator(".wday")).toHaveCount(7);
  await expect(page.getByRole("heading", { name: /^Today · Tue 22/ })).toBeVisible();
  await expect(page.locator(".wday", { hasText: "Fri 25" })).toContainText("Gym closed");
  await expect(page.locator(".wday", { hasText: "Fri 25" })).toContainText("Bar Muscle-up");
  await page.getByRole("button", { name: "At-Home", exact: true }).tap();
  await expect(page.locator(".wday", { hasText: "Tue 22" })).toContainText("Nothing for At-Home that day");
  await tab(page, "Today");
  await page.getByRole("button", { name: "Tomorrow and the week" }).tap(); // opens on one day, not on the list
  await expect(page.getByRole("button", { name: /^Wed 23/ })).toHaveAttribute("aria-pressed", "true");
});

test("WOD: Share week sends the week as one message", async ({ page }) => {
  await openWeek(page, "share");
  await share(page).tap();
  await expect.poll(async () => (await sent(page)).length).toBe(1);
  const [message] = await sent(page);
  expect(message.startsWith(`WOD prog for Mon 21 to Sun 27 of December (Rx)

📅 Monday 📅
🎯 Skill
For quality:
100 Hollow Rocks

🔥 WOD
6 rounds for time of:
6 Alternating Dumbbell Turkish Get-ups, 23/16 kg`)).toBe(true);
  expect(message).toContain(`

-------------

📅 Tuesday 📅
💪 Strength
Shoulder Press 3-3-3-3-3, using heaviest weight per set`);
  expect(message.match(/📅 \w+day 📅/g)).toHaveLength(7);
});

test("WOD: with no share sheet, Share week copies the message; days without a workout say why", async ({ page }) => {
  await page.route("**/api/wod?*", async (route) => {
    const res = await route.fetch(), body = await res.json();
    Object.assign(body.days[2], { published: false, gym_closed: false, stale: true, blocks: [], by_level: {} });
    await route.fulfill({ response: res, json: body });
  });
  await openWeek(page, "none");
  await page.getByRole("button", { name: "At-Home", exact: true }).tap();
  await share(page).tap();
  await expect(page.getByText("Week copied.")).toBeVisible();
  const [message] = await sent(page);
  expect(message).toContain("📅 Tuesday 📅\nNothing for At-Home that day");
  expect(message).toContain("📅 Wednesday 📅\nCould not load this day");
});

test("WOD: closing the share sheet says nothing, and an unpublished week can't be shared", async ({ page }) => {
  await openWeek(page, "cancel");
  await share(page).tap();
  await expect(page.locator(".toast.on")).toHaveCount(0);
  await page.getByRole("button", { name: "Next week" }).tap();
  await expect(page.getByRole("heading", { name: "28 Dec – 3 Jan" })).toBeVisible();
  await expect(page.locator(".wday")).toHaveCount(7);
  await expect(page.getByText("Not published yet").first()).toBeVisible();
  await expect(share(page)).toHaveCount(0);
});
