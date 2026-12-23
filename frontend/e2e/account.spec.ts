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
  await expect(page.getByText(/Step 1 of 3/)).toBeVisible();
  await expect(nav(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  const status = await page.evaluate(async () => (await fetch("/api/admin/users")).status);
  expect(status).toBe(403); // signed in, but not an admin
});
