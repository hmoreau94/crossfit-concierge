<script lang="ts">
  import Sheet from "./Sheet.svelte";
  let { tab, onclose }: { tab: "t" | "w" | "c" | "o"; onclose: () => void } = $props();

  type Item = { term: string; text: string; pill?: [string, string] };
  const HELP: Record<string, { title: string; intro: string; items: Item[] }> = {
    t: {
      title: "Today", intro: "Your next class and today’s workout, in one place.",
      items: [
        { term: "Next class", text: "The soonest class you’re booked into, or that the app will book for you. The time left counts down." },
        { term: "Today’s workout", text: "The gym’s workout for your level. Choose your level and kg or lb once; the app remembers." },
        { term: "Coming up", text: "The next classes after that. Tap Whole week to see all of them." },
      ],
    },
    w: {
      title: "This week", intro: "What the app has done, and will do, for you over the next days.",
      items: [
        { term: "Booked", pill: ["ok", "✓"], text: "You have a place on Deciplus." },
        { term: "Will book", pill: ["ok", "✓"], text: "One of your rules matches. The app books it as soon as Deciplus opens the class." },
        { term: "Waitlist", pill: ["wl", "⏳"], text: "The class is full and you’re on the waiting list. “Will waitlist” means the app will join it." },
        { term: "Skipped", pill: ["skip", "⊘"], text: "The app left this one out. The reason shows under the class." },
        { term: "Gym closed", pill: ["skip", "⊘"], text: "The gym has no classes that day, so nothing is booked." },
        { term: "Done", pill: ["skip", "✓"], text: "Today’s class has already taken place." },
        { term: "Away", pill: ["skip", "⏸"], text: "You’re away that day, so nothing is booked." },
        { term: "Away dates", text: "Pick your first and last day away. Nothing is booked on those two days or between them. If classes are already booked then, you choose to keep or cancel them. Ending your away dates early books the classes your rules ask for." },
      ],
    },
    c: {
      title: "My classes", intro: "Your rules: the classes you want booked every week.",
      items: [
        { term: "Add a rule", text: "Pick a day, then tap a class time. The check mark means a rule exists." },
        { term: "Change or remove", text: "Tap a rule again, in the list at the top or in the day, to edit or delete it." },
        { term: "Class types", text: "The chips choose which kinds of class you see. Open Gym and Intro are hidden until you ask." },
      ],
    },
    o: {
      title: "WOD", intro: "The gym’s workout of the day, for each level.",
      items: [
        { term: "Days", text: "Tap a day to read it. The arrows move a week at a time." },
        { term: "Level", text: "Pick your level and the loads shown change with it." },
        { term: "Metric or imperial", text: "Choose kg and metres, or lb and feet, in your profile (tap your initial at the top)." },
        { term: "Not there yet?", text: "The gym usually posts tomorrow’s workout the evening before." },
      ],
    },
  };
  const h = $derived(HELP[tab]);
</script>

<Sheet {onclose}>
  <div class="help">
    <h2>{h.title}</h2>
    <p class="s">{h.intro}</p>
    <dl>
      {#each h.items as it (it.term)}
        <dt>{#if it.pill}<span class="pill {it.pill[0]}"><span aria-hidden="true">{it.pill[1]}</span>{it.term}</span>{:else}{it.term}{/if}</dt>
        <dd>{it.text}</dd>
      {/each}
    </dl>
    <button class="btn" onclick={onclose}>Got it</button>
  </div>
</Sheet>
