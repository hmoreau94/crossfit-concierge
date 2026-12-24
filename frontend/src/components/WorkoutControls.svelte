<script lang="ts">
  import { app } from "../lib/state.svelte";
  import { LEVELS } from "../lib/levels";
  // Level and units: the same two choices on Today, WOD and Profile, kept in the shared store.
  let { title = "" }: { title?: string } = $props();
  // The row scrolls: bring the chosen level into view, clear of the fade at the edge.
  function showChosen(el: HTMLElement) {
    const on = app.level && el.querySelector<HTMLElement>(".on");
    if (on) el.scrollLeft = on.offsetLeft - el.offsetLeft - 28;
  }
</script>

<div class="wc">
  <div class="wc-top">
    <span class="wc-t">{title}</span>
    <div class="seg sm" role="group" aria-label="Units">
      <button class={[app.units === "metric" && "on"]} aria-pressed={app.units === "metric"} onclick={() => app.setUnits("metric")}>kg</button>
      <button class={[app.units === "imperial" && "on"]} aria-pressed={app.units === "imperial"} onclick={() => app.setUnits("imperial")}>lb</button>
    </div>
  </div>
  <div class="chips tight flt" role="group" aria-label="Level" {@attach showChosen} onscroll={(e) => e.currentTarget.classList.toggle("scrolled", e.currentTarget.scrollLeft > 0)}>
    {#each LEVELS as l (l)}<button class={["chip", app.level === l && "on"]} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
  </div>
</div>
