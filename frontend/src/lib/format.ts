export const DAY_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
export const DAY_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

/** Parse YYYY-MM-DD as a local date (no timezone shift). */
export function parseDay(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function dayNum(iso: string): number {
  return parseDay(iso).getDate();
}

/** "Updated 5 min ago" style caption. */
export function ago(minutes: number | null): string {
  if (minutes === null) return "Not synced yet";
  if (minutes < 1) return "Updated just now";
  if (minutes < 60) return `Updated ${minutes} min ago`;
  return `Updated ${Math.round(minutes / 60)} h ago`;
}

export const isoToday = () => isoDay(new Date());

export function isoDay(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function mondayOf(iso: string): string {
  const d = parseDay(iso);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function addDays(iso: string, n: number): string {
  const d = parseDay(iso);
  d.setDate(d.getDate() + n);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** lb text for the lb toggle, kg text (already converted by the backend) otherwise. */
export const ruleText = (r: { type: string; exact_name: string | null }) => (r.exact_name ? `only “${r.exact_name}”` : `any ${r.type}`);

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "Sat 2 Jan" (day and month never split over two lines), with the year ("Sat 2 Jan 2027") when asked. */
export function fmtDay(iso: string, year = false): string {
  const d = parseDay(iso);
  return `${DAY_SHORT[(d.getDay() + 6) % 7]} ${d.getDate()}\u00a0${MONTHS[d.getMonth()]}${year ? " " + d.getFullYear() : ""}`;
}

export const monthName = (iso: string) => parseDay(iso).toLocaleDateString("en-GB", { month: "long" });

/** "21 – 27 Dec", or "28 Dec – 3 Jan" over two months. */
export function fmtWeek(first: string, last: string): string {
  const [a, b] = [first, last].map((d) => fmtDay(d).slice(4));
  return `${a.slice(-3) === b.slice(-3) ? dayNum(first) : a} – ${b}`;
}

/** Days from first to last, both included (same day = 1). */
export function daysIncluded(first: string, last: string): number {
  return Math.round((parseDay(last).getTime() - parseDay(first).getTime()) / 86400000) + 1;
}
