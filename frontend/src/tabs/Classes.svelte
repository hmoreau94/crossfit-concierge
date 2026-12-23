<script lang="ts">
  import Empty from "../components/Empty.svelte";
  import Skeleton from "../components/Skeleton.svelte";
    import { app } from "../lib/state.svelte";
  import { DAY_FULL, DAY_SHORT, ruleText } from "../lib/format";
  import RuleSheet from "../components/RuleSheet.svelte";
  import type { Rule, TimetableClass } from "../lib/types";

  let dow = $state((new Date().getDay() + 6) % 7);
  let showAll = $state(false);
  let rulesAll = $state(false);
  let filters = $state<string[] | null>(null);
  let open = $state<{ weekday: number; time: string; cls: TimetableClass; rule?: Rule } | null>(null);

  const types = $derived(app.timetable?.types ?? []);
  const active = $derived(filters ?? types);
  const ruleOf = (w: number, t: string, ty: string) => app.rules.find((r) => r.weekday === w && r.time === t && r.type === ty);
  const slots = $derived(
    (app.timetable?.days[String(dow)] ?? [])
      .map((s) => ({ time: s.time, classes: s.classes.filter((c) => (c.hidden_by_default ? showAll : active.includes(c.type))) }))
      .filter((s) => s.classes.length),
  );
  const shownRules = $derived(rulesAll ? app.rules : app.rules.slice(0, 4));

  function toggle(t: string) {
    const cur = new Set(active);
    cur.has(t) ? cur.delete(t) : cur.add(t);
    filters = [...cur];
  }

  function pick(weekday: number, time: string, ty: string) {
    if (app.offline) return app.toast("You’re offline. Changes are disabled.");
    const cls = app.timetable?.days[String(weekday)]?.find((s) => s.time === time)?.classes.find((c) => c.type === ty);
    if (cls) open = { weekday, time, cls, rule: ruleOf(weekday, time, ty) };
  }
</script>

<div class="lbl">
  <span>My weekly rules ({app.rules.length})</span>
  {#if app.rules.length > 4}<button onclick={() => (rulesAll = !rulesAll)}>{rulesAll ? "Show less" : "Show all"}</button>{/if}
</div>
<div class="card tight">
  {#each shownRules as r (r.id)}
    <button class="rule" onclick={() => pick(r.weekday, r.time, r.type)}>
      <span class="dw">{DAY_SHORT[r.weekday]}</span><span class="t">{r.time}</span><span class="s grow">{ruleText(r)}</span><span class="s">›</span>
    </button>
  {:else}
    <Empty icon="calendar" title="No rules yet" text="Pick a day below and tap a class time. The app then books it every week." />
  {/each}
</div>

<div class="lbl step"><span>Pick a class to book every week</span></div>
<div class="chips tight flt">
  {#each types as t}<button class={["chip", active.includes(t) && "on"]} aria-pressed={active.includes(t)} onclick={() => toggle(t)}>{t}</button>{/each}
</div>
<div class="days">
  {#each DAY_SHORT as d, i}
    <button class={["d", dow === i && "on"]} aria-pressed={dow === i} aria-label="{DAY_FULL[i]}, {app.rules.filter((r) => r.weekday === i).length} {app.rules.filter((r) => r.weekday === i).length === 1 ? "rule" : "rules"}" onclick={() => (dow = i)}>
      <small>{d}</small><span class="dots" aria-hidden="true">{#each Array(Math.min(app.rules.filter((r) => r.weekday === i).length, 3)) as _}<i></i>{/each}</span>
    </button>
  {/each}
</div>

{#if !app.timetable}
  <Skeleton kind="rows" n={4} />
{:else if !(app.timetable.days[String(dow)] ?? []).length}
  <Empty icon="moon" title="No classes on {DAY_FULL[dow]}s" text="The gym doesn’t run its usual classes that day. Try another day." />
{:else if !slots.length}
  <Empty icon="barbell" title="Nothing for these filters" text="Turn a class type back on above." />
{:else}
  <div class="card tight">
    {#each slots as s (s.time)}
      <div class="slot">
        <div class="tm">{s.time}</div>
        <div class="opts">
          {#each s.classes as c (c.type)}
            {const r = $derived(ruleOf(dow, s.time, c.type))}
            <button class={["opt", !!r && "on"]} aria-pressed={!!r} onclick={() => pick(dow, s.time, c.type)}>
              <span class="grow">
                <span class="t">{c.type}</span>{#if c.type !== "CrossFit" && (c.names.length > 1 || c.names[0] !== c.type)}<span class="s"> · {c.names.length > 1 ? c.names.length + " kinds of class" : c.names[0]}</span>{/if}
                {#if r?.exact_name}<span class="s" style="display:block">only “{r.exact_name}”</span>{/if}
              </span>
              <span class="chk" aria-hidden="true">✓</span>
            </button>
          {/each}
        </div>
      </div>
    {/each}
  </div>
{/if}
<div class="s" style="padding:0 6px">
  <button class="link" style="padding:0" onclick={() => (showAll = !showAll)}>{showAll ? "Hide Open Gym & Intro" : "Show Open Gym & Intro"}</button><br />
  Based on the usual timetable over the next 4 weeks. Closed days are skipped.
</div>

{#if open}<RuleSheet {...open} onclose={() => (open = null)} />{/if}
