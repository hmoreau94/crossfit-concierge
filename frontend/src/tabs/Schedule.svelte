<script lang="ts">
  import { onMount } from "svelte";
  import { app } from "../lib/state.svelte";
  import { preloadCalendar } from "../lib/calendar";
  import Upcoming from "./schedule/Upcoming.svelte";
  import Weekly from "./schedule/Weekly.svelte";
  import Picker from "./schedule/Picker.svelte";

  let picking = $state(false);
  let touched = false;
  const view = $derived(!touched && !app.loading && app.rules.length === 0 ? "wk" : app.scheduleView);

  onMount(() => {
    preloadCalendar();
    if (app.openPicker) { app.openPicker = false; app.scheduleView = "wk"; touched = true; picking = true; }
  });

  const SEGS = [["up", "Upcoming"], ["wk", "Every week"]] as const;
  function pick(k: "up" | "wk") { touched = true; app.scheduleView = k; }
  function key(e: KeyboardEvent) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    pick(view === "up" ? "wk" : "up");
    (e.currentTarget as HTMLElement).querySelector<HTMLElement>('[aria-selected="true"]')?.focus();
  }
</script>

{#if picking}
  <Picker onback={() => { picking = false; app.scheduleView = "wk"; }} />
{:else}
  <!-- svelte-ignore a11y_interactive_supports_focus -->
  <div class="seg main" role="tablist" aria-label="Schedule" onkeydown={key}>
    {#each SEGS as [k, name] (k)}
      <button role="tab" aria-selected={view === k} tabindex={view === k ? 0 : -1} class={[view === k && "on"]} onclick={() => pick(k)}>{name}</button>
    {/each}
  </div>
  {#if view === "up"}<Upcoming />{:else}<Weekly onadd={() => (picking = true)} />{/if}
{/if}
