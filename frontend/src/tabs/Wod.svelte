<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { DAY_SHORT, addDays, dayNum, isoToday, mondayOf } from "../lib/format";
  import WodBoard from "../components/WodBoard.svelte";
  import type { WodWeek } from "../lib/types";

  const LEVELS = ["Rx", "Intermediate", "Beginner", "Masters 55+", "At-Home"];

  let start = $state(mondayOf(isoToday()));
  let day = $state(isoToday());
  let data = $state<WodWeek | null>(null);

  async function load() {
    const w = await app.guard(() => api.wod(start, 7));
    if (w) data = w;
  }
  onMount(load);
  let seenTick = app.refreshTick;
  $effect(() => { if (app.refreshTick !== seenTick) { seenTick = app.refreshTick; load(); } });

  const current = $derived(data?.days.find((d) => d.date === day));
  const blocks = $derived(current?.by_level[app.level] ?? []);

  function shift(n: number) {
    start = addDays(start, n * 7);
    day = start;
    data = null;
    load();
  }
</script>

<div class="days">
  {#each data?.days ?? [] as d}
    <button class="d" class:on={day === d.date} aria-pressed={day === d.date} aria-label={DAY_SHORT[d.weekday] + " " + dayNum(d.date)} onclick={() => (day = d.date)}>
      <small>{DAY_SHORT[d.weekday]}</small><strong>{dayNum(d.date)}</strong>
    </button>
  {/each}
</div>
<div class="lbl"><span>Week of {dayNum(start)}</span>
  <span class="wknav"><button aria-label="Previous week" onclick={() => shift(-1)}>‹</button><button aria-label="Next week" onclick={() => shift(1)}>›</button></span>
  <span class="seg sm" role="group" aria-label="Units">
    <button class:on={app.units === "kg"} aria-pressed={app.units === "kg"} onclick={() => app.setUnits("kg")}>kg</button>
    <button class:on={app.units === "lb"} aria-pressed={app.units === "lb"} onclick={() => app.setUnits("lb")}>lb</button>
  </span>
</div>
<div class="chips tight flt">
  {#each LEVELS as l}<button class="chip" class:on={app.level === l} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
</div>

{#if current?.stale}
  <div class="banner warn" role="status"><div><b>Can’t refresh the workout</b>Showing the saved copy.</div></div>
{/if}

{#if !data}
  <div class="card empty"><b>Loading…</b></div>
{:else if current?.gym_closed}
  <div class="card empty"><b>Gym closed</b>No workout today.</div>
{:else if !current?.published}
  <div class="card empty"><b>Not published yet</b>It usually appears the evening before.</div>
{:else if !blocks.length}
  <div class="card empty"><b>Nothing for {app.level} today</b>Try another level.</div>
{:else}
  <WodBoard {blocks} units={app.units} warmup={current.warmup} />
{/if}
