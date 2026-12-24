<script lang="ts">
  import { phone } from "../lib/install";
  import { app } from "../lib/state.svelte";
</script>

{#snippet ios()}
  <ol class="how">
    <li>Tap <b>Share</b> <svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V3M8 7l4-4 4 4M7 11H5v10h14V11h-2"/></svg> in Safari. Can’t see it? Tap <b>•••</b> first.</li>
    <li>Scroll down, tap <b>Add to Home Screen</b>, then <b>Add</b>.</li>
    <li>Open <b>Crossfit</b> from your Home Screen and sign in once{#if app.me}{" "}with <b class="mail">{app.me.email}</b>{/if}.</li>
  </ol>
{/snippet}
{#snippet android()}
  <ol class="how">
    <li>In Chrome, tap the <b>⋮</b> menu.</li>
    <li>Tap <b>Add to Home screen</b>, then <b>Install</b>.</li>
    <li>Open <b>Crossfit</b> from your Home screen.</li>
  </ol>
{/snippet}

{#if phone === "ios"}{@render ios()}
{:else if phone === "android"}{@render android()}
{:else}
  <h3>iPhone and iPad</h3>{@render ios()}
  <h3>Android</h3>{@render android()}
{/if}
