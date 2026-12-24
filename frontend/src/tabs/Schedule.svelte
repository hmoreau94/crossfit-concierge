<script lang="ts">
  import { onMount, tick } from "svelte";
  import { app } from "../lib/state.svelte";
  import Tabs from "../components/Tabs.svelte";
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
</script>

{#if picking}
  <Picker onback={closePicker} />
{:else}
  <Tabs label="Schedule" items={SEGS} value={view} onpick={pick}>
    {#if view === "up"}<Upcoming />{:else}<Weekly onadd={() => (picking = true)} />{/if}
  </Tabs>
{/if}
