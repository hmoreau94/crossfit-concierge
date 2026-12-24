import { expect, test, type Page } from "@playwright/test";
import { signIn, tab } from "./helpers";

// The whole week in WOD, and sharing it. The phone's share sheet is replaced: "how" says what it accepts.
type Shared = { names: string[]; types: string[]; widths: number[]; text?: string };
async function openWeek(page: Page, how: "files" | "text" | "none" | "cancel") {
  await page.clock.setFixedTime(new Date("2026-12-22T09:00:00+01:00"));
  await page.addInitScript((how) => {
    const w = window as unknown as { shared: Promise<unknown>[]; copied: string };
    w.shared = [];
    const set = (k: string, value: unknown) => Object.defineProperty(navigator, k, { value, configurable: true });
    set("canShare", how === "none" ? undefined : (d: ShareData) => !d.files || how !== "text");
    set("share", how === "none" ? undefined : (d: ShareData) => {
      if (!navigator.userActivation.isActive) return Promise.reject(new Error("no tap"));
      if (how === "cancel") return Promise.reject(new DOMException("closed", "AbortError"));
      w.shared.push((async () => ({
        names: (d.files ?? []).map((f) => f.name), types: (d.files ?? []).map((f) => f.type),
        widths: await Promise.all((d.files ?? []).map(async (f) => (await createImageBitmap(f)).width)), text: d.text,
      }))());
      return Promise.resolve();
    });
    set("clipboard", { writeText: async (t: string) => { w.copied = t; } });
  }, how);
  await signIn(page);
  await tab(page, "WOD");
  await page.getByRole("tab", { name: "Whole week" }).tap();
}
const shared = (page: Page) => page.evaluate(() => Promise.all((window as unknown as { shared: Promise<Shared>[] }).shared));
const share = (page: Page) => page.getByRole("button", { name: "Share week" });

test("WOD: the whole week is one list and follows the level", async ({ page }) => {
  await openWeek(page, "files");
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

test("WOD: Share week hands pictures to the share sheet, straight from the tap", async ({ page }) => {
  await openWeek(page, "files");
  await share(page).tap();
  await expect.poll(async () => (await shared(page)).length).toBe(1);
  const [s] = await shared(page);
  expect(s.names.length).toBeGreaterThan(1);
  expect(s.names[0]).toBe("workouts-2026-12-21-1.png");
  expect(new Set(s.types)).toEqual(new Set(["image/png"]));
  expect(new Set(s.widths)).toEqual(new Set([1075]));
});

test("WOD: Share week falls back to text, then to a copy", async ({ page }) => {
  await openWeek(page, "text");
  await share(page).tap();
  await expect.poll(async () => (await shared(page))[0]?.text).toMatch(/^Workouts, 21 – 27\sDec \(Rx · kg\)[\s\S]*TUE 22[\s\S]*Shoulder Press 3-3-3-3-3[\s\S]*SUN 27/);
});

test("WOD: with no share sheet, Share week copies the text", async ({ page }) => {
  await openWeek(page, "none");
  await share(page).tap();
  await expect(page.getByText("Week copied as text.")).toBeVisible();
  expect(await page.evaluate(() => (window as unknown as { copied: string }).copied)).toMatch(/MON 21\sDEC/);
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

test("WOD: a phone that can't draw the pictures shares the text", async ({ page }) => {
  await page.addInitScript(() => { delete (CanvasRenderingContext2D.prototype as Partial<CanvasRenderingContext2D>).roundRect; });
  await openWeek(page, "files");
  await share(page).tap();
  await expect.poll(async () => (await shared(page))[0]?.text).toContain("Shoulder Press 3-3-3-3-3");
});

test("WOD: in the pictures a long ladder stays inside, and a day that failed to load says so", async ({ page }) => {
  const ladder = [...Array(21).keys()].map((i) => 21 - i).join("-");
  await page.route("**/api/wod?*", async (route) => {
    const res = await route.fetch(), body = await res.json();
    const [mon, tue] = body.days;
    if (mon.by_level.Rx?.[0]) Object.assign(mon.by_level.Rx[0], { text: `${ladder} Thrusters, 43/29 kg`, text_metric: `${ladder} Thrusters, 43/29 kg` });
    Object.assign(tue, { published: false, gym_closed: false, stale: true, blocks: [], by_level: {} });
    await route.fulfill({ response: res, json: body });
  });
  await page.addInitScript(() => {
    const w = window as unknown as { drawn: [string, number][] }, draw = CanvasRenderingContext2D.prototype.fillText;
    w.drawn = [];
    CanvasRenderingContext2D.prototype.fillText = function (t: string, x: number, y: number) {
      w.drawn.push([t, this.textAlign === "right" ? x : x + this.measureText(t).width]);
      draw.call(this, t, x, y);
    };
  });
  await openWeek(page, "files");
  await expect(page.locator(".wday", { hasText: "Tue 22" })).toContainText("Could not load this day");
  await share(page).tap();
  await expect.poll(async () => (await shared(page)).length).toBe(1);
  const drawn = await page.evaluate(() => (window as unknown as { drawn: [string, number][] }).drawn);
  expect(drawn.map(([t]) => t)).toEqual(expect.arrayContaining(["Thrusters", "Could not load this day"]));
  expect(Math.max(...drawn.map(([, right]) => right))).toBeLessThanOrEqual(430 - 16); // the picture is 430 wide with a 16 margin
});
