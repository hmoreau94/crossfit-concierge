<script lang="ts">
  import { tick } from "svelte";
  import Sheet from "./Sheet.svelte";
  import { api } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { addDays, daysIncluded, fmtDay, isoToday, parseDay } from "../lib/format";
  import type { AwayClass } from "../lib/types";
  let { onclose }: { onclose: () => void } = $props();

  // One sheet, three steps: pick the dates, confirm what happens to classes already booked, see the outcome.
  type Step = "form" | "confirm" | "result";
  let step = $state<Step>("form");
  let busy = $state(false);
  let title: HTMLElement | undefined = $state();

  const today = isoToday();
  const existing = app.pause.state !== "none" ? app.pause : null;
  let from = $state(existing?.from ?? today);
  let to = $state(existing?.to ?? "");
  let classes = $state<AwayClass[]>([]);
  let dryRun = $state(true);
  let result = $state<{ cancelled: AwayClass[]; failed: AwayClass[]; dry: boolean } | null>(null);

  const started = $derived(existing?.state === "active");  // the first day is behind us: only the last day can move
  const validDates = $derived(/^\d{4}-\d{2}-\d{2}$/.test(from) && /^\d{4}-\d{2}-\d{2}$/.test(to));
  const problem = $derived.by(() => {
    if (!validDates) return "";
    if (to < from) return "Your last day can’t be before your first day.";
    if (to < today) return "That day has already passed.";
    if (daysIncluded(from, to) > 366) return "Away dates can last up to a year.";
    return "";
  });
  const ok = $derived(validDates && !problem);
  const n = $derived(ok ? daysIncluded(from, to) : 0);
  const yr = $derived(ok && (from.slice(0, 4) !== to.slice(0, 4) || to.slice(0, 4) !== today.slice(0, 4)));

  function onfrom() {
    if (to && from && to < from) to = from;  // never leave an impossible period behind: a one-day period instead
  }

  async function go(next: Step) {
    step = next;
    await tick();
    title?.focus();  // the heading change is what a screen reader announces
  }

  async function save() {
    if (!ok || busy) return;
    busy = true;
    try {
      const p = await app.guard(() => api.awayPreview(from, to));
      if (!p) return;
      dryRun = p.dry_run;
      classes = p.classes;
      if (p.classes.length) await go("confirm");
      else await commit(false);
    } finally { busy = false; }
  }

  async function commit(cancel: boolean) {
    busy = true;
    try {
      const out = await app.guard(() => api.setAway({ from, to, cancel_bookings: cancel }));
      if (!out) return;
      app.pause = { state: out.state, from: out.from, to: out.to };
      const cancelled = out.cancelled, failed = out.failed, would = out.would_cancel;
      if (failed.length) {
        result = { cancelled, failed, dry: false };
        await go("result");
      } else {
        const kept = classes.length;
        app.toast(
          !kept ? "Away dates saved. No classes were booked in them."
          : !cancel ? `Away dates saved. Your ${kept} ${kept === 1 ? "class is" : "classes are"} kept.`
          : out.dry_run ? `Away dates saved. Practice mode: ${would.length} would be cancelled, none really were.`
          : `Away dates saved. ${cancelled.length} cancelled.`);
        onclose();
      }
      await app.reloadRules();
    } finally { busy = false; }
  }

  async function remove() {
    busy = true;
    try {
      const out = await app.guard(() => api.setAway({ from: null, to: null }));
      if (!out) return;
      app.pause = { state: "none", from: null, to: null };
      app.toast(existing?.state === "active" ? "You’re back: booking is on again." : "Away dates removed.");
      onclose();
      await app.reloadRules();
    } finally { busy = false; }
  }

  // A stray backdrop tap or Escape must not drop a decision half way: it steps back instead, and waits while saving.
  function close() {
    if (busy) return;
    if (step === "confirm") void go("form");
    else onclose();
  }

  const dayLabel = (c: AwayClass) => fmtDay(c.date);
</script>

{#snippet list(items: AwayClass[], failed = false)}
  <ul class="card tight cl" aria-label={failed ? "Classes not cancelled" : "Classes in your away dates"}>
    {#each items as c (c.session_id)}
      <li class="row">
        <div class="date"><small>{dayLabel(c).split(" ")[0]}</small><strong>{parseDay(c.date).getDate()}</strong></div>
        <div class="grow"><div class="t">{c.name}</div><div class="s">{failed && c.reason ? c.reason : dayLabel(c) + " · " + c.time}</div></div>
        {#if failed}<span class="pill bad"><span aria-hidden="true">!</span>Not cancelled</span>
        {:else if c.status === "waitlist"}<span class="pill wl"><span aria-hidden="true">⏳</span>Waitlist</span>
        {:else}<span class="pill ok"><span aria-hidden="true">✓</span>Booked</span>{/if}
      </li>
    {/each}
  </ul>
{/snippet}

<Sheet onclose={close}>
  {#if step === "form"}
    <h2 id="away-title" tabindex="-1" bind:this={title}>Away dates</h2>
    <div class="s">No class is booked on the days you pick: the first and the last day are included.</div>
    <div class="dates">
      <label>First day away
        <input type="date" bind:value={from} min={existing?.from && existing.from < today ? existing.from : today} onchange={onfrom} readonly={started} aria-invalid={!!problem} />
      </label>
      <label>Last day away
        <input type="date" bind:value={to} min={from || today} aria-invalid={!!problem} />
      </label>
    </div>
    <div aria-live="polite" aria-atomic="true" role="status">
      {#if problem}<div class="err">{problem}</div>
      {:else if ok}
        <div class="hint"><div>
          <b>{n === 1 ? `${fmtDay(from, yr)} only · 1 day` : `${fmtDay(from, yr)} to ${fmtDay(to, yr)} · ${n} days`}</b>
          <p>{n === 1 ? "That day is included." : "Both days are included."} Booking starts again {fmtDay(addDays(to, 1), yr)}.</p>
        </div></div>
      {:else}<div class="s" style="margin-top:10px">Pick your last day away.</div>{/if}
    </div>
    <button class="btn" disabled={!ok || busy || app.offline} onclick={save}>{busy ? "Checking…" : "Save"}</button>
    {#if existing}
      <button class="btn del" disabled={busy || app.offline} onclick={remove}>{started ? "End away period now" : "Remove away dates"}</button>
      {#if started}<div class="s" style="margin-top:8px">Ending it now books the classes your rules ask for, as soon as they are open.</div>{/if}
    {/if}
    <button class="btn g" onclick={onclose}>Cancel</button>
  {:else if step === "confirm"}
    <h2 id="away-title" tabindex="-1" bind:this={title}>{classes.length === 1 ? "1 class is" : classes.length + " classes are"} already booked</h2>
    <div class="s">They fall in your away dates, {fmtDay(from, yr)} to {fmtDay(to, yr)}. Keep them or cancel them?</div>
    {@render list(classes)}
    {#if dryRun}
      <div class="banner info" role="note"><div><b>Practice mode</b>Nothing is really cancelled. Your places on Deciplus stay as they are. Your away dates are still saved.</div></div>
    {/if}
    <button class="btn g" disabled={busy} onclick={() => commit(false)}>{busy ? "Saving…" : "Keep them booked"}</button>
    <button class="btn del" disabled={busy} onclick={() => commit(true)}>{busy ? "Saving…" : `Cancel ${classes.length === 1 ? "this class" : "these " + classes.length + " classes"}`}</button>
    <button class="link" disabled={busy} onclick={() => go("form")}>Back to dates</button>
  {:else if result}
    <h2 id="away-title" tabindex="-1" bind:this={title}>{result.cancelled.length ? `${result.cancelled.length} cancelled, ${result.failed.length} still booked` : "Saved, but nothing was cancelled"}</h2>
    <div class="s">Your away dates are saved. Deciplus wouldn’t let us cancel these: they’re still booked, so cancel them in the Deciplus app or try again.</div>
    {@render list(result.failed, true)}
    {#if result.cancelled.length}<div class="lbl"><span>Cancelled</span></div>{@render list(result.cancelled)}{/if}
    <button class="btn" disabled={busy} onclick={async () => { await commit(true); }}>Try again</button>
    <button class="btn g" onclick={onclose}>Done</button>
  {/if}
</Sheet>
