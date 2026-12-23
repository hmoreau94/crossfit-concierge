import { api } from "./api";
import { app } from "./state.svelte";

/** Open the calendar feed with the webcal scheme: iPhone offers "Subscribe", Android and desktop open their calendar app. */
export async function addToCalendar() {
  const c = await app.guard(api.calendar);
  if (c) location.href = c.url.replace(/^https?:/, "webcal:");
}

export async function copyCalendarLink() {
  const c = await app.guard(api.calendar);
  if (!c) return;
  try {
    await navigator.clipboard.writeText(c.url);
    app.toast("Link copied");
  } catch {
    app.toast(c.url);
  }
}
