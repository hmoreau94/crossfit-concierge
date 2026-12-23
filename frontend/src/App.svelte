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
  import Today from "./tabs/Today.svelte";
  import Week from "./tabs/Week.svelte";
  import Classes from "./tabs/Classes.svelte";
  import Wod from "./tabs/Wod.svelte";

  let profile = $state(false);
  let help = $state(false);
  let pull = $state({ px: 0, busy: false });
  const titles = { t: "Today", w: "This week", c: "My classes", o: "WOD" } as const;
  const tabs = [
    { k: "t", label: "Today", icon: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>' },
    { k: "w", label: "This week", icon: '<rect x="3" y="5" width="18" height="16" rx="4"/><path d="M8 3v4M16 3v4M3 10h18"/>' },
    { k: "c", label: "My classes", icon: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3.5 6 1 1 2-2M3.5 12l1 1 2-2M3.5 18l1 1 2-2"/>' },
    { k: "o", label: "WOD", icon: '<path d="M3 10v4M7 7v10M17 7v10M21 10v4M7 12h10"/>' },
  ] as const;

  const dot = $derived(app.offline ? "warn" : app.health?.level === "ok" || !app.health ? "" : app.health.level);
  const caption = $derived(app.offline ? "Offline: showing saved data" : app.week ? ago(app.week.age_minutes) : "");

  const inviteCode = $derived.by(() => location.hash.match(/^#\/invite\/([\w-]+)/)?.[1] ?? null);
  const initial = $derived((app.me?.name ?? "?").slice(0, 1).toUpperCase());

  onMount(() => {
    app.start();
    const back = () => (app.me === undefined ? app.start() : app.loadAll());
    // Coming back to the app (unlock the phone, switch apps): refresh, and look for a new version.
    const resume = () => {
      if (document.visibilityState !== "visible") return;
      if (app.me) app.loadAll();
      sw()?.getRegistration().then((r) => r?.update()).catch(() => {});
    };
    window.addEventListener("online", back);
    document.addEventListener("visibilitychange", resume);
    return () => {
      window.removeEventListener("online", back);
      document.removeEventListener("visibilitychange", resume);
    };
  });
</script>

{#if app.me === undefined}
  <div id="app" class="auth"><p class="s">{app.offline ? "You’re offline. Reconnect to sign in." : "Loading…"}</p></div>
{:else if !app.me}
  <Auth code={inviteCode} />
{:else if !app.setupDone() && (app.health || !app.loading)}
  <Setup />
{:else}
<div id="app">
  <header>
    <div>
      <h1>{titles[app.tab]}</h1>
      <div class={["cap", (app.offline || app.week?.stale) && "stale"]}>{caption}</div>
    </div>
    <div class="hbtns">
    <button class="avatar help" aria-label="Help for this screen" onclick={() => (help = true)}>?</button>
    <button class="avatar" aria-label="Profile and status" onclick={() => (profile = true)}>
      {initial}<span class="dot {dot}" aria-hidden="true"></span>
    </button>
    </div>
  </header>

  <div class={["ptr", pull.busy && "busy"]} style:height="{pull.px}px" aria-hidden="true">
    <span class="spin" style:opacity={Math.min(1, pull.px / 70)} style:transform="rotate({pull.px * 4}deg)"></span>
  </div>
  <main {@attach pullToRefresh({ onrefresh: () => app.pullRefresh(), onpull: (px, busy) => (pull = { px, busy }) })}>
    <Banners />
    {#if app.tab === "t"}<Today />{:else if app.tab === "w"}<Week />{:else if app.tab === "c"}<Classes />{:else}<Wod />{/if}
  </main>

  <nav aria-label="Main">
    {#each tabs as t}
      <button class={[app.tab === t.k && "on"]} aria-current={app.tab === t.k ? "page" : undefined} onclick={() => (app.tab = t.k)}>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{@html t.icon}</svg>
        {t.label}
      </button>
    {/each}
  </nav>

  {#if help}<Help tab={app.tab} onclose={() => (help = false)} />{/if}
  {#if profile}<Profile onclose={() => (profile = false)} />{/if}
  <div class={["toast", app.toastText && "on"]} role="status" aria-live="polite" aria-atomic="true">{app.toastText}</div>
</div>
{/if}
