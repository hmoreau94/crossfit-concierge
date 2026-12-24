<script lang="ts">
  import { sw } from "./lib/sw";
  import { onMount } from "svelte";
  import { app } from "./lib/state.svelte";
  import { ago } from "./lib/format";
  import { pullToRefresh } from "./lib/pull";
  import Banners from "./components/Banners.svelte";
  import Auth from "./components/Auth.svelte";
  import Setup from "./components/Setup.svelte";
  import Help from "./components/Help.svelte";
  import Profile from "./components/Profile.svelte";
  import Away from "./components/Away.svelte";
  import Today from "./tabs/Today.svelte";
  import Schedule from "./tabs/Schedule.svelte";
  import Wod from "./tabs/Wod.svelte";

  let profile = $state(false);
  let help = $state(false);
  let main = $state<HTMLElement>();
  let pull = $state({ px: 0, busy: false });
  /** The tab names live here only: a rename is one line. */
  const TAB_LABELS = { today: "Today", schedule: "Schedule", wod: "WOD" } as const;
  const tabs = [
    { k: "today", icon: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>' },
    { k: "schedule", icon: '<rect x="3" y="5" width="18" height="16" rx="4"/><path d="M8 3v4M16 3v4M3 10h18"/>' },
    { k: "wod", icon: '<path d="M3 10v4M7 7v10M17 7v10M21 10v4M7 12h10"/>' },
  ] as const;

  const dot = $derived(app.offline ? "warn" : app.health?.level === "ok" || !app.health ? "" : app.health.level);
  const dotLabel = $derived(dot === "bad" ? "needs attention" : dot === "warn" ? "delayed" : "all good");
  const today = () => new Date(app.now).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
  // Offline, the saved age is the age at saving time: the banner says it instead.
  const caption = $derived(app.tab === "today" ? today() : app.tab === "schedule" && app.week && !app.offline ? ago(app.week.age_minutes) : "");

  /** The invite or password reset link the app was opened with, until it is used or put aside. */
  const readLink = () => location.hash.match(/^#\/(invite|reset)\/([\w-]+)/);
  let link = $state.raw(readLink());
  function dropLink() { history.replaceState(null, "", location.pathname); link = null; }
  const initial = $derived((app.me?.name ?? "?").slice(0, 1).toUpperCase());

  // The tabs share one scroller: each one opens at its top, and tapping the current tab goes back up.
  $effect(() => { if (app.tab && main) main.scrollTop = 0; });
  function goTab(k: typeof app.tab) {
    if (k === app.tab) main?.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    app.tab = k;
  }

  onMount(() => {
    app.start();
    const clock = setInterval(() => (app.now = Date.now()), 30_000);
    const back = () => app.resume();
    // Coming back to the app (unlock the phone, switch apps): refresh, and look for a new version.
    const resume = () => {
      if (document.visibilityState !== "visible") return;
      app.resume();
      sw()?.getRegistration().then((r) => r?.update()).catch(() => {});
    };
    window.addEventListener("online", back);
    document.addEventListener("visibilitychange", resume);
    return () => {
      clearInterval(clock);
      window.removeEventListener("online", back);
      document.removeEventListener("visibilitychange", resume);
    };
  });
</script>

<svelte:window onhashchange={() => (link = readLink())} />

{#if app.me === undefined}
  <div id="app" class="auth"><p class="s">{app.offline ? "You’re offline. Reconnect to sign in." : "Loading…"}</p></div>
{:else if !app.me || link?.[1] === "reset"}<!-- a reset link also works where the member is still signed in: they may be locked out of the Home Screen app -->
  {#key link}<Auth code={link?.[2]} reset={link?.[1] === "reset"} ondone={dropLink} />{/key}
{:else if !app.setupDone() && (app.health || !app.loading)}
  <Setup />
{:else}
<div id="app">
  <header>
    <div>
      <h1>{TAB_LABELS[app.tab]}</h1>
      <div class={["cap", app.tab === "schedule" && app.week?.stale && "stale"]}>{caption}</div>
    </div>
    <div class="hbtns">
    <button class="avatar help" aria-label="Help for this screen" onclick={() => (help = true)}>?</button>
    <button class="avatar" aria-label="Profile and status: {dotLabel}" onclick={() => (profile = true)}>
      {initial}{#if dot}<span class="dot {dot}" aria-hidden="true">!</span>{/if}
    </button>
    </div>
  </header>

  <div class={["ptr", pull.busy && "busy"]} style:height="{pull.px}px" style:transition={pull.px && !pull.busy ? "none" : null} aria-hidden="true">
    <span class="spin" style:opacity={Math.min(1, pull.px / 70)} style:transform="rotate({pull.px * 4}deg)"></span>
  </div>
  <main bind:this={main} {@attach pullToRefresh({ onrefresh: () => app.pullRefresh(), onpull: (px, busy) => (pull = { px, busy }) })}>
    <Banners />
    {#if app.tab === "today"}<Today />{:else if app.tab === "schedule"}<Schedule />{:else}<Wod />{/if}
  </main>

  <nav aria-label="Main">
    {#each tabs as t}
      <button class={[app.tab === t.k && "on"]} aria-current={app.tab === t.k ? "page" : undefined} onclick={() => goTab(t.k)}>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{@html t.icon}</svg>
        {TAB_LABELS[t.k]}
      </button>
    {/each}
  </nav>

  {#if help}<Help tab={app.tab} onclose={() => (help = false)} />{/if}
  {#if app.awayOpen}<Away onclose={() => (app.awayOpen = false)} />{/if}
  {#if profile}<Profile onclose={() => (profile = false)} />{/if}
  <div class={["toast", app.toastOn && "on"]} role="status" aria-live="polite" aria-atomic="true">{app.toastText}</div>
</div>
{/if}
