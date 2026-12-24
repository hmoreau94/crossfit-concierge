<script lang="ts">
  import Sheet from "./Sheet.svelte";
  let { tab, onclose }: { tab: "today" | "schedule" | "wod"; onclose: () => void } = $props();

  type Item = { term: string; text: string; pill?: [string, string] };
  const HELP: Record<string, { title: string; intro: string; items: Item[] }> = {
    today: {
      title: "Today", intro: "Your next class and today’s workout, in one place.",
      items: [
        { term: "Next class", text: "The soonest class you’re booked into, or that the app will book for you. The time left counts down." },
        { term: "Today’s workout", text: "The gym’s workout for your level. Choose your level and kg or lb here; the app remembers." },
        { term: "Level", text: "Rx is the workout as written. The other levels scale the loads and movements." },
        { term: "Tomorrow and the week", text: "Opens the WOD tab on tomorrow. Your booked classes are in Schedule." },
      ],
    },
    schedule: {
      title: "Schedule", intro: "What the app has done, and will do, for you.",
      items: [
        { term: "Upcoming", text: "Your next days: booked classes, and the ones the app will book when the gym opens them." },
        { term: "Every week", text: "The classes you want booked every week. Tap Add a weekly class, pick a day, then tap a class." },
        { term: "Booked", pill: ["ok", "✓"], text: "You have a place on Deciplus." },
        { term: "Will book", pill: ["ok", "✓"], text: "One of your weekly classes matches. The app books it as soon as Deciplus opens the class." },
        { term: "Waitlist", pill: ["wl", "⏳"], text: "The class is full and you’re on the waiting list. “Will waitlist” means the app will join it." },
        { term: "Not booked", pill: ["bad", "!"], text: "The app tried and could not book it. The reason shows under the class." },
        { term: "Skipped", pill: ["skip", "⊘"], text: "The app left this one out. The reason shows under the class." },
        { term: "Gym closed", pill: ["skip", "⊘"], text: "The gym has no classes that day, so nothing is booked." },
        { term: "Away", pill: ["skip", "⏸"], text: "You’re away that day, so nothing is booked." },
        { term: "Away dates", text: "Pick your first and last day away. Nothing is booked on those two days or between them. If classes are already booked then, you choose to keep or cancel them." },
      ],
    },
    wod: {
      title: "WOD", intro: "The gym’s workout of the day, for each level.",
      items: [
        { term: "Days", text: "Tap a day to read it. The arrows move a week at a time. A moon means the gym is closed (the workout is still shown when the gym posted one); an empty circle means the workout isn’t posted yet." },
        { term: "Whole week", text: "Every workout of the week in one list. Share week sends it as a message, for the level and units you chose." },
        { term: "Level and units", text: "Pick your level and kg or lb; the loads shown change with them." },
        { term: "Not there yet?", text: "The gym usually posts tomorrow’s workout the evening before. Pull down to check again." },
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
