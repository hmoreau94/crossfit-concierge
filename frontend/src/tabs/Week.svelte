<script lang="ts">
  import Empty from "../components/Empty.svelte";
  import Skeleton from "../components/Skeleton.svelte";
  import Hint from "../components/Hint.svelte";
  import { app } from "../lib/state.svelte";
  import { DAY_SHORT, dayNum, fmtDay, parseDay, ruleText } from "../lib/format";
  import Away from "../components/Away.svelte";
  import { addToCalendar, copyCalendarLink, preloadCalendar } from "../lib/calendar";
  import type { Entry } from "../lib/types";

  let awaySheet = $state(false);
  $effect(() => { preloadCalendar(); });

  const PILL: Record<string, [string, string, string]> = {
    booked: ["ok", "✓", "Booked"], would_book: ["ok", "✓", "Will book"], waitlist: ["wl", "⏳", "Waitlist"], would_waitlist: ["wl", "⏳", "Will waitlist"],
    skipped: ["skip", "⊘", "Skipped"], closed: ["skip", "⊘", "Gym closed"], paused: ["skip", "⏸", "Away"], past: ["skip", "✓", "Done"], failed: ["bad", "!", "Not booked"],
  };

  const rows = $derived((app.week?.days ?? []).flatMap((d) => d.entries.map((e) => ({ d, e }))));
  const good = $derived(rows.filter((r) => ["booked", "would_book", "waitlist", "would_waitlist"].includes(r.e.status)).length);
  const label = (e: Entry) => e.name ?? e.type;

</script>

{#if app.loading && !app.week}
  <Skeleton kind="rows" n={4} />
{:else}
  <div class="card hero">
    {#if rows.length}<div class="ring" role="img" aria-label="{good} of {rows.length} classes booked or planned">
      <svg width="68" height="68" viewBox="0 0 84 84"><circle cx="42" cy="42" r="36" fill="none" stroke="var(--line)" stroke-width="9"/><circle cx="42" cy="42" r="36" fill="none" stroke="var(--acc)" stroke-width="9" stroke-linecap="round" stroke-dasharray="{rows.length ? (226.2 * good) / rows.length : 0} 226.2"/></svg>
      <b aria-hidden="true">{good}/{rows.length}</b>
    </div>{/if}
    <div>
      <h2>{app.pause.state === "active" ? "You’re away" : app.rules.length ? "Auto-booking is on" : "No rules yet"}</h2>
      <div class="s">
        {#if app.pause.state === "active" && app.pause.to}Until {fmtDay(app.pause.to)}. Nothing will be booked.
        {:else if app.pause.state === "upcoming" && app.pause.from && app.pause.to}Away {fmtDay(app.pause.from)} to {fmtDay(app.pause.to)}.
        {:else if app.rules.length}{app.rules.length} rules: {app.rules.slice(0, 3).map((r) => DAY_SHORT[r.weekday] + " " + r.time).join(", ")}{app.rules.length > 3 ? "…" : ""}.
        {:else}Pick your classes first.{/if}
      </div>
      <button class="link" style="padding-left:0" onclick={() => (app.tab = "c")}>See my rules</button>
    </div>
  </div>

  <div class="lbl"><span>Next days</span><button onclick={() => (awaySheet = true)}>{app.pause.state !== "none" ? "Edit away dates" : "Set away dates"}</button></div>
  <div class="card">
    {#each rows as { d, e }}
      {const [tone, glyph, txt] = $derived(PILL[e.status] ?? ["skip", "", e.status])}
      <div class="row">
        <div class="date"><small>{DAY_SHORT[(parseDay(d.date).getDay() + 6) % 7]}</small><strong>{dayNum(d.date)}</strong></div>
        <div class="grow"><div class="t">{label(e)}</div><div class="s">{e.time}{e.note ? " · " + e.note : ""}</div></div>
        <span class="pill {tone}"><span aria-hidden="true">{glyph}</span>{txt}</span>
      </div>
    {:else}
      <Empty icon="calendar" title="Nothing planned" text={app.rules.length ? "No class matches your rules in the next days." : "Your week fills in once you add a rule."} />
    {/each}
  </div>

  <div class="lbl"><span>Calendar</span></div>
  <div class="card">
    <div class="row"><div class="grow"><div class="t">Add to your calendar</div><div class="s">Apple or Google Calendar. It stays up to date.</div></div></div>
    <div class="row" style="flex-wrap:wrap"><button class="btn sm" onclick={addToCalendar}>Add to calendar</button><button class="btn g sm" onclick={copyCalendarLink}>Copy link</button></div>
  </div>
{/if}

{#if awaySheet}<Away onclose={() => (awaySheet = false)} />{/if}
