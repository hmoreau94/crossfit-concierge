<script lang="ts">
  import Sheet from "./Sheet.svelte";
  import { api } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { addDays, isoToday } from "../lib/format";
  let { onclose }: { onclose: () => void } = $props();

  let on = $state(app.pause.paused);
  let until = $state(app.pause.until ?? addDays(isoToday(), 7));

  async function save() {
    const out = await app.guard(() => api.setPause(on ? until : null));
    if (!out) return;
    app.pause = out;
    app.toast(out.paused ? "Paused until " + out.until : "Auto-booking is on");
    onclose();
    await app.reloadRules();
  }
</script>

<Sheet {onclose}>
  <h2>Holiday mode</h2>
  <div class="s">Pause all auto-booking until you’re back.</div>
  <div class="card row" style="box-shadow:none;margin-top:12px">
    <div class="grow t">Pause auto-booking</div>
    <button class="switch" role="switch" aria-checked={on} aria-label="Pause auto-booking" onclick={() => (on = !on)}></button>
  </div>
  {#if on}
    <label class="s" for="until" style="display:block;margin-top:8px">Back on</label>
    <input type="date" id="until" bind:value={until} min={addDays(isoToday(), 1)} />
  {/if}
  <button class="btn" disabled={app.offline} onclick={save}>Done</button>
</Sheet>
