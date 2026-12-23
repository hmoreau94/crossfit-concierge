// Shapes returned by the FastAPI backend (see concierge/schemas.py and the routes_*.py files).
export type Rule = { id: number; weekday: number; time: string; type: string; exact_name: string | null; enabled: boolean };
export type RuleIn = { weekday: number; time: string; type: string; exact_name?: string | null; enabled?: boolean };
/** The away period: first and last day are both included. */
export type Pause = { state: "none" | "upcoming" | "active"; from: string | null; to: string | null };
export type AwayClass = { session_id: number; date: string; time: string; name: string; type: string; status: "booked" | "waitlist"; reason?: string };
export type AwayPreview = { classes: AwayClass[]; dry_run: boolean };
export type AwayResult = Pause & { dry_run: boolean; cancelled: AwayClass[]; failed: AwayClass[]; would_cancel: AwayClass[] };
export type AwayIn = { from: string | null; to: string | null; cancel_bookings?: boolean };

export type EntryStatus = "booked" | "would_book" | "waitlist" | "would_waitlist" | "skipped" | "closed" | "paused" | "past" | "failed";
export type Entry = {
  status: EntryStatus; reason: string | null; note: string | null; time: string; type: string; name: string | null;
  session_id: number | null; capacity: number | null; booked: number | null; opens_at: string | null;
};
export type Day = { date: string; weekday: number; entries: Entry[] };
export type Week = {
  dry_run: boolean; engine_state: string; stale: boolean; last_sync: string | null; age_minutes: number | null;
  away: Pause; days: Day[];
};

export type TimetableClass = { type: string; names: string[]; capacity: number; hidden_by_default: boolean };
export type Timetable = { types: string[]; days: Record<string, { time: string; classes: TimetableClass[] }[]> };

export type Block = {
  kind: "wod" | "strength" | "skill" | "event" | string; name: string; text: string; levels: string[];
  text_metric: string; name_metric: string; text_imperial?: string; name_imperial?: string; variant?: string;
};
export type WodDay = {
  date: string; weekday: number; gym_closed: boolean; published: boolean; warmup?: string | null; stale?: boolean;
  blocks: Block[]; by_level: Record<string, Block[]>;
};
export type WodWeek = { track_id: number; units: string; days: WodDay[] };

export type Health = {
  ok: boolean; state: "ok" | "retrying" | "login" | "failed" | string; level: "ok" | "warn" | "bad" | string;
  title: string; message: string | null; dry_run: boolean; stale: boolean; last_sync: string | null;
};

export interface Me {
  authenticated: true;
  id: number;
  name: string;
  email: string;
  is_admin: boolean;
  has_deciplus: boolean;
  deciplus_email: string | null;
}

export interface Admin {
  users: { id: number; name: string; email: string; is_admin: boolean; has_deciplus: boolean; state: string | null }[];
  invites: { code: string; email: string | null; name: string | null; expires_at: string }[];
}
