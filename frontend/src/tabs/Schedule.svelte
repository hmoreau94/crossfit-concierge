<script lang="ts">
  import { onMount, tick } from "svelte";
  import { app } from "../lib/state.svelte";
  import Upcoming from "./schedule/Upcoming.svelte";
  import Weekly from "./schedule/Weekly.svelte";
  import Picker from "./schedule/Picker.svelte";

  let picking = $state(false);
  const view = $derived(app.scheduleView);

  // A member with no weekly class yet lands on "Every week", once, when the first answer is in.
  let decided = false;
  $effect(() => {
    if (decided || app.loading) return;
    decided = true;
    if (app.rules.length === 0) app.scheduleView = "wk";
  });

  onMount(() => {
    if (app.openPicker) { app.openPicker = false; app.scheduleView = "wk"; decided = true; picking = true; }
  });

  async function closePicker() {
    picking = false;
    app.scheduleView = "wk";
    await tick();
    document.querySelector<HTMLElement>("[data-add-weekly]")?.focus();
  }

  const SEGS = [["up", "Upcoming"], ["wk", "Every week"]] as const;
  function pick(k: "up" | "wk") { decided = true; app.scheduleView = k; }
  async function key(e: KeyboardEvent) {
    const to = e.key === "ArrowLeft" || e.key === "Home" ? "up" : e.key === "ArrowRight" || e.key === "End" ? "wk" : null;
    if (!to) return;
    e.preventDefault();
    const bar = e.currentTarget as HTMLElement;
    pick(to);
    await tick();
    bar.querySelector<HTMLElement>('[aria-selected="true"]')?.focus();
  }
</script>

{#if picking}
  <Picker onback={closePicker} />
{:else}
  <!-- svelte-ignore a11y_interactive_supports_focus -->
  <div class="seg main" role="tablist" aria-label="Schedule" onkeydown={key}>
    {#each SEGS as [k, name] (k)}
      <button role="tab" id="seg-{k}" aria-controls="seg-panel" aria-selected={view === k} tabindex={view === k ? 0 : -1} class={[view === k && "on"]} onclick={() => pick(k)}>{name}</button>
    {/each}
  </div>
  <div id="seg-panel" role="tabpanel" aria-labelledby="seg-{view}">
    {#if view === "up"}<Upcoming />{:else}<Weekly onadd={() => (picking = true)} />{/if}
  </div>
{/if}
