// Turns the gym's free-text workout blocks into rows: quantity | movement | muted detail.
import type { Block } from "./types";

export type Units = "metric" | "imperial";
export type Line =
  | { qty: string; rest: string; extra?: string; scheme?: boolean }
  | { note: string; kind?: "rest" | "meta" | "sep" };

export const KIND: Record<string, string> = { wod: "Workout", strength: "Strength", skill: "Skill", event: "Event" };
const ORDER: Record<string, number> = { event: 0, wod: 1, strength: 2, skill: 3 };

// "5 L/5 R": reps per side count as one quantity.
const QTY = /^\s*(\d+\s?L\s?\/\s?\d+\s?R\b|\d+(?:\s?[x×]\s?\d+|[-–+/]\d+)*(?:\s?(?:m|cal|min|s)\b)?)\s+(\S.*)$/i;
const SCHEME = /^(.+?)\s+(\d+(?:-\d+){1,}|\d+\s?[x×]\s?\d+)(?:,\s*(.*))?$/i;
const TAIL = /^(.+?),\s*(\d+(?:[.,]\d+)?(?:\/\d+(?:[.,]\d+)?)?\s?(?:m|km|cal|mi|ft|yd|yds|secs?|mins?|reps?|in|cm)\b)\s*$/i;
const LOADED = /^([^,]+?),\s*(\d+(?:[.,]\d+)?(?:\/\d+(?:[.,]\d+)?)?\s?(?:kg|lbs?)\b.*)$/i; // "Thruster, 43/29 kg"
const COMPLEX = /^(?:(\d+)\s?[x×]\s*)?\[\s*(.+?)\s*\](?:,\s*(.*))?$/;
const MAXREPS = /^max reps in remaining time\s+(.+)$/i;
const LABELED = /^([A-Za-z][A-Za-z \-]{1,24}):\s*(\d+\s?[x×]\s?\d+(?:\s?(?:m|km|cal|min|s)\b)?)$/i; // "Run: 10x 200 m"
const STRENGTH = /^[^:]*?\s*:?\s*(\d+(?:-\d+)+|\d+\s?[x×]\s?\d+)\s*(,|$)/i; // "Back Squat: 5-5-5", "Box Jump : 3x3"
const REST = /^rest\b/i;
const META = /^(time cap|score|note|cap)\b/i;
const SEP = /^[-–—=*~ ]*(then|and then|followed by)[-–—=*~ ]*$/i;
const FORMAT = /\b(tabata|amrap|as many (reps|rounds)|emom|for time|rounds?|rft|chipper|intervals?)\b/i;

// BTWB writes in imperial (lb, ft, in). The API sends a metric copy and an imperial copy; older caches may lack the latter.
export const text = (b: Block, u: Units) => (u === "metric" ? b.text_metric : b.text_imperial ?? b.text) || b.text || "";
export const title = (b: Block, u: Units) => ((u === "metric" ? b.name_metric : b.name_imperial ?? b.name) || b.name || "").trim();

/** "5 Pull-ups" -> qty | movement; "Row, 500 m" -> 500 m | Row; "…, 43/29 kg" -> load goes muted under the movement. */
export function lines(b: Block, u: Units): Line[] {
  const out: Line[] = [];
  const ttl = title(b, u).replace(/\s*:\s*/g, " ").replace(/\s+/g, " ").trim().toLowerCase();
  for (const raw of text(b, u).split("\n")) {
    const l = raw.trim();
    if (!l || l.replace(/\s+/g, " ").toLowerCase() === ttl) continue;
    if (SEP.test(l)) { out.push({ note: "then", kind: "sep" }); continue; }
    const cx = l.match(COMPLEX);
    if (cx) { out.push({ qty: cx[1] ? cx[1] + "×" : "1×", rest: cx[2].split(/\s+\+\s+/).join(" + "), extra: cx[3] }); continue; }
    const mx = l.match(MAXREPS);
    if (mx) {
      const i = mx[1].indexOf(", ");
      out.push(i > 0 ? { qty: "max", rest: mx[1].slice(0, i), extra: mx[1].slice(i + 2) } : { qty: "max", rest: mx[1] });
      continue;
    }
    const lb = !l.endsWith(":") && l.match(LABELED);
    if (lb) { out.push({ qty: lb[2], rest: lb[1] }); continue; }
    if (REST.test(l)) { out.push({ note: l, kind: "rest" }); continue; }
    if (META.test(l)) { out.push({ note: l, kind: "meta" }); continue; }
    const sc = !l.endsWith(":") && l.match(SCHEME);
    if (sc && !QTY.test(l)) { out.push({ qty: sc[2], rest: sc[1], extra: sc[3], scheme: true }); continue; }
    const q = !l.endsWith(":") && l.match(QTY);
    if (q) {
      const i = q[2].indexOf(", ");
      out.push(i > 0 ? { qty: q[1], rest: q[2].slice(0, i), extra: q[2].slice(i + 2) } : { qty: q[1], rest: q[2] });
      continue;
    }
    const ld = !l.endsWith(":") && !TAIL.test(l) && l.match(LOADED);
    if (ld) { out.push({ qty: "", rest: ld[1], extra: ld[2] }); continue; }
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
export const eff = (b: Block, u: Units) => {
  // BTWB's own tag is often off: "Skill Work" holding a 5x5 back squat is strength, "Workout" holding a rep-max test too.
  if (b.kind === "skill" && STRENGTH.test(title(b, u)) && !/tabata|emom|for time/i.test(title(b, u))) return "strength";
  if (b.kind === "wod" && !lines(b, u).some((l) => "qty" in l) && !FORMAT.test(title(b, u) + " " + text(b, u))) return "strength";
  return b.kind;
};

/** What to call a block that BTWB left without a usable name. */
export const heading = (b: Block, u: Units) => short(title(b, u)) || KIND[eff(b, u)] || "Workout";

export const sorted = (list: Block[], u: Units) => [...list].sort((a, b) => (ORDER[eff(a, u)] ?? 9) - (ORDER[eff(b, u)] ?? 9));
