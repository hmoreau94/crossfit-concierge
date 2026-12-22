import { expect, test, type Page } from "@playwright/test";

// Every bottom sheet must take real taps and close again. A sheet rendered inside the region that
// Sheet.svelte makes inert used to open but ignore every tap and Escape (fixed in 0.3.6).
// locator.tap() fails if another element covers the target or an inert ancestor swallows it, like a finger would.

const ADMIN = { email: "qa-admin@example.test", password: "qa-password-123" };

async function signIn(page: Page) {
  await page.goto("/");
  await page.getByLabel("Email").fill(ADMIN.email);
  await page.getByLabel("Password").fill(ADMIN.password);
  await page.locator("form").getByRole("button", { name: "Sign in" }).tap();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
  const gotIt = page.getByRole("button", { name: "Got it" });
  if (await gotIt.isVisible().catch(() => false)) await gotIt.tap();
}

const tab = (page: Page, name: string) => page.getByRole("navigation", { name: "Main" }).getByRole("button", { name }).tap();
const noSheetNoInert = async (page: Page) => {
  await expect(page.locator(".sheet")).toHaveCount(0);
  await expect(page.locator("[inert]")).toHaveCount(0);
};

test.beforeEach(async ({ page }) => signIn(page));

test("Help and Profile sheets open and close", async ({ page }) => {
  for (const label of ["Help for this screen", "Profile and status"]) {
    await page.getByRole("button", { name: label }).tap();
    await expect(page.locator(".sheet")).toBeVisible();
    await page.keyboard.press("Escape");
    await noSheetNoInert(page);
  }
});

test("Holiday mode: switch takes a tap, Escape and backdrop close, Done saves", async ({ page }) => {
  await tab(page, "This week");
  const open = () => page.getByRole("button", { name: /Holiday mode|Edit holiday/ }).tap();
  const toggle = page.getByRole("switch", { name: "Pause auto-booking" });

  await open();
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await toggle.tap();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await page.keyboard.press("Escape");
  await noSheetNoInert(page);

  await open(); // Escape did not save: still off
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await page.mouse.click(195, 20); // backdrop, above the panel
  await noSheetNoInert(page);

  await open();
  await toggle.tap();
  await page.getByRole("button", { name: "Done" }).tap();
  await noSheetNoInert(page);
  await expect(page.getByText("Auto-booking paused").first()).toBeVisible();

  await open(); // leave the QA data as we found it
  await toggle.tap();
  await page.getByRole("button", { name: "Done" }).tap();
  await noSheetNoInert(page);
  await expect(page.getByText("Auto-booking paused")).toHaveCount(0);
});

test("Rule sheet on My classes: buttons take taps, Cancel closes", async ({ page }) => {
  await tab(page, "My classes");
  await page.getByRole("button", { name: /18:00/ }).first().tap();
  await expect(page.locator(".sheet")).toBeVisible();
  for (const name of ["Save changes", "Remove rule", "Cancel"]) await expect(page.getByRole("button", { name })).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).tap();
  await noSheetNoInert(page);
});
