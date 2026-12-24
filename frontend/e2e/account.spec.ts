import { expect, test } from "@playwright/test";
import { ADMIN, MEMBER, nav, noSheetNoInert, signIn } from "./helpers";

test("wrong password shows an error and stays signed out", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Email").fill(ADMIN.email);
  await page.getByLabel("Password").fill("not-the-password");
  await page.locator("form").getByRole("button", { name: "Sign in" }).tap();
  await expect(page.getByRole("alert").or(page.getByText(/incorrect|wrong|invalid|didn.t match/i)).first()).toBeVisible();
  await expect(nav(page)).toHaveCount(0);
});

test("admin sees the members list in Profile, and can sign out", async ({ page }) => {
  await signIn(page);
  await page.getByRole("button", { name: "Profile and status" }).tap();
  const sheet = page.locator(".sheet");
  await sheet.getByRole("button", { name: /Members and invites/ }).tap();
  await expect(sheet.getByRole("heading", { name: "Members and invites" })).toBeFocused(); // focus moves to the new view
  await expect(sheet.getByText("qa-member@example.test")).toBeVisible();
  await expect(sheet.getByText("qa-invited@example.test")).toBeVisible();
  await sheet.getByRole("button", { name: "Back" }).tap();
  await sheet.getByRole("button", { name: "Sign out" }).tap();
  await expect(page.getByLabel("Email")).toBeVisible();
  await noSheetNoInert(page);
  await expect(nav(page)).toHaveCount(0);
});

test("signing out empties the saved copy of the API answers", async ({ page }) => {
  await signIn(page);
  // The service worker is blocked in e2e, so plant what it would have saved under the name the app clears.
  await page.evaluate(async () => { const c = await caches.open("data-v3"); await c.put("/api/week", new Response("{}")); });
  expect(await page.evaluate(async () => (await caches.keys()).includes("data-v3"))).toBe(true);
  await page.getByRole("button", { name: "Profile and status" }).tap();
  await page.locator(".sheet").getByRole("button", { name: "Sign out" }).tap();
  await expect(page.getByLabel("Email")).toBeVisible();
  expect(await page.evaluate(async () => (await caches.keys()).includes("data-v3"))).toBe(false);
});

test("Profile: level can be changed and the calendar link is there", async ({ page }) => {
  await signIn(page);
  await page.getByRole("button", { name: "Profile and status" }).tap();
  const sheet = page.locator(".sheet");
  const beginner = sheet.getByRole("button", { name: "Beginner", exact: true });
  await beginner.tap();
  await expect(beginner).toHaveAttribute("aria-pressed", "true");
  expect(await page.evaluate(() => localStorage.getItem("level"))).toBe("Beginner");
  const fits = await sheet.getByRole("group", { name: "Level" }).evaluate((el) => el.scrollWidth <= el.clientWidth); // the five levels wrap, none hides behind the edge fade
  expect(fits).toBe(true);
  await sheet.getByRole("button", { name: "Rx", exact: true }).tap(); // back to the default
  expect(await page.evaluate(() => localStorage.getItem("level"))).toBe("Rx");
  await sheet.getByRole("button", { name: /Add to calendar/ }).tap();
  await expect(sheet.getByRole("button", { name: "Add to calendar", exact: true })).toBeVisible();
  await expect(sheet.getByRole("button", { name: "Copy link" })).toBeVisible();
});

test("a member without Deciplus gets the setup steps, not the tabs, and no admin list", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Email").fill(MEMBER.email);
  await page.getByLabel("Password").fill(MEMBER.password);
  await page.locator("form").getByRole("button", { name: "Sign in" }).tap();
  await expect(page.getByText(/Step 1 of 4/)).toBeVisible();
  await expect(page.getByText("qa-member@example.test")).toBeVisible(); // the login to use in the Home Screen app
  await page.getByRole("button", { name: "Continue in the browser" }).tap();
  await expect(page.getByText(/Step 2 of 4/)).toBeVisible();
  await expect(nav(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  const status = await page.evaluate(async () => (await fetch("/api/admin/users")).status);
  expect(status).toBe(403); // signed in, but not an admin
});

test("a new member joins, loses their password, and gets back in with a reset link", async ({ page, browser, contextOptions }) => {
  const email = `friend-${Date.now()}@example.test`;
  const phone = async (url: string) => {
    const p = await (await browser.newContext({ ...contextOptions, serviceWorkers: "block" })).newPage();
    await p.goto(url);
    return p;
  };
  // The links carry the server's public address: keep only their path.
  const shown = async () => new URL((await sheet.getByText(/\/#\/(invite|reset)\//).textContent())!).hash;

  await page.addInitScript(() => { Object.assign(navigator, { share: async (d: ShareData) => { (window as any).shared = d; } }); });
  await signIn(page);
  await page.getByRole("button", { name: "Profile and status" }).tap();
  const sheet = page.locator(".sheet");
  await sheet.getByRole("button", { name: /Members and invites/ }).tap();
  await sheet.getByPlaceholder("friend@email.com").fill(email);
  await sheet.getByRole("button", { name: "Invite" }).tap();
  await expect(sheet.getByRole("button", { name: "Share" })).toBeFocused();
  await sheet.getByRole("button", { name: "Share" }).tap();
  expect(await page.evaluate(() => (window as any).shared.text)).toMatch(/^Join me on Crossfit Concierge[\s\S]*#\/invite\/[\w-]+$/);
  const invite = await shown();

  const safari = await phone("/" + invite);
  await expect(safari.getByText("Books your weekly classes")).toBeVisible();
  await expect(safari.getByLabel("Email")).toHaveValue(email);
  await safari.getByLabel("First name").fill("Sam");
  await safari.getByLabel("Password").fill("first-password");
  await safari.getByRole("button", { name: "Create my account" }).tap();
  await expect(safari.getByRole("heading", { name: "Add to your Home Screen" })).toBeVisible();

  // The invite tapped again in the Home Screen app, which knows nothing of the browser's session
  const app = await phone("/" + invite);
  await expect(app.getByText("This link doesn’t work any more")).toBeVisible();
  await app.getByRole("button", { name: "Sign in" }).tap();
  await expect(app.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(new URL(app.url()).hash).toBe("");

  await sheet.getByRole("button", { name: "Back" }).tap();
  await page.reload();
  await page.getByRole("button", { name: "Profile and status" }).tap();
  await sheet.getByRole("button", { name: /Members and invites/ }).tap();
  await sheet.getByRole("button", { name: "Reset password for Sam" }).tap();
  const reset = await shown();

  await safari.goto("/" + reset); // still signed in here: the link must win over the session
  await expect(safari.getByRole("heading", { name: "Choose a new password" })).toBeVisible();
  await safari.getByLabel("New password").fill("second-password");
  await safari.getByRole("button", { name: "Save and sign in" }).tap();
  await expect(safari.getByText(/Step 1 of 4/)).toBeVisible();
  expect(new URL(safari.url()).hash).toBe("");

  await app.getByLabel("Email").fill(email);
  await app.getByLabel("Password").fill("second-password");
  await app.locator("form").getByRole("button", { name: "Sign in" }).tap();
  await expect(app.getByText(/Step 1 of 4/)).toBeVisible();
  await safari.context().close();
  await app.context().close();
});

test("the installed app skips the Home Screen step and hides its guide", async ({ page }) => {
  await page.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true }));
  await page.goto("/");
  await page.getByLabel("Email").fill(MEMBER.email);
  await page.getByLabel("Password").fill(MEMBER.password);
  await page.locator("form").getByRole("button", { name: "Sign in" }).tap();
  await expect(page.getByText("Step 1 of 3 · Connect Deciplus")).toBeVisible();
  await expect(page.getByRole("link", { name: "Test my login on the gym’s site" })).toHaveAttribute("href", "https://member-app.deciplus.pro/cfmontpellier/signin");
  await page.getByRole("button", { name: "Sign out" }).tap();
  await signIn(page);
  await page.getByRole("button", { name: "Profile and status" }).tap();
  await expect(page.locator(".sheet").getByText("Change password")).toBeVisible();
  await expect(page.locator(".sheet").getByText("Add to your Home Screen")).toHaveCount(0);
});

test("Profile: the Home Screen guide opens in a browser", async ({ page }) => {
  await signIn(page);
  await page.getByRole("button", { name: "Profile and status" }).tap();
  const sheet = page.locator(".sheet");
  await sheet.getByRole("button", { name: /Add to your Home Screen/ }).tap();
  await expect(sheet.getByRole("heading", { name: "Add to your Home Screen" })).toBeFocused();
  await expect(sheet.getByRole("listitem")).toHaveCount(3); // the steps for this phone only
  await sheet.getByRole("button", { name: "Back" }).tap();
  await expect(sheet.getByText("Change password")).toBeVisible();
});

test("a reset link opened offline still works once back online, and never shows the previous member", async ({ page }) => {
  await signIn(page);
  const url = await page.evaluate(async (email) => {
    const { users } = await (await fetch("/api/admin/users")).json();
    const id = users.find((u: { email: string }) => u.email === email).id;
    return (await (await fetch(`/api/admin/users/${id}/reset`, { method: "POST" })).json()).url;
  }, MEMBER.email);
  await page.route("**/api/invites/*", (r) => r.abort(), { times: 1 });
  await page.goto("about:blank");
  await page.goto("/" + new URL(url).hash);
  await expect(page.getByRole("alert")).toContainText("offline");
  await page.getByLabel("New password").fill(MEMBER.password); // the same one: other specs sign in with it
  await page.route("**/api/session", (r) => r.abort()); // the connection drops again during the reload
  await page.getByRole("button", { name: "Save and sign in" }).tap();
  await expect.poll(() => new URL(page.url()).hash).toBe("");
  await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem("me") ?? "{}").email)).toBe(MEMBER.email);
});
