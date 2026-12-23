<script lang="ts">
  import Connect from "./Connect.svelte";
  import UnitsPicker from "./UnitsPicker.svelte";
  import { app } from "../lib/state.svelte";
  import { LEVELS } from "../lib/levels";

  const NAMES = ["Connect Deciplus", "Your level", "Your first class"];
  let step = $state<2 | 3>(2);
  // Not connected yet: always the first step. Afterwards the person moves on by hand.
  const at = $derived(app.me?.has_deciplus ? step : 1);

  function finish(toClasses: boolean) {
    app.finishSetup();
    if (toClasses) { app.scheduleView = "wk"; app.openPicker = true; app.tab = "schedule"; }
  }
</script>

<div id="app" class="auth setup">
  <ol class="steps" aria-label="Setup progress">
    {#each NAMES as n, i (n)}<li class={[i + 1 < at && "done", i + 1 === at && "now"]} aria-current={i + 1 === at ? "step" : undefined}><span class="sr">{n}</span></li>{/each}
  </ol>
  <p class="s" aria-live="polite">Step {at} of 3 · {NAMES[at - 1]}</p>

  {#if at === 1}
    <Connect />
    <button class="btn g" onclick={() => app.signOut()}>Sign out</button>
  {:else if at === 2}
    <h1>What’s your level?</h1>
    <p class="s">Workouts show the loads for your level. Rx is the workout as written; the others are scaled. You can change it any time.</p>
    <div class="chips" role="group" aria-label="Level">
      {#each LEVELS as l (l)}<button class={["chip", app.level === l && "on"]} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
    </div>
    <h2 class="h-s" style="margin-top:8px">Measurement system</h2>
    <UnitsPicker />
    <button class="btn" onclick={() => (step = 3)}>Continue</button>
  {:else}
    <h1>Pick your classes</h1>
    <p class="s">A weekly class is one you want booked every week.</p>
    <ol class="how">
      <li>Choose a day and tap a class.</li>
      <li>The app books it for you as soon as Deciplus opens it.</li>
      <li>Schedule shows what’s booked, and what’s coming.</li>
    </ol>
    <button class="btn" onclick={() => finish(true)}>Pick my classes</button>
    <button class="btn g" onclick={() => finish(false)}>Skip for now</button>
  {/if}
</div>
