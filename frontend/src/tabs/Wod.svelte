<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { DAY_SHORT, addDays, dayNum, isoToday, mondayOf } from "../lib/format";
  import type { Block, WodWeek } from "../lib/types";

  const LEVELS = ["Rx", "Intermediate", "Beginner", "Masters 55+", "At-Home"];
  const LABEL: Record<string, string> = { wod: "Workout", strength: "Strength", skill: "Skill", event: "Event" };
  const ORDER: Record<string, number> = { event: 0, wod: 1, strength: 2, skill: 3 };

  let start = $state(mondayOf(isoToday()));
  let day = $state(isoToday());
  let data = $state<WodWeek | null>(null);
  let openIds = $state<Record<string, boolean>>({});

  async function load() {
    const w = await app.guard(() => api.wod(start, 7));
    if (w) data = w;
  }
  onMount(load);
  let seenTick = app.refreshTick;
  $effect(() => { if (app.refreshTick !== seenTick) { seenTick = app.refreshTick; load(); } });

  const current = $derived(data?.days.find((d) => d.date === day));
  const blocks = $derived.by(() => {
    const list: Block[] = current?.by_level[app.level] ?? [];
    return [...list].sort((a, b) => (ORDER[a.kind] ?? 9) - (ORDER[b.kind] ?? 9));
  });
  const text = (b: Block) => (app.units === "kg" ? b.text_metric : b.text);
  const name = (b: Block) => (app.units === "kg" ? b.name_metric : b.name);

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
<div class="chips">
  <button class="chip" onclick={() => shift(-1)}>‹ Previous week</button>
  {#each LEVELS as l}<button class="chip" class:on={app.level === l} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
  <button class="chip" onclick={() => shift(1)}>Next week ›</button>
</div>
<div class="seg" role="group" aria-label="Units">
  <button class:on={app.units === "kg"} aria-pressed={app.units === "kg"} onclick={() => app.setUnits("kg")}>kg</button>
  <button class:on={app.units === "lb"} aria-pressed={app.units === "lb"} onclick={() => app.setUnits("lb")}>lb</button>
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
  {#if current.warmup}<div class="card"><span class="tag">Warm-up</span><div style="white-space:pre-wrap">{current.warmup}</div></div>{/if}
  {#each blocks as b, i}
    {@const id = day + i}
    {@const isOpen = openIds[id] ?? i === 0}
    <div class="card blk" class:open={isOpen}>
      <button aria-expanded={isOpen} onclick={() => (openIds[id] = !isOpen)}>
        <span style="min-width:0">
          <span class="tag">{LABEL[b.kind] ?? b.kind}</span>
          <h3>{name(b)}</h3>
          {#if !isOpen}<div class="prev">{text(b).split("\n")[0]}</div>{/if}
        </span>
        <span class="chev">›</span>
      </button>
      {#if isOpen}<div class="body">{text(b)}</div>{/if}
    </div>
  {/each}
{/if}
