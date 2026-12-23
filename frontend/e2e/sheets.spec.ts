import { expect, test, type Page } from "@playwright/test";
import { noSheetNoInert, signIn, tab } from "./helpers";

// Every bottom sheet must take real taps and close again. A sheet rendered inside the region that
// Sheet.svelte makes inert used to open but ignore every tap and Escape (fixed in 0.3.6).
// locator.tap() fails if another element covers the target or an inert ancestor swallows it, like a finger would.


test.beforeEach(async ({ page }) => signIn(page));

test("Help and Profile sheets open and close", async ({ page }) => {
  for (const label of ["Help for this screen", "Profile and status"]) {
    await page.getByRole("button", { name: label }).tap();
    await expect(page.locator(".sheet")).toBeVisible();
    await page.keyboard.press("Escape");
    await noSheetNoInert(page);
  }
});

// The app's own clock must match the QA server's (Tue 22 Dec 2026 09:00), or "today" would drift as the real date moves.
test.use({ timezoneId: "Europe/Paris" });
const openAway = (page: Page) => page.getByRole("button", { name: /Set away dates|Edit away dates/ }).tap();

test.describe("Away dates", () => {
  test.beforeEach(async ({ page }) => {
    await page.clock.setFixedTime(new Date("2026-12-22T09:00:00+01:00"));  // the file-level hook already signed in
    await page.reload();
    await tab(page, "This week");
  });

  test("dates: today by default, both days stated included, last day required", async ({ page }) => {
    await openAway(page);
    const first = page.getByLabel("First day away"), last = page.getByLabel("Last day away");
    await expect(first).toHaveValue("2026-12-22");
    await expect(page.getByText("first and the last day are included")).toBeVisible();
    await expect(page.getByRole("button", { name: "Save" })).toBeDisabled();  // no last day yet
    await last.fill("2026-12-22");
    await expect(page.getByRole("dialog").getByRole("status")).toContainText("Tue 22 Dec only · 1 day");
    await last.fill("2026-12-27");
    await expect(page.getByRole("dialog").getByRole("status")).toContainText("Tue 22 Dec to Sun 27 Dec · 6 days");
    await expect(page.getByRole("dialog").getByRole("status")).toContainText("Both days are included. Booking starts again Mon 28 Dec");
    await first.fill("2026-12-30");  // after the last day: the period becomes that one day, never an impossible range
    await expect(last).toHaveValue("2026-12-30");
    const [a, b] = [await first.boundingBox(), await last.boundingBox()];
    expect(Math.abs(a!.y - b!.y)).toBeLessThan(2);  // side by side
    expect(a!.height).toBeGreaterThanOrEqual(44);
    await page.keyboard.press("Escape");
    await noSheetNoInert(page);
  });

  test("no class booked inside: saves straight away, shows the banner, can be removed", async ({ page }) => {
    await openAway(page);
    await page.getByLabel("Last day away").fill("2026-12-27");  // the only booked classes are Wed 23 07:00 and Mon 28 07:00
    await page.getByLabel("First day away").fill("2026-12-24");
    await page.getByLabel("Last day away").fill("2026-12-27");
    await page.getByRole("button", { name: "Save" }).tap();
    await noSheetNoInert(page);
    await expect(page.getByText("Away from Thu 24 Dec").first()).toBeVisible();
    await openAway(page);
    await page.getByRole("button", { name: "Remove away dates" }).tap();
    await noSheetNoInert(page);
    await expect(page.getByText(/Away from/)).toHaveCount(0);
  });

  test("classes already booked: popup lists them, Escape steps back, Keep and Cancel both save", async ({ page }) => {
    const save = async (last: string) => {
      await openAway(page);
      await page.getByLabel("First day away").fill("2026-12-22");
      await page.getByLabel("Last day away").fill(last);
      await page.getByRole("button", { name: "Save" }).tap();
    };
    await save("2026-12-28");  // Wed 23 07:00 and the last day Mon 28 07:00 are both held
    const dlg = page.getByRole("dialog");
    await expect(dlg.getByRole("heading", { name: "2 classes are already booked" })).toBeFocused();
    await expect(dlg.getByRole("listitem")).toHaveCount(2);
    await expect(dlg.getByText("Mon 28 Dec · 07:00")).toBeVisible();  // the last day is included
    await expect(dlg.getByText("Practice mode")).toBeVisible();
    await page.keyboard.press("Escape");  // back to the dates, nothing saved
    await expect(page.getByLabel("Last day away")).toHaveValue("2026-12-28");
    await expect(page.getByText(/You’re away|Away from/)).toHaveCount(0);
    await page.getByRole("button", { name: "Save" }).tap();
    await page.getByRole("button", { name: "Keep them booked" }).tap();
    await noSheetNoInert(page);
    await expect(page.getByText("You’re away until Mon 28 Dec", { exact: true })).toBeVisible();

    await openAway(page);  // editing an active period: first day is read-only, End now is offered
    await expect(page.getByLabel("First day away")).toHaveJSProperty("readOnly", true);
    await page.getByRole("button", { name: "Save" }).tap();
    await page.getByRole("button", { name: /Cancel these 2 classes/ }).tap();
    await noSheetNoInert(page);
    await expect(page.getByText("Practice mode: 2 would be cancelled").first()).toBeVisible();

    await openAway(page);  // leave the QA data as we found it
    await page.getByRole("button", { name: "End away period now" }).tap();
    await noSheetNoInert(page);
    await expect(page.getByText("You’re away until", { exact: false })).toHaveCount(0);
  });
});

test("Rule sheet on My classes: buttons take taps, Cancel closes", async ({ page }) => {
  await tab(page, "My classes");
  await page.getByRole("button", { name: /18:00/ }).first().tap();
  await expect(page.locator(".sheet")).toBeVisible();
  for (const name of ["Save changes", "Remove rule", "Cancel"]) await expect(page.getByRole("button", { name })).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).tap();
  await noSheetNoInert(page);
});
