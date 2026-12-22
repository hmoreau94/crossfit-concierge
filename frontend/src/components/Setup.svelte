<script lang="ts">
  import Connect from "./Connect.svelte";
  import { app } from "../lib/state.svelte";

  const LEVELS = ["Rx", "Intermediate", "Beginner", "Masters 55+", "At-Home"];
  const NAMES = ["Connect Deciplus", "Your level", "Your first class"];
  let step = $state<2 | 3>(2);
  // Not connected yet: always the first step. Afterwards the person moves on by hand.
  const at = $derived(app.me?.has_deciplus ? step : 1);

  function finish(toClasses: boolean) {
    app.finishSetup();
    if (toClasses) app.tab = "c";
  }
</script>

<div id="app" class="auth setup">
  <ol class="steps" aria-label="Setup progress">
    {#each NAMES as n, i (n)}<li class:done={i + 1 < at} class:now={i + 1 === at} aria-current={i + 1 === at ? "step" : undefined}><span class="sr">{n}</span></li>{/each}
  </ol>
  <p class="s" aria-live="polite">Step {at} of 3 · {NAMES[at - 1]}</p>

  {#if at === 1}
    <Connect />
    <button class="btn g" onclick={() => app.signOut()}>Sign out</button>
  {:else if at === 2}
    <h1>What’s your level?</h1>
    <p class="s">Workouts show the loads for your level. You can change it any time.</p>
    <div class="chips" role="group" aria-label="Level">
      {#each LEVELS as l (l)}<button class="chip" class:on={app.level === l} aria-pressed={app.level === l} onclick={() => app.setLevel(l)}>{l}</button>{/each}
    </div>
    <h2 class="h-s" style="margin-top:8px">Weights in</h2>
    <div class="seg" role="group" aria-label="Units">
      <button class:on={app.units === "kg"} aria-pressed={app.units === "kg"} onclick={() => app.setUnits("kg")}>kg</button>
      <button class:on={app.units === "lb"} aria-pressed={app.units === "lb"} onclick={() => app.setUnits("lb")}>lb</button>
    </div>
    <button class="btn" onclick={() => (step = 3)}>Continue</button>
  {:else}
    <h1>Pick your classes</h1>
    <p class="s">A rule is a class you want every week.</p>
    <ol class="how">
      <li>Open My classes, choose a day and tap a class time.</li>
      <li>The app books it for you as soon as Deciplus opens it.</li>
      <li>This week shows what’s booked, and what’s coming.</li>
    </ol>
    {#if app.health?.dry_run}<div class="banner info"><div><b>Practice mode</b>Nothing is booked for real yet. You’ll see what would happen.</div></div>{/if}
    <button class="btn" onclick={() => finish(true)}>Pick my classes</button>
    <button class="btn g" onclick={() => finish(false)}>Skip for now</button>
  {/if}
</div>
