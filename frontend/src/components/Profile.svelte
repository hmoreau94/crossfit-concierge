<script lang="ts">
  import Sheet from "./Sheet.svelte";
  import { app } from "../lib/state.svelte";
  let { onclose }: { onclose: () => void } = $props();
  const h = $derived(app.health);
  const tone = $derived(h?.level === "ok" || !h ? "ok" : h.level);
</script>

<Sheet {onclose}>
  <h2>Profile</h2>
  <div class="banner {tone}" style="margin:8px 0">
    <div><b>{h?.title ?? "Checking…"}</b>{h?.message ?? (h?.last_sync ? "Last sync " + new Date(h.last_sync).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "")}</div>
  </div>
  <div class="card">
    <div class="row"><div class="grow t">Default level</div><div class="s">{app.level}</div></div>
    <div class="row"><div class="grow t">Units</div><div class="s">{app.units}</div></div>
    <div class="row"><div class="grow"><div class="t">Notifications</div><div class="s">Coming soon</div></div></div>
  </div>
  <button class="btn g" onclick={onclose}>Close</button>
</Sheet>
