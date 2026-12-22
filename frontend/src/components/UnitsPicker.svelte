<script lang="ts">
  import { app } from "../lib/state.svelte";
  const OPTS = [
    { id: "metric", name: "Metric", ex: "kg · m · cm", text: "Weights in kilograms, distances in metres, box heights in centimetres." },
    { id: "imperial", name: "Imperial", ex: "lb · ft · in", text: "Weights in pounds, distances in feet and miles, box heights in inches." },
  ] as const;
</script>

<div class="units" role="group" aria-label="Measurement system">
  {#each OPTS as o (o.id)}
    <button aria-pressed={app.units === o.id} onclick={() => app.setUnits(o.id)}>
      <b>{o.name} <em>{o.ex}</em></b><span>{o.text}</span>
    </button>
  {/each}
</div>
<p class="s">The gym posts workouts in pounds and feet. The app converts them for you, for example 50 ft becomes 15 m.</p>
