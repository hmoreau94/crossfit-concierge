<script lang="ts">
  import type { Snippet } from "svelte";
  let { onclose, children }: { onclose: () => void; children: Snippet } = $props();
</script>

<svelte:window onkeydown={(e) => e.key === "Escape" && onclose()} />
<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="sheet on" onclick={(e) => e.target === e.currentTarget && onclose()}>
  <div role="dialog" aria-modal="true">
    <div class="grab"></div>
    {@render children()}
  </div>
</div>
