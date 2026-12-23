<script lang="ts">
  import Empty from "../../components/Empty.svelte";
  import RuleSheet from "../../components/RuleSheet.svelte";
  import { app } from "../../lib/state.svelte";
  import { DAY_FULL, ruleText } from "../../lib/format";
  import type { Rule, TimetableClass } from "../../lib/types";

  let { onadd }: { onadd: () => void } = $props();
  let open = $state<{ weekday: number; time: string; cls: TimetableClass; rule?: Rule } | null>(null);

  const byDay = $derived(DAY_FULL.map((name, i) => ({ name, rules: app.rules.filter((r) => r.weekday === i).sort((a, b) => a.time.localeCompare(b.time)) })).filter((d) => d.rules.length));

  function edit(r: Rule) {
    if (app.offline) return app.toast("You’re offline. Changes are disabled.");
    const cls = app.timetable?.days[String(r.weekday)]?.find((s) => s.time === r.time)?.classes.find((c) => c.type === r.type);
    if (cls) open = { weekday: r.weekday, time: r.time, cls, rule: r };
    else app.toast("The gym no longer runs this class at this time.");
  }
</script>

<div class="lbl"><span>Your weekly classes ({app.rules.length})</span></div>
{#if app.rules.length}
  <div class="card tight">
    {#each byDay as d (d.name)}
      {#each d.rules as r (r.id)}
        <button class="rule" onclick={() => edit(r)}>
          <span class="dw">{d.name.slice(0, 3)}</span><span class="t">{r.time}</span><span class="s grow">{ruleText(r)}</span><span class="s" aria-hidden="true">›</span>
        </button>
      {/each}
    {/each}
  </div>
{:else}
  <Empty icon="calendar" title="No weekly classes yet" text="Pick a class below. The app then books it every week." />
{/if}
<button class="btn" disabled={app.offline} onclick={onadd}>Add a weekly class</button>

{#if open}<RuleSheet {...open} onclose={() => (open = null)} />{/if}
