import { expect, type Page } from "@playwright/test";

export const ADMIN = { email: "qa-admin@example.test", password: "qa-password-123" };
export const MEMBER = { email: "qa-member@example.test", password: "qa-password-123" };

export async function signIn(page: Page, who = ADMIN) {
  await page.goto("/");
  await page.getByLabel("Email").fill(who.email);
  await page.getByLabel("Password").fill(who.password);
  await page.locator("form").getByRole("button", { name: "Sign in" }).tap();
  await expect(page.getByRole("button", { name: "Profile and status" })).toBeVisible();
  const gotIt = page.getByRole("button", { name: "Got it" });
  if (await gotIt.isVisible().catch(() => false)) await gotIt.tap();
}

export const nav = (page: Page) => page.getByRole("navigation", { name: "Main" });
export const tab = (page: Page, name: string) => nav(page).getByRole("button", { name }).tap();
export const noSheetNoInert = async (page: Page) => {
  await expect(page.locator(".sheet")).toHaveCount(0);
  await expect(page.locator("[inert]")).toHaveCount(0);
};
