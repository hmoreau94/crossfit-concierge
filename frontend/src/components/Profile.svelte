<script lang="ts">
  import Sheet from "./Sheet.svelte";
  import Connect from "./Connect.svelte";
  import UnitsPicker from "./UnitsPicker.svelte";
  import { api } from "../lib/api";
  import type { Admin } from "../lib/types";
  import { app } from "../lib/state.svelte";
  import { LEVELS } from "../lib/levels";
  import { addToCalendar, copyCalendarLink, preloadCalendar } from "../lib/calendar";
  let { onclose }: { onclose: () => void } = $props();
  const h = $derived(app.health);
  const tone = $derived(h?.level === "ok" || !h ? "ok" : h.level);
  let admin = $state<Admin | null>(null);
  let inviteEmail = $state("");
  let link = $state("");
  let current = $state("");
  let next = $state("");
  let view = $state<"main" | "connect" | "password" | "units">("main");

  $effect(() => { preloadCalendar(); });
  $effect(() => { if (app.me?.is_admin) api.admin().then((a) => (admin = a)).catch(() => {}); });

  async function invite(e: Event) {
    e.preventDefault();
    const r = await app.guard(() => api.newInvite(inviteEmail));
    if (r) { link = r.url; inviteEmail = ""; admin = await api.admin(); }
  }
  async function share() {
    if (navigator.share) await navigator.share({ title: "Crossfit Concierge", url: link }).catch(() => {});
    else { await navigator.clipboard?.writeText(link); app.toast("Link copied."); }
  }
  async function revoke(code: string) { await app.guard(() => api.revokeInvite(code)); admin = await api.admin(); }
  async function remove(id: number, name: string) {
    if (!confirm("Remove " + name + " and everything saved for them?")) return;
    await app.guard(() => api.removeUser(id)); admin = await api.admin();
  }
  async function forget() {
    if (!confirm("Forget your Deciplus login? Your rules stay, but nothing is booked until you connect again.")) return;
    await app.guard(api.forgetDeciplus);
    app.me = (await api.session()) as typeof app.me;
    await app.loadAll();
  }
  async function pw(e: Event) {
    e.preventDefault();
    const ok = await app.guard(async () => { await api.changePassword(current, next); return true; });
    if (ok) { current = next = ""; view = "main"; app.toast("Password changed. Other devices are signed out."); }
  }
  async function out() { await app.signOut(); onclose(); }
</script>

<Sheet {onclose}>
  {#if view === "connect"}
    <Connect onclose={() => (view = "main")} />
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else if view === "units"}
    <h2>Measurement system</h2>
    <UnitsPicker />
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else if view === "password"}
    <form onsubmit={pw}>
      <h2>Change password</h2>
      <label>Current password<input type="password" bind:value={current} autocomplete="current-password" required /></label>
      <label>New password (10+ characters)<input type="password" bind:value={next} autocomplete="new-password" minlength="10" required /></label>
      <button class="btn">Change password</button>
    </form>
    <button class="btn g" onclick={() => (view = "main")}>Back</button>
  {:else}
    <h2>{app.me?.name}</h2>
    <div class="s">{app.me?.email}</div>
    <div class="banner {tone}" style="margin:8px 0">
      <div><b>{h?.title ?? "Checking…"}</b>{h?.message ?? (h?.last_sync ? "Last sync " + new Date(h.last_sync).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "")}</div>
    </div>
    <div class="card">
      <div class="row"><div class="grow"><div class="t">Deciplus</div><div class="s">{app.me?.has_deciplus ? app.me.deciplus_email : "Not connected"}</div></div>
        <button class="btn g sm" onclick={() => (view = "connect")}>{app.me?.has_deciplus ? "Change" : "Connect"}</button></div>
      <div class="row" style="flex-wrap:wrap"><div class="grow"><div class="t">Your level</div><div class="s">Saved on this phone</div></div></div>
      <div class="chips" role="group" aria-label="Level">
        {#each LEVELS as l (l)}<button class={["chip", app.level === l && "on"]} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
      </div>
      <button class="row" onclick={() => (view = "units")}><div class="grow"><div class="t">Measurement system</div><div class="s">{app.units === "metric" ? "Metric (kg, m)" : "Imperial (lb, ft)"}</div></div><span class="s" aria-hidden="true">›</span></button>
      <div class="row"><div class="grow"><div class="t">Calendar</div><div class="s">Your booked classes in Apple or Google Calendar</div></div>
        <button class="btn sm" onclick={addToCalendar}>Add</button><button class="btn g sm" onclick={copyCalendarLink}>Copy link</button></div>
      <div class="row"><div class="grow"><div class="t">Notifications</div><div class="s">Coming soon</div></div></div>
    </div>
    {#if app.me?.is_admin && admin}
      <div class="card">
        <div class="row"><div class="grow t">Members</div></div>
        {#each admin.users as u}
          <div class="row"><div class="grow"><div class="t">{u.name}{u.is_admin ? " (admin)" : ""}</div><div class="s">{u.email} · {u.has_deciplus ? "connected" : "no Deciplus yet"}</div></div>
            {#if u.id !== app.me.id}<button class="btn g sm" onclick={() => remove(u.id, u.name)}>Remove</button>{/if}</div>
        {/each}
        {#each admin.invites as i}
          <div class="row"><div class="grow"><div class="t">{i.email}</div><div class="s">Invite waiting</div></div><button class="btn g sm" onclick={() => revoke(i.code)}>Cancel</button></div>
        {/each}
        <form class="row" onsubmit={invite}><input type="email" placeholder="friend@email.com" bind:value={inviteEmail} required /><button class="btn sm">Invite</button></form>
        {#if link}<div class="row"><div class="grow s" style="word-break:break-all">{link}</div><button class="btn sm" onclick={share}>Share</button></div>{/if}
      </div>
    {/if}
    <button class="btn g" onclick={() => (view = "password")}>Change password</button>
    {#if app.me?.has_deciplus}<button class="btn g" onclick={forget}>Forget my Deciplus login</button>{/if}
    <button class="btn g" onclick={out}>Sign out</button>
    <button class="btn g" onclick={onclose}>Close</button>
  {/if}
</Sheet>
