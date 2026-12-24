// Small shared state: the data each tab shows, loaded once and refreshed after changes.
import { api, ApiError, net } from "./api";
import { clearData, sw } from "./sw";
import { isoDay, mondayOf } from "./format";
import type { Health, Me, Pause, Rule, Timetable, Week, WodDay } from "./types";

/** A week of workouts is shown from memory this long before the next visit to a tab asks the server again. */
const WOD_FRESH_MS = 5 * 60_000;

class Store {
  tab = $state<"today" | "schedule" | "wod">("today");
  /** Schedule tab: what is coming up, or the classes booked every week. Starts on the weekly list while there are none. */
  scheduleView = $state<"up" | "wk">("up");
  /** The Away sheet can be opened from the banner, the Schedule tab and Profile: one flag, one sheet (mounted in App). */
  awayOpen = $state(false);
  /** Open the class picker when the Schedule tab shows (first-run setup ends there). */
  openPicker = $state(false);
  /** A day the WOD tab should open on (set by Today's "Tomorrow and the week"). */
  wodOpenOn: string | null = null;
  wodView = $state<"day" | "week">("day");
  /** undefined: not asked yet. null: signed out. */
  private user = $state<Me | null | undefined>(undefined);
  get me() { return this.user; }
  /** Remembered on this phone, so the saved schedule can open without a connection. */
  set me(m: Me | null | undefined) {
    this.user = m;
    if (m) localStorage.setItem("me", JSON.stringify(m));
    else localStorage.removeItem("me");
  }
  /** Goes up when a session ends: answers asked for before that are dropped. */
  private epoch = 0;
  rules = $state<Rule[]>([]);
  pause = $state<Pause>({ state: "none", from: null, to: null });
  week = $state<Week | null>(null);
  timetable = $state<Timetable | null>(null);
  health = $state<Health | null>(null);
  loading = $state(true);
  /** Workouts by week (keyed by the Monday): kept between tab visits so switching tabs shows them at once. */
  wodWeeks = $state<Record<string, { days: WodDay[]; at: number }>>({});
  private wodBusy = new Map<string, Promise<void>>();
  /** Requests are numbered. Per week, the number of the newest answer shown: an older answer that arrives late must not overwrite it,
   *  but it is still used when the newer request failed. After a sign-out nothing numbered before it is shown. */
  private wodApplied = new Map<string, number>();
  private wodCount = 0;
  private wodFloor = 0;
  /** The week the WOD tab last showed: pull to refresh checks it again whichever week it is. */
  wodShown: string | null = null;
  private lastPull = 0;
  /** One clock for every screen (kept by App, and set when the app is opened again): iOS can keep the page open overnight. */
  now = $state(Date.now());
  today = $derived(isoDay(new Date(this.now)));
  offline = $state(false);
  /** A new service worker is installed and waiting. */
  updateReady = $state(false);
  toastText = $state("");
  toastOn = $state(false);
  level = $state(localStorage.getItem("level") ?? "Rx");
  /** Metric (kg, m, cm) or imperial (lb, ft, in). Older installs stored "kg" or "lb". */
  units = $state<"metric" | "imperial">(localStorage.getItem("units") === "lb" || localStorage.getItem("units") === "imperial" ? "imperial" : "metric");
  /** Set once the person has been through (or skipped) the first-run steps. */
  private setup = $state(localStorage.getItem("setup") === "1");
  hintsSeen = $state<string[]>(JSON.parse(localStorage.getItem("hints") ?? "[]"));
  private toastTimer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    net.report = (offline) => (this.offline = offline);
  }

  toast(text: string) {
    this.toastText = text;
    this.toastOn = true;
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => {
      this.toastOn = false;
      this.toastTimer = setTimeout(() => (this.toastText = ""), 300);  // keep the words while it fades out
    }, Math.max(2600, text.length * 70));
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

  wodDay(date: string): WodDay | null {
    return this.wodWeeks[mondayOf(date)]?.days.find((d) => d.date === date) ?? null;
  }

  /** Load a week of workouts unless a recent copy is in memory. Shows the old copy meanwhile; `recheck` also asks the gym site again about days not published yet. */
  loadWod(start: string, recheck = false): Promise<void> {
    const have = this.wodWeeks[start];
    if (!recheck && have && Date.now() - have.at < WOD_FRESH_MS) return Promise.resolve();
    const running = this.wodBusy.get(start);
    if (running && !recheck) return running;
    const seq = ++this.wodCount;
    const p = (async () => {
      const w = await this.guard(() => api.wod(start, 7, recheck));
      if (!w || seq <= Math.max(this.wodFloor, this.wodApplied.get(start) ?? 0)) return;  // failed, or a newer answer (or a sign-out) came first
      this.wodApplied.set(start, seq);
      this.wodWeeks[start] = { days: w.days, at: Date.now() };
    })().finally(() => { if (this.wodBusy.get(start) === p) this.wodBusy.delete(start); });
    this.wodBusy.set(start, p);
    return p;
  }

  /** This week and the week on the WOD tab (even if its first load failed): two requests at most, however many weeks were browsed. */
  private refreshWod(recheck: boolean): Promise<unknown> {
    const weeks = new Set([mondayOf(this.today)]);
    if (this.wodShown) weeks.add(this.wodShown);
    return Promise.all([...weeks].map((w) => this.loadWod(w, recheck)));
  }

  /** Run a request; on failure show the plain-language message. */
  async guard<T>(fn: () => Promise<T>): Promise<T | undefined> {
    try {
      return await fn();
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.status === 401 && this.me) { await this.endSession(); return undefined; }  // session ended: back to sign-in
        this.toast(e.title + ". " + e.message);
      }
      return undefined;
    }
  }

  async start() {
    try {
      const s = await api.session();
      if (s.authenticated) this.me = s;
      else await this.endSession();
    } catch {
      this.offline = true;
      const last = localStorage.getItem("me");  // open the saved copy; the first answer from the server checks the session again
      if (last) this.me = JSON.parse(last);
    }
    if (this.me) await this.loadAll();
    else this.loading = false;
  }

  /** Refresh when the phone is back online or the app is opened again. Nothing to do on the sign-in screen. */
  async resume() {
    this.now = Date.now();
    if (this.me) await this.loadAll();
    else if (this.me === undefined) await this.start();
  }

  /** First visit: what loaded before the service worker took over was not saved on the phone. Ask again, workouts included. */
  async saveForOffline() {
    this.wodBusy.clear();
    for (const w of Object.values(this.wodWeeks)) w.at = 0;
    await this.resume();
  }

  /** Screen state belongs to the session: the next person starts on Today with nothing open. */
  resetUi() { this.tab = "today"; this.scheduleView = "up"; this.wodView = "day"; this.awayOpen = false; this.openPicker = false; }

  /** Forget everything that belongs to the last user, however the session ended (a phone can be shared). */
  private async endSession() {
    this.epoch++;
    this.me = null;
    this.rules = []; this.week = null; this.health = null; this.timetable = null; this.wodWeeks = {};
    this.wodFloor = this.wodCount; this.wodApplied.clear(); this.wodBusy.clear(); this.wodShown = null;  // answers still on their way are dropped
    this.pause = { state: "none", from: null, to: null };
    this.resetUi();
    await clearData();
  }

  async signOut() {
    try {
      await this.guard(api.logout);
    } finally {  // even when the server call fails: the next person on this phone must not see this account's data
      await this.endSession();
    }
  }

  async loadAll(recheckWod = false) {
    this.loading = true;
    const epoch = this.epoch;
    const wod = this.refreshWod(recheckWod);  // in the background: the tabs that show it have their own placeholder
    const [rules, pause, week, timetable, health] = await Promise.all([
      this.guard(api.rules), this.guard(api.pause), this.guard(api.week), this.guard(api.timetable), this.guard(api.health),
    ]);
    if (epoch !== this.epoch) return void (this.loading = false);
    if (rules) this.rules = rules;
    if (pause) this.pause = pause;
    if (week) this.week = week;
    if (timetable) this.timetable = timetable;
    if (health) this.health = health;
    this.loading = false;
    await wod;
  }

  /** Manual refresh: reload everything (the week request also syncs with Deciplus, read-only). */
  async pullRefresh() {
    if (Date.now() - this.lastPull < 5000) return;  // ignore rapid repeat pulls
    this.lastPull = Date.now();
    await this.loadAll(true);
    this.toast(this.offline ? "You’re offline. Showing saved data." : "Up to date");
  }

  async reloadRules() {
    const epoch = this.epoch;
    const [rules, week] = await Promise.all([this.guard(api.rules), this.guard(api.week)]);
    if (epoch !== this.epoch) return;
    if (rules) this.rules = rules;
    if (week) this.week = week;
  }
}

export const app = new Store();
