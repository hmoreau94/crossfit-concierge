import type { AwayIn, AwayPreview, AwayResult, Health, Me, Admin, Pause, Rule, RuleIn, Timetable, Week, WodWeek } from "./types";

/** An API error in the backend's single format: a short title and one plain sentence. */
export class ApiError extends Error {
  constructor(public status: number, public code: string, public title: string, message: string, public field: string | null = null) {
    super(message);
  }
  get offline() {
    return this.code === "offline";
  }
}

/** Told after every request whether the server could not be reached (a saved copy or nothing came back). Set by the store. */
export const net = { report: (_offline: boolean) => {} };
/** Gateway errors from the tunnel: the server is down. Keep in step with public/sw.js. */
const unreachable = (s: number) => s === 502 || s === 504 || (s >= 520 && s <= 530);

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { method, headers: body ? { "content-type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined });
  } catch {
    net.report(true);
    throw new ApiError(0, "offline", "You’re offline", "Check your connection and try again.");
  }
  net.report(res.headers.has("x-saved-copy") || unreachable(res.status));
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const e = data?.error;
    throw new ApiError(res.status, e?.code ?? "http_error", e?.title ?? "Something went wrong", e?.message ?? "Please try again.", e?.field ?? null);
  }
  return data as T;
}

export const api = {
  rules: () => call<Rule[]>("GET", "/api/rules"),
  addRule: (r: RuleIn) => call<Rule>("POST", "/api/rules", r),
  patchRule: (id: number, r: Partial<RuleIn>) => call<Rule>("PATCH", "/api/rules/" + id, r),
  deleteRule: (id: number) => call<void>("DELETE", "/api/rules/" + id),
  pause: () => call<Pause>("GET", "/api/pause"),
  awayPreview: (from: string, to: string) => call<AwayPreview>("GET", `/api/pause/preview?from=${from}&to=${to}`),
  setAway: (body: AwayIn) => call<AwayResult>("PUT", "/api/pause", body),
  week: () => call<Week>("GET", "/api/week"),
  timetable: () => call<Timetable>("GET", "/api/timetable"),
  wod: (start: string, days = 7, recheck = false) => call<WodWeek>("GET", `/api/wod?start=${start}&days=${days}${recheck ? "&recheck=true" : ""}`),
  health: () => call<Health>("GET", "/api/health"),
  session: () => call<Me | { authenticated: false }>("GET", "/api/session"),
  login: (email: string, password: string) => call<Me>("POST", "/api/login", { email, password }),
  logout: () => call<void>("POST", "/api/logout"),
  invite: (code: string) => call<{ email: string | null; name: string | null; reset: boolean }>("GET", "/api/invites/" + code),
  accept: (code: string, b: { name: string; password: string; email?: string }) => call<Me>("POST", `/api/invites/${code}/accept`, b),
  setDeciplus: (email: string, password: string) => call<Me>("POST", "/api/me/deciplus", { email, password }),
  forgetDeciplus: () => call<void>("DELETE", "/api/me/deciplus"),
  changePassword: (current: string, next: string) => call<void>("POST", "/api/me/password", { current, new: next }),
  admin: () => call<Admin>("GET", "/api/admin/users"),
  newInvite: (email: string) => call<{ url: string; code: string; email: string }>("POST", "/api/admin/invites", { email }),
  revokeInvite: (code: string) => call<void>("DELETE", "/api/admin/invites/" + code),
  resetLink: (id: number) => call<{ url: string }>("POST", `/api/admin/users/${id}/reset`),
  removeUser: (id: number) => call<void>("DELETE", "/api/admin/users/" + id),
  calendar: () => call<{ url: string }>("GET", "/api/calendar"),
};
