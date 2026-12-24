<script lang="ts">
  import type { Block } from "../lib/types";
  import { KIND, eff, head, heading, lines, sorted, title, type Units } from "../lib/wodparse";

  let { blocks, units, warmup = null }: { blocks: Block[]; units: Units; warmup?: string | null } = $props();
  const list = $derived(sorted(blocks, units));
  const mainAt = $derived(list.findIndex((b) => eff(b, units) === "wod"));
</script>

{#if warmup}<details class="card board warm"><summary><span class="tag">Warm-up</span></summary><div class="wl-note">{warmup}</div></details>{/if}
{#each list as b, i}
  {const k = $derived(eff(b, units))}
  <section class={["card board", i === mainAt && "main"]}>
    <div class="bh"><span class="ki" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{#if k === "strength"}<path d="M6.5 6.5v11M17.5 6.5v11M3.5 9v6M20.5 9v6M6.5 12h11"/>{:else if k === "skill"}<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".8" fill="currentColor"/>{:else}<circle cx="12" cy="13.5" r="7"/><path d="M12 13.5V9.5M9.5 3h5M12 3v3.5"/>{/if}</svg></span><div class="bt"><span class="tag">{KIND[k] ?? k}{#if b.variant}<span class="vr">{" · "}{b.variant}</span>{/if}</span><h3 title={title(b, units)}>{heading(b, units)}</h3></div></div>
    <ul>
      {#each lines(b, units) as l}
        {#if "qty" in l && l.scheme}<li class="sc"><span>{l.rest}</span><b>{l.qty}</b>{#if l.extra}<small>{l.extra}</small>{/if}</li>
        {:else if "qty" in l}<li class="mv"><b>{l.qty}</b><span>{l.rest}{#if l.extra}<small>{l.extra}</small>{/if}</span></li>
        {:else if l.kind === "sep"}<li class="sep" aria-hidden="true"><span>then</span></li>
        {:else}<li class={["nt", head(l.note) && "hd", l.note.endsWith(":") && !head(l.note) && "cap", l.kind === "rest" && "rest", l.kind === "meta" && "meta"]}>{l.note}</li>{/if}
      {/each}
    </ul>
  </section>
{/each}
