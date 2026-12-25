import { readFileSync, renameSync, writeFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { nav, signIn } from "./helpers";

// The only spec that runs with the real service worker: offline use, updates, and one account's data kept from another.
test.use({ serviceWorkers: "allow" });

// Same day as the QA server (Tue 22 Dec 2026): on a day the gym is closed, the workout is folded away.
test.beforeEach(({ page }) => page.clock.setFixedTime(new Date("2026-12-22T09:00:00+01:00")));

const ready = (page: Page) => page.waitForFunction(() => !!navigator.serviceWorker.controller);
const savedAnswers = (page: Page) => page.evaluate(async () => (await (await caches.open("data-v3")).keys()).map((r) => new URL(r.url).pathname));
const reopen = (page: Page) => page.evaluate(() => { document.dispatchEvent(new Event("visibilitychange")); });
const banner = (page: Page) => page.getByText("You’re offline", { exact: true });

async function openWithData(page: Page) {
  await signIn(page);
  await ready(page);
  await reopen(page); // the worker may have taken over after the first answers: ask again
  await expect.poll(() => savedAnswers(page)).toEqual(expect.arrayContaining(["/api/week", "/api/rules", "/api/health", "/api/pause", "/api/wod"]));
}

test("the first install does not reload the page under someone typing", async ({ page }) => {
  let loads = 0;
  page.on("load", () => loads++);
  await page.goto("/");
  await page.getByLabel("Email").fill("someone@example.test");
  await ready(page);
  await page.waitForTimeout(500);
  await expect(page.getByLabel("Email")).toHaveValue("someone@example.test");
  expect(loads).toBe(1);
});

test("first visit: what loaded before the worker took over is saved too, workouts included", async ({ page }) => {
  await page.addInitScript(() => { // hold the worker back until everything is on screen
    const sw = navigator.serviceWorker, register = sw.register.bind(sw);
    sw.register = async (...a) => { await new Promise((go) => addEventListener("start-worker", go, { once: true })); return register(...a); };
  });
  await signIn(page);
  await expect(page.locator(".nextbar")).toBeVisible();
  await expect(page.locator(".board").first()).toBeVisible();
  await page.evaluate(() => dispatchEvent(new Event("start-worker")));
  await ready(page);
  await expect.poll(() => savedAnswers(page)).toEqual(expect.arrayContaining(["/api/week", "/api/rules", "/api/health", "/api/pause", "/api/wod"]));
});

test("signing in: the wipe of the last account's data never drops the new answers", async ({ page }) => {
  await page.addInitScript(() => { // the worker gets the message late, as on a busy phone
    const post = ServiceWorker.prototype.postMessage as (...a: unknown[]) => void;
    ServiceWorker.prototype.postMessage = function (...a: unknown[]) { setTimeout(() => post.apply(this, a), 300); };
  });
  await page.goto("/");
  await ready(page);
  await signIn(page);
  await expect(page.locator(".board").first()).toBeVisible();
  await page.waitForTimeout(400);
  expect(await savedAnswers(page)).toEqual(expect.arrayContaining(["/api/week", "/api/rules", "/api/health", "/api/pause", "/api/wod"]));
});

test("offline: the app opens on the saved schedule, says so, and recovers", async ({ page, context }) => {
  await openWithData(page);
  await context.setOffline(true);
  await page.reload();
  await expect(nav(page)).toBeVisible();
  await expect(banner(page)).toBeVisible();
  await expect(page.locator(".nextbar")).toBeVisible(); // the saved next class
  await nav(page).getByRole("button", { name: "Schedule" }).tap();
  await expect(page.locator("header").getByText(/^Updated/)).toHaveCount(0); // a saved answer does not know its age
  await page.getByRole("tab", { name: "Every week" }).tap();
  await expect(page.getByRole("button", { name: "Add a weekly class" })).toBeDisabled();
  await context.setOffline(false);
  await reopen(page);
  await expect(banner(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Add a weekly class" })).toBeEnabled();
});

test("an expired session leaves nothing of the account on the phone", async ({ page, context }) => {
  await openWithData(page);
  await context.clearCookies();
  await reopen(page);
  await expect(page.getByLabel("Email")).toBeVisible();
  await expect.poll(() => savedAnswers(page)).toEqual([]);
  expect(await page.evaluate(() => localStorage.getItem("me"))).toBeNull();
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByText("Reconnect to sign in")).toBeVisible();
});

test("a release keeps the open version working, offers the update, then switches", async ({ page }) => {
  await openWithData(page);
  const web = "../web/", html = readFileSync(web + "index.html", "utf8"), sw = readFileSync(web + "sw.js", "utf8");
  const js = html.match(/assets\/index-[\w-]+\.js/)![0], next = "assets/index-NEXTBUILD.js";
  try { // what a new image does: new file names, the old ones are gone
    renameSync(web + js, web + next);
    writeFileSync(web + "index.html", html.replace(js, next));
    writeFileSync(web + "sw.js", sw.replace(js, next).replace(/BUILD = "\w+"/, 'BUILD = "nextbuild"'));
    await (await page.context().newCDPSession(page)).send("Network.clearBrowserCache");
    await page.reload();
    await expect(nav(page)).toBeVisible(); // was a blank screen
    await page.getByRole("button", { name: "Update now" }).tap();
    await expect(page.locator(`script[src="/${next}"]`)).toHaveCount(1);
    await expect(nav(page)).toBeVisible();
    await expect.poll(() => page.evaluate(async () => (await caches.keys()).filter((k) => k.startsWith("shell-")))).toEqual(["shell-nextbuild"]);
  } finally {
    renameSync(web + next, web + js);
    writeFileSync(web + "index.html", html);
    writeFileSync(web + "sw.js", sw);
  }
});
