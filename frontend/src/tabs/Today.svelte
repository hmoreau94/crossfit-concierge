<script lang="ts">
  import { untrack } from "svelte";
  import { app } from "../lib/state.svelte";
  import { addDays, dayNum, fmtDay, mondayOf, parseDay } from "../lib/format";
  import Empty from "../components/Empty.svelte";
  import Skeleton from "../components/Skeleton.svelte";
  import WorkoutControls from "../components/WorkoutControls.svelte";
  import WodBoard from "../components/WodBoard.svelte";
  import type { Block, Entry } from "../lib/types";

  const LIVE = ["booked", "would_book", "waitlist", "would_waitlist"];
  const LABEL: Record<string, [string, string]> = {
    booked: ["ok", "Booked"], would_book: ["ok", "Will book"], waitlist: ["wl", "Waitlist"], would_waitlist: ["wl", "Will waitlist"],
  };
  const KIND: Record<string, string> = { wod: "Workout", strength: "Strength", skill: "Skill", event: "Event" };
  const ORDER: Record<string, number> = { event: 0, wod: 1, strength: 2, skill: 3 };
  const GRACE = 60 * 60_000; // a class stays "next" while it runs

  const now = $derived(app.now);
  /** Today's workout comes from the store shared with the WOD tab, so it is there as soon as this tab opens. */
  const wod = $derived(app.wodDay(app.today));

  $effect(() => { const week = mondayOf(app.today); untrack(() => app.loadWod(week)); });

  const startOf = (date: string, time: string) => {
    const d = parseDay(date);
    const [h, m] = time.split(":").map(Number);
    d.setHours(h, m, 0, 0);
    return d.getTime();
  };
  const upcoming = $derived(
    (app.week?.days ?? [])
      .flatMap((d) => d.entries.filter((e) => LIVE.includes(e.status)).map((e) => ({ date: d.date, e, at: startOf(d.date, e.time) })))
      .filter((x) => x.at + GRACE > now)
      .sort((a, b) => a.at - b.at),
  );
  const next = $derived(upcoming[0]);

  /** Short time note under the class; empty from the day after tomorrow, where the date block says it all. */
  function when(date: string, at: number): string {
    if (date === addDays(app.today, 1)) return "Tomorrow";
    if (date !== app.today) return "";
    const mins = Math.round((at - now) / 60_000);
    if (mins <= 0) return "Under way";
    if (mins < 60) return "In " + mins + " min";
    if (mins < 12 * 60) return "In " + Math.floor(mins / 60) + " h " + String(mins % 60).padStart(2, "0");
    return "Today";
  }
  const label = (e: Entry) => e.name ?? e.type;
  const spots = (e: Entry) => (e.capacity && e.booked != null ? e.capacity - e.booked : null);

  const blocks = $derived<Block[]>(wod?.by_level[app.level] ?? []);
  function tomorrow() { app.wodOpenOn = addDays(app.today, 1); app.tab = "wod"; }
</script>

{#if app.loading && !app.week}
  <Skeleton kind="bar" />
{:else if next}
  {const [tone, txt] = $derived(LABEL[next.e.status])}
  {const left = $derived(spots(next.e))}
  {const isToday = $derived(next.date === app.today)}
  {const sub = $derived([when(next.date, next.at), left === null ? "" : left === 0 ? "Full" : left + "/" + next.e.capacity + " spots"].filter(Boolean).join(" · "))}
  <section class="card nextbar" aria-labelledby="next-h">
    {#if isToday}
      <div class="nb-time">{next.e.time}</div>
    {:else}
      {const [day, , month] = $derived(fmtDay(next.date).split(/\s/))}
      <div class="date"><small>{day}</small><strong>{dayNum(next.date)}</strong><small>{month}</small></div>
    {/if}
    <div class="grow">
      <div class="t" id="next-h">{#if !isToday}{next.e.time}{"\u00a0·\u00a0"}{/if}{label(next.e)}</div>
      {#if sub}<div class="s">{sub}</div>{/if}
      {#if next.e.note && !(next.e.status === "would_waitlist" && left === 0)}<div class="s">{next.e.note}</div>{/if}
    </div>
    <span class="pill {tone}"><span aria-hidden="true">{tone === "ok" ? "✓" : "⏳"}</span>{txt}</span>
  </section>
{:else if app.pause.state !== "active"}<!-- away: the banner above already says it -->
  <section class="card off tight" aria-labelledby="next-h">
    <h2 id="next-h" class="h-s">Nothing booked</h2>
    <p class="s">{app.rules.length ? "None of your weekly classes is coming up." : "Add the classes you want booked every week."}</p>
    <button class="btn sm" onclick={() => { app.scheduleView = "wk"; app.tab = "schedule"; }}>{app.rules.length ? "See my weekly classes" : "Add a weekly class"}</button>
  </section>
{/if}

<WorkoutControls title="Today’s workout" />

{#if wod?.gym_closed}
  <Empty icon="moon" title="Gym closed today" text="No classes today. See you at the next one." />
  {#if wod.published && blocks.length}
    <details class="posted"><summary>Show the workout the gym posted anyway</summary><WodBoard {blocks} units={app.units} warmup={wod.warmup} /></details>
  {/if}
{:else if wod && !wod.published}
  <Empty icon="clock" title="Workout not published yet" text="The gym usually posts it the evening before. Pull down to check again." />
{:else if wod && !blocks.length}
  <Empty icon="barbell" title="Nothing for {app.level} today" text="The gym posted workouts, but none for this level. Try another level above." />
{:else if !wod}
  <Skeleton kind="board" n={4} />
{:else}
  <WodBoard {blocks} units={app.units} warmup={wod.warmup} />
{/if}

<button class="btn g" onclick={tomorrow}>Tomorrow and the week</button>
