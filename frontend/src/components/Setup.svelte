<script lang="ts">
  import Connect from "./Connect.svelte";
  import HomeScreen from "./HomeScreen.svelte";
  import UnitsPicker from "./UnitsPicker.svelte";
  import { app } from "../lib/state.svelte";
  import { LEVELS } from "../lib/levels";
  import { installed, phone } from "../lib/install";

  // In a phone's browser, the Home Screen comes first: on iPhone the installed app does not share the browser's sign-in
  // or settings, so the rest of the setup is best done there. The other steps keep their numbers, 1 to 3.
  const home = !!phone && !installed();
  const NAMES = [...(home ? ["Add to your Home Screen"] : []), "Connect Deciplus", "Your level", "Your first class"];
  let homeDone = $state(!home);
  let step = $state<2 | 3>(2);
  // Not connected yet: always the first step. Afterwards the person moves on by hand.
  const at = $derived(!homeDone ? 0 : app.me?.has_deciplus ? step : 1);
  const pos = $derived(home ? at : at - 1);

  function finish(toClasses: boolean) {
    app.finishSetup();
    if (toClasses) { app.scheduleView = "wk"; app.openPicker = true; app.tab = "schedule"; }
  }
</script>

<div id="app" class="auth setup">
  <ol class="steps" aria-label="Setup progress">
    {#each NAMES as n, i (n)}<li class={[i < pos && "done", i === pos && "now"]} aria-current={i === pos ? "step" : undefined}><span class="sr">{n}</span></li>{/each}
  </ol>
  <p class="s" aria-live="polite">Step {pos + 1} of {NAMES.length} · {NAMES[pos]}</p>

  {#if at === 0}
    <h1>Add to your Home Screen</h1>
    <p class="s">Your account is ready. Add the app now, then finish the setup from its icon.</p>
    <HomeScreen />
    <button class="btn g" onclick={() => (homeDone = true)}>Continue in the browser</button>
  {:else if at === 1}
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
