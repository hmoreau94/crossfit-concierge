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
  await expect(sheet.getByText("qa-member@example.test")).toBeVisible();
  await expect(sheet.getByText("qa-invited@example.test")).toBeVisible();
  await sheet.getByRole("button", { name: "Sign out" }).tap();
  await expect(page.getByLabel("Email")).toBeVisible();
  await noSheetNoInert(page);
  await expect(nav(page)).toHaveCount(0);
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
