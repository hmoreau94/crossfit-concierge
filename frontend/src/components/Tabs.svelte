<script lang="ts" generics="K extends string">
  import type { Snippet } from "svelte";
  import { tick } from "svelte";
  // Two views of one screen. Arrow keys move between them; the panel below belongs to the chosen one.
  let { label, items, value, onpick, children }: { label: string; items: readonly (readonly [K, string])[]; value: K; onpick: (k: K) => void; children: Snippet } = $props();

  async function key(e: KeyboardEvent) {
    const to = e.key === "ArrowLeft" || e.key === "Home" ? items[0][0] : e.key === "ArrowRight" || e.key === "End" ? items[items.length - 1][0] : null;
    if (!to) return;
    e.preventDefault();
    const bar = e.currentTarget as HTMLElement;
    onpick(to);
    await tick();
    bar.querySelector<HTMLElement>('[aria-selected="true"]')?.focus();
  }
</script>

<!-- svelte-ignore a11y_interactive_supports_focus -->
<div class="seg main" role="tablist" aria-label={label} onkeydown={key}>
  {#each items as [k, name] (k)}
    <button role="tab" id="seg-{k}" aria-controls="seg-panel" aria-selected={value === k} tabindex={value === k ? 0 : -1} class={[value === k && "on"]} onclick={() => onpick(k)}>{name}</button>
  {/each}
</div>
<div id="seg-panel" role="tabpanel" aria-labelledby="seg-{value}">{@render children()}</div>
