<script lang="ts">
  import { onMount, tick } from "svelte";
  import Empty from "../../components/Empty.svelte";
  import Skeleton from "../../components/Skeleton.svelte";
  import RuleSheet from "../../components/RuleSheet.svelte";
  import { app } from "../../lib/state.svelte";
  import { DAY_FULL, DAY_SHORT } from "../../lib/format";
  import type { Rule, TimetableClass } from "../../lib/types";

  let { onback }: { onback: () => void } = $props();
  let dow = $state((new Date().getDay() + 6) % 7);
  let showAll = $state(false);
  let filters = $state<string[] | null>(null);
  let open = $state<{ weekday: number; time: string; cls: TimetableClass; rule?: Rule } | null>(null);
  let title: HTMLElement | undefined = $state();

  onMount(() => { tick().then(() => title?.focus()); });

  const types = $derived(app.timetable?.types ?? []);
  const active = $derived(filters ?? types);
  const ruleOf = (w: number, t: string, ty: string) => app.rules.find((r) => r.weekday === w && r.time === t && r.type === ty);
  const count = (i: number) => app.rules.filter((r) => r.weekday === i).length;
  const slots = $derived(
    (app.timetable?.days[String(dow)] ?? [])
      .map((s) => ({ time: s.time, classes: s.classes.filter((c) => (c.hidden_by_default ? showAll : active.includes(c.type))) }))
      .filter((s) => s.classes.length),
  );
  const part = (t: string) => (t < "11:00" ? "Morning" : t < "16:00" ? "Lunchtime" : "Evening");
  const parts = $derived(["Morning", "Lunchtime", "Evening"].map((p) => ({ p, slots: slots.filter((s) => part(s.time) === p) })).filter((g) => g.slots.length));

  function toggle(t: string) {
    const cur = new Set(active);
    cur.has(t) ? cur.delete(t) : cur.add(t);
    filters = [...cur];
  }
  function choose(weekday: number, time: string, ty: string) {
    if (app.offline) return app.toast("You’re offline. Changes are disabled.");
    const cls = app.timetable?.days[String(weekday)]?.find((s) => s.time === time)?.classes.find((c) => c.type === ty);
    if (cls) open = { weekday, time, cls, rule: ruleOf(weekday, time, ty) };
  }
</script>

<svelte:window onkeydown={(e) => { if (e.key === "Escape" && !open && !document.querySelector(".sheet")) onback(); }} />
<button class="back" onclick={onback}><span aria-hidden="true">‹</span> Every week</button>
<h2 class="dayh" tabindex="-1" bind:this={title} style="margin-top:2px">Add a weekly class</h2>
<p class="s" style="margin:0 6px 8px">Pick a day, then tap a class. The app books it every week.</p>

<div class="days">
  {#each DAY_SHORT as d, i}
    <button class={["d", dow === i && "on"]} aria-pressed={dow === i} aria-label="{DAY_FULL[i]}, {count(i)} weekly {count(i) === 1 ? "class" : "classes"}" onclick={() => (dow = i)}>
      <small>{d}</small><span class="dots" aria-hidden="true">{#each Array(Math.min(count(i), 3)) as _}<i></i>{/each}</span>
    </button>
  {/each}
</div>
<div class="chips tight flt" role="group" aria-label="Class types">
  {#each types as t}<button class={["chip", active.includes(t) && "on"]} aria-pressed={active.includes(t)} onclick={() => toggle(t)}>{t}</button>{/each}
</div>

{#if !app.timetable}
  <Skeleton kind="rows" n={4} />
{:else if !(app.timetable.days[String(dow)] ?? []).length}
  <Empty icon="moon" title="No classes on {DAY_FULL[dow]}s" text="The gym doesn’t run its usual classes that day. Try another day." />
{:else if !slots.length}
  <Empty icon="barbell" title="Nothing for these types" text="Turn a class type back on above." />
{:else}
  {#each parts as g (g.p)}
    <div class="lbl"><span>{g.p}</span></div>
    <div class="card tight">
      {#each g.slots as s (s.time)}
        <div class="slot">
          <div class="tm">{s.time}</div>
          <div class="opts">
            {#each s.classes as c (c.type)}
              {const r = $derived(ruleOf(dow, s.time, c.type))}
              <button class={["opt", !!r && "on"]} aria-pressed={!!r} onclick={() => choose(dow, s.time, c.type)}>
                <span class="grow">
                  <span class="t">{c.type}</span>{#if c.type !== "CrossFit" && (c.names.length > 1 || c.names[0] !== c.type)}<span class="s"> · {c.names.length > 1 ? c.names.length + " kinds of class" : c.names[0]}</span>{/if}
                  {#if r?.exact_name}<span class="s" style="display:block">only “{r.exact_name}”</span>{/if}
                </span>
                {#if r}<span class="added">Added</span>{:else}<span class="plus" aria-hidden="true">+</span>{/if}
              </button>
            {/each}
          </div>
        </div>
      {/each}
    </div>
  {/each}
{/if}
<div class="s" style="padding:0 6px">
  <button class="link" style="padding:0" onclick={() => (showAll = !showAll)}>{showAll ? "Hide Open Gym & Intro" : "Show Open Gym & Intro"}</button><br />
  Based on the usual timetable over the next 4 weeks. Closed days are skipped.
</div>

{#if open}<RuleSheet {...open} onclose={() => (open = null)} />{/if}
