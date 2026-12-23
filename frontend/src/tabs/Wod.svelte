<script lang="ts">
  import Empty from "../components/Empty.svelte";
  import Skeleton from "../components/Skeleton.svelte";
  import Hint from "../components/Hint.svelte";
  import { untrack } from "svelte";
  import { app } from "../lib/state.svelte";
  import { DAY_SHORT, addDays, dayNum, isoToday, mondayOf } from "../lib/format";
  import WodBoard from "../components/WodBoard.svelte";

  const LEVELS = ["Rx", "Intermediate", "Beginner", "Masters 55+", "At-Home"];

  let start = $state(mondayOf(isoToday()));
  let day = $state(isoToday());
  /** Kept in the shared store: coming back to this tab shows the last copy at once, and refreshes it if it is old. */
  const data = $derived(app.wodWeeks[start]);

  $effect(() => { const s = start; untrack(() => { app.wodShown = s; app.loadWod(s); }); });

  const current = $derived(data?.days.find((d) => d.date === day));
  const blocks = $derived(current?.by_level[app.level] ?? []);

  function shift(n: number) {
    start = addDays(start, n * 7);
    day = start;
  }
</script>

<div class="days">
  {#each data?.days ?? [] as d}
    <button class={["d", day === d.date && "on"]} aria-pressed={day === d.date} aria-label={DAY_SHORT[d.weekday] + " " + dayNum(d.date)} onclick={() => (day = d.date)}>
      <small>{DAY_SHORT[d.weekday]}</small><strong>{dayNum(d.date)}</strong>
    </button>
  {/each}
</div>
<div class="lbl"><span>Week of {dayNum(start)}</span>
  <span class="wknav"><button aria-label="Previous week" onclick={() => shift(-1)}>‹</button><button aria-label="Next week" onclick={() => shift(1)}>›</button></span>
</div>
<div class="chips tight flt">
  {#each LEVELS as l}<button class={["chip", app.level === l && "on"]} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
</div>

{#if current?.stale}
  <div class="banner warn" role="status"><div><b>Can’t refresh the workout</b>Showing the saved copy.</div></div>
{/if}

{#if !data}
  <Skeleton kind="board" n={4} />
{:else if current?.gym_closed && !current.published}
  <Empty icon="moon" title="Gym closed" text="No workout that day." />
{:else if !current?.published}
  <Empty icon="clock" title="Not published yet" text="The gym usually posts it the evening before. Pull down to check again." />
{:else if !blocks.length}
  <Empty icon="barbell" title="Nothing for {app.level} that day" text="Try another level above." />
{:else}
  <WodBoard {blocks} units={app.units} warmup={current.warmup} />
{/if}
