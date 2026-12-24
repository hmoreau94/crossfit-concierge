<script lang="ts">
  import Sheet from "./Sheet.svelte";
  import { api } from "../lib/api";
  import { app } from "../lib/state.svelte";
  import { DAY_FULL } from "../lib/format";
  import type { Rule, TimetableClass } from "../lib/types";

  let props: { weekday: number; time: string; cls: TimetableClass; rule?: Rule; onclose: () => void } = $props();
  // Copy once: the parent clears its state when the sheet closes, and these props read from it.
  // svelte-ignore state_referenced_locally
  const { weekday, time, cls, rule, onclose } = props;

  const many = cls.names.length > 1;
  let exact = $state<string | null>(rule?.exact_name ?? null);

  /** The request on its way: a second tap must not send it again. Closing the sheet meanwhile is fine, the message still says how it went. */
  let busy = $state<"" | "save" | "remove">("");
  let closed = false;
  const close = () => { if (!closed) { closed = true; onclose(); } };

  async function save() {
    if (busy) return;
    busy = "save";
    const body = { weekday, time, type: cls.type, exact_name: exact };
    const out = await app.guard(() => (rule ? api.patchRule(rule.id, { exact_name: exact }) : api.addRule(body)));
    busy = "";
    if (!out) return;
    close();
    app.toast((rule ? "Saved. " : "Added. ") + DAY_FULL[weekday].slice(0, 3) + " " + time + " is booked every week.");
    await app.reloadRules();
  }

  async function remove() {
    if (!rule || busy) return;
    busy = "remove";
    const ok = await app.guard(async () => (await api.deleteRule(rule.id), true));
    busy = "";
    if (!ok) return;
    close();
    app.toast("Weekly class removed");
    await app.reloadRules();
  }
</script>

<Sheet onclose={close}>
  <h2>{rule ? "Your weekly class" : "Add to your weekly classes?"}</h2>
  <div class="s" style="margin-bottom:12px">Every {DAY_FULL[weekday]} at {time} · {cls.type}</div>
  <button class={["opt", !exact && "on"]} disabled={!!busy} aria-pressed={!exact} style="margin-bottom:8px" onclick={() => (exact = null)}>
    <span class="grow">
      <span class="t">{many ? "Any " + cls.type + " class at this time" : cls.names[0]}</span>
      <span class="s" style="display:block">{many ? cls.names.slice(0, 4).join(", ") + (cls.names.length > 4 ? "…" : "") + ": whichever runs." : "Booked every week at this time. If the gym renames the class, it’s still booked."}</span>
    </span><span class="chk" aria-hidden="true">✓</span>
  </button>
  {#if many}
    <button class={["opt", !!exact && "on"]} disabled={!!busy} aria-pressed={!!exact} onclick={() => (exact = exact ?? cls.names[0])}>
      <span class="grow"><span class="t">Only one kind of class</span><span class="s" style="display:block">Skips the weeks when something else runs.</span></span><span class="chk" aria-hidden="true">✓</span>
    </button>
    {#if exact}
      <div class="chips" style="margin-top:8px">
        {#each cls.names as n}<button class={["chip", exact === n && "on"]} disabled={!!busy} aria-pressed={exact === n} onclick={() => (exact = n)}>{n}</button>{/each}
      </div>
    {/if}
  {/if}
  <div class="s" style="margin:10px 0 0">If it’s full, we join the waitlist.</div>
  <button class="btn" disabled={app.offline} aria-disabled={!!busy} onclick={save}>{busy === "save" ? (rule ? "Saving…" : "Adding…") : rule ? "Save changes" : "Add to my weekly classes"}</button>
  {#if rule}<button class="btn del" disabled={app.offline} aria-disabled={!!busy} onclick={remove}>{busy === "remove" ? "Removing…" : "Remove weekly class"}</button>{/if}
  <button class="btn g" onclick={close}>Cancel</button>
</Sheet>
