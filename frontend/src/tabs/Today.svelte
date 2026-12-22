<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { DAY_FULL, DAY_SHORT, isoToday, parseDay } from "../lib/format";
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

  onMount(() => {
    const t = setInterval(() => (now = Date.now()), 30_000);
    app.guard(() => api.wod(isoToday(), 1)).then((w) => (wod = w?.days[0] ?? null));
    return () => clearInterval(t);
  });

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

  const blocks = $derived.by(() => {
    const list: Block[] = wod?.by_level[app.level] ?? [];
    return [...list].sort((a, b) => (ORDER[eff(a)] ?? 9) - (ORDER[eff(b)] ?? 9));
  });
  const text = (b: Block) => (app.units === "kg" ? b.text_metric : b.text);
  const title = (b: Block) => (app.units === "kg" ? b.name_metric : b.name);
  const LEVELS = ["Rx", "Intermediate", "Beginner", "Masters 55+", "At-Home"];
  type Line = { qty: string; rest: string; extra?: string; scheme?: boolean } | { note: string };
  const QTY = /^\s*(\d+(?:\s?[x×]\s?\d+|[-–+/]\d+)*(?:\s?(?:m|cal|min|s)\b)?)\s+(\S.*)$/i;
  const SCHEME = /^(.+?)\s+(\d+(?:-\d+){1,}|\d+\s?[x×]\s?\d+)(?:,\s*(.*))?$/i;
  const TAIL = /^(.+?),\s*(\d+(?:\/\d+)?\s?(?:m|km|ft|cal|mi)\b)\s*$/i;
  // "5 Pull-ups" -> qty | movement; "Row, 500 m" -> 500 m | Row; "…, 43/29 kg" -> load goes muted under the movement.
  // Header lines ("3 rounds for time of:") and prose stay plain.
  function lines(b: Block): Line[] {
    const out: Line[] = [];
    const ttl = title(b).replace(/\s*:\s*/g, " ").replace(/\s+/g, " ").trim().toLowerCase();
    for (const raw of text(b).split("\n")) {
      const l = raw.trim();
      if (!l || l.replace(/\s+/g, " ").toLowerCase() === ttl) continue;
      const sc = !l.endsWith(":") && l.match(SCHEME);
      if (sc && !QTY.test(l)) { out.push({ qty: sc[2], rest: sc[1], extra: sc[3], scheme: true }); continue; }
      const q = !l.endsWith(":") && l.match(QTY);
      if (q) {
        const i = q[2].indexOf(", ");
        out.push(i > 0 ? { qty: q[1], rest: q[2].slice(0, i), extra: q[2].slice(i + 2) } : { qty: q[1], rest: q[2] });
        continue;
      }
      const d = !l.endsWith(":") && l.match(TAIL);
      out.push(d ? { qty: d[2], rest: d[1] } : { note: l });
    }
    return out;
  }
  // BTWB auto-names like "6 RFT: Turkish Get-ups, Box Step Overs, and 2 more" repeat the lines below: keep the label.
  const short = (s: string) => {
    s = s.replace(/\s+:/g, ":");
    const i = s.indexOf(":");
    return s.length > 38 && i > 0 ? s.slice(0, i).trim() : s;
  };
  const head = (l: string) => l.endsWith(":") || /^(AMRAP|EMOM|E\d+MOM|Tabata|\d+ rounds?\b)/i.test(l);
  // BTWB tags a max-effort test ("Overhead Squat: 15 Rep Max") as a workout; with no movements to do, it is strength.
  const eff = (b: Block) => (b.kind === "wod" && !lines(b).some((l) => "qty" in l) ? "strength" : b.kind);
</script>

{#if app.loading && !app.week}
  <div class="card empty"><b>Loading…</b></div>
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
<div class="chips tight">
  {#each LEVELS as l}<button class="chip" class:on={app.level === l} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
</div>

{#if wod?.gym_closed}
  <div class="card empty"><b>Gym closed today</b>No workout.</div>
{:else if wod && !wod.published}
  <div class="card empty"><b>Workout not published yet</b>It usually appears the evening before.</div>
{:else if wod && !blocks.length}
  <div class="card empty"><b>Nothing for {app.level} today</b>Try another level.</div>
{:else if !wod}
  <div class="card empty"><b>Loading…</b></div>
{:else}
  {#if wod.warmup}<details class="card board warm"><summary><span class="tag">Warm-up</span></summary><div class="wl-note">{wod.warmup}</div></details>{/if}
  {#each blocks as b, i}
    {@const k = eff(b)}
    <section class="card board" class:main={k === "wod" && i === blocks.findIndex((x) => eff(x) === "wod")}>
      <div class="bh"><span class="ki" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{#if k === "strength"}<path d="M6.5 6.5v11M17.5 6.5v11M3.5 9v6M20.5 9v6M6.5 12h11"/>{:else if k === "skill"}<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".8" fill="currentColor"/>{:else}<circle cx="12" cy="13.5" r="7"/><path d="M12 13.5V9.5M9.5 3h5M12 3v3.5"/>{/if}</svg></span><div class="bt"><span class="tag">{KIND[k] ?? k}</span><h3 title={title(b)}>{short(title(b))}</h3></div></div>
      <ul>
        {#each lines(b) as l}
          {#if "qty" in l && l.scheme}<li class="sc"><span>{l.rest}</span><b>{l.qty}</b>{#if l.extra}<small>{l.extra}</small>{/if}</li>
          {:else if "qty" in l}<li class="mv"><b>{l.qty}</b><span>{l.rest}{#if l.extra}<small>{l.extra}</small>{/if}</span></li>
          {:else}<li class="nt" class:hd={head(l.note)}>{l.note}</li>{/if}
        {/each}
      </ul>
    </section>
  {/each}
{/if}

{#if later.length}
  <div class="lbl"><span>Coming up</span><button onclick={() => (app.tab = "w")}>Whole week</button></div>
  <div class="card tight">
    {#each later as { date, e, at }}
      {@const [tone, txt] = LABEL[e.status]}
      <div class="row">
        <div class="date at"><small>{DAY_SHORT[(parseDay(date).getDay() + 6) % 7]}</small><strong>{e.time}</strong></div>
        <div class="grow"><div class="t">{label(e)}</div></div>
        <span class="pill {tone}"><span aria-hidden="true">{tone === "ok" ? "✓" : "⏳"}</span>{txt}</span>
      </div>
    {/each}
  </div>
{/if}
