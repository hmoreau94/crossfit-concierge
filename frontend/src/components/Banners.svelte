<script lang="ts">
  import { app } from "../lib/state.svelte";
  import { parseDay, DAY_SHORT } from "../lib/format";

  const backTxt = $derived.by(() => {
    if (!app.pause.until) return "";
    const d = parseDay(app.pause.until);
    return `${DAY_SHORT[(d.getDay() + 6) % 7]} ${d.getDate()}`;
  });
</script>

{#snippet warnIcon()}<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17v.5"/></svg>{/snippet}
{#snippet infoIcon()}<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.5"/></svg>{/snippet}

{#if app.updateReady}
  <div class="banner info" role="status">{@render infoIcon()}<div><b>Update available</b>A new version of the app is ready.<br /><button class="act" onclick={() => app.applyUpdate()}>Update now</button></div></div>
{/if}
{#if app.offline}
  <div class="banner grey" role="status">{@render infoIcon()}<div><b>You’re offline</b>Showing what you saved. Changes are disabled until you’re back.</div></div>
{/if}
{#if app.health?.state === "login"}
  <div class="banner bad" role="status">{@render warnIcon()}<div><b>{app.health.title}</b>{app.health.message ?? "Your Deciplus password may have changed. No classes will be booked until you fix it."}</div></div>
{:else if app.health?.state === "failed"}
  <div class="banner bad" role="status">{@render warnIcon()}<div><b>{app.health.title}</b>{app.health.message ?? "Auto-booking is not working right now."}</div></div>
{:else if app.health?.state === "retrying"}
  <div class="banner warn" role="status">{@render warnIcon()}<div><b>{app.health.title}</b>{app.health.message ?? "Deciplus isn’t answering. We’ll keep trying. Nothing for you to do."}</div></div>
{/if}
{#if app.health?.dry_run}
  <div class="banner info" role="status">{@render infoIcon()}<div><b>Practice mode</b>Nothing is booked for real yet. This shows what would happen.</div></div>
{/if}
{#if app.pause.paused}
  <div class="banner warn" role="status">{@render warnIcon()}<div><b>Auto-booking paused</b>Back on {backTxt}. Nothing will be booked until then.</div></div>
{/if}
