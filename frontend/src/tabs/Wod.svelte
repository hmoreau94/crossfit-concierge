<script lang="ts">
  import Empty from "../components/Empty.svelte";
  import Skeleton from "../components/Skeleton.svelte";
  import WorkoutControls from "../components/WorkoutControls.svelte";
  import { untrack } from "svelte";
  import { app } from "../lib/state.svelte";
  import { DAY_FULL, DAY_SHORT, addDays, dayNum, fmtDay, mondayOf } from "../lib/format";
  import WodBoard from "../components/WodBoard.svelte";


  const first = app.wodOpenOn ?? app.today;
  app.wodOpenOn = null;
  let start = $state(mondayOf(first));
  let day = $state(first);
  /** Kept in the shared store: coming back to this tab shows the last copy at once, and refreshes it if it is old. */
  const data = $derived(app.wodWeeks[start]);

  $effect(() => { const s = start; untrack(() => { app.wodShown = s; app.loadWod(s); }); });

  const current = $derived(data?.days.find((d) => d.date === day));
  const blocks = $derived(current?.by_level[app.level] ?? []);

  const todayIso = $derived(app.today);
  // Left open on "today" overnight: follow the date. A day the member picked stays.
  let lastToday = app.today;
  $effect(() => { const t = todayIso; untrack(() => { if (day === lastToday && t !== lastToday) goToday(); lastToday = t; }); });
  const heading = $derived((day === todayIso ? "Today · " : "") + fmtDay(day));
  function goToday() { start = mondayOf(todayIso); day = todayIso; }
  function shift(n: number) {
    start = addDays(start, n * 7);
    day = start;
  }
</script>

<div class="days">
  {#each data?.days ?? [] as d}
    <button class={["d", day === d.date && "on"]} aria-pressed={day === d.date} aria-label={DAY_SHORT[d.weekday] + " " + dayNum(d.date) + (d.date === todayIso ? ", today" : "") + (d.gym_closed ? ", gym closed" : !d.published ? ", not published yet" : "")} onclick={() => (day = d.date)}>
      <small>{DAY_SHORT[d.weekday]}</small><strong>{dayNum(d.date)}</strong>
      {#if d.gym_closed}<svg class="mk" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>{:else if !d.published}<span class="mk hollow" aria-hidden="true"></span>{:else}<span class="mk" aria-hidden="true"></span>{/if}
      {#if d.date === todayIso}<span class="tdy" aria-hidden="true"></span>{/if}
    </button>
  {:else}
    {#each { length: 7 }}<span class="d wait" aria-hidden="true"></span>{/each}
  {/each}
</div>
<div class="lbl"><span>Week of {dayNum(start)}</span>
  <span class="wknav">{#if start !== mondayOf(todayIso)}<button style="font-size:13px" onclick={goToday}>Today</button>{/if}<button aria-label="Previous week" onclick={() => shift(-1)}>‹</button><button aria-label="Next week" onclick={() => shift(1)}>›</button></span>
</div>
<WorkoutControls title="Level and units" />
<h2 class="dayh">{heading}</h2>

{#if current?.gym_closed && current.published}
  <div class="banner grey" role="status"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg><div><b>Gym closed</b>No classes that day. This is the workout the gym posted.</div></div>
{/if}
{#if current?.stale}
  <div class="banner warn" role="status"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17v.5"/></svg><div><b>Can’t refresh the workout</b>Showing the saved copy.</div></div>
{/if}

{#if !data && app.offline}
  <Empty icon="offline" title="This week isn’t saved on your phone" text="Connect to the internet to read it." action="Try again" onaction={() => app.loadWod(start, true)} />
{:else if !data}
  <Skeleton kind="board" n={4} />
{:else if current?.gym_closed && !current.published}
  <Empty icon="moon" title="Gym closed" text="No classes that day, and no workout posted." />
{:else if !current?.published}
  <Empty icon="clock" title="Not published yet" text="The gym usually posts it the evening before. Pull down to check again." />
{:else if !blocks.length}
  <Empty icon="barbell" title="Nothing for {app.level} that day" text="Try another level above." />
{:else}
  <WodBoard {blocks} units={app.units} warmup={current.warmup} />
{/if}
