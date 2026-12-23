<script lang="ts">
  import { api, ApiError } from "../lib/api";
  import { app } from "../lib/state.svelte";

  let { onclose = null }: { onclose?: (() => void) | null } = $props();
  let email = $state(app.me?.deciplus_email ?? "");
  let password = $state("");
  let busy = $state(false);
  let err = $state<ApiError | null>(null);

  async function submit(e: Event) {
    e.preventDefault();
    busy = true; err = null;
    try {
      app.me = await api.setDeciplus(email, password);
      password = "";
      await app.loadAll();
      onclose?.();
    } catch (x) {
      err = x instanceof ApiError ? x : null;
    }
    busy = false;
  }
</script>

<form onsubmit={submit}>
  <h2>Connect Deciplus</h2>
  <p class="s">Use the email and password you use on the gym’s Deciplus site. We check them once, then keep the password encrypted on this server. {app.health?.dry_run ? "It’s only used to read your classes (practice mode: nothing is booked)." : "It’s only used to read your classes and to book the ones you picked."}</p>
  <label>Deciplus email<input type="email" bind:value={email} autocomplete="username" required /></label>
  <label>Deciplus password<input type="password" bind:value={password} autocomplete="current-password" required /></label>
  {#if err}<div class="err" role="alert"><b>{err.title}.</b> {err.message}</div>{/if}
  <button class="btn" disabled={busy}>{busy ? "Checking…" : "Connect"}</button>
</form>
