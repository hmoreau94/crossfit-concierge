// Turns the gym's free-text workout blocks into rows: quantity | movement | muted detail.
import type { Block } from "./types";

export type Units = "kg" | "lb";
export type Line = { qty: string; rest: string; extra?: string; scheme?: boolean } | { note: string };

export const KIND: Record<string, string> = { wod: "Workout", strength: "Strength", skill: "Skill", event: "Event" };
const ORDER: Record<string, number> = { event: 0, wod: 1, strength: 2, skill: 3 };

const QTY = /^\s*(\d+(?:\s?[x×]\s?\d+|[-–+/]\d+)*(?:\s?(?:m|cal|min|s)\b)?)\s+(\S.*)$/i;
const SCHEME = /^(.+?)\s+(\d+(?:-\d+){1,}|\d+\s?[x×]\s?\d+)(?:,\s*(.*))?$/i;
const TAIL = /^(.+?),\s*(\d+(?:\/\d+)?\s?(?:m|km|ft|cal|mi)\b)\s*$/i;
const FORMAT = /\b(tabata|amrap|as many (reps|rounds)|emom|for time|rounds?|rft|chipper|intervals?)\b/i;

export const text = (b: Block, u: Units) => (u === "kg" ? b.text_metric : b.text);
export const title = (b: Block, u: Units) => (u === "kg" ? b.name_metric : b.name);

/** "5 Pull-ups" -> qty | movement; "Row, 500 m" -> 500 m | Row; "…, 43/29 kg" -> load goes muted under the movement. */
export function lines(b: Block, u: Units): Line[] {
  const out: Line[] = [];
  const ttl = title(b, u).replace(/\s*:\s*/g, " ").replace(/\s+/g, " ").trim().toLowerCase();
  for (const raw of text(b, u).split("\n")) {
    const l = raw.trim();
    if (!l || l.replace(/\s+/g, " ").toLowerCase() === ttl) continue;
    const sc = !l.endsWith(":") && l.match(SCHEME);
    if (sc && !QTY.test(l)) { out.push({ qty: sc[2], rest: sc[1], extra: sc[3], scheme: true }); continue; }
    const q = !l.endsWith(":") && l.match(QTY);
    if (q) {
      const i = q[2].indexOf(", ");
      out.push(i > 0 ? { qty: q[1], rest: q[2].slice(0, i), extra: q[2].slice(i + 2) } : { qty: q[1], rest: q[2] });
      continue;
    }
    const d = !l.endsWith(":") && l.match(TAIL);
    if (d) {
      const i = d[1].indexOf(", ");
      out.push(i > 0 ? { qty: d[2], rest: d[1].slice(0, i), extra: d[1].slice(i + 2) } : { qty: d[2], rest: d[1] });
    } else out.push({ note: l });
  }
  return out;
}

/** BTWB auto-names like "6 RFT: Turkish Get-ups, … and 2 more" repeat the lines below: keep the label. */
export const short = (s: string) => {
  s = s.replace(/\s+:/g, ":");
  const i = s.indexOf(":");
  return s.length > 38 && i > 0 ? s.slice(0, i).trim() : s;
};
export const head = (l: string) => l.length <= 40 && (l.endsWith(":") || /^(AMRAP|EMOM|E\d+MOM|Tabata|\d+ rounds?\b)/i.test(l));

/** BTWB tags a max-effort test ("Overhead Squat: 15 Rep Max") as a workout; with no movements and no format, it is strength. */
export const eff = (b: Block, u: Units) =>
  b.kind === "wod" && !lines(b, u).some((l) => "qty" in l) && !FORMAT.test(title(b, u) + " " + text(b, u)) ? "strength" : b.kind;

export const sorted = (list: Block[], u: Units) => [...list].sort((a, b) => (ORDER[eff(a, u)] ?? 9) - (ORDER[eff(b, u)] ?? 9));
