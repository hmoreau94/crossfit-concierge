<script lang="ts">
  import { tick } from "svelte";
  import Sheet from "./Sheet.svelte";
  import Connect from "./Connect.svelte";
  import HomeScreen from "./HomeScreen.svelte";
  import WorkoutControls from "./WorkoutControls.svelte";
  import { api } from "../lib/api";
  import type { Admin } from "../lib/types";
  import { app } from "../lib/state.svelte";
  import { fmtDay } from "../lib/format";
  import { LEVEL_HELP } from "../lib/levels";
  import { installed } from "../lib/install";
  import { shareText } from "../lib/share";
  import { addToCalendar, copyCalendarLink, preloadCalendar } from "../lib/calendar";
  let { onclose }: { onclose: () => void } = $props();
  const h = $derived(app.health);
  const tone = $derived(h?.level === "ok" || !h ? "ok" : h.level);
  let admin = $state<Admin | null>(null);
  let inviteEmail = $state("");
  /** The one-time link just made, for an invite or a new password. */
  let link = $state<{ title: string; url: string; message: string } | null>(null);
  let shareBtn: HTMLElement | undefined = $state();
  let current = $state("");
  let next = $state("");
  let view = $state<"main" | "connect" | "password" | "members" | "calendar" | "home">("main");
  let heading: HTMLElement | undefined = $state();
  let first = true;
  // Each sub-view replaces the button that opened it: put focus on its heading so it isn't lost behind the sheet.
  $effect(() => { view; if (first) { first = false; return; } tick().then(() => heading?.focus()); });

  $effect(() => { preloadCalendar(); });
  $effect(() => { if (app.me?.is_admin) api.admin().then((a) => (admin = a)).catch(() => {}); });

  async function invite(e: Event) {
    e.preventDefault();
    const r = await app.guard(() => api.newInvite(inviteEmail));
    if (!r) return;
    inviteEmail = "";
    showLink("Invite for " + r.email, r.url, `Join me on Crossfit Concierge 🏋️\nIt books your weekly classes as soon as they open, and shows the workout of the day.\n\nHave your Deciplus email and password ready, then create your account here (the link works once, for 7 days):\n${r.url}`);
    admin = await api.admin();
  }
  async function reset(id: number, name: string) {
    const r = await app.guard(() => api.resetLink(id));
    if (r) showLink("New password link for " + name, r.url, `Here’s your link to choose a new Crossfit Concierge password (it works once, for 24 hours):\n${r.url}`);
  }
  /** The link shows under the list: focus its button, which also scrolls it into view. */
  async function showLink(title: string, url: string, message: string) {
    link = { title, url, message };
    await tick();
    shareBtn?.focus();
  }
  async function revoke(code: string) { link = null; await app.guard(() => api.revokeInvite(code)); admin = await api.admin(); }
  async function remove(id: number, name: string) {
    if (!confirm("Remove " + name + " and everything saved for them?")) return;
    link = null;
    await app.guard(() => api.removeUser(id)); admin = await api.admin();
  }
  async function forget() {
    if (!confirm("Forget your Deciplus login? Your weekly classes stay, but nothing is booked until you connect again.")) return;
    await app.guard(api.forgetDeciplus);
    const s = await app.guard(api.session);
    if (s?.authenticated) app.me = s;
    await app.loadAll();
  }
  async function pw(e: Event) {
    e.preventDefault();
    const ok = await app.guard(async () => { await api.changePassword(current, next); return true; });
    if (ok) { current = next = ""; view = "main"; app.toast("Password changed. Other devices are signed out."); }
  }
  function openAway() { onclose(); app.awayOpen = true; }
  async function out() { await app.signOut(); onclose(); }
</script>

<Sheet {onclose}>
  {#if view === "connect"}
    <Connect onclose={() => (view = "main")} />
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else if view === "calendar"}
    <h2 tabindex="-1" bind:this={heading}>Add to calendar</h2>
    <p class="s">Your booked classes show up in Apple or Google Calendar and stay up to date.</p>
    <button class="btn" onclick={addToCalendar}>Add to calendar</button>
    <button class="btn g" onclick={copyCalendarLink}>Copy link</button>
    <p class="s" style="margin-top:12px">On Android or Google Calendar, copy the link, then choose “From URL” when adding a calendar.</p>
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else if view === "home"}
    <h2 tabindex="-1" bind:this={heading}>Add to your Home Screen</h2>
    <p class="s" style="margin-bottom:14px">Open the app like any other, full screen, and see your schedule even offline.</p>
    <HomeScreen />
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else if view === "members"}
    <h2 tabindex="-1" bind:this={heading}>Members and invites</h2>
    {#if admin}
      <div class="card">
        {#each admin.users as u}
          <div class="row"><div class="grow"><div class="t">{u.name}{u.is_admin ? " (admin)" : ""}</div><div class="s">{u.email}</div><div class="s">{u.has_deciplus ? "Connected" : "No Deciplus yet"}</div>
            {#if u.id !== app.me?.id}<button class="link reset" aria-label="Reset password for {u.name}" onclick={() => reset(u.id, u.name)}>Reset password</button>{/if}</div>
            {#if u.id !== app.me?.id}<button class="btn g sm" onclick={() => remove(u.id, u.name)}>Remove</button>{/if}</div>
        {/each}
        {#each admin.invites as i}
          <div class="row"><div class="grow"><div class="t">{i.email}</div><div class="s">Invite waiting</div></div><button class="btn g sm" onclick={() => revoke(i.code)}>Cancel</button></div>
        {/each}
        <form class="row" onsubmit={invite}><input type="email" placeholder="friend@email.com" bind:value={inviteEmail} required /><button class="btn sm">Invite</button></form>
        {#if link}{const l = $derived(link)}<div class="row"><div class="grow"><div class="t">{l.title}</div><div class="s" style="word-break:break-all">{l.url}</div></div><button class="btn sm" bind:this={shareBtn} onclick={() => shareText(l.message, "Message copied.", "Could not share the link. Try again.")}>Share</button></div>{/if}
      </div>
    {/if}
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else if view === "password"}
    <form onsubmit={pw}>
      <h2 tabindex="-1" bind:this={heading}>Change password</h2>
      <label>Current password<input type="password" bind:value={current} autocomplete="current-password" required /></label>
      <label>New password (10+ characters)<input type="password" bind:value={next} autocomplete="new-password" minlength="10" required /></label>
      <button class="btn">Change password</button>
    </form>
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else}
    <div class="sheet-h"><div><h2 tabindex="-1" bind:this={heading}>{app.me?.name}</h2><div class="s">{app.me?.email}</div></div><button class="done" onclick={onclose}>Done</button></div>

    <div class="lbl sec"><span>Status</span></div>
    <div class="banner {tone}" style="margin:0 0 8px">
      <div><b>{h?.title ?? "Checking…"}</b>{h?.message ?? (h?.last_sync ? "Last sync " + new Date(h.last_sync).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "")}</div>
    </div>
    <details class="card tight">
      <summary>What does the dot on my initial mean?</summary>
      <ul class="legend">
        <li>No dot: everything works.</li>
        <li><span class="pill warn">Delayed</span> The gym site isn’t answering. We keep trying; nothing to do.</li>
        <li><span class="pill bad">Needs attention</span> Auto-booking is stopped, often because the Deciplus password changed. Fix it in Booking below.</li>
      </ul>
    </details>

    <div class="lbl sec"><span>Workouts</span></div>
    <div class="card" style="padding:14px"><WorkoutControls title="Level and units" /><p class="s">{LEVEL_HELP[app.level] ?? ""} Saved on this phone.</p></div>

    <div class="lbl sec"><span>Booking</span></div>
    <div class="card tight">
      <div class="row"><div class="grow"><div class="t">Deciplus</div><div class="s">{app.me?.has_deciplus ? app.me.deciplus_email : "Not connected"}</div></div>
        <button class="btn g sm" onclick={() => (view = "connect")}>{app.me?.has_deciplus ? "Change" : "Connect"}</button></div>
      <button class="row btnrow" onclick={openAway}><div class="grow"><div class="t">Away dates</div><div class="s">{app.pause.state !== "none" && app.pause.from && app.pause.to ? fmtDay(app.pause.from) + " to " + fmtDay(app.pause.to) : "None set"}</div></div><span class="s" aria-hidden="true">›</span></button>
      <button class="row btnrow" onclick={() => (view = "calendar")}><div class="grow"><div class="t">Add to calendar</div><div class="s">Your booked classes in Apple or Google Calendar</div></div><span class="s" aria-hidden="true">›</span></button>
      <div class="row"><div class="grow"><div class="t">Notifications</div><div class="s">Coming soon</div></div></div>
    </div>

    <div class="lbl sec"><span>Account</span></div>
    {#if !installed()}
      <div class="card tight"><button class="row btnrow" onclick={() => (view = "home")}><div class="grow"><div class="t">Add to your Home Screen</div><div class="s">Open it like any other app</div></div><span class="s" aria-hidden="true">›</span></button></div>
    {/if}
    <button class="btn g" style="margin-top:4px" onclick={() => (view = "password")}>Change password</button>
    <button class="btn g" onclick={out}>Sign out</button>
    {#if app.me?.has_deciplus}<button class="btn del" onclick={forget}>Forget my Deciplus login</button>{/if}

    {#if app.me?.is_admin}
      <div class="lbl sec"><span>Admin</span></div>
      <div class="card tight"><button class="row btnrow" onclick={() => (view = "members")}><div class="grow"><div class="t">Members and invites</div><div class="s">{admin ? admin.users.length + " members" : "Loading…"}</div></div><span class="s" aria-hidden="true">›</span></button></div>
    {/if}
  {/if}
</Sheet>
