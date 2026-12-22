<script lang="ts">
  import { app } from "../lib/state.svelte";
  // A one-time explanation at the top of a screen. "Got it" hides it for good; the ? button brings the full help back.
  let { id, title, text }: { id: string; title: string; text: string } = $props();
</script>

{#if app.setupDone() && !app.loading && !app.hintsSeen.includes(id)}
  <aside class="hint" aria-label="Tip">
    <div class="grow"><b>{title}</b><p>{text}</p></div>
    <button class="link" onclick={() => app.dismissHint(id)}>Got it</button>
  </aside>
{/if}
