<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { DAY_FULL, DAY_SHORT, dayNum, isoToday, parseDay } from "../lib/format";
  import Empty from "../components/Empty.svelte";
  import Skeleton from "../components/Skeleton.svelte";
  import Hint from "../components/Hint.svelte";
  import WodBoard from "../components/WodBoard.svelte";
  import type { Block, Entry, WodDay } from "../lib/types";

  const LIVE = ["booked", "would_book", "waitlist", "would_waitlist"];
  const LABEL: Record<string, [string, string]> = {
    booked: ["ok", "Booked"], would_book: ["ok", "Will book"], waitlist: ["wl", "Waitlist"], would_waitlist: ["wl", "Will waitlist"],
  };
  const KIND: Record<string, string> = { wod: "Workout", strength: "Strength", skill: "Skill", event: "Event" };
  const ORDER: Record<string, number> = { event: 0, wod: 1, strength: 2, skill: 3 };
  const GRACE = 60 * 60_000; // a class stays "next" while it runs

  let now = $state(Date.now());
  let wod = $state<WodDay | null>(null);

  const loadWod = () => app.guard(() => api.wod(isoToday(), 1)).then((w) => { if (w) wod = w.days[0] ?? null; });
  onMount(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    loadWod();
    return () => clearInterval(t);
  });
  let seenTick = app.refreshTick;
  $effect(() => { if (app.refreshTick !== seenTick) { seenTick = app.refreshTick; loadWod(); } });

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
  const later = $derived(upcoming.slice(1, 4));

  function dayName(at: number): string {
    const d = new Date(at);
    if (d.toDateString() === new Date(now).toDateString()) return "Today";
    if (d.toDateString() === new Date(now + 864e5).toDateString()) return "Tomorrow";
    return DAY_FULL[(d.getDay() + 6) % 7];
  }
  function when(at: number): string {
    const mins = Math.round((at - now) / 60_000);
    if (mins <= 0) return "Under way";
    if (mins < 60) return "In " + mins + " min";
    if (mins < 12 * 60 && dayName(at) === "Today") return "In " + Math.floor(mins / 60) + " h " + String(mins % 60).padStart(2, "0");
    return dayName(at);
  }
  const label = (e: Entry) => e.name ?? e.type;
  const spots = (e: Entry) => (e.capacity && e.booked != null ? e.capacity - e.booked : null);

  const LEVELS = ["Rx", "Intermediate", "Beginner", "Masters 55+", "At-Home"];
  const blocks = $derived<Block[]>(wod?.by_level[app.level] ?? []);
</script>

{#if next}<Hint id="today" title="Your day at a glance" text="Your next class, then today’s workout for your level. Tap ? any time for help." />{/if}
{#if app.loading && !app.week}
  <Skeleton kind="bar" />
{:else if app.pause.paused}
  <section class="card off tight" aria-labelledby="next-h">
    <h2 id="next-h" class="h-s">Auto-booking is paused</h2>
    <p class="s">Back on {app.pause.until}. Nothing will be booked until then.</p>
    <button class="btn sm" onclick={() => (app.tab = "w")}>Edit holiday mode</button>
  </section>
{:else if next}
  {@const [tone, txt] = LABEL[next.e.status]}
  {@const left = spots(next.e)}
  <section class="card nextbar" aria-labelledby="next-h">
    <div class="nb-time">{next.e.time}</div>
    <div class="grow">
      <div class="t" id="next-h">{label(next.e)} <span class="when">· {when(next.at)}</span></div>
      <div class="s">{dayName(next.at)}{#if left !== null}{" · "}{left === 0 ? "Full" : left + "/" + next.e.capacity + " spots"}{/if}{#if next.e.note}{" · "}{next.e.note}{/if}</div>
    </div>
    <span class="pill {tone}"><span aria-hidden="true">{tone === "ok" ? "✓" : "⏳"}</span>{txt}</span>
  </section>
{:else}
  <section class="card off tight" aria-labelledby="next-h">
    <h2 id="next-h" class="h-s">Nothing booked</h2>
    <p class="s">{app.rules.length ? "No class matches your rules in the next days." : "Pick the classes you want booked every week."}</p>
    <button class="btn sm" onclick={() => (app.tab = "c")}>{app.rules.length ? "See my rules" : "Pick classes"}</button>
  </section>
{/if}

<div class="lbl"><span>Today’s workout</span>
  <span class="seg sm" role="group" aria-label="Units">
    <button class:on={app.units === "kg"} aria-pressed={app.units === "kg"} onclick={() => app.setUnits("kg")}>kg</button>
    <button class:on={app.units === "lb"} aria-pressed={app.units === "lb"} onclick={() => app.setUnits("lb")}>lb</button>
  </span>
</div>
<div class="chips tight flt">
  {#each LEVELS as l}<button class="chip" class:on={app.level === l} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
</div>

{#if wod?.gym_closed}
  <Empty icon="moon" title="Gym closed today" text="No workout today. See you at the next class." />
{:else if wod && !wod.published}
  <Empty icon="clock" title="Workout not published yet" text="The gym usually posts it the evening before. Pull down to check again." />
{:else if wod && !blocks.length}
  <Empty icon="barbell" title="Nothing for {app.level} today" text="The gym posted workouts, but none for this level. Try another level above." />
{:else if !wod}
  <Skeleton kind="board" n={4} />
{:else}
  <WodBoard {blocks} units={app.units} warmup={wod.warmup} />
{/if}

{#if later.length}
  <div class="lbl"><span>Coming up</span><button onclick={() => (app.tab = "w")}>Whole week</button></div>
  <div class="card tight">
    {#each later as { date, e, at }}
      {@const [tone, txt] = LABEL[e.status]}
      <div class="row">
        <div class="date"><small>{DAY_SHORT[(parseDay(date).getDay() + 6) % 7]}</small><strong>{dayNum(date)}</strong></div>
        <div class="grow"><div class="t">{label(e)}</div><div class="s">{e.time}</div></div>
        <span class="pill {tone}"><span aria-hidden="true">{tone === "ok" ? "✓" : "⏳"}</span>{txt}</span>
      </div>
    {/each}
  </div>
{/if}
