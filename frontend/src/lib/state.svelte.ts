// Small shared state: the data each tab shows, loaded once and refreshed after changes.
import { api, ApiError } from "./api";
import { sw } from "./sw";
import type { Health, Me, Pause, Rule, Timetable, Week } from "./types";

class Store {
  tab = $state<"t" | "w" | "c" | "o">("t");
  /** undefined: not asked yet. null: signed out. */
  me = $state<Me | null | undefined>(undefined);
  rules = $state<Rule[]>([]);
  pause = $state<Pause>({ state: "none", from: null, to: null });
  week = $state<Week | null>(null);
  timetable = $state<Timetable | null>(null);
  health = $state<Health | null>(null);
  loading = $state(true);
  /** Bumped by a manual pull-to-refresh so tabs with their own data (WOD) reload too. */
  refreshTick = $state(0);
  private lastPull = 0;
  offline = $state(false);
  /** A new service worker is installed and waiting. */
  updateReady = $state(false);
  toastText = $state("");
  level = $state(localStorage.getItem("level") ?? "Rx");
  /** Metric (kg, m, cm) or imperial (lb, ft, in). Older installs stored "kg" or "lb". */
  units = $state<"metric" | "imperial">(localStorage.getItem("units") === "lb" || localStorage.getItem("units") === "imperial" ? "imperial" : "metric");
  /** Set once the person has been through (or skipped) the first-run steps. */
  private setup = $state(localStorage.getItem("setup") === "1");
  hintsSeen = $state<string[]>(JSON.parse(localStorage.getItem("hints") ?? "[]"));
  private toastTimer: ReturnType<typeof setTimeout> | undefined;

  toast(text: string) {
    this.toastText = text;
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => (this.toastText = ""), Math.max(2600, text.length * 70));
  }

  /** Ask the waiting service worker to take over; the page reloads when it does. */
  async applyUpdate() {
    const reg = await sw()?.getRegistration();
    reg?.waiting?.postMessage("SKIP_WAITING");
  }

  /** Existing members (connected, with rules) never see the first-run steps. */
  setupDone(): boolean {
    return this.setup || (!!this.me?.has_deciplus && this.rules.length > 0);
  }

  finishSetup() {
    this.setup = true;
    localStorage.setItem("setup", "1");
  }

  dismissHint(id: string) {
    this.hintsSeen = [...this.hintsSeen, id];
    localStorage.setItem("hints", JSON.stringify(this.hintsSeen));
  }

  setLevel(l: string) {
    this.level = l;
    localStorage.setItem("level", l);
  }

  setUnits(u: "metric" | "imperial") {
    this.units = u;
    localStorage.setItem("units", u);
  }

  /** Run a request; on failure show the plain-language message and track offline state. */
  async guard<T>(fn: () => Promise<T>): Promise<T | undefined> {
    try {
      const out = await fn();
      this.offline = false;
      return out;
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.offline) this.offline = true;
        if (e.status === 401 && this.me) { this.me = null; return undefined; }  // session ended: back to sign-in
        this.toast(e.title + ". " + e.message);
      }
      return undefined;
    }
  }

  async start() {
    try {
      const s = await api.session();
      this.me = s.authenticated ? s : null;
    } catch {
      this.offline = true; // keep the cached app usable; the session is checked again when we are back
      this.me = undefined;
    }
    if (this.me) await this.loadAll();
    else this.loading = false;
  }

  /** Forget everything that belongs to the last user (a phone can be shared). */
  async signOut() {
    try {
      await this.guard(api.logout);
    } finally {  // even when the server call fails: the next person on this phone must not see this account's data
      this.me = null;
      this.rules = []; this.week = null; this.health = null; this.timetable = null;
      this.pause = { state: "none", from: null, to: null };
      if ("caches" in window) await caches.delete("data-v2");
    }
  }

  async loadAll() {
    this.loading = true;
    const [rules, pause, week, timetable, health] = await Promise.all([
      this.guard(api.rules), this.guard(api.pause), this.guard(api.week), this.guard(api.timetable), this.guard(api.health),
    ]);
    if (rules) this.rules = rules;
    if (pause) this.pause = pause;
    if (week) this.week = week;
    if (timetable) this.timetable = timetable;
    if (health) this.health = health;
    this.loading = false;
  }

  /** Manual refresh: reload everything (the week request also syncs with Deciplus, read-only). */
  async pullRefresh() {
    if (Date.now() - this.lastPull < 5000) return;  // ignore rapid repeat pulls
    this.lastPull = Date.now();
    await this.loadAll();
    this.refreshTick++;
    this.toast(this.offline ? "You’re offline. Showing saved data." : "Up to date");
  }

  async reloadRules() {
    const [rules, week] = await Promise.all([this.guard(api.rules), this.guard(api.week)]);
    if (rules) this.rules = rules;
    if (week) this.week = week;
  }
}

export const app = new Store();
