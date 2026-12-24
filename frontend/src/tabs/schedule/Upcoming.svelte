<script lang="ts">
  import Empty from "../../components/Empty.svelte";
  import Skeleton from "../../components/Skeleton.svelte";
  import { app } from "../../lib/state.svelte";
  import { DAY_SHORT, dayNum, mondayOf, parseDay } from "../../lib/format";
  import type { Day, Entry } from "../../lib/types";

  const PILL: Record<string, [string, string, string]> = {
    booked: ["ok", "✓", "Booked"], would_book: ["ok", "✓", "Will book"], waitlist: ["wl", "⏳", "Waitlist"], would_waitlist: ["wl", "⏳", "Will waitlist"],
    skipped: ["skip", "⊘", "Skipped"], closed: ["skip", "⊘", "Gym closed"], paused: ["skip", "⏸", "Away"], past: ["skip", "✓", "Done"], failed: ["bad", "!", "Not booked"],
  };
  const label = (e: Entry) => e.name ?? e.type;
  const days = $derived((app.week?.days ?? []).filter((d) => d.entries.length));
  const all = $derived(days.flatMap((d) => d.entries));
  const n = (...s: string[]) => all.filter((e) => s.includes(e.status)).length;
  const booked = $derived(n("booked", "past"));
  const planned = $derived(n("would_book"));
  const wait = $derived(n("waitlist", "would_waitlist"));
  const failed = $derived(n("failed"));
  const groups = $derived.by(() => {
    const m = new Map<string, Day[]>();
    for (const d of days) { const k = mondayOf(d.date); m.set(k, [...(m.get(k) ?? []), d]); }
    return [...m.entries()].map(([k, ds]) => ({ k, ds }));
  });
  const heading = (i: number) => (i === 0 ? "Next days" : "Following week");
</script>

{#if app.loading && !app.week}
  <Skeleton kind="rows" n={4} />
{:else}
  <!-- While away, the banner above says it and holds the button. -->
  {#if app.pause.state !== "active" && (app.rules.length || all.length)}
  <section class="card" aria-labelledby="st-h">
    <h2 id="st-h" class="h-s">{app.rules.length ? "Auto-booking is on" : "No weekly classes yet"}</h2>
    <div class="s">{app.rules.length ? "The app books your weekly classes as soon as the gym opens them." : "Add the classes you want booked every week, in Every week."}</div>
    {#if all.length}
      <div class="cnt"><span><b>{booked}</b> booked</span>{#if planned}<span><b>{planned}</b> to book</span>{/if}{#if wait}<span><b>{wait}</b> waitlist</span>{/if}{#if failed}<span><b>{failed}</b> not booked</span>{/if}</div>
    {/if}
    {#if app.pause.state === "none"}<button class="btn g sm" style="margin-top:10px" onclick={() => (app.awayOpen = true)}>Set away dates</button>{/if}
  </section>
  {/if}

  {#each groups as g, i (g.k)}
    <div class="lbl"><span>{heading(i)}</span></div>
    <div class="card tight">
      {#each g.ds as d (d.date)}{#each d.entries as e}
        {const [tone, glyph, txt] = $derived(PILL[e.status] ?? ["skip", "", e.status])}
        <div class="row up">
          <div class="date"><small>{DAY_SHORT[(parseDay(d.date).getDay() + 6) % 7]}</small><strong>{dayNum(d.date)}</strong></div>
          <div class="grow"><div class="t">{e.time}{"\u00a0·\u00a0"}{label(e)}</div>{#if e.note && !["closed", "paused"].includes(e.status)}<div class="s">{e.note}</div>{/if}</div>
          <span class="pill {tone}"><span aria-hidden="true">{glyph}</span>{txt}</span>
        </div>
      {/each}{/each}
    </div>
  {:else}
    <Empty icon="calendar" title="Nothing planned" text={app.rules.length ? "None of your weekly classes is coming up." : "Your schedule fills in once you add a weekly class."} action={app.rules.length ? "" : "Add a weekly class"} onaction={() => (app.scheduleView = "wk")} />
  {/each}
{/if}
