// The week's workouts as one message for the share sheet.
import { app } from "./state.svelte";
import { DAY_FULL, DAY_SHORT, dayNum, monthName } from "./format";
import type { WodDay } from "./types";
import { text, title, type Units } from "./wodparse";

/** Why a day has nothing to read, or "" when it has a workout for this level. */
export function emptyReason(d: WodDay, level: string): string {
  if (!d.published) return d.gym_closed ? "Gym closed" : d.stale ? "Could not load this day" : "Not published yet";
  return d.by_level[level]?.length ? "" : `Nothing for ${level} that day`;
}

// The gym's own tags, in the order of a class: skill first, then the workout.
const TAGS: Record<string, string> = { skill: "🎯 Skill", strength: "💪 Strength", wod: "🔥 WOD", event: "🎉 Event" };
const ORDER = Object.keys(TAGS);

function weekText(days: WodDay[], level: string, u: Units): string {
  const first = days[0], last = days[days.length - 1], month = monthName(last.date);
  const on = (d: WodDay) => `${DAY_SHORT[d.weekday]} ${dayNum(d.date)}`;
  const from = on(first) + (monthName(first.date) === month ? "" : ` of ${monthName(first.date)}`);
  const day = (d: WodDay) => {
    const blocks = [...(d.by_level[level] ?? [])].sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind))
      .map((b) => `${TAGS[b.kind] ?? b.kind}${b.variant ? ` · ${b.variant}` : ""}\n${text(b, u).trim() || title(b, u)}`);
    return `📅 ${DAY_FULL[d.weekday]} 📅\n${emptyReason(d, level) || blocks.join("\n\n")}`;
  };
  return `WOD prog for ${from} to ${on(last)} of ${month} (${level})\n\n${days.map(day).join("\n\n-------------\n\n")}`;
}

export async function shareWeek(week: WodDay[]) {
  const message = weekText(week, app.level, app.units);
  try {
    if (navigator.share) return await navigator.share({ text: message });
    await navigator.clipboard.writeText(message);
    app.toast("Week copied.");
  } catch (e) {
    if ((e as Error).name !== "AbortError") app.toast("Could not share the week. Try again."); // AbortError: closed by the member
  }
}
