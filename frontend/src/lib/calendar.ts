import { api } from "./api";
import { app } from "./state.svelte";

let known: string | null = null;

/** Fetch the feed address ahead of the tap: iOS drops a navigation that comes after an await, so "Add" must be able to act at once. */
export async function preloadCalendar() {
  try { known = (await api.calendar()).url; } catch { /* the tap fetches it again and shows the error */ }
}

/** Open the calendar feed with the webcal scheme: iPhone offers "Subscribe", Android and desktop open their calendar app. */
export async function addToCalendar() {
  if (!known) await preloadCalendar();
  if (!known) { await app.guard(api.calendar); return; }
  location.href = known.replace(/^https?:/, "webcal:");
}

export async function copyCalendarLink() {
  const c = await app.guard(api.calendar);
  if (!c) return;
  try {
    await navigator.clipboard.writeText(c.url);
    app.toast("Link copied");
  } catch {
    window.prompt("Copy this link", c.url); // the link is the only key to the feed: show it where it can be selected
  }
}
